import os
from typing import Optional
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # DeepSeek API配置（保留用于兼容性）
    deepseek_api_key: str = "sk-35e180af30034319bea605a79f9be7c1"
    deepseek_api_url: str = "https://api.deepseek.com/v1/chat/completions"
    debug: bool = True
    
    # Docker API配置
    docker_api_url: str = "http://192.168.142.128:5000"
    docker_api_timeout: int = 150
    
    # 模型配置
    model_name: str = "deepseek-chat"  # 可选: deepseek-chat, deepseek-coder, deepseek-reasoner
    
    # 超时设置
    api_timeout: int = 120
    max_retries: int = 2
    connection_timeout: int = 10
    
    # 连接优化
    enable_connection_pooling: bool = True
    pool_connections: int = 10
    pool_maxsize: int = 10
    
    # 大文件处理配置
    max_file_size: int = 10000
    max_file_lines: int = 800
    chunk_size: int = 800 
    chunk_overlap: int = 20
    enable_chunk_analysis: bool = True
    
    class Config:
        env_file = ".env"
        protected_namespaces = ('settings_',)

settings = Settings() 