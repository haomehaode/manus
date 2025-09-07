"""
系统核心：ManusSystem
负责任务提交流程编排：意图分析 -> 规划 -> 执行 -> 验证 -> 汇总
供 run.py/demo.py 通过 `from src.system import ManusSystem` 调用。
"""

from __future__ import annotations

import asyncio
from typing import Dict, Any, Optional, List
from datetime import datetime
from loguru import logger

# 确保环境变量在系统初始化时已加载
from dotenv import load_dotenv
load_dotenv()

from .models import (
    Task, TaskStatus, TaskContext, ExecutionResult, SubTask
)
from .tools.registry import ToolRegistry
from .agents.intent import IntentClassifierAgent
from .agents.planner import TaskPlannerAgent
from .agents.worker import WorkerAgent
from .agents.verifier import VerifierAgent


class ManusSystem:
    """Manus 智能体系统编排器"""

    def __init__(self):
        # 任务存储（内存）
        self._tasks: Dict[str, Task] = {}
        # 任务上下文
        self._contexts: Dict[str, TaskContext] = {}
        # 任务最终聚合结果（包含验证信息等）
        self._task_results: Dict[str, Dict[str, Any]] = {}

        # 工具注册中心
        self.tool_registry = ToolRegistry()

        # 智能体
        self.intent_agent = IntentClassifierAgent()
        self.planner_agent = TaskPlannerAgent(init_llm=True)
        # 简单起见，创建一个默认 worker
        self.default_worker = WorkerAgent(worker_id="A")
        self.verifier_agent = VerifierAgent()

        # 运行中异步任务
        self._running: Dict[str, asyncio.Task] = {}

        # 统计
        self._completed = 0
        self._failed = 0

    # --------- 对外接口 ---------
    def get_system_info(self) -> Dict[str, Any]:
        """返回系统概览信息，供 UI/CLI 显示"""
        active = sum(1 for t in self._tasks.values() if t.status not in (TaskStatus.COMPLETED, TaskStatus.FAILED))
        return {
            "system_name": "Manus",
            "version": "0.1.0",
            "total_tasks": len(self._tasks),
            "completed_tasks": self._completed,
            "failed_tasks": self._failed,
            "active_tasks": active,
            "total_workers": 1,
            "total_tools": self.tool_registry.get_tool_count(),
        }

    async def submit_task(self, title: str, description: str, created_by: str = "user") -> str:
        """提交任务并异步执行完整管线，返回 task_id"""
        task = Task(
            title=title,
            description=description,
            created_by=created_by,
            status=TaskStatus.PENDING,
        )
        self._tasks[task.id] = task

        context = TaskContext(
            task_id=task.id,
            global_context={"task_description": description, "task_title": title},
            agent_contexts={},
            tool_registry=self.tool_registry,
            execution_history=[],
        )
        self._contexts[task.id] = context

        # 启动异步流水线
        self._running[task.id] = asyncio.create_task(self._run_pipeline(task.id))
        return task.id

    def get_task_status(self, task_id: str) -> str:
        task = self._tasks.get(task_id)
        if not task:
            return "unknown"
        return task.status.value

    async def get_task_result(self, task_id: str) -> Optional[Dict[str, Any]]:
        # 等待异步任务结束（如果仍在运行）
        if task_id in self._running:
            task_obj = self._running[task_id]
            if not task_obj.done():
                try:
                    await task_obj
                except Exception:
                    # 已在流水线内部记录
                    pass
        task = self._tasks.get(task_id)
        if not task:
            return None
        result = self._task_results.get(task_id, {})
        return {
            "id": task.id,
            "title": task.title,
            "description": task.description,
            "status": task.status.value,
            "created_at": task.created_at.isoformat(),
            "completed_at": task.completed_at.isoformat() if task.completed_at else None,
            "final_result": task.final_result,
            "metadata": task.metadata,
            "pipeline": result,
        }

    async def graceful_shutdown(self):
        """优雅关闭，等待在途任务并清理资源"""
        logger.info("开始优雅关闭 ManusSystem ...")
        # 等待全部在途任务
        if self._running:
            await asyncio.gather(*self._running.values(), return_exceptions=True)
        await self.cleanup()
        logger.info("ManusSystem 关闭完成")

    async def cleanup(self):
        """清理资源（工具注册器、智能体）"""
        try:
            if hasattr(self.tool_registry, "cleanup"):
                await self.tool_registry.cleanup()
        except Exception as e:
            logger.warning(f"清理工具注册中心出错: {e}")
        # 智能体清理（如有需要）
        try:
            await self.intent_agent.cleanup()
            await self.planner_agent.cleanup()
            await self.default_worker.cleanup()
            await self.verifier_agent.cleanup()
        except Exception as e:
            logger.warning(f"清理智能体出错: {e}")

    # --------- 内部执行流水线 ---------
    async def _run_pipeline(self, task_id: str) -> None:
        """
        执行任务流水线：意图分析 -> 规划 -> 串行执行子任务（支持重新规划）
        
        执行流程：
        1. 意图分析：分析用户任务类型和意图
        2. 任务规划：将复杂任务分解为子任务序列
        3. 串行执行：按顺序执行子任务，每个子任务执行后立即验证
        4. 智能重试：子任务验证失败时最多重试3次
        5. 失败处理：某个子任务3次失败时立即停止，收集失败原因
        6. 重新规划：基于失败原因让总规划重新生成新的子任务序列
        7. 结果确定：串行执行，最后一个子任务的结果就是最终结果
        
        串行执行逻辑：
        - 子任务按顺序执行，前一个成功才能执行下一个
        - 某个子任务3次尝试都失败时，立即停止当前轮次
        - 串行执行中任何子任务失败就意味着整个计划失败
        - 直接进入重新规划，不需要检查成功率
        - 收集详细的失败原因，传递给规划器进行重新规划
        
        重新规划机制：
        - 每轮执行完成后，如果有子任务失败，立即触发重新规划
        - 重新规划会考虑失败原因，生成新的子任务序列
        - 最多支持3次重新规划，避免无限循环
        
        最终结果：
        - 串行执行：最后一个子任务的结果就是最终结果
        - 不需要额外的结果汇总或验证步骤
        """
        task = self._tasks[task_id]
        context = self._contexts[task_id]

        try:
            # 1) 意图分析
            task.status = TaskStatus.ANALYZING
            intent_result = await self.intent_agent.execute(context, task_description=task.description)
            if not intent_result.success:
                raise RuntimeError(intent_result.error_message or "意图分析失败")
            context.agent_contexts["IntentClassifier"] = intent_result.data or {}

            # 2) 规划
            task.status = TaskStatus.PLANNING
            plan_result = await self.planner_agent.execute(
                context,
                task_description=task.description,
            )
            if not plan_result.success:
                raise RuntimeError(plan_result.error_message or "任务规划失败")

            sub_tasks: List[SubTask] = plan_result.data.get("sub_tasks", []) if plan_result.data else []
            task.sub_tasks = sub_tasks
            
            # 输出任务拆解结果
            logger.info(f"🎯 任务拆解完成，共 {len(sub_tasks)} 个子任务:")
            for i, sub_task in enumerate(sub_tasks, 1):
                logger.info(f"  {i}. {sub_task.name}")
                logger.info(f"     描述: {sub_task.description}")
                logger.info(f"     工具: {sub_task.required_tools or '无'}")
                logger.info(f"     依赖: {sub_task.dependencies or '无'}")
                logger.info(f"     优先级: {getattr(sub_task, 'priority', 'medium')}")
                logger.info("")

            # 3) 串行执行子任务（每个子任务执行后立即验证，支持重新规划）
            task.status = TaskStatus.EXECUTING
            sub_task_results: List[Dict[str, Any]] = []
            
            # 支持重新规划的最大次数
            max_replanning_attempts = 3
            replanning_count = 0
            
            while replanning_count < max_replanning_attempts:
                logger.info(f"第 {replanning_count + 1} 轮执行计划，共 {len(sub_tasks)} 个子任务")
                
                # 清空上一轮的结果
                sub_task_results = []
                
                for sub_task_index, sub_task in enumerate(sub_tasks, start=1):
                    logger.info(f"🚀 开始执行子任务 {sub_task_index}/{len(sub_tasks)}: {sub_task.name}")
                    logger.info(f"   描述: {sub_task.description}")
                    logger.info(f"   所需工具: {sub_task.required_tools or '无'}")
                    logger.info(f"   依赖任务: {sub_task.dependencies or '无'}")
                    
                    # 单个子任务最多 3 次尝试
                    sub_task_success = False
                    sub_task_failure_reason = None
                    
                    for attempt_index in range(1, 4):
                        try:
                            # 执行子任务
                            exec_res = await self.default_worker.execute(context, sub_task=sub_task)
                            
                            # 立即验证本次执行结果
                            verify_result = await self.verifier_agent.execute(
                                context, 
                                sub_task_result=exec_res,  # 传递单个结果对象，不是数组
                                sub_task=sub_task
                            )
                            
                            if verify_result.success:
                                # 验证成功，检查是否需要重试
                                needs_reexec = bool((verify_result.data or {}).get("needs_reexecution", False))
                                if not needs_reexec:
                                    # 验证通过，不需要重试
                                    logger.info(f"✅ 子任务 {sub_task.name} 第 {attempt_index} 次验证通过")
                                    logger.info(f"   执行结果: {str(exec_res.data)[:200]}...")
                                    # 更新任务上下文的已完成任务
                                    context.completed_tasks[sub_task.id] = exec_res.data
                                    
                                    sub_task_results.append({
                                        "task_id": sub_task.id,
                                        "task_name": sub_task.name,
                                        "success": True,
                                        "data": exec_res.data,
                                        "attempt": attempt_index,
                                        "verification": verify_result.data
                                    })
                                    sub_task_success = True
                                    break
                                else:
                                    # 需要重试
                                    logger.warning(f"子任务 {sub_task.name} 第 {attempt_index} 次验证不通过，准备重试")
                                    if attempt_index == 3:
                                        # 最后一次尝试也失败
                                        sub_task_failure_reason = "连续3次验证失败"
                                        sub_task_results.append({
                                            "task_id": sub_task.id,
                                            "task_name": sub_task.name,
                                            "success": False,
                                            "data": exec_res.data,
                                            "error": sub_task_failure_reason,
                                            "attempt": attempt_index,
                                            "verification": verify_result.data
                                        })
                            else:
                                # 验证失败
                                logger.warning(f"子任务 {sub_task.name} 第 {attempt_index} 次验证失败: {verify_result.error_message}")
                                if attempt_index == 3:
                                    sub_task_failure_reason = f"验证失败: {verify_result.error_message}"
                                    sub_task_results.append({
                                        "task_id": sub_task.id,
                                        "task_name": sub_task.name,
                                        "success": False,
                                        "data": exec_res.data,
                                        "error": sub_task_failure_reason,
                                        "attempt": attempt_index,
                                        "verification": verify_result.data
                                    })
                        
                        except Exception as exec_exc:
                            logger.error(f"子任务 {sub_task.name} 第 {attempt_index} 次执行异常: {exec_exc}")
                            if attempt_index == 3:
                                sub_task_failure_reason = f"执行异常: {str(exec_exc)}"
                                sub_task_results.append({
                                    "task_id": sub_task.id,
                                    "task_name": sub_task.name,
                                    "success": False,
                                    "data": None,
                                    "error": sub_task_failure_reason,
                                    "attempt": attempt_index,
                                    "verification": None
                                })
                    
                    # 检查当前子任务是否成功
                    if not sub_task_success:
                        logger.error(f"子任务 {sub_task.name} 连续 3 次失败，失败原因: {sub_task_failure_reason}")
                        logger.info("串行执行计划失败，准备重新规划")
                        
                        # 串行执行中任何子任务失败就意味着整个计划失败
                        # 直接进入重新规划，不需要检查成功率
                        if replanning_count < max_replanning_attempts - 1:
                            # 重新规划任务
                            task.status = TaskStatus.PLANNING
                            logger.info(f"🔄 子任务 {sub_task.name} 连续失败，开始第 {replanning_count + 1} 次重新规划")
                            logger.info(f"   失败原因: {sub_task_failure_reason}")
                            
                            # 收集失败原因，传递给规划器
                            failure_summary = {
                                "failed_count": 1,
                                "failure_details": [
                                    {
                                        "task_name": sub_task.name,
                                        "error": sub_task_failure_reason,
                                        "attempts": 3
                                    }
                                ]
                            }
                            
                            # 基于失败情况重新规划
                            replan_result = await self.planner_agent.execute(
                                context,
                                task_description=task.description,
                                failure_summary=failure_summary,  # 传递失败摘要
                                failed_sub_tasks=sub_task_results, # 传递详细失败信息
                                previous_plan=plan_result.data     # 传递之前的规划结果
                            )
                            
                            if not replan_result.success:
                                logger.error("重新规划失败")
                                break
                            
                            # 更新子任务列表
                            sub_tasks = replan_result.data.get("sub_tasks", []) if replan_result.data else []
                            task.sub_tasks = sub_tasks
                            
                            replanning_count += 1
                            logger.info(f"🔄 重新规划完成，生成 {len(sub_tasks)} 个新子任务")
                            logger.info("🎯 新的任务拆解:")
                            for i, new_sub_task in enumerate(sub_tasks, 1):
                                logger.info(f"  {i}. {new_sub_task.name}")
                                logger.info(f"     描述: {new_sub_task.description}")
                                logger.info(f"     工具: {new_sub_task.required_tools or '无'}")
                                logger.info("")
                        else:
                            # 已达到最大重新规划次数
                            logger.error("已达到最大重新规划次数，任务失败")
                        break  # 跳出子任务循环，准备重新规划
                
                # 如果所有子任务都成功执行完成，任务成功
                if sub_task_success and len(sub_task_results) == len(sub_tasks):
                    logger.info(f"第 {replanning_count + 1} 轮所有子任务执行成功")
                    break
            
            # 检查最终执行结果
            if replanning_count >= max_replanning_attempts:
                # 重新规划次数用尽，任务失败
                logger.error("重新规划次数用尽，标记任务失败")
                task.status = TaskStatus.FAILED
                task.completed_at = datetime.now()
                self._failed += 1
                self._task_results[task_id] = {
                    "intent": intent_result.data,
                    "plan": plan_result.data,
                    "sub_task_results": sub_task_results,
                    "final_result": None,
                    "replanning_count": replanning_count
                }
                return
            
            # 4) 所有子任务执行完成，生成最终结果
            logger.info("🎉 所有子任务执行完成，生成最终结果")
            logger.info(f"📊 执行统计:")
            logger.info(f"   总子任务数: {len(sub_tasks)}")
            logger.info(f"   成功子任务数: {len([r for r in sub_task_results if r.get('success', False)])}")
            logger.info(f"   重新规划次数: {replanning_count}")
            logger.info(f"   总执行时间: {datetime.now() - task.created_at}")
            
            task.status = TaskStatus.COMPLETED
            self._completed += 1
            task.completed_at = datetime.now()
            
            # 串行执行：最后一个子任务的结果就是最终结果
            if sub_task_results:
                final_result = sub_task_results[-1].get("data", sub_task_results[-1])
            else:
                final_result = None
            
            task.final_result = final_result
            self._task_results[task_id] = {
                "intent": intent_result.data,
                "plan": plan_result.data,
                "sub_task_results": sub_task_results,
                "final_result": final_result,
                "replanning_count": replanning_count
            }
            logger.info(f"任务 {task_id} 成功完成，共重新规划 {replanning_count} 次，最终结果来自最后一个子任务")

        except Exception as e:
            logger.error(f"任务 {task_id} 执行失败: {e}")
            task.status = TaskStatus.FAILED
            # 检查Task模型是否有error_message字段
            if hasattr(task, "error_message"):
                task.error_message = str(e)
            task.completed_at = datetime.now()
            self._failed += 1
        finally:
            # 收尾：从运行集中移除
            self._running.pop(task_id, None)

    def _build_parallel_stages(self, sub_tasks: List[SubTask], plan_data: Dict[str, Any]) -> List[List[SubTask]]:
        """根据规划结果或子任务依赖，构建可并行执行的阶段列表。

        优先使用规划产出的 execution_plan.execution_stages；若缺失则基于依赖关系自动分层。
        """
        if not sub_tasks:
            return []

        id_to_task: Dict[str, SubTask] = {t.id: t for t in sub_tasks}

        # 尝试使用规划给出的执行阶段（包含并行任务的 ID 列表）
        try:
            plan = plan_data.get("execution_plan") if isinstance(plan_data, dict) else None
            if plan and isinstance(plan, dict):
                stages_def = plan.get("execution_stages", [])
                if stages_def:
                    stages: List[List[SubTask]] = []
                    for stage in stages_def:
                        ids = stage.get("parallel_sub_tasks", [])
                        stage_tasks = [id_to_task[i] for i in ids if i in id_to_task]
                        if stage_tasks:
                            stages.append(stage_tasks)
                    if stages:
                        return stages
        except Exception as e:
            logger.warning(f"解析执行计划失败，回退为自动分层: {e}")

        # 回退：基于依赖的自动分层（Kahn 分层）
        # 计算入度
        indegree: Dict[str, int] = {t.id: 0 for t in sub_tasks}
        dependents: Dict[str, List[str]] = {t.id: [] for t in sub_tasks}
        for t in sub_tasks:
            for dep in (t.dependencies or []):
                if dep in indegree:
                    indegree[t.id] += 1
                    dependents[dep].append(t.id)

        # 第一层：入度为 0
        current_layer = [id_to_task[tid] for tid, d in indegree.items() if d == 0]
        remaining_indegree = indegree.copy()
        stages: List[List[SubTask]] = []

        while current_layer:
            stages.append(current_layer)
            next_layer_ids: List[str] = []
            for t in current_layer:
                for nxt in dependents.get(t.id, []):
                    remaining_indegree[nxt] -= 1
                    if remaining_indegree[nxt] == 0:
                        next_layer_ids.append(nxt)
            # 去重并保持稳定顺序
            seen = set()
            next_layer = []
            for nid in next_layer_ids:
                if nid not in seen:
                    seen.add(nid)
                    next_layer.append(id_to_task[nid])
            current_layer = next_layer

        # 若存在环，兜底将未调度的任务串到最后一层
        scheduled_ids = {t.id for layer in stages for t in layer}
        leftover = [id_to_task[tid] for tid in id_to_task.keys() if tid not in scheduled_ids]
        if leftover:
            stages.append(leftover)

        return stages


