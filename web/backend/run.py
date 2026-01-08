#!/usr/bin/env python3
"""
代码分析API启动脚本 v2.0
支持用户管理和权限控制
"""
import uvicorn
from config import settings

if __name__ == "__main__":
    uvicorn.run(
        "main:app",  
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
        log_level="info"
    ) 