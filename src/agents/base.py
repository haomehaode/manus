"""
智能体基类
定义所有智能体的通用接口和基础功能
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from ..models import AgentInfo, TaskContext, ExecutionResult
from loguru import logger
import asyncio
import time


class BaseAgent(ABC):
    """智能体基类"""
    
    def __init__(self, name: str, agent_type: str, description: str = ""):
        self.info = AgentInfo(
            name=name,
            agent_type=agent_type,
            description=description,
            capabilities=[]
        )
        self.current_task: Optional[str] = None
        self.is_busy = False
        self.execution_history: List[Dict[str, Any]] = []
    
    @abstractmethod
    async def process(self, context: TaskContext, **kwargs) -> ExecutionResult:
        """
        处理任务的核心方法
        
        Args:
            context: 任务上下文
            **kwargs: 其他参数
            
        Returns:
            ExecutionResult: 处理结果
        """
        pass
    
    async def execute(self, context: TaskContext, **kwargs) -> ExecutionResult:
        """
        执行智能体任务（包装方法）
        
        Args:
            context: 任务上下文
            **kwargs: 其他参数
            
        Returns:
            ExecutionResult: 执行结果
        """
        start_time = time.time()
        
        # 设置忙碌状态
        self.is_busy = True
        self.current_task = context.task_id
        
        # 记录执行开始
        logger.info(f"智能体 {self.info.name} 开始执行任务 {context.task_id}")
        
        try:
            # 执行具体处理逻辑
            result = await self.process(context, **kwargs)
            
            # 记录执行历史
            execution_record = {
                "task_id": context.task_id,
                "start_time": start_time,
                "end_time": time.time(),
                "success": result.success,
                "execution_time": result.execution_time,
                "error": result.error_message
            }
            self.execution_history.append(execution_record)
            
            return result
            
        finally:
            # 重置状态
            self.is_busy = False
            self.current_task = None
    
    def get_info(self) -> AgentInfo:
        """获取智能体信息"""
        return self.info
    
    def is_available(self) -> bool:
        """检查智能体是否可用"""
        return not self.is_busy and self.info.is_available
    
    def get_execution_history(self) -> List[Dict[str, Any]]:
        """获取执行历史"""
        return self.execution_history.copy()
    
    def add_capability(self, capability: str):
        """添加能力"""
        if capability not in self.info.capabilities:
            self.info.capabilities.append(capability)
    
    def remove_capability(self, capability: str):
        """移除能力"""
        if capability in self.info.capabilities:
            self.info.capabilities.remove(capability)
    
    def update_description(self, description: str):
        """更新描述"""
        self.info.description = description
    
    def __str__(self) -> str:
        return f"{self.info.name}({self.info.agent_type})"
    
    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}: {self.info.name}>"
    
    async def cleanup(self) -> None:
        """清理智能体资源"""
        try:
            logger.debug(f"清理智能体 {self.info.name} 的资源...")
            
            # 重置状态
            self.is_busy = False
            self.current_task = None
            
            # 清理执行历史（可选，保留最近的记录）
            if len(self.execution_history) > 100:
                self.execution_history = self.execution_history[-50:]
            
            logger.debug(f"智能体 {self.info.name} 资源清理完成")
            
        except Exception as e:
            logger.warning(f"清理智能体 {self.info.name} 资源时出错: {e}")
    
    async def __aenter__(self):
        """异步上下文管理器入口"""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器退出"""
        await self.cleanup()
