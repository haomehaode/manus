"""
验证智能体
负责校验任务执行结果
"""

from typing import Any, Dict, List, Optional
from ..models import TaskContext, ExecutionResult, SubTask, TaskStatus
from .base import BaseAgent
from .llm import OpenAIProvider
from .promp import Prompts
from loguru import logger
import json


class VerifierAgent(BaseAgent):
    """验证智能体"""
    
    def __init__(self):
        super().__init__(
            name="Verifier",
            agent_type="verifier",
            description="负责校验任务执行结果的智能体"
        )
        self.add_capability("result_validation")
        self.add_capability("quality_assessment")
        self.add_capability("error_detection")
        self.add_capability("result_optimization")
        
        # 初始化AI模型客户端
        self._init_ai_client()
    
    def _init_ai_client(self):
        """初始化AI模型客户端"""
        try:
            self.llm_provider = OpenAIProvider()
        except Exception as e:
            raise RuntimeError(f"无法初始化AI模型: {e}")
    
    async def process(self, context: TaskContext, **kwargs) -> ExecutionResult:
        """
        处理单任务结果验证
        
        Args:
            context: 任务上下文
            **kwargs: 其他参数，包含单个子任务执行结果
            
        Returns:
            ExecutionResult: 验证结果
        """
        try:
            # 获取单个子任务执行结果
            sub_task_result = kwargs.get("sub_task_result")
            sub_task = kwargs.get("sub_task")
            
            if not sub_task_result:
                return ExecutionResult(
                    success=False,
                    error_message="缺少子任务执行结果",
                    execution_time=0.0
                )
            
            # 验证子任务结果
            validation_result = await self._validate_task_result_with_ai(sub_task_result)
            
            # 基于验证结果判断是否需要重试
            if validation_result.get("is_valid", False) and validation_result.get("quality_score", 0) >= 70:
                # 结果质量足够好，不需要重试
                logger.info(f"子任务 {sub_task.name if sub_task else 'unknown'} 验证通过，质量分数: {validation_result.get('quality_score', 0)}")
                
                return ExecutionResult(
                    success=True,
                    data={
                        "validation_result": validation_result,
                        "needs_reexecution": False,
                        "message": "子任务验证通过，结果质量达标"
                    },
                    execution_time=0.0
                )
            else:
                # 结果质量不够好，需要重试
                logger.warning(f"子任务 {sub_task.name if sub_task else 'unknown'} 验证不通过，质量分数: {validation_result.get('quality_score', 0)}")
                
                return ExecutionResult(
                    success=True,  # 验证本身成功，但结果需要重试
                    data={
                        "validation_result": validation_result,
                        "needs_reexecution": True,
                        "message": "子任务验证不通过，建议重新执行"
                    },
                    execution_time=0.0
                )
            
        except Exception as e:
            logger.error(f"结果验证失败: {str(e)}")
            return ExecutionResult(
                success=False,
                error_message=f"结果验证失败: {str(e)}",
                execution_time=0.0
            )
    
    async def _validate_task_result_with_ai(self, result: Any) -> Dict[str, Any]:
        """使用AI模型验证单个任务的结果"""
        system_prompt = Prompts.TASK_VALIDATION

        # 处理不同类型的输入结果
        if hasattr(result, 'data') and result.data is not None:
            # 如果是ExecutionResult对象，提取其data属性
            result_data = result.data
        elif hasattr(result, '__dict__'):
            # 如果是其他对象，转换为字典
            result_data = result.__dict__
        else:
            # 如果已经是基本类型，直接使用
            result_data = result

        # 确保结果是可序列化的
        try:
            # 尝试序列化以验证数据格式
            json.dumps(result_data, ensure_ascii=False)
        except (TypeError, ValueError):
            # 如果无法序列化，转换为字符串
            result_data = str(result_data)

        user_prompt = f"""
            任务执行结果：
            {json.dumps(result_data, ensure_ascii=False, indent=2)}

            请对上述结果进行全面验证和质量评估。重点关注：
            1. 结果是否回答了用户的问题
            2. 信息的准确性和权威性
            3. 结果的完整性（是否包含必要信息）
            4. 是否需要额外处理或计算

            请基于我们的验证标准进行评估。
        """

        response = self.llm_provider.call(system_prompt, user_prompt)
        validation = json.loads(response.content)
        
        # 确保必要字段存在
        validation.setdefault("task_id", getattr(result, 'task_id', None))
        validation.setdefault("task_name", getattr(result, 'task_name', "任务验证"))
        validation.setdefault("is_valid", True)
        validation.setdefault("quality_score", 100.0)
        validation.setdefault("issues", [])
        validation.setdefault("suggestions", [])
        validation.setdefault("strengths", [])
        validation.setdefault("validation_details", "")
        
        logger.info(f"AI验证任务 {validation.get('task_name', 'unknown')} 结果: 分数={validation.get('quality_score', 0)}, 有效={validation.get('is_valid', True)}")
        return validation
    
    async def _make_reexecution_decision_with_ai(self, validation_result: Dict[str, Any], 
                                                task_result: Dict[str, Any]) -> Dict[str, Any]:
        """使用AI模型判断是否需要重新执行任务（单任务简化版）"""
        system_prompt = Prompts.REEXECUTION_DECISION

        user_prompt = f"""
            验证结果：
            {json.dumps(validation_result, ensure_ascii=False, indent=2)}

            任务结果：
            {json.dumps(task_result, ensure_ascii=False, indent=2)}

            请基于上述信息判断是否需要重新执行任务。
        """

        response = self.llm_provider.call(system_prompt, user_prompt)
        decision = json.loads(response.content)
        
        # 确保必要字段存在
        decision.setdefault("needs_reexecution", False)
        decision.setdefault("reason", "未提供决策理由")
        decision.setdefault("urgency_level", "medium")
        decision.setdefault("affected_tasks", [])
        decision.setdefault("reexecution_scope", "selective")
        decision.setdefault("estimated_impact", "未评估影响")
        decision.setdefault("recommended_actions", [])
        
        logger.info(f"AI重新执行决策: 需要重新执行={decision.get('needs_reexecution', False)}, 理由={decision.get('reason', '')}")
        return decision
    
    async def _generate_reexecution_plan_with_ai(self, task_result: Dict[str, Any], 
                                               validation_result: Dict[str, Any], 
                                               reexecution_decision: Dict[str, Any]) -> Dict[str, Any]:
        """使用AI模型生成重新执行计划（单任务简化版）"""
        system_prompt = Prompts.REEXECUTION_PLAN

        user_prompt = f"""
            任务结果：
            {json.dumps(task_result, ensure_ascii=False, indent=2)}

            验证结果：
            {json.dumps(validation_result, ensure_ascii=False, indent=2)}

            重新执行决策：
            {json.dumps(reexecution_decision, ensure_ascii=False, indent=2)}

            请基于上述信息生成详细的重新执行计划。
        """

        response = self.llm_provider.call(system_prompt, user_prompt)
        plan = json.loads(response.content)
        
        # 确保必要字段存在
        plan.setdefault("strategy", "selective_reexecution")
        plan.setdefault("tasks_to_reexecute", [])
        plan.setdefault("tasks_to_skip", [])
        plan.setdefault("modifications", {})
        plan.setdefault("estimated_total_time", 0)
        plan.setdefault("risk_assessment", "未评估风险")
        plan.setdefault("success_criteria", ["任务成功完成"])
        
        logger.info(f"AI生成重新执行计划: 策略={plan.get('strategy', 'unknown')}, 任务数量={len(plan.get('tasks_to_reexecute', []))}")
        return plan
    
    async def _generate_final_result_with_ai(self, task_result: Dict[str, Any], 
                                           validation_result: Dict[str, Any]) -> Dict[str, Any]:
        """使用AI模型生成最终结果（单任务简化版）"""
        system_prompt = Prompts.FINAL_RESULT

        user_prompt = f"""
            任务结果：
            {json.dumps(task_result, ensure_ascii=False, indent=2)}

            验证结果：
            {json.dumps(validation_result, ensure_ascii=False, indent=2)}

            请基于上述信息生成综合的最终结果报告。
        """

        response = self.llm_provider.call(system_prompt, user_prompt)
        final_result = json.loads(response.content)
        
        # 确保必要字段存在
        final_result.setdefault("summary", {})
        final_result.setdefault("detailed_results", [])
        final_result.setdefault("recommendations", [])
        final_result.setdefault("lessons_learned", [])
        final_result.setdefault("next_steps", [])
        
        # 填充摘要信息
        summary = final_result["summary"]
        summary.setdefault("total_tasks", 1)
        summary.setdefault("successful_tasks", 1 if validation_result.get("is_valid", False) else 0)
        summary.setdefault("success_rate", 1.0 if validation_result.get("is_valid", False) else 0.0)
        summary.setdefault("overall_quality", "excellent" if validation_result.get("quality_score", 0) >= 90 else "good" if validation_result.get("quality_score", 0) >= 80 else "fair" if validation_result.get("quality_score", 0) >= 70 else "poor")
        summary.setdefault("execution_status", "completed")
        
        logger.info(f"AI生成最终结果: 总任务={summary.get('total_tasks', 0)}, 成功={summary.get('successful_tasks', 0)}")
        return final_result
