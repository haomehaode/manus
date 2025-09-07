"""
任务规划智能体 - 基于大模型实现
负责分析用户任务，拆解为子任务，并分配执行资源
"""

from typing import Any, Dict, List
from ..models import TaskContext, ExecutionResult, SubTask, TaskStatus
from .base import BaseAgent
from ..tools.registry import ToolRegistry
from .llm import OpenAIProvider
from .promp import Prompts
from loguru import logger
import json


class TaskPlannerAgent(BaseAgent):
    """基于大模型的任务规划智能体"""
    
    def __init__(self, init_llm: bool = True):
        super().__init__(
            name="TaskPlanner",
            agent_type="planner",
            description="基于大模型的任务拆解和资源分配智能体"
        )
        self.add_capability("task_decomposition")
        self.add_capability("resource_allocation")
        self.add_capability("workflow_planning")
        
        # 初始化OpenAI客户端
        self.llm_client = None
        if init_llm:
            self._init_llm_client()
    
    def _init_llm_client(self):
        """初始化LLM客户端"""
        try:
            self.llm_client = OpenAIProvider()
        except Exception as e:
            raise Exception("LLM客户端初始化失败，无法进行任务规划")
    
    async def process(self, context: TaskContext, **kwargs) -> ExecutionResult:
        """
        处理任务规划
        
        Args:
            context: 任务上下文
            **kwargs: 其他参数，包含任务描述
            
        Returns:
            ExecutionResult: 规划结果
        """
        try:
            task_description = kwargs.get("task_description", "")
            if not task_description:
                return self._create_error_result("缺少任务描述")
            
            # 检查是否有LLM客户端
            if not self.llm_client:
                return self._create_error_result("LLM客户端未初始化，无法进行任务规划")
            
            # 从意图阶段获取最小必要信息
            intent_data = self._extract_intent_data(context)
            task_types = intent_data.get("task_types", [])
            can_direct_answer = intent_data.get("can_direct_answer", False)

            # 使用大模型拆解任务
            sub_tasks_with_tools = await self._decompose_task_with_llm(
                task_description,
                task_types,
                can_direct_answer,
                context.tool_registry
            )
            
            # 生成执行计划
            execution_plan = await self._generate_execution_plan_with_llm(sub_tasks_with_tools)
            
            # 更新任务上下文
            self._update_context(context, execution_plan, sub_tasks_with_tools)
            
            return self._create_success_result(sub_tasks_with_tools, execution_plan)
            
        except Exception as e:
            logger.error(f"任务规划失败: {str(e)}")
            return self._create_error_result(f"任务规划失败: {str(e)}")
    
    def _extract_intent_data(self, context: TaskContext) -> Dict[str, Any]:
        """提取意图数据（仅保留 task_types 与 can_direct_answer）"""
        intent_data = context.agent_contexts.get("IntentClassifier", {}) if context.agent_contexts else {}
        if isinstance(intent_data, dict):
            return {
                "task_types": intent_data.get("task_types", []),
                "can_direct_answer": intent_data.get("can_direct_answer", False)
            }
        return {"task_types": [], "can_direct_answer": False}
    
    def _update_context(self, context: TaskContext, execution_plan: Dict, sub_tasks: List[SubTask]):
        """更新任务上下文"""
        context.global_context.update({
            "execution_plan": execution_plan
        })
    
    def _create_success_result(self, sub_tasks: List[SubTask], execution_plan: Dict ) -> ExecutionResult:
        """创建成功结果"""
        return ExecutionResult(
            success=True,
            data={
                "sub_tasks": sub_tasks,
                "execution_plan": execution_plan
            },
            execution_time=0.0
        )
    
    def _create_error_result(self, error_message: str) -> ExecutionResult:
        """创建错误结果"""
        return ExecutionResult(
            success=False,
            error_message=error_message,
            execution_time=0.0
        )
    
    async def _decompose_task_with_llm(self, task_description: str,  task_types: List[str], can_direct_answer: bool, tool_registry) -> List[SubTask]:
        """使用大模型拆解任务"""
        system_prompt = Prompts.TASK_DECOMPOSE

        available_tools = self._get_available_tools_info(tool_registry)

        user_prompt = f"""
            任务描述：{task_description}
            意图任务类型：{task_types}
            是否可直接回答：{can_direct_answer}
            可用工具清单：{available_tools}

            请基于以上信息拆解为可执行的子任务：
            - 优先使用提供的工具；
            - 无匹配工具时允许AI直出，但在描述中标注"AI生成兜底"；
            - 明确依赖顺序，便于并行与串行执行调度。
        """

        try:
            result = await self._call_llm_with_json_parsing(
                system_prompt, user_prompt, "任务拆解"
            )         
            tasks = self._create_sub_tasks_from_llm_response(result)
            return tasks
            
        except Exception as e:
            logger.error(f"任务拆解失败: {e}")
            raise
    
    def _create_sub_tasks_from_llm_response(self, result: Dict) -> List[SubTask]:
        """从LLM响应创建子任务"""
        sub_tasks = []
        
        for i, task_data in enumerate(result.get("sub_tasks", [])):
            dependencies = self._resolve_dependencies(task_data.get("dependencies", []), sub_tasks)
            
            sub_task = SubTask(
                name=task_data.get("name", f"子任务_{i+1}"),
                description=task_data.get("description", ""),
                required_tools=task_data.get("required_tools", []),
                tool_params=task_data.get("tool_params", {}),
                dependencies=dependencies,
                status=TaskStatus.PENDING
            )
            sub_tasks.append(sub_task)
        
        logger.info(f"大模型任务拆解结果: {len(sub_tasks)} 个子任务")
        return sub_tasks
    
    def _resolve_dependencies(self, dependency_names: List[str], existing_tasks: List[SubTask]) -> List[str]:
        """解析依赖关系，将名称转换为ID"""
        dependencies = []
        
        for dep_name in dependency_names:
            for existing_task in existing_tasks:
                if existing_task.name == dep_name:
                    dependencies.append(existing_task.id)
                    break
        
        return dependencies

    async def _generate_execution_plan_with_llm(self, sub_tasks: List[SubTask]) -> Dict[str, Any]:
        """使用大模型生成执行计划"""
        tasks_info: List[Dict[str, Any]] = []
        id_to_name = {t.id: t.name for t in sub_tasks}
        for task in sub_tasks:
            dependency_names = [id_to_name.get(dep_id, dep_id) for dep_id in (task.dependencies or [])]
            tasks_info.append({
                "id": task.id,
                "name": task.name,
                "description": task.description,
                "dependencies": task.dependencies,  # ID列表
                "dependency_names": dependency_names,  # 便于可读性与调试
                "required_tools": task.required_tools,
            })
        
        system_prompt = Prompts.EXECUTION_PLAN

        user_prompt = f"""
            请为以下子任务生成执行计划：
            子任务列表：{json.dumps(tasks_info, ensure_ascii=False)}
        """

        try:
            return await self._call_llm_with_json_parsing(
                system_prompt, user_prompt, "执行计划生成"
            )
        except Exception as e:
            logger.error(f"执行计划生成失败: {e}")
            raise
    
    async def _call_llm_with_json_parsing(self, system_prompt: str, user_prompt: str, operation_name: str) -> Dict:
        """调用LLM并解析JSON响应"""
        try:
            response = self.llm_client.call(system_prompt, user_prompt)
            result = json.loads(response.content)
            logger.info(f"{operation_name}成功")
            return result
        except json.JSONDecodeError as e:
            logger.error(f"{operation_name}返回的JSON格式无效: {e}")
            logger.error(f"原始响应: {response.content}")
            raise ValueError(f"{operation_name}返回格式无效: {e}")
        except Exception as e:
            logger.error(f"{operation_name}调用失败: {e}")
            raise
    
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
                        if hasattr(tool, 'description'):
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