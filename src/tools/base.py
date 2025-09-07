"""
工具基类
定义所有工具的通用接口和基础功能
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from ..models import ToolMetadata, ExecutionResult
import time
import asyncio
from loguru import logger


class BaseTool(ABC):
    """工具基类"""
    
    def __init__(self, metadata: ToolMetadata):
        self.metadata = metadata
        self.name = metadata.name
        self.description = metadata.description
        self.inputs = metadata.inputs
        self.outputs = metadata.outputs
    
    @abstractmethod
    async def execute(self, **kwargs) -> ExecutionResult:
        """
        执行工具功能
        
        Args:
            **kwargs: 工具执行所需的参数
            
        Returns:
            ExecutionResult: 执行结果
        """
        pass
    
    def validate_inputs(self, **kwargs) -> bool:
        """
        验证输入参数
        
        Args:
            **kwargs: 输入参数
            
        Returns:
            bool: 参数是否有效
        """
        # 使用 required_inputs 字段，如果没有则回退到 inputs
        required_inputs = getattr(self.metadata, 'required_inputs', None)
        if required_inputs is None:
            required_inputs = self.inputs
        
        for required_input in required_inputs:
            if required_input not in kwargs:
                logger.error(f"缺少必需参数: {required_input}")
                return False
        return True
    
    def get_metadata(self) -> ToolMetadata:
        """获取工具元数据"""
        return self.metadata
    
    def __str__(self) -> str:
        return f"{self.name}"
    
    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}: {self.name}>"


class AsyncTool(BaseTool):
    """异步工具基类"""
    
    async def execute(self, **kwargs) -> ExecutionResult:
        """异步执行工具功能"""
        start_time = time.time()
        
        try:
            # 验证输入参数
            if not self.validate_inputs(**kwargs):
                return ExecutionResult(
                    success=False,
                    error_message="输入参数验证失败",
                    execution_time=time.time() - start_time
                )
            
            # 执行具体功能
            result = await self._execute_async(**kwargs)
            
            return ExecutionResult(
                success=True,
                data=result,
                execution_time=time.time() - start_time
            )
            
        except Exception as e:
            logger.error(f"工具 {self.name} 执行失败: {str(e)}")
            return ExecutionResult(
                success=False,
                error_message=str(e),
                execution_time=time.time() - start_time
            )
    
    @abstractmethod
    async def _execute_async(self, **kwargs) -> Any:
        """异步执行具体功能"""
        pass


class SyncTool(BaseTool):
    """同步工具基类"""
    
    async def execute(self, **kwargs) -> ExecutionResult:
        """同步执行工具功能（包装为异步）"""
        start_time = time.time()
        
        try:
            # 验证输入参数
            if not self.validate_inputs(**kwargs):
                return ExecutionResult(
                    success=False,
                    error_message="输入参数验证失败",
                    execution_time=time.time() - start_time
                )
            
            # 在线程池中执行同步操作
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(None, lambda: self._execute_sync(**kwargs))
            
            return ExecutionResult(
                success=True,
                data=result,
                execution_time=time.time() - start_time
            )
            
        except Exception as e:
            logger.error(f"工具 {self.name} 执行失败: {str(e)}")
            return ExecutionResult(
                success=False,
                error_message=str(e),
                execution_time=time.time() - start_time
            )
    
    @abstractmethod
    def _execute_sync(self, **kwargs) -> Any:
        """同步执行具体功能"""
        pass
