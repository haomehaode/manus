"""
数据模型定义
定义任务、智能体、工具等核心数据结构
"""

from typing import List, Dict, Any, Optional, Union
from enum import Enum
from pydantic import BaseModel, Field
from datetime import datetime
import uuid


class TaskStatus(str, Enum):
    """任务状态枚举"""
    PENDING = "pending"
    ANALYZING = "analyzing"  
    PLANNING = "planning"
    EXECUTING = "executing"
    VERIFYING = "verifying"
    COMPLETED = "completed"
    FAILED = "failed"

class ToolType(str, Enum):
    """工具类型枚举"""
    LOCAL = "local"
    MCP = "mcp"
    BROWSER_AUTOMATION = "browser_automation"


class ToolMetadata(BaseModel):
    """工具元数据 - 严格按照 MCP 官方标准"""
    name: str = Field(..., description="工具唯一标识符")
    description: str = Field(..., description="功能的人类可读描述")
    inputSchema: Dict[str, Any] = Field(..., description="输入参数的 JSON Schema 格式")
    outputSchema: Optional[Dict[str, Any]] = Field(default=None, description="输出参数的 JSON Schema 格式（可选）")
    
    # 兼容性属性，从 inputSchema 自动解析
    @property
    def inputs(self) -> List[str]:
        """从 inputSchema 自动解析输入参数列表"""
        if self.inputSchema and isinstance(self.inputSchema, dict):
            properties = self.inputSchema.get("properties", {})
            return list(properties.keys())
        return []
    
    @property
    def required_inputs(self) -> List[str]:
        """从 inputSchema 自动解析必需输入参数列表"""
        if self.inputSchema and isinstance(self.inputSchema, dict):
            return self.inputSchema.get("required", [])
        return []
    
    @property
    def outputs(self) -> List[str]:
        """从 outputSchema 自动解析输出结果列表"""
        if self.outputSchema and isinstance(self.outputSchema, dict):
            properties = self.outputSchema.get("properties", {})
            return list(properties.keys())
        return []
    
    def to_mcp_format(self) -> Dict[str, Any]:
        """转换为 MCP 官方格式"""
        mcp_data = {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.inputSchema
        }
        
        if self.outputSchema:
            mcp_data["outputSchema"] = self.outputSchema
            
        return mcp_data





class SubTask(BaseModel):
    """子任务模型"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="子任务ID")
    name: str = Field(..., description="子任务名称")
    description: str = Field(..., description="子任务描述")
    required_tools: List[str] = Field(default=[], description="需要的工具名称列表")
    tool_params: Dict[str, Dict[str, Any]] = Field(default_factory=dict, description="工具参数配置")
    dependencies: List[str] = Field(default=[], description="依赖的子任务ID列表")
    assigned_worker: Optional[str] = Field(default=None, description="分配的Worker ID")
    status: TaskStatus = Field(default=TaskStatus.PENDING, description="子任务状态")
    result: Optional[Any] = Field(default=None, description="执行结果")
    error_message: Optional[str] = Field(default=None, description="错误信息")
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")
    completed_at: Optional[datetime] = Field(default=None, description="完成时间")


class Task(BaseModel):
    """主任务模型"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="任务ID")
    title: str = Field(..., description="任务标题")
    description: str = Field(..., description="任务描述")
    status: TaskStatus = Field(default=TaskStatus.PENDING, description="任务状态")
    sub_tasks: List[SubTask] = Field(default=[], description="子任务列表")
    created_by: str = Field(..., description="创建者")
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")
    updated_at: datetime = Field(default_factory=datetime.now, description="更新时间")
    completed_at: Optional[datetime] = Field(default=None, description="完成时间")
    final_result: Optional[Any] = Field(default=None, description="最终结果")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="元数据")


class AgentInfo(BaseModel):
    """智能体信息"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="智能体ID")
    name: str = Field(..., description="智能体名称")
    agent_type: str = Field(..., description="智能体类型")
    description: str = Field(..., description="智能体描述")
    capabilities: List[str] = Field(default=[], description="能力列表")
    is_available: bool = Field(default=True, description="是否可用")
    current_task: Optional[str] = Field(default=None, description="当前执行的任务ID")
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")


class TaskContext(BaseModel):
    """任务上下文"""
    task_id: str = Field(..., description="任务ID")
    global_context: Dict[str, Any] = Field(default_factory=dict, description="全局上下文")
    agent_contexts: Dict[str, Dict[str, Any]] = Field(default_factory=dict, description="各智能体的局部上下文")
    tool_registry: Any = Field(default_factory=dict, description="可用工具注册表")
    execution_history: List[Dict[str, Any]] = Field(default_factory=list, description="执行历史")
    completed_tasks: Dict[str, Any] = Field(default_factory=dict, description="已完成的任务结果")


class ExecutionResult(BaseModel):
    """执行结果"""
    success: bool = Field(..., description="是否成功")
    data: Optional[Any] = Field(default=None, description="结果数据")
    error_message: Optional[str] = Field(default=None, description="错误信息")
    execution_time: float = Field(..., description="执行时间(秒)")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="元数据")
