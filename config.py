"""
配置管理模块
"""
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """应用配置"""
    
    # MongoDB 配置
    mongodb_url: str = "mongodb://192.168.1.30:27017"
    mongodb_db_name: str = "dify_memory"
    
    # API 配置
    api_host: str = "0.0.0.0"
    api_port: int = 8100
    
    # MCP 配置
    mcp_enabled: bool = True
    mcp_server_name: str = "Dify Memory Server"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    """获取配置单例"""
    return Settings()
