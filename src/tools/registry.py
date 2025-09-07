"""
工具注册中心
管理所有可用工具的注册、查询和动态加载
"""

from typing import Dict, List, Optional, Type
from ..models import ToolMetadata, ToolType
from .base import BaseTool
from .mcp import MCPToolRegistry
from loguru import logger


class ToolRegistry:
    """工具注册中心"""
    
    def __init__(self):
        self._tools: Dict[str, BaseTool] = {}
        self._tool_metadata: Dict[str, ToolMetadata] = {}
        self._tool_classes: Dict[str, Type[BaseTool]] = {}
        self._mcp_registry = MCPToolRegistry()
        
        # 加载本地工具
        self._load_local_tools()
        
        # 仅从配置文件加载 MCP 服务器（不再有默认内置）
        self._load_mcp_servers_from_config()
    
    def register_tool(self, tool: BaseTool) -> bool:
        """
        注册工具
        
        Args:
            tool: 工具实例
            
        Returns:
            bool: 注册是否成功
        """
        try:
            tool_name = tool.name
            if tool_name in self._tools:
                logger.warning(f"工具 {tool_name} 已存在，将被覆盖")
            
            self._tools[tool_name] = tool
            self._tool_metadata[tool_name] = tool.get_metadata()
            # 静默注册，不显示工具信息
            return True
            
        except Exception as e:
            logger.error(f"注册工具 {tool.name} 失败: {str(e)}")
            return False

    def register_tools(self, tools: List[BaseTool]) -> int:
        """
        批量注册工具，返回成功数量
        """
        success_count = 0
        for tool in tools:
            try:
                if self.register_tool(tool):
                    success_count += 1
            except Exception as e:
                logger.error(f"批量注册工具 {getattr(tool, 'name', str(tool))} 失败: {str(e)}")
        # 静默批量注册，不显示结果
        return success_count
    
    def register_tool_class(self, tool_class: Type[BaseTool], metadata: ToolMetadata) -> bool:
        """
        注册工具类（延迟实例化）
        
        Args:
            tool_class: 工具类
            metadata: 工具元数据
            
        Returns:
            bool: 注册是否成功
        """
        try:
            tool_name = metadata.name
            self._tool_classes[tool_name] = tool_class
            self._tool_metadata[tool_name] = metadata
            # 静默注册工具类，不显示信息
            return True
            
        except Exception as e:
            logger.error(f"注册工具类 {metadata.name} 失败: {str(e)}")
            return False
    
    def get_tool(self, tool_name: str) -> Optional[BaseTool]:
        """
        获取工具实例
        
        Args:
            tool_name: 工具名称
            
        Returns:
            BaseTool: 工具实例，如果不存在则返回None
        """
        # 如果工具已实例化，直接返回
        if tool_name in self._tools:
            return self._tools[tool_name]
        
        # 如果工具类已注册，实例化后返回
        if tool_name in self._tool_classes:
            try:
                tool_class = self._tool_classes[tool_name]
                metadata = self._tool_metadata[tool_name]
                tool_instance = tool_class(metadata)
                self._tools[tool_name] = tool_instance
                # 静默实例化，不显示信息
                return tool_instance
            except Exception as e:
                logger.error(f"实例化工具 {tool_name} 失败: {str(e)}")
                return None
        
        # 检查是否是 MCP 工具（当执行开关启用时才返回实例）
        mcp_tool = self._mcp_registry.get_mcp_tool(tool_name)
        if mcp_tool:
            self._tools[tool_name] = mcp_tool
            return mcp_tool
        
        return None

    async def get_tool_async(self, tool_name: str) -> Optional[BaseTool]:
        """
        异步获取工具实例（支持自动发现 MCP 工具）
        
        Args:
            tool_name: 工具名称
            
        Returns:
            BaseTool: 工具实例，如果不存在则返回None
        """
        # 如果工具已实例化，直接返回
        if tool_name in self._tools:
            return self._tools[tool_name]
        
        # 如果工具类已注册，实例化后返回
        if tool_name in self._tool_classes:
            try:
                tool_class = self._tool_classes[tool_name]
                metadata = self._tool_metadata[tool_name]
                tool_instance = tool_class(metadata)
                self._tools[tool_name] = tool_instance
                # 静默实例化，不显示信息
                return tool_instance
            except Exception as e:
                logger.error(f"实例化工具 {tool_name} 失败: {str(e)}")
                return None
        
        # 检查是否是 MCP 工具
        mcp_tool = self._mcp_registry.get_mcp_tool(tool_name)
        if mcp_tool:
            self._tools[tool_name] = mcp_tool
            return mcp_tool
        
        # 尝试从 MCP 服务器名称推断并自动发现
        if "_" in tool_name:
            server_name = tool_name.split("_")[0]
            if server_name in self._mcp_registry.get_mcp_servers():
                server_config = self._mcp_registry._mcp_servers[server_name]
                if server_config.get("mode") in ("sse", "stdio", "process"):
                    logger.info(f"自动发现 MCP 服务器 {server_name} 的工具...")
                    try:
                        success = await self._mcp_registry.discover_tools_async(server_name)
                        if success:
                            # 重新尝试获取工具
                            mcp_tool = self._mcp_registry.get_mcp_tool(tool_name)
                            if mcp_tool:
                                self._tools[tool_name] = mcp_tool
                                logger.info(f"自动发现并注册工具 {tool_name} 成功")
                                return mcp_tool
                    except Exception as e:
                        logger.error(f"自动发现 MCP 工具失败: {str(e)}")
        
        return None
    
    def get_tool_metadata(self, tool_name: str) -> Optional[ToolMetadata]:
        """
        获取工具元数据
        
        Args:
            tool_name: 工具名称
            
        Returns:
            ToolMetadata: 工具元数据，如果不存在则返回None
        """
        # 先检查本地工具
        if tool_name in self._tool_metadata:
            return self._tool_metadata[tool_name]
        
        # 检查 MCP 工具
        mcp_tool = self._mcp_registry.get_mcp_tool(tool_name)
        if mcp_tool:
            return mcp_tool.get_metadata()
        
        return None

    def get_all_tool_metadata(self) -> List[ToolMetadata]:
        """
        获取所有工具的元数据（本地 + MCP，去重）
        """
        all_metadata: List[ToolMetadata] = []
        seen: set[str] = set()
        for metadata in self._tool_metadata.values():
            if metadata.name not in seen:
                all_metadata.append(metadata)
                seen.add(metadata.name)
        for metadata in self._mcp_registry.get_all_tools():
            if metadata.name not in seen:
                all_metadata.append(metadata)
                seen.add(metadata.name)
        return all_metadata
    
    def query_tools(self, task_type: str = None, tool_type: ToolType = None) -> List[ToolMetadata]:
        """
        查询工具
        
        Args:
            task_type: 任务类型关键词
            tool_type: 工具类型
            
        Returns:
            List[ToolMetadata]: 匹配的工具元数据列表（去重）
        """
        matching_tools: List[ToolMetadata] = []
        seen: set[str] = set()
        
        # 查询本地工具
        for metadata in self._tool_metadata.values():
            if task_type and (task_type.lower() not in metadata.name.lower() and task_type.lower() not in metadata.description.lower()):
                continue
            if metadata.name not in seen:
                matching_tools.append(metadata)
                seen.add(metadata.name)
        
        # 查询 MCP 工具
        for metadata in self._mcp_registry.get_all_tools():
            if task_type and (task_type.lower() not in metadata.name.lower() and task_type.lower() not in metadata.description.lower()):
                continue
            if metadata.name not in seen:
                matching_tools.append(metadata)
                seen.add(metadata.name)
        
        return matching_tools

    async def query_tools_async(self, task_type: str = None, tool_type: ToolType = None) -> List[ToolMetadata]:
        """
        异步查询工具（支持自动发现 MCP 工具）
        
        Args:
            task_type: 任务类型关键词
            tool_type: 工具类型
            
        Returns:
            List[ToolMetadata]: 匹配的工具元数据列表（去重）
        """
        # 先尝试同步查询
        matching_tools = self.query_tools(task_type, tool_type)
        
        # 如果没有找到工具，尝试自动发现 MCP 工具（不再依赖特定工具类型）
        if not matching_tools:
            logger.info("🔍 未找到工具，尝试自动发现 MCP 工具...")
            
            # 遍历所有 MCP 服务器，尝试发现工具
            for server_name in self._mcp_registry.get_mcp_servers():
                server_config = self._mcp_registry._mcp_servers[server_name]
                if server_config.get("mode") in ("sse", "stdio", "process"):
                    try:
                        logger.info(f"🔄 自动发现服务器 {server_name} 的工具...")
                        success = await self._mcp_registry.discover_tools_async(server_name)
                        if success:
                            logger.info(f"✅ 服务器 {server_name} 工具发现成功")
                        else:
                            logger.warning(f"⚠️ 服务器 {server_name} 工具发现失败")
                    except Exception as e:
                        logger.error(f"❌ 服务器 {server_name} 工具发现异常: {str(e)}")
            
            # 重新查询工具
            matching_tools = self.query_tools(task_type, tool_type)
        
        return matching_tools
    
    def get_available_tools(self) -> List[str]:
        """获取所有可用工具名称（去重）"""
        names: set[str] = set()
        # 本地工具名
        names.update(self._tool_metadata.keys())
        # MCP 工具名（只添加不存在的）
        for tool in self._mcp_registry.get_all_tools():
            if tool.name not in names:
                names.add(tool.name)
        return sorted(names)
    
    def is_tool_available(self, tool_name: str) -> bool:
        """检查工具是否可用"""
        if tool_name in self._tool_metadata:
            return True  # 所有注册的工具都认为是可用的
        mcp_tool = self._mcp_registry.get_mcp_tool(tool_name)
        return mcp_tool is not None
    
    def remove_tool(self, tool_name: str) -> bool:
        """
        移除工具
        
        Args:
            tool_name: 工具名称
            
        Returns:
            bool: 移除是否成功
        """
        try:
            if tool_name in self._tools:
                del self._tools[tool_name]
            if tool_name in self._tool_metadata:
                del self._tool_metadata[tool_name]
            if tool_name in self._tool_classes:
                del self._tool_classes[tool_name]
            
            logger.info(f"工具 {tool_name} 移除成功")
            return True
            
        except Exception as e:
            logger.error(f"移除工具 {tool_name} 失败: {str(e)}")
            return False
    
    def get_tool_count(self) -> int:
        """获取工具总数（去重）"""
        return len(self.get_available_tools())
    
    def clear(self):
        """清空所有工具"""
        self._tools.clear()
        self._tool_metadata.clear()
        self._tool_classes.clear()
        logger.info("工具注册中心已清空")
    
    def __str__(self) -> str:
        return f"ToolRegistry({self.get_tool_count()} tools)"
    
    def __repr__(self) -> str:
        return f"<ToolRegistry: {self.get_tool_count()} tools>"
    
    def _load_local_tools(self):
        """加载本地工具"""
        try:
            # 导入本地工具工厂函数
            from .local import (
                create_file_operation_tool,
                create_baidu_web_search_tool,
                create_baidu_ai_search_tool,
                create_bash_tool,
                create_python_execute_tool,
                create_web_search_tool,

                create_browser_use_tool,
                create_time_tool,
                create_location_tool,
                create_system_info_tool
            )
            
            # 创建并注册本地工具
            local_tools = [
                create_file_operation_tool(),
                create_baidu_web_search_tool(),
                create_baidu_ai_search_tool(),
                create_bash_tool(),
                create_python_execute_tool(),
                create_web_search_tool(),

                create_browser_use_tool(),
                create_time_tool(),
                create_location_tool(),
                create_system_info_tool()
            ]
            
            # 注册所有本地工具
            success_count = self.register_tools(local_tools)
            logger.info(f"✅ 成功加载 {success_count} 个本地工具")
            
        except Exception as e:
            logger.error(f"加载本地工具时出错: {str(e)}")
    
    def _load_mcp_servers_from_config(self):
        """从配置文件加载 MCP 服务器"""
        try:
            configs = self._load_server_configs()
            for server_name, server_config in configs.items():
                try:
                    # 注册 MCP 服务器
                    success = self._mcp_registry.register_mcp_server(server_name, server_config)
                except Exception as e:
                    logger.error(f"加载 MCP 服务器 {server_name} 时出错: {str(e)}")
        except Exception as e:
            logger.error(f"加载 MCP 服务器配置时出错: {str(e)}")
    
    def _load_server_configs(self) -> Dict[str, Dict]:
        """加载 MCP 服务器配置（内部方法）"""
        import os
        import json
        
        config_dir = os.path.join(os.getcwd(), "config")
        config_file = os.path.join(config_dir, "servers.json")
        
        if not os.path.exists(config_file):
            return {}
        
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                raw_config = json.load(f)
            
            if "mcpServers" in raw_config:
                return raw_config["mcpServers"]
            else:
                logger.warning("配置文件格式不正确，缺少 'mcpServers' 字段")
                return {}
                
        except Exception as e:
            logger.error(f"加载配置文件失败: {e}")
            return {}
    
    async def _discover_mcp_tools_async(self, server_name: str):
        """异步发现指定 MCP 服务器的工具（兼容接口）"""
        try:
            logger.info(f"🔄 开始异步发现服务器 {server_name} 的工具...")
            
            # 使用简化的异步发现
            success = await self._mcp_registry.discover_tools_async(server_name)
            
            if success:
                # 获取发现的工具数量
                tools = self._mcp_registry.get_all_tools()
                tool_count = len([t for t in tools if t.name.startswith(server_name)])
                logger.info(f"✅ 服务器 {server_name} 工具发现成功，共 {tool_count} 个工具")
            else:
                logger.info(f"⚠️ 服务器 {server_name} 未发现任何工具")
                
        except Exception as e:
            logger.error(f"❌ 服务器 {server_name} 工具发现失败: {str(e)}")
    
    async def cleanup(self):
        """清理资源"""
        try:
            if hasattr(self._mcp_registry, 'graceful_shutdown'):
                await self._mcp_registry.graceful_shutdown()
        except Exception as e:
            logger.error(f"清理 MCP 注册器时出错: {e}")
