"""
文件操作工具实现
包含文件读写、目录操作等工具
完全适配ToolRegistry注册中心
"""

from typing import Any, Dict, List
from ...models import ToolMetadata, ToolType, ExecutionResult
from ..base import SyncTool
import os
import json
import shutil
from pathlib import Path
from loguru import logger


class FileOperationTool(SyncTool):
    """
    文件系统操作工具
    
    功能说明：
    - 支持完整的文件管理功能，包括读写、目录操作、文件信息查询等
    - 支持文本文件编码处理，自动创建目录结构
    - 支持递归目录操作，文件权限查看
    - 支持文件复制、移动、删除等高级操作
    
    操作方法：
    - read: 读取文件内容，返回文件内容和大小
    - write: 写入文件内容，自动创建目录，返回写入大小
    - list: 列出目录内容，返回文件/目录列表及详细信息
    - create_dir: 创建目录，支持多级目录创建
    - delete: 删除文件或目录，支持递归删除
    - copy: 复制文件或目录，支持目录递归复制
    - move: 移动文件或目录
    - info: 获取文件/目录详细信息，包括大小、权限、时间等
    
    参数说明：
    - operation: 操作类型，必填
    - path: 文件/目录路径，必填
    - content: 文件内容（write操作时使用）
    - dest: 目标路径（copy/move操作时使用）
    
    返回格式：
    - result: 操作结果（success/failed）
    - operation: 执行的操作类型
    - path: 操作的文件路径
    - content: 文件内容（read操作）
    - size: 文件大小
    - items: 目录内容列表（list操作）
    - count: 目录项目数量
    - type: 文件类型（file/directory）
    - modified: 修改时间
    - permissions: 文件权限
    
    适用场景：
    - 文件管理和数据备份
    - 系统维护和配置管理
    - 开发调试和日志处理
    - 自动化脚本和批处理
    """
    
    def __init__(self, metadata: ToolMetadata):
        """
        初始化工具
        
        Args:
            metadata: 工具元数据，必须包含name、description、tool_type等字段
        """
        super().__init__(metadata)
    
    def _execute_sync(self, **kwargs) -> Any:
        """执行文件操作"""
        operation = kwargs.get("operation", "")
        path = kwargs.get("path", "")
        
        try:
            if operation == "read":
                return self._read_file(path)
            elif operation == "write":
                content = kwargs.get("content", "")
                return self._write_file(path, content)
            elif operation == "list":
                return self._list_directory(path)
            elif operation == "create_dir":
                return self._create_directory(path)
            elif operation == "delete":
                return self._delete_path(path)
            elif operation == "copy":
                dest = kwargs.get("dest", "")
                return self._copy_path(path, dest)
            elif operation == "move":
                dest = kwargs.get("dest", "")
                return self._move_path(path, dest)
            elif operation == "info":
                return self._get_path_info(path)
            else:
                return {
                    "error": f"不支持的操作: {operation}",
                    "result": None
                }
                
        except Exception as e:
            logger.error(f"文件操作 {operation} 失败: {str(e)}")
            return {
                "operation": operation,
                "path": path,
                "error": f"操作失败: {str(e)}",
                "result": None
            }
    
    def _read_file(self, path: str) -> Dict[str, Any]:
        """读取文件"""
        try:
            with open(path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            return {
                "operation": "read",
                "path": path,
                "content": content,
                "size": len(content),
                "result": "success"
            }
        except Exception as e:
            return {
                "operation": "read",
                "path": path,
                "error": str(e),
                "result": "failed"
            }
    
    def _write_file(self, path: str, content: str) -> Dict[str, Any]:
        """写入文件"""
        try:
            # 确保目录存在
            os.makedirs(os.path.dirname(path), exist_ok=True)
            
            with open(path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            return {
                "operation": "write",
                "path": path,
                "size": len(content),
                "result": "success"
            }
        except Exception as e:
            return {
                "operation": "write",
                "path": path,
                "error": str(e),
                "result": "failed"
            }
    
    def _list_directory(self, path: str) -> Dict[str, Any]:
        """列出目录内容"""
        try:
            if not os.path.exists(path):
                return {
                    "operation": "list",
                    "path": path,
                    "error": "路径不存在",
                    "result": "failed"
                }
            
            items = []
            for item in os.listdir(path):
                item_path = os.path.join(path, item)
                item_stat = os.stat(item_path)
                
                items.append({
                    "name": item,
                    "path": item_path,
                    "type": "directory" if os.path.isdir(item_path) else "file",
                    "size": item_stat.st_size,
                    "modified": item_stat.st_mtime
                })
            
            return {
                "operation": "list",
                "path": path,
                "items": items,
                "count": len(items),
                "result": "success"
            }
        except Exception as e:
            return {
                "operation": "list",
                "path": path,
                "error": str(e),
                "result": "failed"
            }
    
    def _create_directory(self, path: str) -> Dict[str, Any]:
        """创建目录"""
        try:
            os.makedirs(path, exist_ok=True)
            
            return {
                "operation": "create_dir",
                "path": path,
                "result": "success"
            }
        except Exception as e:
            return {
                "operation": "create_dir",
                "path": path,
                "error": str(e),
                "result": "failed"
            }
    
    def _delete_path(self, path: str) -> Dict[str, Any]:
        """删除文件或目录"""
        try:
            if os.path.isfile(path):
                os.remove(path)
            elif os.path.isdir(path):
                shutil.rmtree(path)
            else:
                return {
                    "operation": "delete",
                    "path": path,
                    "error": "路径不存在",
                    "result": "failed"
                }
            
            return {
                "operation": "delete",
                "path": path,
                "result": "success"
            }
        except Exception as e:
            return {
                "operation": "delete",
                "path": path,
                "error": str(e),
                "result": "failed"
            }
    
    def _copy_path(self, src: str, dest: str) -> Dict[str, Any]:
        """复制文件或目录"""
        try:
            if os.path.isfile(src):
                shutil.copy2(src, dest)
            elif os.path.isdir(src):
                shutil.copytree(src, dest, dirs_exist_ok=True)
            else:
                return {
                    "operation": "copy",
                    "src": src,
                    "dest": dest,
                    "error": "源路径不存在",
                    "result": "failed"
                }
            
            return {
                "operation": "copy",
                "src": src,
                "dest": dest,
                "result": "success"
            }
        except Exception as e:
            return {
                "operation": "copy",
                "src": src,
                "dest": dest,
                "error": str(e),
                "result": "failed"
            }
    
    def _move_path(self, src: str, dest: str) -> Dict[str, Any]:
        """移动文件或目录"""
        try:
            shutil.move(src, dest)
            
            return {
                "operation": "move",
                "src": src,
                "dest": dest,
                "result": "success"
            }
        except Exception as e:
            return {
                "operation": "move",
                "src": src,
                "dest": dest,
                "error": str(e),
                "result": "failed"
            }
    
    def _get_path_info(self, path: str) -> Dict[str, Any]:
        """获取路径信息"""
        try:
            if not os.path.exists(path):
                return {
                    "operation": "info",
                    "path": path,
                    "error": "路径不存在",
                    "result": "failed"
                }
            
            stat = os.stat(path)
            
            return {
                "operation": "info",
                "path": path,
                "type": "directory" if os.path.isdir(path) else "file",
                "size": stat.st_size,
                "created": stat.st_ctime,
                "modified": stat.st_mtime,
                "accessed": stat.st_atime,
                "permissions": oct(stat.st_mode)[-3:],
                "result": "success"
            }
        except Exception as e:
            return {
                "operation": "info",
                "path": path,
                "error": str(e),
                "result": "failed"
            }


# 工具元数据定义（用于注册中心）- 严格按照 MCP 官方标准
FILE_OPERATION_TOOL_METADATA = ToolMetadata(
    name="FileOperation",
    description="文件系统操作工具，支持完整的文件管理功能。包括：文件读写(read/write)、目录浏览(list)、目录创建(create_dir)、文件删除(delete)、文件复制(copy)、文件移动(move)、文件信息查询(info)。支持文本文件编码、目录递归操作、文件权限查看等。适用于文件管理、数据备份、系统维护、开发调试等场景。",
    inputSchema={
        "type": "object",
        "properties": {
            "operation": {
                "type": "string",
                "description": "操作类型：read(读取)、write(写入)、list(列出)、create_dir(创建目录)、delete(删除)、copy(复制)、move(移动)、info(信息查询)",
                "enum": ["read", "write", "list", "create_dir", "delete", "copy", "move", "info"]
            },
            "path": {
                "type": "string",
                "description": "文件或目录路径"
            },
            "content": {
                "type": "string",
                "description": "文件内容（write操作时使用）"
            },
            "dest": {
                "type": "string",
                "description": "目标路径（copy/move操作时使用）"
            }
        },
        "required": ["operation", "path"]
    },
    outputSchema={
        "type": "object",
        "properties": {
            "result": {
                "type": "string",
                "description": "操作结果：success(成功) 或 failed(失败)"
            },
            "operation": {
                "type": "string",
                "description": "执行的操作类型"
            },
            "path": {
                "type": "string",
                "description": "操作的文件路径"
            },
            "content": {
                "type": "string",
                "description": "文件内容（read操作）"
            },
            "size": {
                "type": "integer",
                "description": "文件大小（字节）"
            },
            "items": {
                "type": "array",
                "description": "目录内容列表（list操作）"
            },
            "count": {
                "type": "integer",
                "description": "目录项目数量"
            },
            "type": {
                "type": "string",
                "description": "文件类型：file(文件) 或 directory(目录)"
            },
            "modified": {
                "type": "number",
                "description": "修改时间戳"
            },
            "permissions": {
                "type": "string",
                "description": "文件权限（八进制）"
            }
        }
    }
)


# 工具工厂函数（用于注册中心）
def create_file_operation_tool() -> FileOperationTool:
    """创建文件操作工具实例"""
    return FileOperationTool(FILE_OPERATION_TOOL_METADATA)


# 工具类（用于延迟实例化注册）
def get_file_operation_tool_class():
    """获取文件操作工具类（用于register_tool_class）"""
    return FileOperationTool


# 工具元数据（用于register_tool_class）
def get_file_operation_tool_metadata() -> ToolMetadata:
    """获取文件操作工具元数据（用于register_tool_class）"""
    return FILE_OPERATION_TOOL_METADATA
