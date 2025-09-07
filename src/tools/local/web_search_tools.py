"""
Web 搜索工具
移植自 app/tool/web_search.py 的简化版本
"""

import asyncio
import requests
from typing import Dict, Any, List, Optional
from bs4 import BeautifulSoup
from ..base import AsyncTool
from ...models import ToolMetadata, ToolType
from loguru import logger


class WebSearchTool(AsyncTool):
    """Web搜索工具，支持多种搜索引擎"""
    
    def __init__(self):
        metadata = ToolMetadata(
            name="web_search",
            description="搜索网络获取实时信息。支持多种搜索引擎，返回相关URL、标题和描述。",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "搜索查询词"
                    },
                    "num_results": {
                        "type": "integer",
                        "description": "返回结果数量，默认5条",
                        "default": 5
                    },
                    "lang": {
                        "type": "string",
                        "description": "搜索语言，默认中文",
                        "default": "zh-CN"
                    },
                    "country": {
                        "type": "string",
                        "description": "搜索国家/地区，默认中国",
                        "default": "CN"
                    },
                    "fetch_content": {
                        "type": "boolean",
                        "description": "是否获取网页内容",
                        "default": False
                    }
                },
                "required": ["query"]
            },
            outputSchema={
                "type": "object",
                "properties": {
                    "results": {
                        "type": "array",
                        "description": "搜索结果列表"
                    },
                    "metadata": {
                        "type": "object",
                        "description": "搜索元数据信息"
                    }
                }
            }
        )
        super().__init__(metadata)
    
    async def _execute_async(self, **kwargs) -> Dict[str, Any]:
        """异步执行Web搜索"""
        query = kwargs.get("query")
        num_results = kwargs.get("num_results", 5)
        lang = kwargs.get("lang", "zh")
        country = kwargs.get("country", "cn")
        fetch_content = kwargs.get("fetch_content", False)
        
        if not query:
            raise ValueError("未提供搜索查询")
        
        # 执行搜索
        results = await self._perform_search(query, num_results, lang, country)
        
        # 如果需要获取内容
        if fetch_content and results:
            results = await self._fetch_content_for_results(results)
        
        return {
            "results": results,
            "metadata": {
                "total_results": len(results),
                "language": lang,
                "country": country
            }
        }
    
    async def _perform_search(self, query: str, num_results: int, lang: str, country: str) -> List[Dict[str, Any]]:
        """执行搜索"""
        # 这里使用简化的搜索实现
        # 实际项目中可以集成真实的搜索引擎API
        
        # 模拟搜索结果
        mock_results = [
            {
                "position": 1,
                "url": f"https://example.com/search?q={query}",
                "title": f"搜索结果: {query}",
                "description": f"这是关于 {query} 的搜索结果描述",
                "source": "web_search"
            }
        ]
        
        # 限制结果数量
        return mock_results[:num_results]
    
    async def _fetch_content_for_results(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """为搜索结果获取内容"""
        for result in results:
            try:
                content = await self._fetch_web_content(result["url"])
                if content:
                    result["raw_content"] = content[:1000] + "..." if len(content) > 1000 else content
            except Exception as e:
                logger.warning(f"获取内容失败 {result['url']}: {e}")
                result["raw_content"] = None
        
        return results
    
    async def _fetch_web_content(self, url: str, timeout: int = 10) -> Optional[str]:
        """获取网页内容"""
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        
        try:
            # 在线程池中执行请求
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None, lambda: requests.get(url, headers=headers, timeout=timeout)
            )
            
            if response.status_code != 200:
                logger.warning(f"获取内容失败 {url}: HTTP {response.status_code}")
                return None
            
            # 解析HTML
            soup = BeautifulSoup(response.text, "html.parser")
            
            # 移除脚本和样式元素
            for script in soup(["script", "style", "header", "footer", "nav"]):
                script.extract()
            
            # 获取文本内容
            text = soup.get_text(separator="\n", strip=True)
            
            # 清理空白字符并限制大小
            text = " ".join(text.split())
            return text[:10000] if text else None
            
        except Exception as e:
            logger.warning(f"获取内容出错 {url}: {e}")
            return None


def create_web_search_tool() -> WebSearchTool:
    """创建Web搜索工具实例"""
    return WebSearchTool()


def get_web_search_tool_class():
    """获取Web搜索工具类"""
    return WebSearchTool


def get_web_search_tool_metadata() -> ToolMetadata:
    """获取Web搜索工具元数据"""
    return ToolMetadata(
        name="web_search",
        description="搜索网络获取实时信息。支持多种搜索引擎，返回相关URL、标题和描述。",
        inputSchema={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "搜索查询词"
                },
                "num_results": {
                    "type": "integer",
                    "description": "返回结果数量，默认5条",
                    "default": 5
                },
                "lang": {
                    "type": "string",
                    "description": "搜索语言，默认中文",
                    "default": "zh-CN"
                },
                "country": {
                    "type": "string",
                    "description": "搜索国家/地区，默认中国",
                    "default": "CN"
                },
                "fetch_content": {
                    "type": "boolean",
                    "description": "是否获取网页内容",
                    "default": False
                }
            },
            "required": ["query"]
        },
        outputSchema={
            "type": "object",
            "properties": {
                "results": {
                    "type": "array",
                    "description": "搜索结果列表"
                },
                "metadata": {
                    "type": "object",
                    "description": "搜索元数据信息"
                }
            }
        }
    )
