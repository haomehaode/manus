"""
Browser Use 智能浏览器自动化工具
基于 browser-use 库实现，提供更智能的网页操作和内容理解
"""

import asyncio
import time
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from browser_use import Agent
from ..base import AsyncTool
from ...models import ToolMetadata, ToolType
from loguru import logger


@dataclass
class ElementInfo:
    """元素信息"""
    element: Any
    tag_name: str
    text_content: str
    attributes: Dict[str, str]
    bounds: Optional[Dict[str, float]] = None
    is_visible: bool = False
    is_interactive: bool = False
    interactive_index: Optional[int] = None


class BrowserUseTool(AsyncTool):
    """Browser Use 智能浏览器自动化工具"""
    
    def __init__(self):
        metadata = ToolMetadata(
            name="browser_use",
            description="【推荐优先使用】智能浏览器自动化工具，基于 Playwright 和 browser-use 库实现。提供基础浏览器操作（导航、截图、前进后退等）和智能AI操作（AI代理任务执行）。支持两种模式：基础模式（快速执行）和智能模式（AI驱动）。",
            inputSchema={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "description": "要执行的操作类型",
                        "enum": [
                            # 基础操作（不需要大模型）
                            "navigate",       # 导航到指定网页
                            "screenshot",     # 截取页面截图
                            "go_back",        # 浏览器后退
                            "go_forward",     # 浏览器前进
                            "refresh",        # 刷新页面
                            "wait",           # 等待页面加载
                            "get_url",        # 获取当前URL
                            "get_title",      # 获取页面标题
                            "close_tab",      # 关闭当前标签页
                            "new_tab",        # 新建标签页
                            "click",          # 点击页面元素
                            "input",          # 在输入框中输入文本
                            "search",         # 在搜索框中搜索内容
                            "form_fill",      # 表单填写
                            "interaction",    # 元素交互
                            
                            # 智能操作（需要大模型）
                            "run_agent",      # 运行AI代理执行任务
                        ]
                    },
                    "task": {
                        "type": "string",
                        "description": "AI代理要执行的任务描述（智能操作必需）"
                    },
                    "url": {
                        "type": "string",
                        "description": "要访问的网页URL（navigate操作必需）"
                    },
                    "query": {
                        "type": "string",
                        "description": "搜索查询内容（search操作必需）"
                    },
                    "selector": {
                        "type": "string",
                        "description": "CSS选择器（可选，优先使用）"
                    },
                    "text": {
                        "type": "string",
                        "description": "要输入的文本内容（input操作必需）或元素文本内容（click/interaction操作可选）"
                    },
                    "element_type": {
                        "type": "string",
                        "description": "元素类型：button, input, link, div等（可选）"
                    },
                    "placeholder": {
                        "type": "string",
                        "description": "占位符文本（input/search操作可选）"
                    },
                    "label": {
                        "type": "string",
                        "description": "标签文本（input/form_fill操作可选）"
                    },
                    "wait_time": {
                        "type": "integer",
                        "description": "等待时间（秒）",
                        "default": 5
                    },
                    "screenshot_path": {
                        "type": "string",
                        "description": "截图保存路径（可选）"
                    },
                    "max_steps": {
                        "type": "integer",
                        "description": "AI代理最大执行步数（智能操作可选）",
                        "default": 100
                    },
                    "auto_close_timeout": {
                        "type": "integer",
                        "description": "自动关闭超时时间（秒），0表示不自动关闭",
                        "default": 300
                    },
                    "form_data": {
                        "type": "object",
                        "description": "表单数据，键为字段名，值为要填写的内容（form_fill操作必需）"
                    },
                    "form_labels": {
                        "type": "object",
                        "description": "表单标签映射，键为字段名，值为标签文本（form_fill操作可选）"
                    },
                    "button_text": {
                        "type": "string",
                        "description": "搜索按钮文本（search操作可选，默认'搜索'）"
                    }
                },
                "required": ["action"]
            },
            outputSchema={
                "type": "object",
                "properties": {
                    "success": {"type": "boolean"},
                    "message": {"type": "string"},
                    "data": {"type": "object"},
                    "error": {"type": "string"},
                    "mode": {"type": "string", "description": "执行模式：basic 或 ai"}
                }
            },
            toolType=ToolType.BROWSER_AUTOMATION
        )
        super().__init__(metadata)
        
        # 基础浏览器实例（用于基础操作）
        self.browser = None
        self.page = None
        self.playwright = None
        
        # 选择器映射缓存（优化功能）
        self._selector_map: Dict[int, ElementInfo] = {}
        self._interactive_counter: int = 1
        
        # 禁用元素列表
        self.DISABLED_ELEMENTS = {
            'style', 'script', 'head', 'meta', 'link', 'title', 
            'noscript', 'template', 'slot', 'svg', 'path'
        }
        
        # 交互式标签列表
        self.INTERACTIVE_TAGS = {
            'button', 'input', 'select', 'textarea', 'a', 
            'details', 'summary', 'option', 'optgroup'
        }
        
        # 交互式属性列表
        self.INTERACTIVE_ATTRIBUTES = {
            'onclick', 'onmousedown', 'onmouseup', 'onkeydown', 
            'onkeyup', 'tabindex', 'role', 'data-action'
        }
        
        # 交互式ARIA角色
        self.INTERACTIVE_ARIA_ROLES = {
            'button', 'link', 'menuitem', 'option', 'radio', 
            'checkbox', 'tab', 'textbox', 'combobox', 'slider', 
            'spinbutton', 'search', 'searchbox'
        }
        
        # AI代理状态
        self._initialized = False
        self._last_activity = None
        self._auto_close_timeout = 300  # 5分钟无活动自动关闭
        
        # 操作模式映射
        # 基础操作（不需要大模型）
        self.basic_actions = {
            "navigate", "screenshot", "go_back", "go_forward", 
            "refresh", "wait", "get_url", "get_title", 
            "close_tab", "new_tab", "click", "input", "search",
            "form_fill", "interaction"
        }
        
        # 智能操作（需要大模型）
        self.ai_actions = {
            "run_agent"
        }
    
    async def _initialize_browser(self):
        """初始化基础浏览器实例"""
        if not self.browser:
            try:
                logger.info("🌐 正在初始化基础浏览器...")
                
                # 尝试使用 playwright 创建浏览器实例
                try:
                    from playwright.async_api import async_playwright
                    self.playwright = await async_playwright().start()
                    self.browser = await self.playwright.chromium.launch(
                        headless=False,  # 显示浏览器窗口
                        args=['--no-sandbox', '--disable-dev-shm-usage']
                    )
                    self.page = await self.browser.new_page()
                    logger.info("✅ 基础浏览器初始化成功（Playwright）")
                    
                except ImportError:
                    logger.warning("⚠️ 无法导入Playwright")
                    raise ImportError("需要安装 playwright: pip install playwright")
                
            except Exception as e:
                logger.error(f"❌ 基础浏览器初始化失败: {str(e)}")
                raise
    
    async def _build_selector_map(self) -> Dict[int, ElementInfo]:
        """预构建选择器映射 - 只保留交互式和可见元素（优化版本）"""
        if not self.page:
            return {}
        
        # 只在需要时构建，避免不必要的开销
        if self._selector_map:
            return self._selector_map
        
        logger.info("🔧 开始构建选择器映射...")
        start_time = time.time()
        
        try:
            # 重置计数器
            self._interactive_counter = 1
            self._selector_map = {}
            
            # 只获取主要的交互元素，减少分析开销
            main_selectors = [
                'input', 'button', 'a', 'select', 'textarea',
                '[role="button"]', '[onclick]', '[class*="btn"]'
            ]
            
            interactive_elements = []
            
            for selector in main_selectors:
                try:
                    elements = await self.page.query_selector_all(selector)
                    for element in elements[:10]:  # 限制每个类型最多10个元素
                        try:
                            if await element.is_visible():
                                element_info = await self._analyze_element(element)
                                if self._is_interactive_element(element_info):
                                    element_info.is_interactive = True
                                    element_info.interactive_index = self._interactive_counter
                                    self._selector_map[self._interactive_counter] = element_info
                                    interactive_elements.append(element_info)
                                    self._interactive_counter += 1
                        except:
                            continue
                except:
                    continue
            
            end_time = time.time()
            logger.info(f"✅ 选择器映射构建完成: {len(interactive_elements)} 个交互式元素，耗时 {end_time - start_time:.2f}秒")
            
            return self._selector_map
            
        except Exception as e:
            logger.error(f"❌ 构建选择器映射失败: {str(e)}")
            return {}
    
    async def _analyze_element(self, element) -> ElementInfo:
        """分析单个元素"""
        try:
            # 获取基本属性
            tag_name = await element.evaluate('el => el.tagName.toLowerCase()')
            text_content = await element.evaluate('el => el.textContent?.trim() || ""')
            
            # 获取属性
            attributes = await element.evaluate('''el => {
                const attrs = {};
                for (let attr of el.attributes) {
                    attrs[attr.name] = attr.value;
                }
                return attrs;
            }''')
            
            # 获取边界框
            bounds = await element.bounding_box()
            
            # 检查可见性
            is_visible = await element.is_visible()
            
            return ElementInfo(
                element=element,
                tag_name=tag_name,
                text_content=text_content,
                attributes=attributes,
                bounds=bounds,
                is_visible=is_visible
            )
            
        except Exception as e:
            logger.warning(f"⚠️ 元素分析失败: {str(e)}")
            return ElementInfo(
                element=element,
                tag_name="unknown",
                text_content="",
                attributes={},
                is_visible=False
            )
    
    def _is_interactive_element(self, element_info: ElementInfo) -> bool:
        """判断元素是否为交互式元素"""
        # 1. 检查标签名
        if element_info.tag_name in self.INTERACTIVE_TAGS:
            return True
        
        # 2. 检查禁用元素
        if element_info.tag_name in self.DISABLED_ELEMENTS:
            return False
        
        # 3. 检查交互式属性
        for attr_name in self.INTERACTIVE_ATTRIBUTES:
            if attr_name in element_info.attributes:
                return True
        
        # 4. 检查ARIA角色
        role = element_info.attributes.get('role', '')
        if role in self.INTERACTIVE_ARIA_ROLES:
            return True
        
        # 5. 检查事件处理器
        for attr_name, attr_value in element_info.attributes.items():
            if attr_name.startswith('on') and attr_value:
                return True
        
        # 6. 检查特殊类名（搜索框等）
        class_list = element_info.attributes.get('class', '').lower().split()
        search_indicators = {'search', 'magnify', 'glass', 'lookup', 'find', 'query'}
        if any(indicator in ' '.join(class_list) for indicator in search_indicators):
            return True
        
        # 7. 检查ID中的搜索指示器
        element_id = element_info.attributes.get('id', '').lower()
        if any(indicator in element_id for indicator in search_indicators):
            return True
        
        return False
    
    async def _initialize_agent(self):
        """初始化AI代理处理器"""
        if not self._initialized:
            try:
                logger.info("🤖 正在初始化AI代理处理器...")
                
                # 确保有浏览器实例
                if not hasattr(self, 'browser') or not self.browser:
                    logger.warning("⚠️ 没有浏览器实例，先初始化基础浏览器")
                    await self._initialize_browser()
                
                logger.info("✅ AI代理处理器初始化成功")
                
                self._initialized = True
                self._last_activity = asyncio.get_event_loop().time()
                
            except Exception as e:
                logger.error(f"❌ AI代理处理器初始化失败: {str(e)}")
                raise
        else:
            # 更新活动时间
            self._last_activity = asyncio.get_event_loop().time()
    
    async def _check_auto_close(self):
        """检查是否需要自动关闭浏览器"""
        if self._initialized and self._last_activity:
            current_time = asyncio.get_event_loop().time()
            if current_time - self._last_activity > self._auto_close_timeout:
                logger.info("⏰ 浏览器超时，自动关闭...")
                await self._close()
                return True
        return False
    
    async def _execute_async(self, **kwargs) -> Dict[str, Any]:
        """执行浏览器操作"""
        try:
            action = kwargs.get("action")
            
            if not action:
                return {
                    "success": False,
                    "error": "缺少必需的 action 参数"
                }
            
            # 判断操作类型
            if action in self.basic_actions:
                # 基础操作 - 不需要大模型
                logger.info(f"🔧 执行基础操作: {action}")
                await self._initialize_browser()
                return await self._execute_basic_action(action, kwargs)
                
            elif action in self.ai_actions:
                # 智能操作 - 需要大模型
                logger.info(f"🧠 执行智能操作: {action}")
                await self._initialize_agent()
                
                # 检查是否需要自动关闭
                if await self._check_auto_close():
                    # 如果自动关闭了，重新初始化
                    await self._initialize_agent()
                
                # 更新超时时间（如果用户指定了）
                user_timeout = kwargs.get("auto_close_timeout")
                if user_timeout is not None:
                    self._auto_close_timeout = user_timeout
                    logger.info(f"⏰ 设置自动关闭超时时间: {user_timeout} 秒")
                
                return await self._execute_ai_action(action, kwargs)
                
            else:
                return {
                    "success": False,
                    "error": f"不支持的操作类型: {action}",
                    "suggestion": f"支持的基础操作: {', '.join(self.basic_actions)} | 支持的智能操作: {', '.join(self.ai_actions)}"
                }
                
        except Exception as e:
            logger.error(f"Browser Use 执行出错: {str(e)}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def _execute_basic_action(self, action: str, kwargs: Dict[str, Any]) -> Dict[str, Any]:
        """执行基础浏览器操作（不需要大模型）"""
        try:
            if action == "navigate":
                return await self._basic_navigate(kwargs)
            elif action == "screenshot":
                return await self._basic_screenshot(kwargs)
            elif action == "go_back":
                return await self._basic_go_back()
            elif action == "go_forward":
                return await self._basic_go_forward()
            elif action == "refresh":
                return await self._basic_refresh()
            elif action == "wait":
                return await self._basic_wait(kwargs)
            elif action == "get_url":
                return await self._basic_get_url()
            elif action == "get_title":
                return await self._basic_get_title()
            elif action == "close_tab":
                return await self._basic_close_tab()
            elif action == "new_tab":
                return await self._basic_new_tab()
            elif action == "click":
                return await self._basic_click(kwargs)
            elif action == "input":
                return await self._basic_input(kwargs)
            elif action == "search":
                return await self._basic_search(kwargs)
            elif action == "form_fill":
                return await self._basic_form_fill(kwargs)
            elif action == "interaction":
                return await self._basic_interaction(kwargs)
            else:
                return {
                    "success": False,
                    "error": f"不支持的基础操作: {action}"
                }
        except Exception as e:
            logger.error(f"基础操作执行失败: {str(e)}")
            return {
                "success": False,
                "error": f"基础操作执行失败: {str(e)}",
                "mode": "basic"
            }
    
    async def _execute_ai_action(self, action: str, kwargs: Dict[str, Any]) -> Dict[str, Any]:
        """执行智能AI操作（需要大模型）"""
        try:
            if action == "run_agent":
                return await self._run_agent(kwargs)
            else:
                return {
                    "success": False,
                    "error": f"不支持的智能操作: {action}",
                    "suggestion": "目前只支持 run_agent 操作"
                }
        except Exception as e:
            logger.error(f"智能操作执行失败: {str(e)}")
            return {
                "success": False,
                "error": f"智能操作执行失败: {str(e)}",
                "mode": "ai"
            }
    
    # ==================== 基础操作实现（不需要大模型） ====================
    
    async def _basic_navigate(self, kwargs: Dict[str, Any]) -> Dict[str, Any]:
        """基础导航操作 - 直接执行，无需AI推理"""
        url = kwargs.get("url")
        if not url:
            return {
                "success": False,
                "error": "navigate 操作需要 url 参数"
            }
        
        try:
            logger.info(f"🌐 正在导航到: {url}")
            await self.page.goto(url, wait_until="networkidle")
            
            # 构建选择器映射（优化功能）
            await self._build_selector_map()
            
            return {
                "success": True,
                "message": f"成功导航到 {url}",
                "data": {
                    "url": url,
                    "current_url": self.page.url,
                    "title": await self.page.title(),
                    "interactive_elements": len(self._selector_map)
                },
                "mode": "basic"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"导航失败: {str(e)}",
                "mode": "basic"
            }
    
    async def _basic_screenshot(self, kwargs: Dict[str, Any]) -> Dict[str, Any]:
        """基础截图操作 - 直接执行，无需AI推理"""
        screenshot_path = kwargs.get("screenshot_path", "screenshot.png")
        
        try:
            logger.info(f"📸 正在截取页面截图: {screenshot_path}")
            await self.page.screenshot(path=screenshot_path, full_page=True)
            
            return {
                "success": True,
                "message": f"截图保存成功: {screenshot_path}",
                "data": {
                    "screenshot_path": screenshot_path,
                    "url": self.page.url
                },
                "mode": "basic"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"截图失败: {str(e)}",
                "mode": "basic"
            }
    
    async def _basic_go_back(self) -> Dict[str, Any]:
        """浏览器后退 - 直接执行，无需AI推理"""
        try:
            await self.page.go_back()
            return {
                "success": True,
                "message": "浏览器后退成功",
                "data": {
                    "current_url": self.page.url,
                    "title": await self.page.title()
                },
                "mode": "basic"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"后退失败: {str(e)}",
                "mode": "basic"
            }
    
    async def _basic_go_forward(self) -> Dict[str, Any]:
        """浏览器前进 - 直接执行，无需AI推理"""
        try:
            await self.page.go_forward()
            return {
                "success": True,
                "message": "浏览器前进成功",
                "data": {
                    "current_url": self.page.url,
                    "title": await self.page.title()
                },
                "mode": "basic"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"前进失败: {str(e)}",
                "mode": "basic"
            }
    
    async def _basic_refresh(self) -> Dict[str, Any]:
        """刷新页面 - 直接执行，无需AI推理"""
        try:
            await self.page.reload()
            return {
                "success": True,
                "message": "页面刷新成功",
                "data": {
                    "current_url": self.page.url,
                    "title": await self.page.title()
                },
                "mode": "basic"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"刷新失败: {str(e)}",
                "mode": "basic"
            }
    
    async def _basic_wait(self, kwargs: Dict[str, Any]) -> Dict[str, Any]:
        """等待页面加载 - 直接执行，无需AI推理"""
        wait_time = kwargs.get("wait_time", 5)
        
        try:
            logger.info(f"⏳ 等待 {wait_time} 秒...")
            await asyncio.sleep(wait_time)
            
            return {
                "success": True,
                "message": f"等待 {wait_time} 秒完成",
                "data": {
                    "wait_time": wait_time,
                    "current_url": self.page.url
                },
                "mode": "basic"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"等待失败: {str(e)}",
                "mode": "basic"
            }
    
    async def _basic_get_url(self) -> Dict[str, Any]:
        """获取当前URL - 直接执行，无需AI推理"""
        try:
            current_url = self.page.url
            return {
                "success": True,
                "message": "获取当前URL成功",
                "data": {
                    "current_url": current_url
                },
                "mode": "basic"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"获取URL失败: {str(e)}",
                "mode": "basic"
            }
    
    async def _basic_get_title(self) -> Dict[str, Any]:
        """获取页面标题 - 直接执行，无需AI推理"""
        try:
            title = await self.page.title()
            return {
                "success": True,
                "message": "获取页面标题成功",
                "data": {
                    "title": title,
                    "current_url": self.page.url
                },
                "mode": "basic"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"获取标题失败: {str(e)}",
                "mode": "basic"
            }
    
    async def _basic_close_tab(self) -> Dict[str, Any]:
        """关闭当前标签页 - 直接执行，无需AI推理"""
        try:
            await self.page.close()
            # 创建新标签页
            self.page = await self.browser.new_page()
            return {
                "success": True,
                "message": "当前标签页已关闭，新标签页已创建",
                "data": {
                    "status": "tab_closed_and_new_created"
                },
                "mode": "basic"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"关闭标签页失败: {str(e)}",
                "mode": "basic"
            }
    
    async def _basic_new_tab(self) -> Dict[str, Any]:
        """新建标签页 - 直接执行，无需AI推理"""
        try:
            new_page = await self.browser.new_page()
            # 切换到新标签页
            self.page = new_page
            return {
                "success": True,
                "message": "新标签页已创建并激活",
                "data": {
                    "status": "new_tab_created_and_activated"
                },
                "mode": "basic"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"新建标签页失败: {str(e)}",
                "mode": "basic"
            }
    
    async def _basic_click(self, kwargs: Dict[str, Any]) -> Dict[str, Any]:
        """基础点击操作 - 智能元素定位，无需AI推理"""
        selector = kwargs.get("selector")
        text = kwargs.get("text", "")  # 元素文本内容
        element_type = kwargs.get("element_type", "")  # 元素类型：button, link, input等
        
        if not selector and not text and not element_type:
            return {
                "success": False,
                "error": "click 操作需要 selector、text 或 element_type 参数"
            }
        
        try:
            logger.info(f"🖱️ 正在智能定位并点击元素...")
            
            # 智能元素定位策略
            element = await self._smart_find_element(selector, text, element_type, "clickable")
            
            if not element:
                return {
                    "success": False,
                    "error": "无法找到可点击的元素",
                    "suggestion": "请检查选择器、文本内容或元素类型是否正确"
                }
            
            # 确保元素可见和可交互
            await element.scroll_into_view_if_needed()
            await self.page.wait_for_timeout(500)  # 等待滚动完成
            
            # 尝试点击元素
            try:
                await element.click()
                logger.info(f"✅ 成功点击元素: {selector or text or element_type}")
            except Exception as click_error:
                # 如果直接点击失败，尝试JavaScript点击
                logger.warning(f"⚠️ 直接点击失败，尝试JavaScript点击: {click_error}")
                await self.page.evaluate("(element) => element.click()", element)
            
            return {
                "success": True,
                "message": f"成功点击元素: {selector or text or element_type}",
                "data": {
                    "selector": selector,
                    "text": text,
                    "element_type": element_type,
                    "method": "smart_element_finding",
                    "current_url": self.page.url
                },
                "mode": "basic"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"点击失败: {str(e)}",
                "mode": "basic"
            }
    
    async def _basic_input(self, kwargs: Dict[str, Any]) -> Dict[str, Any]:
        """基础输入操作 - 智能元素定位，无需AI推理"""
        selector = kwargs.get("selector")
        text = kwargs.get("text")
        placeholder = kwargs.get("placeholder", "")  # 占位符文本
        label = kwargs.get("label", "")  # 标签文本
        
        if not text:
            return {
                "success": False,
                "error": "input 操作需要 text 参数"
            }
        
        if not selector and not placeholder and not label:
            return {
                "success": False,
                "error": "input 操作需要 selector、placeholder 或 label 参数"
            }
        
        try:
            logger.info(f"⌨️ 正在智能定位输入框并输入文本...")
            
            # 智能元素定位策略
            element = await self._smart_find_element(selector, "", "input", "input", placeholder, label)
            
            if not element:
                return {
                    "success": False,
                    "error": "无法找到输入框元素",
                    "suggestion": "请检查选择器、占位符或标签文本是否正确"
                }
            
            # 确保元素可见和可交互
            await element.scroll_into_view_if_needed()
            await self.page.wait_for_timeout(500)  # 等待滚动完成
            
            # 清空并输入文本
            try:
                await element.click()
                await element.fill("")
                await element.type(text, delay=100)
                logger.info(f"✅ 成功输入文本: {text}")
            except Exception as input_error:
                # 如果直接输入失败，尝试JavaScript输入
                logger.warning(f"⚠️ 直接输入失败，尝试JavaScript输入: {input_error}")
                await self.page.evaluate("(element, text) => { element.value = text; element.dispatchEvent(new Event('input')); }", element, text)
            
            return {
                "success": True,
                "message": f"成功输入文本到输入框",
                "data": {
                    "selector": selector,
                    "placeholder": placeholder,
                    "label": label,
                    "text": text,
                    "method": "smart_element_finding",
                    "current_url": self.page.url
                },
                "mode": "basic"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"输入失败: {str(e)}",
                "mode": "basic"
            }
    
    async def _basic_search(self, kwargs: Dict[str, Any]) -> Dict[str, Any]:
        """基础搜索操作 - 智能元素定位，无需AI推理"""
        query = kwargs.get("query")
        selector = kwargs.get("selector", "")
        placeholder = kwargs.get("placeholder", "搜索")  # 搜索框占位符
        button_text = kwargs.get("button_text", "搜索")  # 搜索按钮文本
        
        if not query:
            return {
                "success": False,
                "error": "search 操作需要 query 参数"
            }
        
        try:
            logger.info(f"🔍 正在使用选择器映射快速定位搜索框: {query}")
            
            # 优先使用选择器映射中的搜索框（快速路径）
            search_input = None
            
            # 1. 直接通过选择器映射查找搜索框
            for index, element_info in self._selector_map.items():
                if (element_info.tag_name == "input" and 
                    element_info.attributes.get('id') == 'kw'):  # 百度搜索框
                    search_input = element_info.element
                    logger.info(f"✅ 通过选择器映射找到百度搜索框: 索引{index}")
                    break
            
            # 2. 如果没找到，尝试其他常见搜索框
            if not search_input:
                for index, element_info in self._selector_map.items():
                    if element_info.tag_name == "input":
                        input_type = element_info.attributes.get('type', '')
                        input_id = element_info.attributes.get('id', '')
                        input_name = element_info.attributes.get('name', '')
                        
                        # 检查是否为搜索框
                        if (input_type in ['text', 'search'] or
                            'search' in input_id.lower() or
                            'search' in input_name.lower() or
                            input_id == 'q' or input_name == 'q' or
                            input_id == 'key' or input_name == 'keyword'):
                            search_input = element_info.element
                            logger.info(f"✅ 通过选择器映射找到搜索框: 索引{index}, id={input_id}, name={input_name}")
                            break
            
            # 3. 如果选择器映射中没找到，使用快速选择器查找
            if not search_input:
                logger.info("⚠️ 选择器映射中未找到搜索框，使用快速选择器查找...")
                quick_selectors = [
                    'input[id="kw"]',      # 百度
                    'input[id="q"]',       # 360、谷歌
                    'input[name="q"]',     # 通用
                    'input[type="search"]', # 通用搜索
                    'textarea[name="q"]',   # 谷歌
                    'input[placeholder*="搜索"]' # 通用
                ]
                
                for quick_selector in quick_selectors:
                    try:
                        search_input = await self.page.wait_for_selector(quick_selector, timeout=1000)
                        if search_input:
                            logger.info(f"✅ 通过快速选择器找到搜索框: {quick_selector}")
                            break
                    except:
                        continue
            
            if not search_input:
                return {
                    "success": False,
                    "error": "无法找到搜索框",
                    "suggestion": "请检查选择器、占位符文本是否正确"
                }
            
            # 确保元素可见和可交互
            await search_input.scroll_into_view_if_needed()
            await self.page.wait_for_timeout(500)  # 等待滚动完成
            
            # 快速输入搜索内容（优化版本）
            try:
                await search_input.click()
                await search_input.fill("")
                await search_input.type(query, delay=50)  # 减少延迟到50ms
                logger.info(f"✅ 已输入搜索内容: {query}")
            except Exception as input_error:
                # 如果直接输入失败，使用快速填充
                logger.warning(f"⚠️ 直接输入失败，使用快速填充: {input_error}")
                await search_input.fill(query)
                logger.info("✅ 快速填充成功")
            
            # 快速搜索执行（优化版本）
            try:
                # 直接按回车键搜索，避免复杂的按钮查找
                await search_input.press("Enter")
                logger.info("✅ 已按回车键执行搜索")
            except Exception as search_error:
                logger.warning(f"⚠️ 回车键搜索失败，尝试查找搜索按钮: {search_error}")
                # 备选方案：查找搜索按钮
                try:
                    search_button = await self.page.wait_for_selector('button[type="submit"], input[type="submit"]', timeout=2000)
                    if search_button:
                        await search_button.click()
                        logger.info("✅ 已点击搜索按钮")
                except:
                    logger.warning("⚠️ 搜索按钮查找失败，继续等待...")
            
            # 等待搜索结果加载
            try:
                await self.page.wait_for_load_state("networkidle", timeout=10000)
                logger.info("✅ 搜索结果页面加载完成")
            except Exception as e:
                logger.warning(f"⚠️ 等待页面加载超时: {e}")
            
            return {
                "success": True,
                "message": f"搜索执行成功: {query}",
                "data": {
                    "query": query,
                    "selector": selector,
                    "placeholder": placeholder,
                    "method": "smart_element_finding",
                    "current_url": self.page.url
                },
                "mode": "basic"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"搜索失败: {str(e)}",
                "mode": "basic"
            }
    
    async def _basic_form_fill(self, kwargs: Dict[str, Any]) -> Dict[str, Any]:
        """基础表单填写操作 - 智能元素定位，无需AI推理"""
        form_data = kwargs.get("form_data", {})
        form_labels = kwargs.get("form_labels", {})  # 表单标签映射
        
        if not form_data:
                return {
                    "success": False,
                "error": "form_fill 操作需要 form_data 参数"
            }
        
        try:
            logger.info(f"📝 正在智能定位并填写表单...")
            
            filled_fields = []
            failed_fields = []
            
            for field_name, value in form_data.items():
                try:
                    # 尝试多种定位策略
                    element = None
                    
                    # 1. 直接选择器
                    if field_name.startswith('#'):
                        element = await self.page.wait_for_selector(field_name, timeout=3000)
                    
                    # 2. 通过标签文本查找
                    elif field_name in form_labels:
                        label_text = form_labels[field_name]
                        element = await self._smart_find_element("", "", "input", "form", "", label_text)
                    
                    # 3. 通过字段名查找
                    else:
                        # 尝试多种选择器
                        selectors = [
                            f'input[name="{field_name}"]',
                            f'input[id="{field_name}"]',
                            f'input[placeholder*="{field_name}"]',
                            f'textarea[name="{field_name}"]',
                            f'select[name="{field_name}"]'
                        ]
                        
                        for selector in selectors:
                            try:
                                element = await self.page.wait_for_selector(selector, timeout=2000)
                                if element:
                                    break
                            except Exception:
                                continue
                
                    if element:
                        # 确保元素可见和可交互
                        await element.scroll_into_view_if_needed()
                        await self.page.wait_for_timeout(300)  # 等待滚动完成
                        
                        # 清空并填写内容
                        try:
                            await element.click()
                            await element.fill("")
                            
                            # 根据元素类型选择填写方式
                            tag_name = await element.evaluate("el => el.tagName.toLowerCase()")
                            if tag_name == "select":
                                await element.select_option(value)
                            else:
                                await element.type(value, delay=100)
                            
                            logger.info(f"✅ 已填写 {field_name}: {value}")
                            filled_fields.append(field_name)
                            
                        except Exception as fill_error:
                            # 如果直接填写失败，尝试JavaScript填写
                            logger.warning(f"⚠️ 直接填写失败，尝试JavaScript填写: {fill_error}")
                            try:
                                if tag_name == "select":
                                    await self.page.evaluate("(element, value) => { element.value = value; element.dispatchEvent(new Event('change')); }", element, value)
                                else:
                                    await self.page.evaluate("(element, value) => { element.value = value; element.dispatchEvent(new Event('input')); }", element, value)
                                logger.info(f"✅ JavaScript填写成功 {field_name}: {value}")
                                filled_fields.append(field_name)
                            except Exception as js_error:
                                logger.error(f"❌ JavaScript填写也失败: {js_error}")
                                failed_fields.append(field_name)
                    else:
                        logger.warning(f"⚠️ 未找到表单字段: {field_name}")
                        failed_fields.append(field_name)
                        
                except Exception as e:
                    logger.warning(f"⚠️ 填写 {field_name} 失败: {e}")
                    failed_fields.append(field_name)
                
                                        # 返回表单填写结果
                    return {
                        "success": len(failed_fields) == 0,
                        "message": f"表单填写完成，成功: {len(filled_fields)} 个字段，失败: {len(failed_fields)} 个字段",
                        "data": {
                            "form_data": form_data,
                            "filled_fields": filled_fields,
                            "failed_fields": failed_fields,
                            "method": "smart_element_finding",
                            "current_url": self.page.url
                        },
                        "mode": "basic"
                    }
        except Exception as e:
            return {
                "success": False,
                "error": f"表单填写失败: {str(e)}",
                "mode": "basic"
            }
    
    async def _basic_interaction(self, kwargs: Dict[str, Any]) -> Dict[str, Any]:
        """基础元素交互操作 - 智能元素定位，无需AI推理"""
        selector = kwargs.get("selector")
        action = kwargs.get("action", "click")
        text = kwargs.get("text", "")  # 元素文本内容
        element_type = kwargs.get("element_type", "")  # 元素类型
        
        if not selector and not text and not element_type:
            return {
                "success": False,
                "error": "interaction 操作需要 selector、text 或 element_type 参数"
            }
        
        try:
            logger.info(f"🔗 正在智能定位并执行元素交互: {action}")
            
            # 智能元素定位策略
            element = await self._smart_find_element(selector, text, element_type, "interactive")
            
            if not element:
                return {
                    "success": False,
                    "error": f"无法找到可交互的元素",
                    "suggestion": "请检查选择器、文本内容或元素类型是否正确"
                }
            
            # 确保元素可见和可交互
            await element.scroll_into_view_if_needed()
            await self.page.wait_for_timeout(500)  # 等待滚动完成
            
            # 执行交互操作
            try:
                if action == "click":
                    await element.click()
                elif action == "hover":
                    await element.hover()
                elif action == "focus":
                    await element.focus()
                elif action == "scroll":
                    await element.scroll_into_view_if_needed()
                elif action == "double_click":
                    await element.dblclick()
                elif action == "right_click":
                    await element.click(button="right")
                elif action == "select_text":
                    await element.select_text()
                elif action == "check":
                    await element.check()
                elif action == "uncheck":
                    await element.uncheck()
                else:
                    return {
                        "success": False,
                        "error": f"不支持的操作类型: {action}",
                        "supported_actions": ["click", "hover", "focus", "scroll", "double_click", "right_click", "select_text", "check", "uncheck"]
                    }
                
                logger.info(f"✅ 元素交互成功: {action}")
                
            except Exception as interaction_error:
                # 如果直接交互失败，尝试JavaScript交互
                logger.warning(f"⚠️ 直接交互失败，尝试JavaScript交互: {interaction_error}")
                try:
                    if action == "click":
                        await self.page.evaluate("(element) => element.click()", element)
                    elif action == "hover":
                        await self.page.evaluate("(element) => element.dispatchEvent(new MouseEvent('mouseover'))", element)
                    elif action == "focus":
                        await self.page.evaluate("(element) => element.focus()", element)
                    elif action == "check":
                        await self.page.evaluate("(element) => { element.checked = true; element.dispatchEvent(new Event('change')); }", element)
                    elif action == "uncheck":
                        await self.page.evaluate("(element) => { element.checked = false; element.dispatchEvent(new Event('change')); }", element)
                    
                    logger.info(f"✅ JavaScript交互成功: {action}")
                    
                except Exception as js_error:
                    logger.error(f"❌ JavaScript交互也失败: {js_error}")
                    return {
                        "success": False,
                        "error": f"元素交互失败: {str(interaction_error)}",
                        "js_error": str(js_error),
                        "mode": "basic"
                    }
            
            return {
                "success": True,
                "message": f"元素交互成功: {action}",
                "data": {
                    "selector": selector,
                    "text": text,
                    "element_type": element_type,
                    "action": action,
                    "method": "smart_element_finding",
                    "current_url": self.page.url
                },
                "mode": "basic"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"元素交互失败: {str(e)}",
                "mode": "basic"
            }
    
    # ==================== 智能元素定位核心方法 ====================
    
    async def _smart_find_element(self, selector: str, text: str, element_type: str, 
                                 purpose: str, placeholder: str = "", label: str = "") -> Any:
        """
        智能元素定位方法 - 参考BrowserUseAgent的视觉识别策略
        
        Args:
            selector: CSS选择器
            text: 元素文本内容
            element_type: 元素类型 (button, input, link, div等)
            purpose: 用途 (clickable, input, search, form, interactive)
            placeholder: 占位符文本
            label: 标签文本
        
        Returns:
            找到的元素或None
        """
        try:
            element = None
            
            # 策略1: 直接选择器（最高优先级）
            if selector:
                try:
                    element = await self.page.wait_for_selector(selector, timeout=3000)
                    if element:
                        logger.info(f"✅ 通过选择器找到元素: {selector}")
                        return element
                except Exception as e:
                    logger.debug(f"选择器 {selector} 未找到元素: {e}")
            
            # 策略2: 通过文本内容查找
            if text:
                element = await self._find_element_by_text(text, element_type, purpose)
                if element:
                    return element
            
            # 策略3: 通过占位符查找
            if placeholder:
                element = await self._find_element_by_placeholder(placeholder, element_type)
                if element:
                    return element
            
            # 策略4: 通过标签文本查找
            if label:
                element = await self._find_element_by_label(label, element_type)
                if element:
                    return element
            
            # 策略5: 通过元素类型和用途智能查找
            if element_type:
                element = await self._find_element_by_type_and_purpose(element_type, purpose)
                if element:
                    return element
            
            # 策略6: 通过视觉特征查找（参考BrowserUseAgent）
            element = await self._find_element_by_visual_features(purpose)
            if element:
                return element
            
            # 如果所有策略都失败，输出调试信息
            if purpose == "search":
                await self._debug_search_elements()
            
            logger.warning(f"⚠️ 所有定位策略都失败，无法找到元素")
            return None
            
        except Exception as e:
            logger.error(f"❌ 智能元素定位失败: {str(e)}")
            return None
    
    async def _find_element_by_text(self, text: str, element_type: str, purpose: str) -> Any:
        """通过文本内容查找元素"""
        try:
            # 精确文本匹配
            selectors = [
                f':has-text("{text}")',
                f'[text="{text}"]',
                f'button:has-text("{text}")',
                f'a:has-text("{text}")',
                f'div:has-text("{text}")',
                f'span:has-text("{text}")'
            ]
            
            for selector in selectors:
                try:
                    element = await self.page.wait_for_selector(selector, timeout=2000)
                    if element:
                        logger.info(f"✅ 通过文本找到元素: {text}")
                        return element
                except:
                    continue
            
            # 模糊文本匹配
            if purpose == "clickable":
                # 查找可点击元素
                clickable_selectors = [
                    f'button:has-text("{text}")',
                    f'a:has-text("{text}")',
                    f'[role="button"]:has-text("{text}")',
                    f'[onclick*="{text}"]',
                    f'[class*="btn"]:has-text("{text}")'
                ]
                
                for selector in clickable_selectors:
                    try:
                        element = await self.page.wait_for_selector(selector, timeout=2000)
                        if element:
                            logger.info(f"✅ 通过文本找到可点击元素: {text}")
                            return element
                    except:
                        continue
            
            return None
            
        except Exception as e:
            logger.debug(f"通过文本查找元素失败: {e}")
            return None
    
    async def _find_element_by_placeholder(self, placeholder: str, element_type: str) -> Any:
        """通过占位符查找元素"""
        try:
            selectors = [
                f'input[placeholder*="{placeholder}"]',
                f'textarea[placeholder*="{placeholder}"]',
                f'input[placeholder="{placeholder}"]',
                f'textarea[placeholder="{placeholder}"]'
            ]
            
            for selector in selectors:
                try:
                    element = await self.page.wait_for_selector(selector, timeout=2000)
                    if element:
                        logger.info(f"✅ 通过占位符找到元素: {placeholder}")
                        return element
                except:
                    continue
            
            return None
            
        except Exception as e:
            logger.debug(f"通过占位符查找元素失败: {e}")
            return None
    
    async def _find_element_by_label(self, label: str, element_type: str) -> Any:
        """通过标签文本查找元素"""
        try:
            # 查找label元素，然后找到对应的input
            label_selectors = [
                f'label:has-text("{label}")',
                f'label[for*="{label}"]',
                f'[aria-label*="{label}"]',
                f'[title*="{label}"]'
            ]
            
            for selector in label_selectors:
                try:
                    label_element = await self.page.wait_for_selector(selector, timeout=2000)
                    if label_element:
                        # 尝试找到关联的input元素
                        try:
                            # 通过for属性
                            for_attr = await label_element.get_attribute("for")
                            if for_attr:
                                input_element = await self.page.wait_for_selector(f"#{for_attr}", timeout=2000)
                                if input_element:
                                    logger.info(f"✅ 通过标签找到输入元素: {label}")
                                    return input_element
                        except:
                            pass
                        
                        # 尝试找到相邻的input元素
                        try:
                            input_element = await label_element.evaluate_handle("""
                                (label) => {
                                    // 查找相邻的input元素
                                    let next = label.nextElementSibling;
                                    while (next) {
                                        if (next.tagName === 'INPUT' || next.tagName === 'TEXTAREA' || next.tagName === 'SELECT') {
                                            return next;
                                        }
                                        next = next.nextElementSibling;
                                    }
                                    
                                    // 查找父级中的input元素
                                    let parent = label.parentElement;
                                    while (parent) {
                                        let input = parent.querySelector('input, textarea, select');
                                        if (input) return input;
                                        parent = parent.parentElement;
                                    }
                                    return null;
                                }
                            """)
                            
                            if input_element:
                                logger.info(f"✅ 通过标签找到关联输入元素: {label}")
                                return input_element
                        except:
                            pass
                except:
                    continue
            
            return None
                
        except Exception as e:
            logger.debug(f"通过标签查找元素失败: {e}")
            return None
    
    async def _find_element_by_type_and_purpose(self, element_type: str, purpose: str) -> Any:
        """通过元素类型和用途查找元素"""
        try:
            if purpose == "input":
                # 查找输入框
                selectors = [
                    'input[type="text"]',
                    'input[type="email"]',
                    'input[type="password"]',
                    'input[type="search"]',
                    'textarea',
                    'input:not([type])'
                ]
            elif purpose == "search":
                # 查找搜索框 - 针对不同网站的搜索框特征
                selectors = [
                    # 通用搜索框
                    'input[type="search"]',
                    'input[placeholder*="搜索"]',
                    'input[placeholder*="search"]',
                    'input[placeholder*="请输入"]',
                    'input[placeholder*="输入"]',
                    'input[name*="search"]',
                    'input[id*="search"]',
                    'input[class*="search"]',
                    'input[aria-label*="搜索"]',
                    'input[aria-label*="search"]',
                    # 京东特定
                    'input[id="key"]',
                    'input[name="keyword"]',
                    # 百度特定
                    'input[id="kw"]',
                    'input[name="wd"]',
                    # 360特定
                    'input[id="q"]',
                    'input[name="q"]',
                    # 通用输入框（作为备选）
                    'input[type="text"]',
                    'input:not([type])'
                ]
            elif purpose == "clickable":
                # 查找可点击元素
                selectors = [
                    'button',
                    'a[href]',
                    '[role="button"]',
                    '[onclick]',
                    '[class*="btn"]',
                    '[class*="button"]'
                ]
            elif purpose == "form":
                # 查找表单元素
                selectors = [
                    'input',
                    'textarea',
                    'select',
                    'button[type="submit"]'
                ]
            else:
                # 通用查找
                selectors = [element_type]
            
            for selector in selectors:
                try:
                    element = await self.page.wait_for_selector(selector, timeout=2000)
                    if element:
                        logger.info(f"✅ 通过类型和用途找到元素: {element_type} - {purpose} (选择器: {selector})")
                        return element
                except:
                    continue
            
            return None
            
        except Exception as e:
            logger.debug(f"通过类型和用途查找元素失败: {e}")
            return None
    
    async def _find_element_by_visual_features(self, purpose: str) -> Any:
        """通过视觉特征查找元素（参考BrowserUseAgent）"""
        try:
            if purpose == "clickable":
                # 查找视觉上明显的可点击元素
                selectors = [
                    'button[class*="primary"]',
                    'button[class*="btn-primary"]',
                    'a[class*="btn"]',
                    '[class*="cta"]',
                    '[class*="action"]',
                    'button:first-child',
                    'a[href]:first-child'
                ]
            elif purpose == "input":
                # 查找视觉上明显的输入框
                selectors = [
                    'input[type="text"]:first-of-type',
                    'textarea:first-of-type',
                    'input[placeholder]:first-of-type'
                ]
            else:
                return None
            
            for selector in selectors:
                try:
                    element = await self.page.wait_for_selector(selector, timeout=2000)
                    if element:
                        logger.info(f"✅ 通过视觉特征找到元素: {purpose}")
                        return element
                except:
                    continue
            
            return None
            
        except Exception as e:
            logger.debug(f"通过视觉特征查找元素失败: {e}")
            return None
    
    async def _debug_search_elements(self):
        """调试搜索元素 - 输出页面上所有可能的搜索框信息"""
        try:
            logger.info("🔍 开始调试搜索元素...")
            
            # 查找所有input元素
            inputs = await self.page.query_selector_all("input")
            logger.info(f"找到 {len(inputs)} 个input元素")
            
            for i, input_elem in enumerate(inputs[:10]):  # 只显示前10个
                try:
                    tag_name = await input_elem.evaluate("el => el.tagName")
                    input_type = await input_elem.get_attribute("type") or "text"
                    input_id = await input_elem.get_attribute("id") or "无"
                    input_name = await input_elem.get_attribute("name") or "无"
                    input_placeholder = await input_elem.get_attribute("placeholder") or "无"
                    input_class = await input_elem.get_attribute("class") or "无"
                    input_aria_label = await input_elem.get_attribute("aria-label") or "无"
                    
                    logger.info(f"Input {i+1}: type={input_type}, id={input_id}, name={input_name}, placeholder={input_placeholder}, class={input_class}, aria-label={input_aria_label}")
                    
                except Exception as e:
                    logger.debug(f"获取input {i+1} 属性失败: {e}")
            
            # 查找所有可能的搜索按钮
            buttons = await self.page.query_selector_all("button, input[type='submit']")
            logger.info(f"找到 {len(buttons)} 个按钮元素")
            
            for i, button in enumerate(buttons[:5]):  # 只显示前5个
                try:
                    button_text = await button.inner_text()
                    button_type = await button.get_attribute("type") or "button"
                    button_class = await button.get_attribute("class") or "无"
                    
                    logger.info(f"Button {i+1}: type={button_type}, text='{button_text[:20]}', class={button_class}")
                    
                except Exception as e:
                    logger.debug(f"获取button {i+1} 属性失败: {e}")
                    
        except Exception as e:
            logger.error(f"调试搜索元素失败: {str(e)}")
    
    # ==================== 智能AI操作实现（需要大模型） ====================
    
    async def _run_agent(self, kwargs: Dict[str, Any]) -> Dict[str, Any]:
        """运行AI代理执行任务 - 需要大模型分析和规划"""
        task = kwargs.get("task")
        max_steps = kwargs.get("max_steps", 100)
        
        if not task:
            return {
                "success": False,
                "error": "run_agent 操作需要 task 参数"
            }
        
        try:
            logger.info(f"🤖 正在运行AI代理执行任务: {task}")
            
            # 创建新的AI代理来执行特定任务
            try:
                from browser_use import ChatOpenAI
                agent = Agent(
                    task=task,
                    llm=ChatOpenAI(model="gpt-4o-mini", temperature=0.2)
                )
            except ImportError:
                # 如果无法导入ChatOpenAI，使用模拟LLM
                agent = Agent(
                    task=task,
                    llm=MockLLM()
                )
            
            # 运行AI代理
            history = await agent.run(max_steps=max_steps)
            
            # 更新活动时间
            self._last_activity = asyncio.get_event_loop().time()
            
            return {
                "success": True,
                "message": f"AI代理任务执行成功: {task}",
                "data": {
                    "task": task,
                    "max_steps": max_steps,
                    "history": history,
                    "status": "completed",
                    "method": "browser_use_agent"
                },
                "mode": "ai"
            }
                
        except Exception as e:
            logger.error(f"❌ AI代理执行失败: {str(e)}")
            return {
                "success": False,
                "error": f"AI代理执行失败: {str(e)}",
                "details": {
                    "task": task,
                    "max_steps": max_steps,
                    "error_type": type(e).__name__
                },
                "mode": "ai"
            }
    
    async def _close(self) -> Dict[str, Any]:
        """关闭浏览器"""
        try:
            logger.info("🔒 正在关闭浏览器...")
            
            # 关闭基础浏览器
            if self.browser and self.page:
                await self.page.close()
                await self.browser.close()
                if self.playwright:
                    await self.playwright.stop()
                self.browser = None
                self.page = None
                self.playwright = None
                logger.info("✅ 基础浏览器已关闭")
            
            # 清理AI代理资源
            if self._initialized:
                self._initialized = False
                logger.info("✅ AI代理资源已清理")
            
            return {
                "success": True,
                "message": "浏览器已关闭",
                "data": {
                    "status": "closed",
                    "browser_closed": True,
                    "ai_agent_cleaned": True
                }
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"关闭失败: {str(e)}"
            }
    
    async def cleanup(self):
        """清理资源"""
        try:
            if self.browser and self.page:
                await self.page.close()
                await self.browser.close()
                if self.playwright:
                    await self.playwright.stop()
                logger.info("✅ 基础浏览器资源清理完成")
            if self._initialized:
                self._initialized = False
                logger.info("✅ AI代理处理器资源清理完成")
        except Exception as e:
            logger.error(f"❌ 资源清理失败: {str(e)}")
    
    def __del__(self):
        """析构函数，确保资源被清理"""
        try:
            if hasattr(self, 'browser') and self.browser and hasattr(self, 'playwright') and self.playwright:
                # 创建新的事件循环来执行异步清理
                import asyncio
                try:
                    loop = asyncio.get_event_loop()
                    if loop.is_running():
                        # 如果事件循环正在运行，创建任务
                        loop.create_task(self._async_cleanup())
                    else:
                        # 如果事件循环没有运行，直接运行
                        loop.run_until_complete(self._async_cleanup())
                except RuntimeError:
                    # 如果没有事件循环，创建新的
                    asyncio.run(self._async_cleanup())
        except Exception as e:
            logger.error(f"❌ 析构函数清理失败: {str(e)}")
    
    async def _async_cleanup(self):
        """异步清理资源"""
        try:
            if self.browser and self.page:
                await self.page.close()
                await self.browser.close()
                if self.playwright:
                    await self.playwright.stop()
                logger.info("✅ 基础浏览器异步资源清理完成")
            if self._initialized:
                self._initialized = False
                logger.info("✅ AI代理处理器异步资源清理完成")
        except Exception as e:
            logger.error(f"❌ 异步资源清理失败: {str(e)}")
    

    
    async def get_selector_map(self) -> Dict[str, Any]:
        """获取选择器映射信息（优化功能）"""
        return {
            "success": True,
            "data": {
                "total_elements": len(self._selector_map),
                "elements": [
                    {
                        "index": index,
                        "tag_name": info.tag_name,
                        "text_content": info.text_content[:50] + "..." if len(info.text_content) > 50 else info.text_content,
                        "attributes": {k: v for k, v in list(info.attributes.items())[:5]},  # 只显示前5个属性
                        "is_visible": info.is_visible,
                        "is_interactive": info.is_interactive
                    }
                    for index, info in self._selector_map.items()
                ]
            }
        }


# 模拟LLM类（作为备用）
class MockLLM:
    """模拟LLM类，当无法使用真实LLM时作为备用"""
    
    def __init__(self):
        self.provider = "mock"
        self.model = "mock-model"
        self.temperature = 0.0
        self.max_tokens = 1000
    
    async def ainvoke(self, messages, **kwargs):
        """模拟异步调用"""
        return {"content": "Mock response"}
    
    def invoke(self, messages, **kwargs):
        """模拟同步调用"""
        return {"content": "Mock response"}


# 工厂函数
def create_browser_use_tool() -> BrowserUseTool:
    """创建 Browser Use 工具实例"""
    return BrowserUseTool()


def get_browser_use_tool_class() -> type:
    """获取 Browser Use 工具类"""
    return BrowserUseTool


def get_browser_use_tool_metadata() -> ToolMetadata:
    """获取 Browser Use 工具元数据"""
    return BrowserUseTool().get_metadata()
