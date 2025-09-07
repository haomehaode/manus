# MCP 工具实现 - 增强版本

## 概述

这个增强版本的 MCP 工具实现基于 OpenManus 的设计模式，支持三种标准的 MCP 服务器模式：`stdio`、`sse` 和 `streamableHttp`。提供了完整的工具发现、注册和执行功能，支持标准的 MCP 协议握手和 JSON-RPC 通信。

## 主要特性

### 1. 完整的 MCP 协议支持
- **STDIO 模式**：支持标准输入输出通信，包含完整的协议握手
- **SSE 模式**：支持 Server-Sent Events 流式通信
- **HTTP 模式**：支持标准的 HTTP JSON-RPC 通信
- **向后兼容**：支持旧的 `process` 模式配置

### 2. 智能工具发现
- **自动工具发现**：支持 `tools/list` 方法自动发现服务器工具
- **协议握手**：STDIO 模式包含完整的初始化握手流程
- **参数推断**：从 `inputSchema` 自动解析工具参数和必填字段
- **通用工具回退**：当工具发现失败时自动创建通用工具

### 3. 配置管理
- **标准配置格式**：支持 Cursor 兼容的 MCP 服务器配置
- **配置验证**：自动验证配置的完整性和有效性
- **多服务器支持**：支持同时注册和管理多个 MCP 服务器
- **动态管理**：支持运行时添加、移除和查询服务器

## 文件结构

```
src/tools/mcp/
├── __init__.py
├── mcp_tools.py      # 增强版 MCP 工具实现
└── README.md         # 本文档
```

## 核心类

### MCPTool
增强版的 MCP 工具实现，支持三种标准模式和完整的协议握手。

```python
class MCPTool(AsyncTool):
    def __init__(self, metadata: ToolMetadata, server_config: Dict):
        # 根据配置自动确定服务器类型
        self.server_type = self._determine_server_type(server_config)
    
    async def _execute_async(self, **kwargs) -> Any:
        # 根据服务器类型选择调用方式
        if self.server_type == "stdio":
            return await self._call_stdio_server(kwargs)
        elif self.server_type == "sse":
            return await self._call_sse_server(kwargs)
        elif self.server_type == "http":
            return await self._call_http_server(kwargs)
```

### MCPToolRegistry
增强版的 MCP 工具注册器，提供完整的工具发现、注册和管理功能。

```python
class MCPToolRegistry:
    def register_mcp_server(self, server_name: str, server_config: Dict) -> bool:
        # 注册服务器并自动发现工具
    
    def _discover_server_tools_sync(self, server_name: str, server_config: Dict) -> List[ToolMetadata]:
        # 同步发现服务器工具，支持三种模式
    
    def load_config_from_file(self, config_file: str = "servers.json") -> bool:
        # 从配置文件加载服务器配置
```

## 支持的服务器模式

### 1. STDIO 模式
通过标准输入输出与 MCP 服务器通信，包含完整的协议握手流程。

```json
{
  "mcpServers": {
    "stdio_server": {
      "type": "stdio",
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-example"],
      "env": {
        "API_KEY": "your_api_key_here"
      },
      "timeout": 30.0,
      "description": "STDIO MCP 服务器示例"
    }
  }
}
```

**特点：**
- 完整的协议握手（initialize + initialized）
- 支持实时响应读取
- 自动进程管理和清理
- 超时控制和错误处理

### 2. SSE 模式
通过 Server-Sent Events 与 MCP 服务器进行流式通信。

```json
{
  "mcpServers": {
    "sse_server": {
      "type": "sse",
      "url": "https://api.example.com/mcp/sse",
      "headers": {
        "Authorization": "Bearer your_token"
      },
      "timeout": 30.0,
      "description": "SSE MCP 服务器"
    }
  }
}
```

**特点：**
- 流式数据接收
- 支持长连接
- 实时数据处理
- 自动 JSON 解析

### 3. HTTP 模式
通过标准的 HTTP JSON-RPC 与 MCP 服务器通信。

```json
{
  "mcpServers": {
    "http_server": {
      "type": "streamableHttp",
      "url": "https://api.example.com/mcp",
      "call_url": "https://api.example.com/mcp/tools/call",
      "headers": {
        "Authorization": "Bearer your_token"
      },
      "timeout": 30.0,
      "description": "HTTP MCP 服务器"
    }
  }
}
```

**特点：**
- 标准 JSON-RPC 2.0 协议
- 支持自定义调用端点
- 灵活的头部配置
- 完整的错误处理

## 工具发现机制

### 自动工具发现
系统会自动调用每个服务器的 `tools/list` 方法来发现可用工具：

```python
# 工具发现流程
1. 发送 initialize 请求（STDIO 模式）
2. 发送 initialized 通知
3. 调用 tools/list 方法
4. 解析工具列表
5. 转换为 ToolMetadata 对象
6. 注册到工具注册表
```

### 参数解析
从 MCP 标准的 `inputSchema` 自动解析工具参数：

```python
# 支持的 inputSchema 格式
{
  "type": "object",
  "properties": {
    "query": {"type": "string", "description": "搜索查询"},
    "limit": {"type": "integer", "description": "结果数量限制"}
  },
  "required": ["query"]
}
```

### 通用工具回退
当工具发现失败时，系统会自动创建通用工具：

```python
# 通用工具示例
ToolMetadata(
    name="server_generic",
    description="server STDIO通用工具",
    tool_type=ToolType.MCP,
    inputs=["input"],
    required_inputs=["input"],
    outputs=["output"],
    version="1.0.0",
    mcp_tool_name="generic"
)
```

## 使用方法

### 1. 基本使用
```python
from src.tools.mcp.mcp_tools import MCPToolRegistry

# 创建注册器
registry = MCPToolRegistry()

# 从配置文件加载服务器
success = registry.load_config_from_file("servers.json")
if success:
    print("配置加载成功")
    
    # 获取所有服务器
    servers = registry.get_mcp_servers()
    print(f"已注册的服务器: {servers}")
    
    # 获取所有工具
    tools = registry.get_all_tools()
    print(f"发现的工具数量: {len(tools)}")
```

### 2. 手动注册服务器
```python
# 手动注册 STDIO 服务器
server_config = {
    "type": "stdio",
    "command": "npx",
    "args": ["-y", "@modelcontextprotocol/server-example"],
    "timeout": 30.0
}

success = registry.register_mcp_server("example", server_config)
if success:
    print("服务器注册成功")
    
    # 获取服务器信息
    info = registry.get_server_info("example")
    print(f"服务器信息: {info}")
```

### 3. 执行工具
```python
# 获取工具实例
tool = registry.get_mcp_tool("example_tool_name")
if tool:
    # 执行工具
    result = await tool.execute(query="test query", limit=10)
    print(f"执行结果: {result}")
```

### 4. 服务器管理
```python
# 移除服务器
success = registry.remove_mcp_server("example")
if success:
    print("服务器移除成功")

# 优雅关闭
await registry.graceful_shutdown()
```

## 配置示例

### 完整配置文件 (servers.json)
```json
{
  "mcpServers": {
    "ai_search": {
      "type": "streamableHttp",
      "url": "https://api.example.com/ai_search",
      "call_url": "https://api.example.com/ai_search/tools/call",
      "headers": {
        "Authorization": "Bearer your_api_key"
      },
      "timeout": 30.0,
      "description": "AI 搜索服务"
    },
    "file_tools": {
      "type": "stdio",
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-file"],
      "env": {
        "ROOT_PATH": "/path/to/files"
      },
      "timeout": 60.0,
      "description": "文件操作工具"
    },
    "data_analysis": {
      "type": "sse",
      "url": "https://api.example.com/data_analysis",
      "headers": {
        "X-API-Key": "your_api_key"
      },
      "timeout": 120.0,
      "description": "数据分析服务"
    }
  }
}
```

## API 参考

### MCPToolRegistry 方法

#### 配置管理
- `load_config_from_file(config_file: str) -> bool`: 从配置文件加载服务器配置
- `register_mcp_server(server_name: str, server_config: Dict) -> bool`: 注册 MCP 服务器
- `remove_mcp_server(server_name: str) -> bool`: 移除 MCP 服务器

#### 工具管理
- `get_mcp_tool(tool_name: str) -> Optional[MCPTool]`: 获取 MCP 工具实例
- `get_discovered_tools(server_name: str) -> List[ToolMetadata]`: 获取服务器发现的工具
- `get_all_tools() -> List[ToolMetadata]`: 获取所有发现的工具

#### 服务器信息
- `get_mcp_servers() -> List[str]`: 获取所有已注册的服务器名称
- `get_server_info(server_name: str) -> Dict`: 获取服务器详细信息

#### 生命周期管理
- `graceful_shutdown() -> None`: 优雅关闭注册器

### MCPTool 方法

#### 执行
- `execute(**kwargs) -> Any`: 执行工具调用（继承自 AsyncTool）
- `_execute_async(**kwargs) -> Any`: 异步执行工具调用

#### 配置
- `_determine_server_type(config: Dict) -> str`: 确定服务器类型
- 支持的类型：`stdio`、`sse`、`http`、`process`（向后兼容）

## 错误处理和调试

### 常见错误类型
1. **配置错误**：配置文件格式错误或服务器配置无效
2. **连接错误**：网络连接失败或服务器不可访问
3. **协议错误**：MCP 协议握手失败或响应格式错误
4. **超时错误**：操作超时或进程无响应

### 调试技巧
1. **启用详细日志**：设置 loguru 的日志级别为 DEBUG
2. **检查配置**：使用 `_validate_server_config` 验证配置
3. **测试连接**：单独测试服务器连接和工具发现
4. **查看进程**：STDIO 模式下检查子进程状态

### 日志信息
系统提供详细的日志记录：
- 🚀 工具执行开始
- ✅ 工具执行成功
- ❌ 工具执行失败
- 📊 配置加载统计
- 🔍 工具发现过程

## 性能优化

### 1. 配置缓存
- 配置文件只读取一次，避免重复 I/O
- 服务器配置在内存中缓存

### 2. 工具发现优化
- 工具发现结果缓存，避免重复调用
- 支持批量工具注册

### 3. 资源管理
- 自动进程清理，避免资源泄漏
- 超时控制，防止长时间等待
- 优雅关闭，确保资源正确释放

## 最佳实践

### 1. 配置管理
- 使用标准的 MCP 配置格式
- 为每个服务器提供清晰的描述
- 设置合理的超时时间

### 2. 错误处理
- 实现适当的错误重试机制
- 记录详细的错误日志
- 提供用户友好的错误信息

### 3. 性能考虑
- 避免频繁的工具发现调用
- 合理设置超时时间
- 监控资源使用情况

### 4. 安全性
- 不要在配置文件中硬编码敏感信息
- 使用环境变量管理 API 密钥
- 验证服务器响应的完整性

## 故障排除

### 常见问题

#### 1. 工具发现失败
**症状：** 无法发现服务器工具
**解决方案：**
- 检查服务器配置是否正确
- 验证服务器是否可访问
- 查看日志中的详细错误信息

#### 2. STDIO 握手失败
**症状：** STDIO 模式下的工具调用失败
**解决方案：**
- 确保服务器支持 MCP 协议
- 检查命令和参数是否正确
- 验证环境变量设置

#### 3. HTTP 请求失败
**症状：** HTTP 模式下的工具调用返回错误
**解决方案：**
- 检查 URL 和端点配置
- 验证认证头部设置
- 确认服务器状态

#### 4. 超时错误
**症状：** 操作超时或进程无响应
**解决方案：**
- 增加超时时间设置
- 检查网络连接状态
- 验证服务器性能

### 调试命令
```python
# 验证服务器配置
registry._validate_server_config(server_config)

# 检查服务器类型
server_type = registry._determine_server_type(server_config)

# 手动发现工具
tools = registry._discover_stdio_tools("server_name", server_config)
```

## 迁移指南

### 从旧版本迁移
1. **更新配置格式**：使用新的 `type` 字段替代 `mode`
2. **检查服务器类型**：确保使用支持的类型值
3. **测试工具发现**：验证新的工具发现机制
4. **更新错误处理**：使用新的错误处理方式

### 配置字段映射
| 旧字段 | 新字段 | 说明 |
|--------|--------|------|
| `mode: "process"` | `type: "stdio"` | STDIO 模式 |
| `mode: "http"` | `type: "streamableHttp"` | HTTP 模式 |
| `mode: "sse"` | `type: "sse"` | SSE 模式 |

## 总结

这个增强版本的 MCP 工具实现提供了完整的 MCP 协议支持，包括三种标准的服务器模式、智能工具发现、完整的协议握手和强大的错误处理。通过支持标准的 MCP 配置格式和提供丰富的 API，使得集成和管理 MCP 工具变得更加简单和可靠。

主要优势：
1. **标准化**：完全支持 MCP 标准协议
2. **智能化**：自动工具发现和参数解析
3. **可靠性**：完善的错误处理和资源管理
4. **灵活性**：支持多种通信模式和配置方式
5. **易用性**：简洁的 API 和详细的文档
