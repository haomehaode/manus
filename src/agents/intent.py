"""
意图分类智能体
负责判断用户任务的意图，决定是否可以直接用大模型回答，还是需要使用工具
"""

from typing import Any, Dict, List, Optional
from ..models import TaskContext, ExecutionResult
from .base import BaseAgent
from .llm import OpenAIProvider
from .promp import Prompts
from loguru import logger
import json


class IntentClassifierAgent(BaseAgent):
    """意图分类智能体"""
    
    def __init__(self):
        super().__init__(
            name="IntentClassifier",
            agent_type="intent_classifier",
            description="分析用户意图，判断任务类型的智能体"
        )
        self.add_capability("intent_analysis")
        self.add_capability("task_classification")
        self.add_capability("direct_answer_generation")
        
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
        处理意图分类
        
        Args:
            context: 任务上下文
            **kwargs: 其他参数，包含任务描述
            
        Returns:
            ExecutionResult: 意图分类结果
        """
        try:
            task_description = kwargs.get("task_description", "")
            if not task_description:
                return ExecutionResult(
                    success=False,
                    error_message="缺少任务描述",
                    execution_time=0.0
                )
            
            # 使用大模型分析任务意图
            intent_analysis = await self._analyze_intent_with_ai(task_description)
            
            # 是否可以直接回答（含时间敏感兜底）
            can_direct_answer = intent_analysis.get("can_direct_answer", False)
            direct_answer = None
            if can_direct_answer:
                direct_answer = await self._generate_direct_answer(task_description, intent_analysis)
            
            return ExecutionResult(
                success=True,
                data={
                    "task_types": intent_analysis.get("task_types", []),
                    "complexity": intent_analysis.get("complexity", "medium"),
                    "direct_answer": direct_answer
                },
                execution_time=0.0
            )
            
        except Exception as e:
            logger.error(f"意图分类失败: {str(e)}")
            return ExecutionResult(
                success=False,
                error_message=f"意图分类失败: {str(e)}",
                execution_time=0.0
            )
    
    async def _analyze_intent_with_ai(self, task_description: str) -> Dict[str, Any]:
        """使用AI模型进行意图分析"""
        try:
            system_prompt = self._get_intent_analysis_prompt()
            user_prompt = f"请分析以下任务的意图：{task_description}"
            
            response = self.llm_provider.call(system_prompt, user_prompt)
            
            # 解析JSON响应
            intent_data = json.loads(response.content)
            return intent_data
                    
        except Exception as e:
            logger.error(f"AI意图分析失败: {str(e)}")
            raise
    
    def _get_intent_analysis_prompt(self) -> str:
        """获取意图分析的系统提示词"""
        return Prompts.INTENT_ANALYSIS
    
    async def _generate_direct_answer(self, task_description: str, intent_analysis: Dict[str, Any]) -> str:
        """生成直接回答（无外部上下文）"""
        try:
            system_prompt = Prompts.DIRECT_ANSWER
            
            user_prompt = f"用户问题：{task_description}\n\n请提供回答："
            
            response = self.llm_provider.call(system_prompt, user_prompt)
            return response.content.strip()
                
        except Exception as e:
            logger.error(f"生成直接回答失败: {str(e)}")
            raise
