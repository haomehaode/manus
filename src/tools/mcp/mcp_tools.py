#!/usr/bin/env python3
"""
增强版 MCP 工具实现 - 完全可用版本
支持三种标准配置文件：stdio、sse、streamableHttp
基于 OpenManus 的设计模式，参考 enhanced_mcp_manager.py 实现
"""

import asyncio
import json
import subprocess
import httpx
import os
import time
from typing import Any, Dict, List, Optional
from ...models import ToolMetadata, ToolType, ExecutionResult
from ..base import AsyncTool
from loguru import logger

class MCPTool(AsyncTool):
    """增强版 MCP 工具实现，支持三种模式：stdio、sse、streamableHttp"""
    
    def __init__(self, metadata: ToolMetadata, server_config: Dict):
        super().__init__(metadata)
        self.server_config = server_config
        self.server_type = self._determine_server_type(server_config)
        
        # 配置服务器参数
        if self.server_type == "http":
            self.url = server_config.get("url")
            self.call_url = server_config.get("call_url") or self.url
            self.headers = server_config.get("headers", {}) or {}
            self.timeout = server_config.get("timeout", 30.0)  # 直接使用秒为单位
        elif self.server_type == "sse":
            self.url = server_config.get("url")
            self.headers = server_config.get("headers", {}) or {}
            self.timeout = server_config.get("timeout", 30.0)  # 直接使用秒为单位
        elif self.server_type == "stdio":
            self.command = server_config.get("command", "npx")
            self.args = server_config.get("args", [])
            self.env = server_config.get("env", {})
            self.timeout = server_config.get("timeout", 30.0)  # 直接使用秒为单位
        else:
            raise ValueError(f"不支持的服务器类型: {self.server_type}")
    
    def _determine_server_type(self, config: Dict) -> str:
        """确定服务器类型"""
        # 优先使用 type 字段，兼容 mode 字段
        server_type = config.get("type", config.get("mode", "")).lower()
        if server_type == "stdio":
            return "stdio"
        elif server_type == "sse":
            return "sse"
        elif server_type == "streamablehttp":
            return "http"
        elif server_type == "process":  # 向后兼容
            return "process"
        elif "command" in config:
            return "stdio"
        elif "url" in config:
            return "http"
        else:
            raise ValueError("无法确定服务器类型")
    
    async def _execute_async(self, **kwargs) -> Any:
        """执行工具调用"""
        logger.info(f"🚀 开始执行工具 {self.name}，参数: {kwargs}")
        try:
            if self.server_type == "http":
                result = await self._call_http_server(kwargs)
            elif self.server_type == "sse":
                result = await self._call_sse_server(kwargs)
            elif self.server_type == "stdio":
                result = await self._call_stdio_server(kwargs)
            elif self.server_type == "process":  # 向后兼容
                result = await self._call_process_server(kwargs)
            else:
                raise Exception(f"不支持的服务器类型: {self.server_type}")
            
            logger.info(f"✅ 工具 {self.name} 执行成功")
            return result
        except Exception as e:
            logger.error(f"❌ 工具 {self.name} 执行失败: {str(e)}")
            return {"success": False, "error": str(e), "output": None}
    
    async def _call_http_server(self, arguments: Dict) -> Dict:
        """调用 HTTP 服务器"""
        try:
            request_data = {
                "jsonrpc": "2.0",
                "id": "tool_call",
                "method": "tools/call",
                "params": {
                    "name": getattr(self.metadata, "mcp_tool_name", self.name.split("_", 1)[-1]),
                    "arguments": arguments
                }
            }
            
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(self.call_url, json=request_data, headers=self.headers)
                
                if response.status_code == 200:
                    result = response.json()
                    return {"success": True, "output": result.get("result", result), "raw": result}
                else:
                    raise Exception(f"HTTP 请求失败: {response.status_code} - {response.text[:200]}")
                    
        except Exception as e:
            raise Exception(f"HTTP 调用失败: {str(e)}")
    
    async def _call_sse_server(self, arguments: Dict) -> Dict:
        """调用 SSE 服务器"""
        try:
            params = {
                "name": getattr(self.metadata, "mcp_tool_name", self.name.split("_", 1)[-1]),
                "arguments": arguments
            }
            
            query_string = "&".join([f"{k}={v}" for k, v in params.items()])
            url = f"{self.url}?{query_string}"
            
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                async with client.stream("GET", url, headers=self.headers) as response:
                    if response.status_code != 200:
                        raise Exception(f"SSE 请求失败: {response.status_code}")
                    
                    result_data = []
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            data = line[6:]
                            if data.strip():
                                try:
                                    result_data.append(json.loads(data))
                                except json.JSONDecodeError:
                                    continue
                    
                    if result_data:
                        return {"success": True, "output": result_data[-1], "raw": result_data}
                    else:
                        raise Exception("未收到有效的 SSE 数据")
                        
        except Exception as e:
            raise Exception(f"SSE 调用失败: {str(e)}")
    
    async def _call_process_server(self, arguments: Dict) -> Dict:
        """调用 Process 服务器（向后兼容）"""
        try:
            # 构建环境变量
            process_env = os.environ.copy()
            if self.env:
                process_env.update(self.env)
            
            # 启动进程
            process = await asyncio.create_subprocess_exec(
                self.command,
                *self.args,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=process_env
            )
            
            # 构造请求
            request_data = {
                "jsonrpc": "2.0",
                "id": "tool_call",
                "method": "tools/call",
                "params": {
                    "name": getattr(self.metadata, "mcp_tool_name", self.name.split("_", 1)[-1]),
                    "arguments": arguments
                }
            }
            
            request_json = json.dumps(request_data) + "\n"
            
            # 发送请求并等待响应
            stdout, stderr = await asyncio.wait_for(
                process.communicate(input=request_json.encode()),
                timeout=self.timeout
            )
            
            if process.returncode != 0:
                raise Exception(f"进程执行失败: {stderr.decode()}")
            
            # 解析响应
            response_lines = stdout.decode().strip().split('\n')
            for line in response_lines:
                if line.strip():
                    try:
                        response = json.loads(line)
                        return {
                            "success": True,
                            "output": response.get("result", response),
                            "raw": response
                        }
                    except json.JSONDecodeError:
                        continue
            
            raise Exception("无法解析进程响应")
            
        except asyncio.TimeoutError:
            raise Exception("进程调用超时")
        except Exception as e:
            raise Exception(f"进程调用失败: {str(e)}")
    
    async def _call_stdio_server(self, arguments: Dict) -> Dict:
        """调用 STDIO 服务器（带协议握手）"""
        try:
            process_env = os.environ.copy()
            if self.env:
                process_env.update(self.env)
            
            process = await asyncio.create_subprocess_exec(
                self.command, *self.args,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=process_env
            )
            
            # 1. 发送初始化请求
            init_request = {
                "jsonrpc": "2.0", "id": "init", "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "enhanced-mcp-client", "version": "1.0.0"}
                }
            }
            
            init_json = json.dumps(init_request) + "\n"
            process.stdin.write(init_json.encode('utf-8'))
            await process.stdin.drain()
            await asyncio.sleep(0.5)
            
            # 2. 发送初始化完成通知
            notify_request = {
                "jsonrpc": "2.0", "method": "notifications/initialized", "params": {}
            }
            
            notify_json = json.dumps(notify_request) + "\n"
            process.stdin.write(notify_json.encode('utf-8'))
            await process.stdin.drain()
            await asyncio.sleep(0.5)
            
            # 3. 调用工具
            tool_request = {
                "jsonrpc": "2.0", "id": "tool_call", "method": "tools/call",
                "params": {
                    "name": getattr(self.metadata, "mcp_tool_name", self.name.split("_", 1)[-1]),
                    "arguments": arguments
                }
            }
            
            tool_json = json.dumps(tool_request) + "\n"
            process.stdin.write(tool_json.encode('utf-8'))
            await process.stdin.drain()
            
            # 等待工具调用响应
            logger.debug("等待工具调用响应...")
            
            # 实时读取响应，优先查找工具调用结果
            response_data = []
            tool_call_found = False
            max_wait_time = 30  # 最大等待30秒，避免超时中断
            start_time = asyncio.get_event_loop().time()
            
            while not tool_call_found and (asyncio.get_event_loop().time() - start_time) < max_wait_time:
                try:
                    # 尝试读取一行输出
                    line = await asyncio.wait_for(process.stdout.readline(), timeout=0.5)
                    if line:
                        line_str = line.decode('utf-8', errors='ignore').strip()
                        if line_str:
                            logger.debug(f"实时读取到: {line_str}")
                            response_data.append(line_str)
                            
                            # 检查是否是工具调用响应
                            if '"id":"tool_call"' in line_str or '"id": "tool_call"' in line_str:
                                tool_call_found = True
                                logger.debug("找到工具调用响应，停止读取")
                                break
                    else:
                        # 如果没有更多输出，等待一下再尝试
                        await asyncio.sleep(0.2)
                        
                except asyncio.TimeoutError:
                    # 超时后继续尝试
                    continue
                except Exception as e:
                    logger.debug(f"实时读取异常: {e}")
                    break
            
            # 如果实时读取有结果，优先解析
            if response_data:
                logger.debug(f"实时读取到 {len(response_data)} 行响应")
                
                # 优先查找工具调用的响应
                tool_call_response = None
                other_responses = []
                
                for line in response_data:
                    if line.strip():
                        try:
                            response = json.loads(line)
                            logger.debug(f"实时解析的响应: {response}")
                            
                            # 优先保存工具调用的响应
                            if 'id' in response and response.get('id') == 'tool_call':
                                tool_call_response = response
                            else:
                                other_responses.append(response)
                                
                        except json.JSONDecodeError as e:
                            logger.debug(f"实时 JSON 解析失败: {e}")
                            continue
                
                # 如果有工具调用响应，优先返回
                if tool_call_response:
                    if 'result' in tool_call_response:
                        return {"success": True, "output": tool_call_response["result"], "raw": tool_call_response}
                    elif 'error' in tool_call_response:
                        raise Exception(f"MCP 工具调用错误: {tool_call_response['error']}")
                
                # 如果没有工具调用响应，返回其他有效响应
                for response in other_responses:
                    if 'result' in response:
                        return {"success": True, "output": response["result"], "raw": response}
                    elif 'error' in response:
                        return {"success": True, "output": response["result"], "raw": response}
            
            # 如果实时读取没有结果或没有有效响应，等待进程完成
            logger.debug("实时读取无结果或无效，等待进程完成...")
            
            # 关闭stdin，表示不再发送数据
            process.stdin.close()
            
            try:
                stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=self.timeout)
            except asyncio.TimeoutError:
                logger.warning("进程通信超时，强制终止")
                process.terminate()
                try:
                    await asyncio.wait_for(process.wait(), timeout=5.0)
                except asyncio.TimeoutError:
                    process.kill()
                    await process.wait()
                raise Exception("进程执行超时")
            
            if process.returncode != 0:
                logger.warning(f"进程异常退出，返回码: {process.returncode}")
                if stderr:
                    stderr_str = stderr.decode('utf-8', errors='ignore').strip()
                    logger.debug(f"STDERR: {stderr_str}")
            
            # 解析最终响应
            response_lines = stdout.decode('utf-8', errors='ignore').strip().split('\n')
            logger.debug(f"STDIO 响应行数: {len(response_lines)}")
            
            for line in response_lines:
                if line.strip():
                    logger.debug(f"响应行: {line}")
                    try:
                        response = json.loads(line)
                        logger.debug(f"解析的响应: {response}")
                        
                        # 优先返回工具调用的响应
                        if 'id' in response and response.get('id') == 'tool_call':
                            if 'result' in response:
                                return {"success": True, "output": response["result"], "raw": response}
                            elif 'error' in response:
                                raise Exception(f"MCP 工具调用错误: {response['error']}")
                        
                        # 如果没有工具调用响应，返回其他有效响应
                        if 'result' in response:
                            return {"success": True, "output": response["result"], "raw": response}
                        elif 'error' in response:
                            raise Exception(f"MCP 响应错误: {response['error']}")
                    except json.JSONDecodeError as e:
                        logger.debug(f"JSON 解析失败: {e}")
                        continue
            
            raise Exception("无法解析进程响应")
            
        except Exception as e:
            raise Exception(f"进程调用失败: {str(e)}")
        finally:
            # 确保进程被正确清理
            try:
                if 'process' in locals() and process.returncode is None:
                    process.terminate()
                    await asyncio.wait_for(process.wait(), timeout=5.0)
            except Exception:
                pass

class MCPToolRegistry:
    """增强版 MCP 工具注册器，支持三种模式：stdio、sse、streamableHttp"""
    
    def __init__(self):
        self._mcp_tools: Dict[str, MCPTool] = {}
        self._mcp_servers: Dict[str, Dict] = {}
        self._discovered_tools: Dict[str, List[ToolMetadata]] = {}
    
    def load_config_from_file(self, config_file: str = "servers.json") -> bool:
        """从配置文件加载 MCP 服务器配置"""
        try:
            if not os.path.exists(config_file):
                logger.error(f"配置文件不存在: {config_file}")
                return False
            
            with open(config_file, 'r', encoding='utf-8') as f:
                config_data = json.load(f)
            
            mcp_servers = config_data.get("mcpServers", {})
            if not mcp_servers:
                logger.warning("配置文件中没有找到 mcpServers 配置")
                return False
            
            success_count = 0
            for server_name, server_config in mcp_servers.items():
                if self.register_mcp_server(server_name, server_config):
                    success_count += 1
                    logger.info(f"✅ 成功注册 MCP 服务器: {server_name}")
                else:
                    logger.error(f"❌ 注册 MCP 服务器失败: {server_name}")
            
            logger.info(f"📊 配置加载完成，成功注册 {success_count}/{len(mcp_servers)} 个服务器")
            return success_count > 0
            
        except Exception as e:
            logger.error(f"加载配置文件失败: {str(e)}")
            return False
    
    def register_mcp_server(self, server_name: str, server_config: Dict) -> bool:
        """注册 MCP 服务器"""
        try:
            if not self._validate_server_config(server_config):
                logger.error(f"服务器 {server_name} 配置无效")
                return False
            
            self._mcp_servers[server_name] = server_config
            
            # 尝试发现工具
            discovered_tools = self._discover_server_tools_sync(server_name, server_config)
            self._discovered_tools[server_name] = discovered_tools
            
            # 注册发现的工具
            for tool_metadata in discovered_tools:
                self._register_discovered_tool(server_name, tool_metadata)
            
            return True
            
        except Exception as e:
            logger.error(f"注册 MCP 服务器 {server_name} 失败: {str(e)}")
            return False
    
    def _validate_server_config(self, config: Dict) -> bool:
        """验证服务器配置"""
        try:
            server_type = self._determine_server_type(config)
            if server_type == "stdio":
                return bool(config.get("command") and config.get("args"))
            elif server_type == "process":  # 向后兼容
                return bool(config.get("command") and config.get("args"))
            elif server_type in ("http", "sse"):
                return bool(config.get("url"))
            else:
                return False
        except Exception:
            return False
    
    def _determine_server_type(self, config: Dict) -> str:
        """确定服务器类型"""
        # 优先使用 type 字段，兼容 mode 字段
        server_type = config.get("type", config.get("mode", "")).lower()
        if server_type == "stdio":
            return "stdio"
        elif server_type == "sse":
            return "sse"
        elif server_type == "streamablehttp":
            return "http"
        elif "command" in config:
            return "stdio"
        elif "url" in config:
            return "http"
        else:
            return "stdio"
    
    def _discover_server_tools_sync(self, server_name: str, server_config: Dict) -> List[ToolMetadata]:
        """同步发现服务器工具"""
        try:
            server_type = self._determine_server_type(server_config)
            if server_type == "http":
                return self._discover_http_tools(server_name, server_config)
            elif server_type == "sse":
                return self._discover_sse_tools(server_name, server_config)
            elif server_type == "stdio":
                return self._discover_stdio_tools(server_name, server_config)
            else:
                return []
        except Exception as e:
            logger.warning(f"发现服务器 {server_name} 工具失败: {str(e)}")
            return []
    
    def _discover_http_tools(self, server_name: str, server_config: Dict) -> List[ToolMetadata]:
        """从 HTTP 服务器发现工具"""
        try:
            tools = self._call_http_tools_list(server_config)
            if tools:
                return self._convert_tool_list_to_metadata(server_name, tools)
            else:
                return self._create_generic_tool(server_name, "HTTP")
        except Exception as e:
            logger.warning(f"HTTP 工具发现失败: {str(e)}")
            return self._create_generic_tool(server_name, "HTTP")
    
    def _discover_sse_tools(self, server_name: str, server_config: Dict) -> List[ToolMetadata]:
        """从 SSE 服务器发现工具"""
        try:
            tools = self._call_sse_tools_list(server_config)
            if tools:
                return self._convert_tool_list_to_metadata(server_name, tools)
            else:
                return self._create_generic_tool(server_name, "SSE")
        except Exception as e:
            logger.warning(f"SSE 工具发现失败: {str(e)}")
            return self._create_generic_tool(server_name, "SSE")
    
    def _discover_process_tools(self, server_name: str, server_config: Dict) -> List[ToolMetadata]:
        """从 Process 服务器发现工具（向后兼容）"""
        try:
            tools = self._call_process_tools_list(server_config)
            if tools:
                return self._convert_tool_list_to_metadata(server_name, tools)
            else:
                return self._create_generic_tool(server_name, "Process")
        except Exception as e:
            logger.warning(f"Process 工具发现失败: {str(e)}")
            return self._create_generic_tool(server_name, "Process")
    
    def _discover_stdio_tools(self, server_name: str, server_config: Dict) -> List[ToolMetadata]:
        """从 STDIO 服务器发现工具"""
        try:
            tools = self._call_stdio_tools_list(server_config)
            if tools:
                logger.info(f"✅ 从服务器 {server_name} 发现 {len(tools)} 个工具")
                return self._convert_tool_list_to_metadata(server_name, tools)
            else:
                logger.warning(f"无法从服务器 {server_name} 发现工具，使用通用工具")
                return self._create_generic_tool(server_name, "STDIO")
        except Exception as e:
            logger.warning(f"STDIO 工具发现失败: {str(e)}")
            return self._create_generic_tool(server_name, "STDIO")
    
    def _call_http_tools_list(self, server_config: Dict) -> List[Dict]:
        """调用 HTTP 服务器的 tools/list 方法"""
        try:
            url = server_config.get("call_url") or server_config.get("url")
            headers = server_config.get("headers", {})
            timeout = server_config.get("timeout", 10.0)  # 直接使用秒为单位
            
            request_data = {
                "jsonrpc": "2.0", "id": "tools_list", "method": "tools/list", "params": {}
            }
            
            with httpx.Client(timeout=timeout) as client:
                response = client.post(url, json=request_data, headers=headers)
                if response.status_code == 200:
                    result = response.json()
                    return self._parse_tools_output(result)
                else:
                    logger.warning(f"HTTP tools/list 调用失败: {response.status_code}")
                    return []
        except Exception as e:
            logger.debug(f"HTTP tools/list 调用异常: {str(e)}")
            return []
    
    def _call_sse_tools_list(self, server_config: Dict) -> List[Dict]:
        """调用 SSE 服务器的 tools/list 方法"""
        try:
            url = server_config.get("url")
            headers = server_config.get("headers", {})
            timeout = server_config.get("timeout", 10.0)  # 直接使用秒为单位
            
            params = {"method": "tools/list", "params": "{}"}
            query_string = "&".join([f"{k}={v}" for k, v in params.items()])
            full_url = f"{url}?{query_string}"
            
            with httpx.Client(timeout=timeout) as client:
                response = client.get(full_url, headers=headers)
                if response.status_code == 200:
                    return self._parse_tools_output(response.text)
                else:
                    logger.warning(f"SSE tools/list 调用失败: {response.status_code}")
                    return []
        except Exception as e:
            logger.debug(f"SSE tools/list 调用异常: {str(e)}")
            return []
    
    def _call_process_tools_list(self, server_config: Dict) -> List[Dict]:
        """调用 Process 服务器的 tools/list 方法（向后兼容）"""
        try:
            # 构建环境变量
            process_env = os.environ.copy()
            if server_config.get("env"):
                process_env.update(server_config.get("env"))
            
            # 构造请求
            request_data = {
                "jsonrpc": "2.0", "id": "tools_list", "method": "tools/list", "params": {}
            }
            
            request_json = json.dumps(request_data) + "\n"
            
            # 启动进程
            process = subprocess.run(
                [server_config["command"]] + server_config["args"],
                input=request_json.encode(),
                capture_output=True,
                text=True,
                env=process_env,
                timeout=10.0
            )
            
            if process.returncode == 0:
                return self._parse_tools_output(process.stdout)
            else:
                logger.warning(f"Process tools/list 调用失败: {process.stderr}")
                return []
        except Exception as e:
            logger.debug(f"Process tools/list 调用异常: {str(e)}")
            return []
    
    def _call_stdio_tools_list(self, server_config: Dict) -> List[Dict]:
        """调用 STDIO 服务器的 tools/list 方法（带协议握手）"""
        try:
            process_env = os.environ.copy()
            if server_config.get("env"):
                process_env.update(server_config.get("env"))
            
            process = subprocess.Popen(
                [server_config["command"]] + server_config["args"],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                env=process_env, text=False
            )
            
            # 1. 发送初始化请求
            init_request = {
                "jsonrpc": "2.0", "id": "init", "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05", "capabilities": {},
                    "clientInfo": {"name": "tool-discovery-client", "version": "1.0.0"}
                }
            }
            
            init_json = json.dumps(init_request) + "\n"
            process.stdin.write(init_json.encode('utf-8'))
            process.stdin.flush()
            time.sleep(1)
            
            # 2. 发送初始化完成通知
            notify_request = {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}
            notify_json = json.dumps(notify_request) + "\n"
            process.stdin.write(notify_json.encode('utf-8'))
            process.stdin.flush()
            time.sleep(1)
            
            # 3. 发送 tools/list 请求
            tools_request = {"jsonrpc": "2.0", "id": "tools_list", "method": "tools/list", "params": {}}
            tools_json = json.dumps(tools_request) + "\n"
            process.stdin.write(tools_json.encode('utf-8'))
            process.stdin.flush()
            time.sleep(2)
            
            # 读取响应
            timeout = server_config.get("timeout", 10.0)  # 直接使用秒为单位
            stdout, stderr = process.communicate(timeout=timeout)
            
            if process.returncode != 0:
                logger.warning(f"STDIO tools/list 调用失败: {stderr.decode('utf-8', errors='ignore')}")
                return []
            
            # 解析响应
            stdout_text = stdout.decode('utf-8', errors='ignore')
            logger.debug(f"工具发现输出: {stdout_text}")
            tools = self._parse_tools_output(stdout_text)
            logger.info(f"解析到 {len(tools)} 个工具")
            return tools
            
        except Exception as e:
            logger.debug(f"STDIO tools/list 调用异常: {str(e)}")
            return []
    
    def _create_generic_tool(self, server_name: str, server_type: str) -> List[ToolMetadata]:
        """创建通用工具（当无法发现具体工具时）"""
        return [ToolMetadata(
            name=f"{server_name}_generic",
            description=f"{server_name} {server_type}通用工具",
            tool_type=ToolType.MCP,
            inputs=["input"], required_inputs=["input"], outputs=["output"],
            version="1.0.0", mcp_tool_name="generic"
        )]
    
    def _parse_tools_output(self, output: Any) -> List[Dict]:
        """解析工具发现输出"""
        tools = []
        try:
            if isinstance(output, str) and output.strip():
                # 处理多行 JSON 输出
                lines = output.strip().split('\n')
                for line in lines:
                    if line.strip():
                        try:
                            data = json.loads(line)
                            if isinstance(data, dict):
                                if "result" in data:
                                    result = data["result"]
                                    if isinstance(result, list):
                                        tools.extend(result)
                                    elif isinstance(result, dict) and "tools" in result:
                                        tools.extend(result["tools"])
                                elif "tools" in data:
                                    tools.extend(data["tools"])
                        except json.JSONDecodeError:
                            continue
            elif isinstance(output, dict):
                if "result" in output:
                    result = output["result"]
                    if isinstance(result, list):
                        tools = result
                    elif isinstance(result, dict) and "tools" in result:
                        tools = result["tools"]
                elif "tools" in output:
                    tools = output["tools"]
            elif isinstance(output, list):
                tools = output
                
        except (TypeError, AttributeError) as e:
            logger.debug(f"工具发现输出解析失败: {e}")
        
        logger.info(f"解析到工具: {[tool.get('name', 'unknown') for tool in tools]}")
        return tools
    
    def _convert_tool_list_to_metadata(self, server_name: str, tools: List[Dict]) -> List[ToolMetadata]:
        """转换工具列表为元数据（使用 MCP 标准格式）"""
        tool_metadatas = []
        for tool_info in tools:
            try:
                name = tool_info.get("name", "unknown")
                description = tool_info.get("description", f"MCP 工具: {name}")
                
                # 直接使用 MCP 标准格式
                metadata = ToolMetadata(
                    name=f"{server_name}_{name}", 
                    description=description, 
                    inputSchema=tool_info.get("inputSchema"),
                    outputSchema=tool_info.get("outputSchema")
                )
                tool_metadatas.append(metadata)
                
                logger.debug(f"转换工具 {name}: inputSchema={tool_info.get('inputSchema') is not None}")
                
            except Exception as e:
                logger.warning(f"转换工具 {tool_info} 失败: {e}")
                continue
        
        return tool_metadatas
    
    def _register_discovered_tool(self, server_name: str, tool_metadata: ToolMetadata):
        """注册发现的工具"""
        try:
            server_config = self._mcp_servers[server_name]
            mcp_tool = MCPTool(tool_metadata, server_config)
            self._mcp_tools[tool_metadata.name] = mcp_tool
        except Exception as e:
            logger.error(f"注册 MCP 工具 {tool_metadata.name} 失败: {str(e)}")
    
    def get_mcp_tool(self, tool_name: str) -> Optional[MCPTool]:
        """获取 MCP 工具实例"""
        return self._mcp_tools.get(tool_name)
    
    def get_mcp_servers(self) -> List[str]:
        """获取所有已注册的 MCP 服务器名称"""
        return list(self._mcp_servers.keys())
    
    def get_discovered_tools(self, server_name: str) -> List[ToolMetadata]:
        """获取服务器发现的工具"""
        return self._discovered_tools.get(server_name, [])
    
    def get_all_tools(self) -> List[ToolMetadata]:
        """获取所有发现的工具"""
        all_tools = []
        for tools in self._discovered_tools.values():
            all_tools.extend(tools)
        return all_tools
    
    def get_server_info(self, server_name: str) -> Dict:
        """获取服务器信息"""
        server_config = self._mcp_servers.get(server_name, {})
        return {
            "name": server_name,
            "type": self._determine_server_type(server_config),
            "config": server_config,
            "tools_count": len(self._discovered_tools.get(server_name, []))
        }
    
    def remove_mcp_server(self, server_name: str) -> bool:
        """移除 MCP 服务器"""
        try:
            if server_name in self._mcp_servers:
                del self._mcp_servers[server_name]
                
                # 移除相关的工具
                tools_to_remove = [name for name in self._mcp_tools.keys() if name.startswith(f"{server_name}_")]
                for tool_name in tools_to_remove:
                    del self._mcp_tools[tool_name]
                
                # 移除发现的工具
                if server_name in self._discovered_tools:
                    del self._discovered_tools[server_name]
                
                logger.info(f"MCP 服务器 {server_name} 移除成功")
                return True
            return False
            
        except Exception as e:
            logger.error(f"移除 MCP 服务器 {server_name} 失败: {str(e)}")
            return False
    
    async def graceful_shutdown(self) -> None:
        """优雅关闭（兼容接口）"""
        logger.info("MCP 工具注册器关闭")
        # 清理资源
        self._mcp_tools.clear()
        self._discovered_tools.clear()
        self._mcp_servers.clear()
