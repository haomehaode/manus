"""
工作智能体
负责执行具体的子任务
"""

from typing import Any, Dict, List, Optional
from ..models import TaskContext, ExecutionResult, SubTask, TaskStatus
from .base import BaseAgent
from ..tools.registry import ToolRegistry
from .llm import OpenAIProvider
from .promp import Prompts
from loguru import logger
import json


class WorkerAgent(BaseAgent):
    """工作智能体"""
    
    def __init__(self, worker_id: str, specializations: List[str] = None):
        super().__init__(
            name=f"Worker_{worker_id}",
            agent_type="worker",
            description=f"执行子任务的工作智能体 {worker_id}"
        )
        self.worker_id = worker_id
        self.specializations = specializations or []
        self.add_capability("task_execution")
        self.add_capability("tool_usage")
        self.add_capability("result_generation")
        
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
        处理子任务执行
        
        Args:
            context: 任务上下文
            **kwargs: 其他参数，包含子任务信息
            
        Returns:
            ExecutionResult: 执行结果
        """
        try:
            sub_task = kwargs.get("sub_task")
            if not sub_task:
                return ExecutionResult(
                    success=False,
                    error_message="缺少子任务信息",
                    execution_time=0.0
                )
            
            # 更新子任务状态
            sub_task.status = TaskStatus.EXECUTING
            
            # 解析规划阶段指定的工具名称，直接从注册表获取工具实例
            tools = self._resolve_tools_from_registry(sub_task, context.tool_registry)

            # 执行子任务：有工具则调用工具并整合结果；无工具则AI兜底
            if tools:
                execution_result = await self._execute_with_tools(sub_task, tools, context)
            else:
                execution_result = await self._execute_with_ai_generation(sub_task, context)
            
            # 更新子任务状态和结果
            if execution_result.success:
                sub_task.status = TaskStatus.COMPLETED
                sub_task.result = execution_result.data
            else:
                sub_task.status = TaskStatus.FAILED
                sub_task.error_message = execution_result.error_message
            
            return execution_result
            
        except Exception as e:
            logger.error(f"工作智能体执行失败: {str(e)}")
            return ExecutionResult(
                success=False,
                error_message=f"执行失败: {str(e)}",
                execution_time=0.0
            )
    
    def _resolve_tools_from_registry(self, sub_task: SubTask, tool_registry: Any) -> Dict[str, Any]:
        """根据 sub_task.required_tools 的名称，从注册表解析工具实例。缺失的工具会记录日志并忽略。"""
        resolved: Dict[str, Any] = {}
        for name in (sub_task.required_tools or []):
            try:
                tool = tool_registry.get_tool(name)
            except Exception:
                tool = None
            if tool:
                resolved[name] = tool
            else:
                logger.warning(f"子任务所需工具未找到: {name}")
        return resolved
    
    async def _execute_with_tools(self, sub_task: SubTask, tools: Dict[str, Any], context: TaskContext) -> ExecutionResult:
        """使用工具执行任务"""
        try:
            execution_results = {}
            
            for tool_name, tool in tools.items():

                params = getattr(sub_task, 'tool_params', {}).get(tool_name, {})
                
                logger.info(f"使用工具 {tool_name} 执行，参数: {params}")
                
                try:
                    # 直接调用 MCPTool 的 _execute_async 方法
                    if hasattr(tool, '_execute_async'):
                        result = await tool._execute_async(**params)
                    else:
                        result = await tool.execute(**params)
                    
                    execution_results[tool_name] = result
                    

                        
                except Exception as e:
                    logger.error(f"❌ 工具 {tool_name} 执行异常: {str(e)}")
                    execution_results[tool_name] = {
                        "success": False,
                        "error": str(e),
                        "output": None
                    }
            
            # 使用AI模型整合工具执行结果
            final_result = await self._integrate_tool_results_with_ai(sub_task, execution_results, context)
            
            return ExecutionResult(
                success=True,
                data={
                    "task_type": "tool_execution",
                    "tool_results": execution_results,
                    "integrated_result": final_result,
                    "tools_used": list(tools.keys())
                },
                execution_time=0.0
            )
            
        except Exception as e:
            logger.error(f"工具执行失败: {str(e)}")
            return ExecutionResult(
                success=False,
                error_message=f"工具执行失败: {str(e)}",
                execution_time=0.0
            )
    
    async def _execute_with_ai_generation(self, sub_task: SubTask, context: TaskContext) -> ExecutionResult:
        """使用AI生成执行任务"""
        try:
            system_prompt = Prompts.AI_GENERATION

            # 获取依赖任务的结果
            dependency_results = {}
            if hasattr(sub_task, 'dependencies') and sub_task.dependencies:
                for dep_id in sub_task.dependencies:
                    if dep_id in context.completed_tasks:
                        dep_result = context.completed_tasks[dep_id]
                        dependency_results[dep_id] = dep_result

            user_prompt = f"""
子任务信息：
名称：{sub_task.name}
描述：{sub_task.description}

依赖任务结果：
{json.dumps(dependency_results, ensure_ascii=False, indent=2)}

请根据上述信息和依赖任务结果生成执行结果。特别注意：
1. 如果有时间相关的依赖任务结果，请使用其中的实际时间信息
2. 如果有搜索相关的依赖任务结果，请使用其中的权威信息
3. 绝对不要使用硬编码的年份（如2023年、2024年等）
4. 对于年龄计算，必须使用依赖任务中的实际年份进行计算
5. 确保结果的准确性和时效性"""

            response = self.llm_provider.call(system_prompt, user_prompt)
            generated_result = response.content.strip()
            

            
            return ExecutionResult(
                success=True,
                data={
                    "task_type": "ai_generation",
                    "generated_content": generated_result,
                    "model_used": "OpenAI",
                    "dependencies_used": list(dependency_results.keys())
                },
                execution_time=0.0
            )
            
        except Exception as e:
            logger.error(f"AI生成执行失败: {str(e)}")
            return ExecutionResult(
                success=False,
                error_message=f"AI生成执行失败: {str(e)}",
                execution_time=0.0
            )
    
    async def _integrate_tool_results_with_ai(self, sub_task: SubTask, execution_results: Dict[str, Any], 
                                            context: TaskContext) -> str:
        """使用AI模型整合工具执行结果"""
        system_prompt = Prompts.RESULT_INTEGRATION

        # 格式化工具执行结果（兼容 dict 与 ExecutionResult）
        results_summary = []
        for tool_name, result in execution_results.items():
            try:
                if isinstance(result, dict):
                    # MCPTool 返回的字典格式
                    if result.get("success", False):
                        results_summary.append(f"{tool_name}: 执行成功")
                        data_val = result.get("output") or result.get("data")
                        if data_val:
                            results_summary.append(f"  结果: {str(data_val)[:200]}...")
                    else:
                        error_msg = result.get("error") or result.get("error_message", "unknown")
                        results_summary.append(f"{tool_name}: 执行失败 - {error_msg}")
                elif hasattr(result, 'success'):
                    # ExecutionResult 对象
                    if result.success:
                        results_summary.append(f"{tool_name}: 执行成功")
                        data_val = getattr(result, 'data', None)
                        if data_val:
                            results_summary.append(f"  结果: {str(data_val)[:200]}...")
                    else:
                        error_msg = getattr(result, 'error_message', 'unknown')
                        results_summary.append(f"{tool_name}: 执行失败 - {error_msg}")
                else:
                    results_summary.append(f"{tool_name}: 执行完成，结果格式未知")
            except Exception:
                results_summary.append(f"{tool_name}: 结果格式异常，无法展示")
        
        user_prompt = f"""
子任务信息：
名称：{sub_task.name}
描述：{sub_task.description}

工具执行结果：
{chr(10).join(results_summary)}

详细工具数据：
{json.dumps(execution_results, ensure_ascii=False, indent=2)}

请整合上述工具执行结果，生成最终的、完整的任务执行结果。

重要提醒：
1. 如果工具返回了时间信息（如year、month、day等），请使用这些实际数据
2. 绝对不要使用硬编码的年份（如2023年、2024年等）
3. 对于年龄计算，必须使用工具返回的实际年份进行计算
4. 确保结果的准确性和时效性"""

        response = self.llm_provider.call(system_prompt, user_prompt)
        integrated_result = response.content.strip()
        
        return integrated_result
    
    async def _execute_general_task(self, sub_task: SubTask, tools: Dict[str, Any], context: TaskContext) -> ExecutionResult:
        """执行通用任务"""
        # 使用AI模型生成通用任务结果
        system_prompt = Prompts.GENERAL_EXECUTION

        user_prompt = f"""
子任务信息：
名称：{sub_task.name}
描述：{sub_task.description}

请根据上述信息生成执行结果。"""

        response = self.llm_provider.call(system_prompt, user_prompt)
        general_result = response.content.strip()
        
        return ExecutionResult(
            success=True,
            data={
                "task_type": "general",
                "description": sub_task.description,
                "generated_result": general_result,
                "status": "completed_with_ai",
                "message": "任务已通过AI生成完成"
            },
            execution_time=0.0
        )

    def _get_available_tools_info(self, tool_registry) -> str:
        """获取可用工具信息"""
        if not tool_registry:
            return "无可用工具"
        
        tools_info = []
        
        # 处理ToolRegistry对象
        if hasattr(tool_registry, 'get_available_tools'):
            try:
                available_tools = tool_registry.get_available_tools()
                for tool_name in available_tools:
                    tool = tool_registry.get_tool(tool_name)
                    if tool:
                        if hasattr(tool, 'get_metadata'):
                            metadata = tool.get_metadata()
                            description = getattr(metadata, 'description', '无描述')
                            inputs = getattr(metadata, 'inputs', [])
                            required_inputs = getattr(metadata, 'required_inputs', [])
                            
                            tools_info.append(f"{tool_name}: {description}")
                            if inputs:
                                tools_info.append(f"  输入参数: {inputs}")
                            if required_inputs:
                                tools_info.append(f"  必需参数: {required_inputs}")
                        elif hasattr(tool, 'description'):
                            tools_info.append(f"{tool_name}: {tool.description}")
                        else:
                            tools_info.append(f"{tool_name}: 可用工具")
                    else:
                        tools_info.append(f"{tool_name}: 工具信息获取失败")
            except Exception as e:
                logger.warning(f"获取工具信息时出错: {e}")
                tools_info.append("工具信息获取失败")
        
        # 处理字典对象（向后兼容）
        elif isinstance(tool_registry, dict):
            for tool_name, tool_info in tool_registry.items():
                if isinstance(tool_info, dict):
                    tool_type = tool_info.get("type", "unknown")
                    description = tool_info.get("description", "无描述")
                    tools_info.append(f"{tool_name} ({tool_type}): {description}")
                else:
                    tools_info.append(f"{tool_name}: {str(tool_info)}")
        
        # 处理其他类型
        else:
            tools_info.append(f"工具注册表类型: {type(tool_registry).__name__}")
            if hasattr(tool_registry, '__dict__'):
                tools_info.append(f"属性: {list(tool_registry.__dict__.keys())}")
        
        if not tools_info:
            return "无可用工具信息"
        
        return "\n".join(tools_info)
