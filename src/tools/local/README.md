# 本地工具集合

本目录包含各种本地工具，提供系统级功能支持。

## 基础工具 (base_tools.py)

### 1. 时间工具 (TimeTool)

获取当前时间信息，包括本地时间、UTC时间、时区信息等。

**工具名称**: `get_time`

**输入参数**:
- `timezone` (可选): 时区名称，如 'Asia/Shanghai'、'America/New_York'，默认为 'local'
- `format` (可选): 时间格式，支持 'iso'、'timestamp'、'human'、'custom'，默认为 'human'
- `custom_format` (可选): 自定义时间格式，当 format 为 'custom' 时使用

**输出结果**:
- `local_time`: 本地时间
- `utc_time`: UTC时间
- `timestamp`: Unix时间戳
- `timezone_info`: 时区信息（名称、偏移量、缩写）
- `formatted_time`: 按指定格式格式化的时间

**使用示例**:
```python
# 获取默认时间信息
result = await time_tool.execute()

# 获取ISO格式时间
result = await time_tool.execute(format="iso")

# 获取自定义格式时间
result = await time_tool.execute(format="custom", custom_format="%Y年%m月%d日")
```

### 2. 地理位置工具 (LocationTool)

获取IP地址的地理位置信息，包括国家、城市、经纬度等。

**工具名称**: `get_location`

**输入参数**:
- `ip_address` (可选): IP地址，不提供则自动检测当前IP，默认为 'auto'
- `service` (可选): 地理位置服务提供商，支持 'ipapi'、'ipinfo'、'freegeoip'，默认为 'ipapi'

**输出结果**:
- `ip`: IP地址
- `country`: 国家名称
- `country_code`: 国家代码
- `region`: 地区/省份
- `city`: 城市名称
- `latitude`: 纬度
- `longitude`: 经度
- `timezone`: 时区
- `isp`: 网络服务提供商
- `org`: 组织信息

**使用示例**:
```python
# 获取当前IP地理位置
result = await location_tool.execute()

# 获取指定IP的地理位置
result = await location_tool.execute(ip_address="8.8.8.8")

# 使用指定服务提供商
result = await location_tool.execute(service="ipinfo")
```

### 3. 系统信息工具 (SystemInfoTool)

获取系统基本信息，包括操作系统、Python版本、内存使用等。

**工具名称**: `get_system_info`

**输入参数**:
- `include_memory` (可选): 是否包含内存使用信息，默认为 True
- `include_disk` (可选): 是否包含磁盘使用信息，默认为 False

**输出结果**:
- `platform`: 操作系统平台
- `system`: 操作系统名称
- `release`: 操作系统版本
- `machine`: 机器架构
- `processor`: 处理器信息
- `python_version`: Python版本
- `memory_info`: 内存使用信息（可选）
- `disk_info`: 磁盘使用信息（可选）

**使用示例**:
```python
# 获取基本系统信息
result = await system_tool.execute()

# 获取包含磁盘信息的系统信息
result = await system_tool.execute(include_disk=True)

# 只获取基本系统信息（不包含内存和磁盘）
result = await system_tool.execute(include_memory=False, include_disk=False)
```

## 依赖要求

确保安装以下Python包：

```bash
pip install psutil requests
```

或者在项目根目录运行：

```bash
pip install -r requirements.txt
```

## 注意事项

1. **地理位置工具**: 需要网络连接才能获取IP地理位置信息
2. **系统信息工具**: 需要 `psutil` 库来获取详细的内存和磁盘信息
3. **时区支持**: 时间工具目前主要支持本地时区，可以扩展支持更多时区
4. **错误处理**: 所有工具都包含完善的错误处理和日志记录

## 扩展开发

如需添加新的基础工具，请遵循以下规范：

1. 继承 `AsyncTool` 基类
2. 实现 `_execute_async` 方法
3. 定义完整的输入输出Schema
4. 添加适当的错误处理和日志记录
5. 编写测试用例验证功能
