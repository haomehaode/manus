"""
Manus 系统配置文件
"""

import os
from typing import Dict, Any


class Config:
    """系统配置类"""
    
    # 系统基本配置
    SYSTEM_NAME = "Manus 智能体任务执行系统"
    VERSION = "1.0.0"
    
    # 日志配置
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FORMAT = "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
    
    # 智能体配置
    DEFAULT_WORKER_COUNT = int(os.getenv("WORKER_COUNT", "3"))
    MAX_WORKER_COUNT = int(os.getenv("MAX_WORKER_COUNT", "10"))
    
    # 任务配置
    TASK_TIMEOUT = int(os.getenv("TASK_TIMEOUT", "300"))  # 秒
    MAX_TASKS = int(os.getenv("MAX_TASKS", "100"))
    
    # 工具配置
    ENABLE_WEB_SEARCH = os.getenv("ENABLE_WEB_SEARCH", "true").lower() == "true"
    ENABLE_FILE_OPERATIONS = os.getenv("ENABLE_FILE_OPERATIONS", "true").lower() == "true"
    
    # 网络配置
    REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "10"))
    MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
    
    # 性能配置
    MAX_CONCURRENT_TASKS = int(os.getenv("MAX_CONCURRENT_TASKS", "5"))
    TASK_QUEUE_SIZE = int(os.getenv("TASK_QUEUE_SIZE", "50"))
    
    @classmethod
    def get_all_config(cls) -> Dict[str, Any]:
        """获取所有配置"""
        return {
            "system": {
                "name": cls.SYSTEM_NAME,
                "version": cls.VERSION
            },
            "logging": {
                "level": cls.LOG_LEVEL,
                "format": cls.LOG_FORMAT
            },
            "agents": {
                "default_worker_count": cls.DEFAULT_WORKER_COUNT,
                "max_worker_count": cls.MAX_WORKER_COUNT
            },
            "tasks": {
                "timeout": cls.TASK_TIMEOUT,
                "max_tasks": cls.MAX_TASKS,
                "max_concurrent": cls.MAX_CONCURRENT_TASKS,
                "queue_size": cls.TASK_QUEUE_SIZE
            },
            "tools": {
                "enable_web_search": cls.ENABLE_WEB_SEARCH,
                "enable_file_operations": cls.ENABLE_FILE_OPERATIONS
            },
            "network": {
                "request_timeout": cls.REQUEST_TIMEOUT,
                "max_retries": cls.MAX_RETRIES
            }
        }
    
    @classmethod
    def validate_config(cls) -> bool:
        """验证配置有效性"""
        try:
            # 验证数值配置
            assert cls.DEFAULT_WORKER_COUNT > 0, "工作智能体数量必须大于0"
            assert cls.MAX_WORKER_COUNT >= cls.DEFAULT_WORKER_COUNT, "最大工作智能体数量必须大于等于默认数量"
            assert cls.TASK_TIMEOUT > 0, "任务超时时间必须大于0"
            assert cls.MAX_TASKS > 0, "最大任务数必须大于0"
            assert cls.REQUEST_TIMEOUT > 0, "请求超时时间必须大于0"
            assert cls.MAX_RETRIES >= 0, "最大重试次数必须大于等于0"
            
            # 验证日志级别
            valid_log_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
            assert cls.LOG_LEVEL.upper() in valid_log_levels, f"无效的日志级别: {cls.LOG_LEVEL}"
            
            return True
            
        except AssertionError as e:
            print(f"配置验证失败: {e}")
            return False
    
    @classmethod
    def print_config(cls):
        """打印当前配置"""
        print("=" * 60)
        print(f"{cls.SYSTEM_NAME} v{cls.VERSION}")
        print("=" * 60)
        
        config = cls.get_all_config()
        for category, settings in config.items():
            print(f"\n{category.upper()}:")
            for key, value in settings.items():
                print(f"  {key}: {value}")
        
        print("\n" + "=" * 60)


# 开发环境配置
class DevelopmentConfig(Config):
    """开发环境配置"""
    LOG_LEVEL = "DEBUG"
    DEFAULT_WORKER_COUNT = 2
    TASK_TIMEOUT = 60


# 生产环境配置
class ProductionConfig(Config):
    """生产环境配置"""
    LOG_LEVEL = "WARNING"
    DEFAULT_WORKER_COUNT = 5
    TASK_TIMEOUT = 600
    MAX_CONCURRENT_TASKS = 10


# 测试环境配置
class TestingConfig(Config):
    """测试环境配置"""
    LOG_LEVEL = "DEBUG"
    DEFAULT_WORKER_COUNT = 1
    TASK_TIMEOUT = 30
    ENABLE_WEB_SEARCH = False


def get_config(env: str = None) -> Config:
    """根据环境获取配置"""
    if env is None:
        env = os.getenv("ENVIRONMENT", "development").lower()
    
    config_map = {
        "development": DevelopmentConfig,
        "production": ProductionConfig,
        "testing": TestingConfig
    }
    
    config_class = config_map.get(env, DevelopmentConfig)
    return config_class()


if __name__ == "__main__":
    # 打印当前配置
    config = get_config()
    config.print_config()
    
    # 验证配置
    if config.validate_config():
        print("\n✅ 配置验证通过")
    else:
        print("\n❌ 配置验证失败")
