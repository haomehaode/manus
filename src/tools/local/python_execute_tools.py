"""
Python 代码执行工具
移植自 app/tool/python_execute.py
"""

import multiprocessing
import sys
from io import StringIO
from typing import Dict, Any
from ..base import AsyncTool
from ...models import ToolMetadata, ToolType


class PythonExecuteTool(AsyncTool):
    """Python代码执行工具，支持超时和安全限制"""
    
    def __init__(self):
        metadata = ToolMetadata(
            name="python_execute",
            description="执行Python代码字符串。注意：只有print输出可见，函数返回值不会被捕获。使用print语句查看结果。",
            inputSchema={
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "要执行的Python代码字符串"
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "执行超时时间（秒），默认5秒",
                        "default": 5
                    }
                },
                "required": ["code"]
            },
            outputSchema={
                "type": "object",
                "properties": {
                    "observation": {
                        "type": "string",
                        "description": "代码执行的输出结果或错误信息"
                    },
                    "success": {
                        "type": "boolean",
                        "description": "代码是否执行成功"
                    }
                }
            }
        )
        super().__init__(metadata)
    
    async def _execute_async(self, **kwargs) -> Dict[str, Any]:
        """异步执行Python代码"""
        code = kwargs.get("code")
        timeout = kwargs.get("timeout", 5)
        
        if not code:
            raise ValueError("未提供Python代码")
        
        return await self._execute_with_timeout(code, timeout)
    
    async def _execute_with_timeout(self, code: str, timeout: int) -> Dict[str, Any]:
        """使用超时执行Python代码"""
        with multiprocessing.Manager() as manager:
            result = manager.dict({"observation": "", "success": False})
            
            # 创建安全的全局变量环境
            if isinstance(__builtins__, dict):
                safe_globals = {"__builtins__": __builtins__}
            else:
                safe_globals = {"__builtins__": __builtins__.__dict__.copy()}
            
            # 创建进程执行代码
            proc = multiprocessing.Process(
                target=self._run_code, args=(code, result, safe_globals)
            )
            proc.start()
            proc.join(timeout)

            # 处理超时
            if proc.is_alive():
                proc.terminate()
                proc.join(1)
                return {
                    "observation": f"执行超时，超过{timeout}秒",
                    "success": False,
                }
            
            return dict(result)
    
    def _run_code(self, code: str, result_dict: dict, safe_globals: dict) -> None:
        """在子进程中运行Python代码"""
        original_stdout = sys.stdout
        try:
            output_buffer = StringIO()
            sys.stdout = output_buffer
            exec(code, safe_globals, safe_globals)
            result_dict["observation"] = output_buffer.getvalue()
            result_dict["success"] = True
        except Exception as e:
            result_dict["observation"] = str(e)
            result_dict["success"] = False
        finally:
            sys.stdout = original_stdout


def create_python_execute_tool() -> PythonExecuteTool:
    """创建Python执行工具实例"""
    return PythonExecuteTool()


def get_python_execute_tool_class():
    """获取Python执行工具类"""
    return PythonExecuteTool


def get_python_execute_tool_metadata() -> ToolMetadata:
    """获取Python执行工具元数据"""
    return ToolMetadata(
        name="python_execute",
        description="执行Python代码字符串。注意：只有print输出可见，函数返回值不会被捕获。使用print语句查看结果。",
        inputSchema={
            "type": "object",
            "properties": {
                "code": {
                    "type": "string",
                    "description": "要执行的Python代码字符串"
                },
                "timeout": {
                    "type": "integer",
                    "description": "执行超时时间（秒），默认5秒",
                    "default": 5
                }
            },
            "required": ["code"]
        },
        outputSchema={
            "type": "object",
            "properties": {
                "observation": {
                    "type": "string",
                    "description": "代码执行的输出结果或错误信息"
                },
                "success": {
                    "type": "boolean",
                    "description": "代码是否执行成功"
                }
            }
        }
    )
