"""
百度搜索工具实现
基于百度搜索官方示例，使用百度搜索V2版本HTTP接口
完全适配ToolRegistry注册中心
"""

from typing import Any, Dict, List
from ...models import ToolMetadata, ToolType
from ..base import AsyncTool
import os
import json
import httpx
from loguru import logger


# 工具元数据定义（用于注册中心）- 严格按照 MCP 官方标准
BAIDU_WEB_SEARCH_TOOL_METADATA = ToolMetadata(
    name="BaiduWebSearch",
    description="百度网页搜索工具，专门用于事实性信息查询和资料收集。适用于：1) 查询人物、事件、地点等具体事实信息（如出生日期、年龄、历史事件）；2) 搜索最新新闻、技术文档、产品信息；3) 竞品分析和市场调研；4) 学术研究和资料收集。支持时间范围过滤：day(今天)、week(本周)、month(本月)、year(今年)。返回结果包含标题、URL、摘要、来源网站、发布时间等详细信息，信息准确性和权威性较高。",
    inputSchema={
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "搜索关键词或查询语句，建议使用具体的事实性查询，如'刘德华出生日期'、'2024年奥运会举办地'等"
            },
            "keyword": {
                "type": "string",
                "description": "搜索关键词（与query字段功能相同，向后兼容）"
            },
            "search_recency": {
                "type": "string",
                "description": "时间范围过滤：day(今天)、week(本周)、month(本月)、year(今年)。对于历史事实查询建议使用year，对于最新信息查询建议使用day或week",
                "enum": ["day", "week", "month", "year"]
            },
            "time_range": {
                "type": "string",
                "description": "时间范围过滤（与search_recency字段功能相同，向后兼容）"
            },
            "max_results": {
                "type": "integer",
                "description": "最大返回结果数量，默认10条，建议不超过20条以保证结果质量",
                "default": 10
            }
        },
        "required": ["query"]
    },
    outputSchema={
        "type": "object",
        "properties": {
            "search_results": {
                "type": "array",
                "description": "搜索结果列表，每个结果包含标题、URL、摘要、来源网站、发布时间等详细信息"
            },
            "total_count": {
                "type": "integer",
                "description": "搜索结果总数"
            },
            "status": {
                "type": "string",
                "description": "搜索状态（success/failed）"
            },
            "query": {
                "type": "string",
                "description": "搜索查询词"
            },
            "search_recency": {
                "type": "string",
                "description": "使用的时间范围过滤"
            },
            "search_type": {
                "type": "string",
                "description": "搜索类型（固定为web）"
            }
        }
    }
)

BAIDU_AI_SEARCH_TOOL_METADATA = ToolMetadata(
    name="BaiduAISearch",
    description="百度AI搜索工具，专门用于复杂问题分析、智能问答和多媒体资源搜索。适用于：1) 需要综合分析的问题（如'如何提高工作效率'、'人工智能的发展趋势'）；2) 创意和灵感类查询（如'设计理念'、'写作技巧'）；3) 需要图片、视频等多媒体资源的搜索；4) 开放性问题的主观分析和建议。AI会基于搜索结果生成智能回答，并提供相关引用。支持多种资源类型：image(图片)、video(视频)、web(网页)。",
    inputSchema={
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "搜索关键词或查询语句，建议使用需要分析、解释或建议的复杂问题，如'如何学习编程'、'现代艺术的特点'等"
            },
            "keyword": {
                "type": "string",
                "description": "搜索关键词（与query字段功能相同，向后兼容）"
            },
            "search_recency": {
                "type": "string",
                "description": "时间范围过滤：day(今天)、week(本周)、month(本月)、year(今年)。对于趋势分析建议使用month或year，对于最新动态建议使用day或week",
                "enum": ["day", "week", "month", "year"]
            },
            "time_range": {
                "type": "string",
                "description": "时间范围过滤（与search_recency字段功能相同，向后兼容）"
            },
            "max_results": {
                "type": "integer",
                "description": "最大返回结果数量，默认10条，建议不超过15条以保证AI回答质量",
                "default": 10
            },
            "resource_types": {
                "type": "array",
                "description": "资源类型列表：image(图片)、video(视频)、web(网页)。对于纯文本分析可只选择web，对于多媒体内容建议包含image和video",
                "items": {
                    "type": "string",
                    "enum": ["image", "video", "web"]
                },
                "default": ["image", "video", "web"]
            },
            "model": {
                "type": "string",
                "description": "AI模型名称，默认ernie-3.5-8k，提供智能分析和综合回答能力",
                "default": "ernie-3.5-8k"
            }
        },
        "required": ["query"]
    },
    outputSchema={
        "type": "object",
        "properties": {
            "search_results": {
                "type": "array",
                "description": "搜索结果列表，包含AI回答和搜索引用"
            },
            "total_count": {
                "type": "integer",
                "description": "搜索结果总数"
            },
            "status": {
                "type": "string",
                "description": "搜索状态（success/failed）"
            },
            "query": {
                "type": "string",
                "description": "搜索查询词"
            },
            "search_recency": {
                "type": "string",
                "description": "使用的时间范围过滤"
            },
            "search_type": {
                "type": "string",
                "description": "搜索类型（固定为ai）"
            },
            "ai_response": {
                "type": "object",
                "description": "AI生成的智能回答，基于搜索结果综合分析得出"
            },
            "search_references": {
                "type": "array",
                "description": "搜索参考结果，支持AI回答的信息来源"
            },
            "usage": {
                "type": "object",
                "description": "API使用统计信息，包括token消耗情况"
            },
            "is_safe": {
                "type": "boolean",
                "description": "内容是否安全，由百度安全系统评估"
            }
        }
    }
)

# 网页搜索工具类
class BaiduWebSearchTool(AsyncTool):
    """百度网页搜索工具"""
    
    def __init__(self, metadata: ToolMetadata):
        super().__init__(metadata)
        self.api_key = os.getenv("QIANFAN_API_KEY")
        if not self.api_key:
            logger.warning("缺少QIANFAN_API_KEY环境变量，请在.env文件中配置")
    
    async def _execute_async(self, **kwargs) -> Any:
        """执行百度网页搜索"""
        query = kwargs.get("query") or kwargs.get("keyword") or ""
        search_recency = kwargs.get("search_recency") or kwargs.get("time_range") or "week"
        max_results = kwargs.get("max_results", 10)
        
        if not self.api_key:
            return {
                "error": "缺少QIANFAN_API_KEY，请在.env文件中配置",
                "status": "failed"
            }
        
        if not query:
            return {
                "error": "缺少搜索关键词，请提供 query 或 keyword 参数",
                "status": "failed"
            }
        
        try:
            logger.info(f"开始百度网页搜索: {query}, 时间范围: {search_recency}")
            
            # 执行网页搜索
            search_results = await self._call_baidu_search(query, search_recency, max_results)
            
            return {
                "query": query,
                "search_recency": search_recency,
                "search_type": "web",
                "search_results": search_results.get("results", []),
                "total_count": search_results.get("total_count", 0),
                "status": "success"
            }
            
        except Exception as e:
            logger.error(f"百度网页搜索失败: {str(e)}")
            return {
                "query": query,
                "search_type": "web",
                "error": f"搜索失败: {str(e)}",
                "status": "failed"
            }
    
    async def _call_baidu_search(self, query: str, search_recency: str, max_results: int) -> Dict[str, Any]:
        """调用百度搜索V2版本接口"""
        try:
            url = "https://qianfan.baidubce.com/v2/ai_search/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "messages": [
                    {
                        "role": "user",
                        "content": query
                    }
                ],
                "search_source": "baidu_search_v2",
                "search_recency_filter": search_recency
            }
            
            logger.info(f"网页搜索请求URL: {url}")
            logger.info(f"网页搜索请求参数: {payload}")
            
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.post(url, headers=headers, json=payload)
                
                logger.info(f"网页搜索响应状态码: {response.status_code}")
                
                if response.status_code == 200:
                    result = response.json()
                    logger.info(f"网页搜索成功，响应: {result}")
                    return self._parse_baidu_search_result(result, query, max_results)
                else:
                    error_msg = f"网页搜索HTTP请求失败: {response.status_code}, 响应内容: {response.text[:200]}"
                    logger.error(error_msg)
                    raise Exception(error_msg)
                    
        except httpx.TimeoutException:
            error_msg = "网页搜索请求超时，API接口响应时间过长"
            logger.error(error_msg)
            raise Exception(error_msg)
        except httpx.RequestError as e:
            error_msg = f"网页搜索网络请求错误: {str(e)}"
            logger.error(error_msg)
            raise Exception(error_msg)
        except Exception as e:
            logger.error(f"调用百度网页搜索失败: {str(e)}")
            raise Exception(f"网页搜索API调用异常: {str(e)}")
    
    def _parse_baidu_search_result(self, result: Dict[str, Any], query: str, max_results: int) -> Dict[str, Any]:
        """解析百度搜索的搜索结果"""
        try:
            if "code" in result and result["code"] != 0:
                error_msg = result.get("message", "未知错误")
                logger.error(f"百度API返回错误: {error_msg}")
                raise Exception(f"百度API返回错误: {error_msg}")
            
            if "references" in result:
                references = result["references"]
                results = []
                
                for i, item in enumerate(references[:max_results]):
                    result_item = {
                        "id": item.get("id", i + 1),
                        "title": item.get("title", f"关于'{query}'的信息 {i+1}"),
                        "url": item.get("url", ""),
                        "snippet": item.get("content", ""),
                        "source": "baidu_search_v2",
                        "date": item.get("date", ""),
                        "type": item.get("type", "web"),
                        "website": item.get("website", ""),
                        "icon": item.get("icon", "")
                    }
                    results.append(result_item)
                
                return {
                    "results": results,
                    "total_count": len(results),
                    "source": "baidu_search_v2",
                    "request_id": result.get("request_id", "")
                }
            else:
                logger.warning("API响应中没有references字段")
                raise Exception("API响应中没有references字段，无法解析搜索结果")
                    
        except Exception as e:
            logger.error(f"解析百度搜索结果失败: {str(e)}")
            raise Exception(f"解析百度搜索结果失败: {str(e)}")

# AI搜索工具类
class BaiduAISearchTool(AsyncTool):
    """百度AI搜索工具"""
    
    def __init__(self, metadata: ToolMetadata):
        super().__init__(metadata)
        self.api_key = os.getenv("QIANFAN_API_KEY")
        if not self.api_key:
            logger.warning("缺少QIANFAN_API_KEY环境变量，请在.env文件中配置")
    
    async def _execute_async(self, **kwargs) -> Any:
        """执行百度AI搜索"""
        query = kwargs.get("query") or kwargs.get("keyword") or ""
        search_recency = kwargs.get("search_recency") or kwargs.get("time_range") or "week"
        max_results = kwargs.get("max_results", 10)
        resource_types = kwargs.get("resource_types", ["image", "video", "web"])
        model = kwargs.get("model", "ernie-3.5-8k")
        
        if not self.api_key:
            return {
                "error": "缺少QIANFAN_API_KEY，请在.env文件中配置",
                "status": "failed"
            }
        
        if not query:
            return {
                "error": "缺少搜索关键词，请提供 query 或 keyword 参数",
                "status": "failed"
            }
        
        try:
            logger.info(f"开始百度AI搜索: {query}, 时间范围: {search_recency}")
            
            # 执行AI搜索
            search_results = await self._call_baidu_ai_search(
                query, search_recency, max_results, resource_types, model
            )
            
            return {
                "query": query,
                "search_recency": search_recency,
                "search_type": "ai",
                "search_results": search_results.get("results", []),
                "total_count": search_results.get("total_count", 0),
                "status": "success",
                "ai_response": search_results.get("ai_response"),
                "search_references": search_results.get("search_references"),
                "usage": search_results.get("usage"),
                "is_safe": search_results.get("is_safe", True)
            }
            
        except Exception as e:
            logger.error(f"百度AI搜索失败: {str(e)}")
            return {
                "query": query,
                "search_type": "ai",
                "error": f"搜索失败: {str(e)}",
                "status": "failed"
            }
    
    async def _call_baidu_ai_search(self, query: str, search_recency: str, max_results: int, 
                                   resource_types: List[str], model: str) -> Dict[str, Any]:
        """调用百度AI搜索接口"""
        try:
            url = "https://qianfan.baidubce.com/v2/ai_search/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            resource_type_filter = []
            for resource_type in resource_types:
                resource_type_filter.append({
                    "type": resource_type,
                    "top_k": max_results
                })
            
            payload = {
                "messages": [
                    {
                        "role": "user",
                        "content": query
                    }
                ],
                "search_source": "baidu_search_v1",
                "resource_type_filter": resource_type_filter,
                "search_recency_filter": search_recency,
                "model": model,
                "temperature": "1e-10",
                "top_p": "1e-10",
                "search_mode": "auto",
                "enable_reasoning": True,
                "enable_deep_search": False,
                "max_completion_tokens": 2048,
                "response_format": "auto",
                "enable_corner_markers": True,
                "enable_followup_queries": False,
                "stream": False,
                "safety_level": "standard",
                "max_search_query_num": 10
            }
            
            logger.info(f"AI搜索请求URL: {url}")
            logger.info(f"AI搜索请求参数: {payload}")
            
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(url, headers=headers, json=payload)
                
                logger.info(f"AI搜索响应状态码: {response.status_code}")
                
                if response.status_code == 200:
                    result = response.json()
                    logger.info(f"AI搜索成功，响应: {result}")
                    return self._parse_baidu_ai_search_result(result, query, max_results)
                else:
                    error_msg = f"AI搜索HTTP请求失败: {response.status_code}, 响应内容: {response.text[:200]}"
                    logger.error(error_msg)
                    raise Exception(error_msg)
                    
        except httpx.TimeoutException:
            error_msg = "AI搜索请求超时，API接口响应时间过长"
            logger.error(error_msg)
            raise Exception(error_msg)
        except httpx.RequestError as e:
            error_msg = f"AI搜索网络请求错误: {str(e)}"
            logger.error(error_msg)
            raise Exception(error_msg)
        except Exception as e:
            logger.error(f"调用百度AI搜索失败: {str(e)}")
            raise Exception(f"AI搜索API调用异常: {str(e)}")
    
    def _parse_baidu_ai_search_result(self, result: Dict[str, Any], query: str, max_results: int) -> Dict[str, Any]:
        """解析百度AI搜索的搜索结果"""
        try:
            if "code" in result and result["code"] != 0:
                error_msg = result.get("message", "未知错误")
                logger.error(f"百度AI搜索API返回错误: {error_msg}")
                raise Exception(f"百度AI搜索API返回错误: {error_msg}")
            
            results = []
            
            if "choices" in result and len(result["choices"]) > 0:
                choice = result["choices"][0]
                if "message" in choice and "content" in choice["message"]:
                    ai_content = choice["message"]["content"]
                    results.append({
                        "id": 1,
                        "title": f"AI回答: {query}",
                        "content": ai_content,
                        "type": "ai_response",
                        "source": "baidu_ai_search",
                        "finish_reason": choice.get("finish_reason", ""),
                        "index": choice.get("index", 0)
                    })
            
            if "references" in result:
                references = result["references"]
                for i, item in enumerate(references[:max_results]):
                    result_item = {
                        "id": len(results) + i + 1,
                        "title": item.get("title", f"关于'{query}'的信息 {i+1}"),
                        "url": item.get("url", ""),
                        "snippet": item.get("content", ""),
                        "source": "baidu_ai_search",
                        "date": item.get("date", ""),
                        "type": item.get("type", "web"),
                        "website": item.get("web_anchor", ""),
                        "icon": item.get("icon", ""),
                        "image": item.get("image"),
                        "video": item.get("video")
                    }
                    results.append(result_item)
            
            usage_info = {}
            if "usage" in result:
                usage_info = {
                    "completion_tokens": result["usage"].get("completion_tokens", 0),
                    "prompt_tokens": result["usage"].get("prompt_tokens", 0),
                    "total_tokens": result["usage"].get("total_tokens", 0)
                }
            
            return {
                "results": results,
                "total_count": len(results),
                "source": "baidu_ai_search",
                "request_id": result.get("request_id", ""),
                "is_safe": result.get("is_safe", True),
                "usage": usage_info,
                "ai_response": results[0] if results and results[0].get("type") == "ai_response" else None,
                "search_references": [r for r in results if r.get("type") != "ai_response"]
            }
                    
        except Exception as e:
            logger.error(f"解析百度AI搜索结果失败: {str(e)}")
            raise Exception(f"解析百度AI搜索结果失败: {str(e)}")

# 工具工厂函数（用于注册中心）
def create_baidu_web_search_tool() -> BaiduWebSearchTool:
    """创建百度网页搜索工具实例"""
    return BaiduWebSearchTool(BAIDU_WEB_SEARCH_TOOL_METADATA)

def create_baidu_ai_search_tool() -> BaiduAISearchTool:
    """创建百度AI搜索工具实例"""
    return BaiduAISearchTool(BAIDU_AI_SEARCH_TOOL_METADATA)

# 工具类（用于延迟实例化注册）
def get_baidu_web_search_tool_class():
    """获取百度网页搜索工具类（用于register_tool_class）"""
    return BaiduWebSearchTool

def get_baidu_ai_search_tool_class():
    """获取百度AI搜索工具类（用于register_tool_class）"""
    return BaiduAISearchTool

# 工具元数据（用于register_tool_class）
def get_baidu_web_search_tool_metadata() -> ToolMetadata:
    """获取百度网页搜索工具元数据（用于register_tool_class）"""
    return BAIDU_WEB_SEARCH_TOOL_METADATA

def get_baidu_ai_search_tool_metadata() -> ToolMetadata:
    """获取百度AI搜索工具元数据（用于register_tool_class）"""
    return BAIDU_AI_SEARCH_TOOL_METADATA
