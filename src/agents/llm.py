"""
模型调用模块 - 支持多种大模型的统一接口
"""
import os
import json
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from loguru import logger
from dotenv import load_dotenv

@dataclass
class ModelResponse:
    """模型响应"""
    content: str
    model: str
    provider: str


class BaseModelProvider(ABC):
    """基础模型提供者抽象类"""
    
    def __init__(self):
        self.config = self._load_config()
        self.client = None
        self._initialize_client()
    
    @abstractmethod
    def _get_provider_name(self) -> str:
        """获取提供者名称"""
        pass
    
    def _load_config(self) -> Dict[str, Any]:
        """从配置文件加载配置"""
        # 确保加载 .env 环境变量（项目根目录）
        try:
            load_dotenv()
        except Exception:
            pass
        config_path = os.path.join('config', 'ai_models.json')
        
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                configs = json.load(f)
            
            provider_name = self._get_provider_name()
            if provider_name not in configs:
                raise ValueError(f"配置文件中未找到 {provider_name} 的配置")
            
            provider_config = configs[provider_name]
            
            # 从环境变量获取API密钥
            api_key = os.getenv(f'{provider_name.upper()}_API_KEY')
            if not api_key:
                raise ValueError(f"未设置 {provider_name.upper()}_API_KEY 环境变量")
            
            return {
                'name': provider_config.get('name', f'{provider_name.title()} Model'),
                'model_id': provider_config.get('model_id', self._get_default_model_id()),
                'max_tokens': provider_config.get('max_tokens', 4000),
                'temperature': provider_config.get('temperature', 0.1),
                'api_key': api_key,
                'base_url': provider_config.get('url')
            }
            
        except Exception as e:
            logger.error(f"加载配置文件失败: {e}")
            raise
    
    def _get_default_model_id(self) -> str:
        """获取默认模型ID"""
        defaults = {
            'openai': 'gpt-4o-mini',
            'anthropic': 'claude-3-sonnet-20240229',
            'google': 'gemini-pro',
            'ollama': 'llama3.2:7b'
        }
        return defaults.get(self._get_provider_name(), 'default')
    
    @abstractmethod
    def _initialize_client(self):
        """初始化客户端"""
        pass
    
    @abstractmethod
    def _call_model(self, messages: List[Dict[str, str]]) -> ModelResponse:
        """调用模型"""
        pass
    
    def call(self, system_prompt: str, user_prompt: str, conversation_history: List[Dict[str, str]] = None) -> ModelResponse:
        """统一的调用接口"""
        messages = [{"role": "system", "content": system_prompt}]
        
        # 添加历史对话
        if conversation_history:
            messages.extend(conversation_history)
        
        # 添加当前用户消息
        messages.append({"role": "user", "content": user_prompt})
        
        try:
            return self._call_model(messages)
        except Exception as e:
            logger.error(f"{self._get_provider_name()} 调用失败: {e}")
            raise


class OpenAIProvider(BaseModelProvider):
    """OpenAI模型提供者"""
    
    def _get_provider_name(self) -> str:
        return "openai"
    
    def _initialize_client(self):
        """初始化OpenAI客户端"""
        try:
            from openai import OpenAI
            self.client = OpenAI(
                api_key=self.config['api_key'],
                base_url=self.config['base_url']
            )
        except Exception as e:
            logger.error(f"OpenAI客户端初始化失败: {e}")
            raise
    
    def _call_model(self, messages: List[Dict[str, str]]) -> ModelResponse:
        """调用OpenAI模型"""
        response = self.client.chat.completions.create(
            model=self.config['model_id'],
            messages=messages,
            max_tokens=self.config['max_tokens'],
            temperature=self.config['temperature']
        )
        
        return ModelResponse(
            content=response.choices[0].message.content,
            model=self.config['model_id'],
            provider="OpenAI"
        )


class AnthropicProvider(BaseModelProvider):
    """Anthropic Claude模型提供者"""
    
    def _get_provider_name(self) -> str:
        return "anthropic"
    
    def _initialize_client(self):
        """初始化Anthropic客户端"""
        try:
            import anthropic
            self.client = anthropic.Anthropic(
                api_key=self.config['api_key'],
                base_url=self.config['base_url']
            )
        except Exception as e:
            logger.error(f"Anthropic客户端初始化失败: {e}")
            raise
    
    def _call_model(self, messages: List[Dict[str, str]]) -> ModelResponse:
        """调用Claude模型"""
        # 将OpenAI格式的消息转换为Claude格式
        claude_messages = []
        for msg in messages:
            if msg["role"] == "system":
                claude_messages.append({"role": "user", "content": f"System: {msg['content']}"})
            else:
                claude_messages.append(msg)
        
        response = self.client.messages.create(
            model=self.config['model_id'],
            messages=claude_messages,
            max_tokens=self.config['max_tokens'],
            temperature=self.config['temperature']
        )
        
        return ModelResponse(
            content=response.content[0].text,
            model=self.config['model_id'],
            provider="Anthropic"
        )


class GoogleProvider(BaseModelProvider):
    """Google Gemini模型提供者"""
    
    def _get_provider_name(self) -> str:
        return "google"
    
    def _initialize_client(self):
        """初始化Google客户端"""
        try:
            import google.generativeai as genai
            genai.configure(api_key=self.config['api_key'])
            self.client = genai.GenerativeModel(self.config['model_id'])
        except Exception as e:
            logger.error(f"Google客户端初始化失败: {e}")
            raise
    
    def _call_model(self, messages: List[Dict[str, str]]) -> ModelResponse:
        """调用Gemini模型"""
        # 构建提示词
        prompt_parts = []
        for msg in messages:
            if msg["role"] == "system":
                prompt_parts.append(f"System: {msg['content']}")
            else:
                prompt_parts.append(msg["content"])
        
        prompt = "\n\n".join(prompt_parts)
        
        response = self.client.generate_content(
            prompt,
            generation_config={
                "max_output_tokens": self.config['max_tokens'],
                "temperature": self.config['temperature']
            }
        )
        
        return ModelResponse(
            content=response.text,
            model=self.config['model_id'],
            provider="Google"
        )


class OllamaProvider(BaseModelProvider):
    """Ollama本地模型提供者"""
    
    def _get_provider_name(self) -> str:
        return "ollama"
    
    def _initialize_client(self):
        """初始化Ollama客户端"""
        try:
            import requests
            self.client = requests
            # 测试连接
            base_url = self.config['base_url'] or "http://localhost:11434"
            response = self.client.get(f"{base_url}/api/tags")
            if response.status_code != 200:
                raise Exception(f"Ollama服务不可用: {response.status_code}")
        except Exception as e:
            logger.error(f"Ollama客户端初始化失败: {e}")
            raise
    
    def _call_model(self, messages: List[Dict[str, str]]) -> ModelResponse:
        """调用Ollama模型"""
        base_url = self.config['base_url'] or "http://localhost:11434"
        
        # 构建请求数据
        data = {
            "model": self.config['model_id'],
            "messages": messages,
            "options": {
                "num_predict": self.config['max_tokens'],
                "temperature": self.config['temperature']
            }
        }
        
        response = self.client.post(f"{base_url}/api/chat", json=data)
        response.raise_for_status()
        
        result = response.json()
        
        return ModelResponse(
            content=result["message"]["content"],
            model=self.config['model_id'],
            provider="Ollama"
        ) 