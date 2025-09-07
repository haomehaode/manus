"""
Bash 命令行执行工具
移植自 app/tool/bash.py
"""

import asyncio
import os
from typing import Optional, Dict, Any
from ..base import AsyncTool
from ...models import ToolMetadata, ToolType, ExecutionResult
from loguru import logger


class BashTool(AsyncTool):
    """Bash 命令行执行工具"""
    
    def __init__(self):
        metadata = ToolMetadata(
            name="bash",
            description="在终端中执行bash命令。支持长时间运行的命令、交互式操作和超时处理。",
            inputSchema={
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "要执行的bash命令"
                    },
                    "restart": {
                        "type": "boolean",
                        "description": "是否重启bash会话"
                    }
                },
                "required": ["command"]
            },
            outputSchema={
                "type": "object",
                "properties": {
                    "output": {
                        "type": "string",
                        "description": "命令执行的标准输出"
                    },
                    "error": {
                        "type": "string",
                        "description": "命令执行的标准错误输出"
                    },
                    "system": {
                        "type": "string",
                        "description": "系统消息或错误信息"
                    }
                }
            }
        )
        super().__init__(metadata)
        self._session = None
    
    async def _execute_async(self, **kwargs) -> Dict[str, Any]:
        """异步执行bash命令"""
        command = kwargs.get("command")
        restart = kwargs.get("restart", False)
        
        if restart:
            if self._session:
                self._session.stop()
            self._session = _BashSession()
            await self._session.start()
            return {"system": "工具已重启"}

        if self._session is None:
            self._session = _BashSession()
            await self._session.start()

        if command is not None:
            result = await self._session.run(command)
            return {
                "output": result.output,
                "error": result.error,
                "system": result.system
            }

        raise ValueError("未提供命令")


class _BashSession:
    """Bash shell 会话"""
    
    def __init__(self):
        self._started = False
        self._timed_out = False
        self._process = None
        self._output_delay = 0.2
        self._timeout = 120.0
        self._sentinel = "<<exit>>"

    async def start(self):
        """启动bash shell"""
        if self._started:
            return

        self._process = await asyncio.create_subprocess_shell(
            "/bin/bash",
            preexec_fn=os.setsid,
            shell=True,
            bufsize=0,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        self._started = True

    def stop(self):
        """终止bash shell"""
        if not self._started:
            raise RuntimeError("会话尚未启动")
        if self._process.returncode is not None:
            return
        self._process.terminate()

    async def run(self, command: str):
        """在bash shell中执行命令"""
        if not self._started:
            raise RuntimeError("会话尚未启动")
        if self._process.returncode is not None:
            return _CLIResult(
                system="工具必须重启",
                error=f"bash已退出，返回码 {self._process.returncode}"
            )
        if self._timed_out:
            raise RuntimeError(
                f"超时：bash在{self._timeout}秒内未返回，必须重启"
            )

        assert self._process.stdin
        assert self._process.stdout
        assert self._process.stderr

        # 发送命令到进程
        self._process.stdin.write(
            command.encode() + f"; echo '{self._sentinel}'\n".encode()
        )
        await self._process.stdin.drain()

        # 读取输出直到找到标记
        try:
            async with asyncio.timeout(self._timeout):
                while True:
                    await asyncio.sleep(self._output_delay)
                    output = self._process.stdout._buffer.decode()
                    if self._sentinel in output:
                        output = output[: output.index(self._sentinel)]
                        break
        except asyncio.TimeoutError:
            self._timed_out = True
            raise RuntimeError(
                f"超时：bash在{self._timeout}秒内未返回，必须重启"
            )

        if output.endswith("\n"):
            output = output[:-1]

        error = self._process.stderr._buffer.decode()
        if error.endswith("\n"):
            error = error[:-1]

        # 清空缓冲区
        self._process.stdout._buffer.clear()
        self._process.stderr._buffer.clear()

        return _CLIResult(output=output, error=error)


class _CLIResult:
    """CLI输出结果"""
    
    def __init__(self, output=None, error=None, system=None):
        self.output = output
        self.error = error
        self.system = system


def create_bash_tool() -> BashTool:
    """创建Bash工具实例"""
    return BashTool()


def get_bash_tool_class():
    """获取Bash工具类"""
    return BashTool


def get_bash_tool_metadata() -> ToolMetadata:
    """获取Bash工具元数据"""
    return ToolMetadata(
        name="bash",
        description="在终端中执行bash命令。支持长时间运行的命令、交互式操作和超时处理。",
        inputSchema={
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "要执行的bash命令"
                },
                "restart": {
                    "type": "boolean",
                    "description": "是否重启bash会话"
                }
            },
            "required": ["command"]
        },
        outputSchema={
            "type": "object",
            "properties": {
                "output": {
                    "type": "string",
                    "description": "命令执行的标准输出"
                },
                "error": {
                    "type": "string",
                    "description": "命令执行的标准错误输出"
                },
                "system": {
                    "type": "string",
                    "description": "系统消息或错误信息"
                }
            }
        }
    )
