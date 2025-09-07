"""
基础工具集合
提供常用的基础功能工具，如时间、地理位置等
"""

import asyncio
import time
import json
import requests
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional
from ..base import AsyncTool
from ...models import ToolMetadata, ToolType
from loguru import logger


class TimeTool(AsyncTool):
    """时间工具 - 获取当前时间、时区信息等"""
    
    def __init__(self):
        metadata = ToolMetadata(
            name="get_time",
            description="获取当前时间信息，包括本地时间、UTC时间、时区信息等",
            inputSchema={
                "type": "object",
                "properties": {
                    "timezone": {
                        "type": "string",
                        "description": "时区名称（可选，如：'Asia/Shanghai'、'America/New_York'），不提供则返回本地时间",
                        "default": "local"
                    },
                    "format": {
                        "type": "string",
                        "description": "时间格式（可选），支持：'iso'、'human'、'custom'",
                        "enum": ["iso", "human", "custom"],
                        "default": "human"
                    },
                    "custom_format": {
                        "type": "string",
                        "description": "自定义时间格式（当format为'custom'时使用，如：'%Y-%m-%d %H:%M:%S'）",
                        "default": "%Y-%m-%d %H:%M:%S"
                    }
                },
                "required": []
            },
            outputSchema={
                "type": "object",
                "properties": {
                    "local_time": {
                        "type": "string",
                        "description": "本地时间"
                    },
                    "utc_time": {
                        "type": "string",
                        "description": "UTC时间"
                    },
                    "year": {
                        "type": "integer",
                        "description": "当前年份（如：2025）"
                    },
                    "month": {
                        "type": "integer",
                        "description": "当前月份（1-12）"
                    },
                    "day": {
                        "type": "integer",
                        "description": "当前日期（1-31）"
                    },
                    "hour": {
                        "type": "integer",
                        "description": "当前小时（0-23）"
                    },
                    "minute": {
                        "type": "integer",
                        "description": "当前分钟（0-59）"
                    },
                    "second": {
                        "type": "integer",
                        "description": "当前秒数（0-59）"
                    },
                    "timezone_info": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "offset": {"type": "string"},
                            "abbreviation": {"type": "string"}
                        }
                    },
                    "formatted_time": {
                        "type": "string",
                        "description": "按指定格式格式化的时间"
                    }
                }
            },
            toolType=ToolType.LOCAL
        )
        super().__init__(metadata)
    
    async def _execute_async(self, **kwargs) -> Dict[str, Any]:
        """异步执行时间获取功能"""
        timezone_name = kwargs.get("timezone", "local")
        format_type = kwargs.get("format", "human")
        custom_format = kwargs.get("custom_format", "%Y-%m-%d %H:%M:%S")
        
        try:
            # 获取当前时间
            now = datetime.now()
            utc_now = datetime.now(timezone.utc)
            timestamp = time.time()
            
            # 获取时区信息
            if timezone_name != "local":
                # 这里可以扩展支持其他时区
                # 目前简单实现，实际项目中可以使用 pytz 库
                tz_info = {
                    "name": timezone_name,
                    "offset": "+00:00",
                    "abbreviation": "UTC"
                }
            else:
                # 本地时区信息
                local_tz = now.astimezone().tzinfo
                if local_tz:
                    offset = local_tz.utcoffset(now)
                    offset_str = f"{'+' if offset.total_seconds() >= 0 else ''}{int(offset.total_seconds() / 3600):02d}:{int((offset.total_seconds() % 3600) / 60):02d}"
                    tz_info = {
                        "name": str(local_tz),
                        "offset": offset_str,
                        "abbreviation": local_tz.tzname(now) or "LOCAL"
                    }
                else:
                    tz_info = {
                        "name": "local",
                        "offset": "+00:00",
                        "abbreviation": "LOCAL"
                    }
            
            # 格式化时间
            if format_type == "iso":
                formatted_time = now.isoformat()
            elif format_type == "custom":
                formatted_time = now.strftime(custom_format)
            else:  # human
                formatted_time = now.strftime("%Y年%m月%d日 %H:%M:%S")
            
            return {
                "local_time": now.strftime("%Y-%m-%d %H:%M:%S"),
                "utc_time": utc_now.strftime("%Y-%m-%d %H:%M:%S"),
                "year": now.year,
                "month": now.month,
                "day": now.day,
                "hour": now.hour,
                "minute": now.minute,
                "second": now.second,
                "timezone_info": tz_info,
                "formatted_time": formatted_time
            }
            
        except Exception as e:
            logger.error(f"时间工具执行失败: {str(e)}")
            raise e


class LocationTool(AsyncTool):
    """地理位置工具 - 获取IP地理位置信息"""
    
    def __init__(self):
        metadata = ToolMetadata(
            name="get_location",
            description="获取IP地址的地理位置信息，包括国家、城市、经纬度等",
            inputSchema={
                "type": "object",
                "properties": {
                    "ip_address": {
                        "type": "string",
                        "description": "IP地址（可选，不提供则自动检测当前IP）",
                        "default": "auto"
                    },
                    "service": {
                        "type": "string",
                        "description": "地理位置服务提供商（可选），支持：'ipapi'、'ipinfo'、'freegeoip'",
                        "enum": ["ipapi", "ipinfo", "freegeoip"],
                        "default": "ipapi"
                    }
                },
                "required": []
            },
            outputSchema={
                "type": "object",
                "properties": {
                    "ip": {
                        "type": "string",
                        "description": "IP地址"
                    },
                    "country": {
                        "type": "string",
                        "description": "国家名称"
                    },
                    "country_code": {
                        "type": "string",
                        "description": "国家代码"
                    },
                    "region": {
                        "type": "string",
                        "description": "地区/省份"
                    },
                    "city": {
                        "type": "string",
                        "description": "城市名称"
                    },
                    "latitude": {
                        "type": "number",
                        "description": "纬度"
                    },
                    "longitude": {
                        "type": "number",
                        "description": "经度"
                    },
                    "timezone": {
                        "type": "string",
                        "description": "时区"
                    },
                    "isp": {
                        "type": "string",
                        "description": "网络服务提供商"
                    },
                    "org": {
                        "type": "string",
                        "description": "组织信息"
                    }
                }
            },
            toolType=ToolType.LOCAL
        )
        super().__init__(metadata)
    
    async def _execute_async(self, **kwargs) -> Dict[str, Any]:
        """异步执行地理位置获取功能"""
        ip_address = kwargs.get("ip_address", "auto")
        service = kwargs.get("service", "ipapi")
        
        try:
            # 如果未指定IP，则自动检测
            if ip_address == "auto":
                ip_address = await self._get_current_ip()
            
            # 根据服务提供商获取地理位置信息
            if service == "ipapi":
                location_data = await self._get_location_from_ipapi(ip_address)
            elif service == "ipinfo":
                location_data = await self._get_location_from_ipinfo(ip_address)
            elif service == "freegeoip":
                location_data = await self._get_location_from_freegeoip(ip_address)
            else:
                # 默认使用 ipapi
                location_data = await self._get_location_from_ipapi(ip_address)
            
            return location_data
            
        except Exception as e:
            logger.error(f"地理位置工具执行失败: {str(e)}")
            raise e
    
    async def _get_current_ip(self) -> str:
        """获取当前公网IP地址"""
        try:
            # 使用多个服务来获取IP，提高成功率
            services = [
                "https://api.ipify.org",
                "https://httpbin.org/ip",
                "https://icanhazip.com"
            ]
            
            for service_url in services:
                try:
                    response = await asyncio.get_event_loop().run_in_executor(
                        None, 
                        lambda: requests.get(service_url, timeout=5)
                    )
                    if response.status_code == 200:
                        if service_url == "https://httpbin.org/ip":
                            return response.json()["origin"]
                        else:
                            return response.text.strip()
                except:
                    continue
            
            raise Exception("无法获取当前IP地址")
            
        except Exception as e:
            logger.error(f"获取当前IP失败: {str(e)}")
            raise e
    
    async def _get_location_from_ipapi(self, ip: str) -> Dict[str, Any]:
        """从 ipapi.co 获取地理位置信息"""
        try:
            url = f"http://ip-api.com/json/{ip}"
            response = await asyncio.get_event_loop().run_in_executor(
                None, 
                lambda: requests.get(url, timeout=10)
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get("status") == "success":
                    return {
                        "ip": ip,
                        "country": data.get("country", ""),
                        "country_code": data.get("countryCode", ""),
                        "region": data.get("regionName", ""),
                        "city": data.get("city", ""),
                        "latitude": data.get("lat", 0),
                        "longitude": data.get("lon", 0),
                        "timezone": data.get("timezone", ""),
                        "isp": data.get("isp", ""),
                        "org": data.get("org", "")
                    }
                else:
                    raise Exception(f"IP API 返回错误: {data.get('message', 'Unknown error')}")
            else:
                raise Exception(f"HTTP 请求失败: {response.status_code}")
                
        except Exception as e:
            logger.error(f"从 ipapi 获取地理位置失败: {str(e)}")
            raise e
    
    async def _get_location_from_ipinfo(self, ip: str) -> Dict[str, Any]:
        """从 ipinfo.io 获取地理位置信息"""
        try:
            url = f"https://ipinfo.io/{ip}/json"
            response = await asyncio.get_event_loop().run_in_executor(
                None, 
                lambda: requests.get(url, timeout=10)
            )
            
            if response.status_code == 200:
                data = response.json()
                # 解析经纬度
                coords = data.get("loc", "0,0").split(",")
                latitude = float(coords[0]) if len(coords) > 0 else 0
                longitude = float(coords[1]) if len(coords) > 1 else 0
                
                return {
                    "ip": ip,
                    "country": data.get("country", ""),
                    "country_code": data.get("country", ""),
                    "region": data.get("region", ""),
                    "city": data.get("city", ""),
                    "latitude": latitude,
                    "longitude": longitude,
                    "timezone": data.get("timezone", ""),
                    "isp": data.get("org", ""),
                    "org": data.get("org", "")
                }
            else:
                raise Exception(f"HTTP 请求失败: {response.status_code}")
                
        except Exception as e:
            logger.error(f"从 ipinfo 获取地理位置失败: {str(e)}")
            raise e
    
    async def _get_location_from_freegeoip(self, ip: str) -> Dict[str, Any]:
        """从 freegeoip.app 获取地理位置信息"""
        try:
            url = f"https://freegeoip.app/json/{ip}"
            response = await asyncio.get_event_loop().run_in_executor(
                None, 
                lambda: requests.get(url, timeout=10)
            )
            
            if response.status_code == 200:
                data = response.json()
                return {
                    "ip": ip,
                    "country": data.get("country_name", ""),
                    "country_code": data.get("country_code", ""),
                    "region": data.get("region_name", ""),
                    "city": data.get("city", ""),
                    "latitude": data.get("latitude", 0),
                    "longitude": data.get("longitude", 0),
                    "timezone": data.get("time_zone", ""),
                    "isp": data.get("isp", ""),
                    "org": data.get("org", "")
                }
            else:
                raise Exception(f"HTTP 请求失败: {response.status_code}")
                
        except Exception as e:
            logger.error(f"从 freegeoip 获取地理位置失败: {str(e)}")
            raise e


class SystemInfoTool(AsyncTool):
    """系统信息工具 - 获取系统基本信息"""
    
    def __init__(self):
        metadata = ToolMetadata(
            name="get_system_info",
            description="获取系统基本信息，包括操作系统、Python版本、内存使用等",
            inputSchema={
                "type": "object",
                "properties": {
                    "include_memory": {
                        "type": "boolean",
                        "description": "是否包含内存使用信息",
                        "default": True
                    },
                    "include_disk": {
                        "type": "boolean",
                        "description": "是否包含磁盘使用信息",
                        "default": False
                    }
                },
                "required": []
            },
            outputSchema={
                "type": "object",
                "properties": {
                    "platform": {
                        "type": "string",
                        "description": "操作系统平台"
                    },
                    "system": {
                        "type": "string",
                        "description": "操作系统名称"
                    },
                    "release": {
                        "type": "string",
                        "description": "操作系统版本"
                    },
                    "machine": {
                        "type": "string",
                        "description": "机器架构"
                    },
                    "processor": {
                        "type": "string",
                        "description": "处理器信息"
                    },
                    "python_version": {
                        "type": "string",
                        "description": "Python版本"
                    },
                    "memory_info": {
                        "type": "object",
                        "properties": {
                            "total": {"type": "number"},
                            "available": {"type": "number"},
                            "used": {"type": "number"},
                            "percent": {"type": "number"}
                        }
                    },
                    "disk_info": {
                        "type": "object",
                        "properties": {
                            "total": {"type": "number"},
                            "used": {"type": "number"},
                            "free": {"type": "number"},
                            "percent": {"type": "number"}
                        }
                    }
                }
            },
            toolType=ToolType.LOCAL
        )
        super().__init__(metadata)
    
    async def _execute_async(self, **kwargs) -> Dict[str, Any]:
        """异步执行系统信息获取功能"""
        include_memory = kwargs.get("include_memory", True)
        include_disk = kwargs.get("include_disk", False)
        
        try:
            import platform
            import psutil
            
            # 基本系统信息
            system_info = {
                "platform": platform.platform(),
                "system": platform.system(),
                "release": platform.release(),
                "machine": platform.machine(),
                "processor": platform.processor(),
                "python_version": platform.python_version()
            }
            
            # 内存信息
            if include_memory:
                try:
                    memory = psutil.virtual_memory()
                    system_info["memory_info"] = {
                        "total": memory.total,
                        "available": memory.available,
                        "used": memory.used,
                        "percent": memory.percent
                    }
                except Exception as e:
                    logger.warning(f"获取内存信息失败: {str(e)}")
                    system_info["memory_info"] = None
            
            # 磁盘信息
            if include_disk:
                try:
                    disk = psutil.disk_usage('/')
                    system_info["disk_info"] = {
                        "total": disk.total,
                        "used": disk.used,
                        "free": disk.free,
                        "percent": (disk.used / disk.total) * 100
                    }
                except Exception as e:
                    logger.warning(f"获取磁盘信息失败: {str(e)}")
                    system_info["disk_info"] = None
            
            return system_info
            
        except ImportError as e:
            if "psutil" in str(e):
                logger.warning("psutil 库未安装，无法获取详细系统信息")
                # 尝试获取基本系统信息
                import platform
                return {
                    "platform": platform.platform(),
                    "system": platform.system(),
                    "release": platform.release(),
                    "machine": platform.machine(),
                    "processor": platform.processor(),
                    "python_version": platform.python_version(),
                    "memory_info": None,
                    "disk_info": None
                }
            else:
                raise e
        except Exception as e:
            logger.error(f"系统信息工具执行失败: {str(e)}")
            raise e


# ===== 工厂函数 =====

def create_time_tool() -> TimeTool:
    """创建时间工具实例"""
    return TimeTool()

def create_location_tool() -> LocationTool:
    """创建地理位置工具实例"""
    return LocationTool()

def create_system_info_tool() -> SystemInfoTool:
    """创建系统信息工具实例"""
    return SystemInfoTool()

def get_time_tool_class():
    """获取时间工具类"""
    return TimeTool

def get_location_tool_class():
    """获取地理位置工具类"""
    return LocationTool

def get_system_info_tool_class():
    """获取系统信息工具类"""
    return SystemInfoTool

def get_time_tool_metadata() -> ToolMetadata:
    """获取时间工具元数据"""
    return TimeTool().metadata

def get_location_tool_metadata() -> ToolMetadata:
    """获取地理位置工具元数据"""
    return LocationTool().metadata

def get_system_info_tool_metadata() -> ToolMetadata:
    """获取系统信息工具元数据"""
    return SystemInfoTool().metadata
