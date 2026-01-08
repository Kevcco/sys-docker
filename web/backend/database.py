from sqlalchemy import create_engine, Column, Integer, String, DateTime, Boolean, ForeignKey, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime, timedelta, timezone
import os

# 北京时区
BEIJING_TZ = timezone(timedelta(hours=8))

# 获取北京时间的函数
def beijing_now():
    """获取当前北京时间（naive datetime，不带时区信息）"""
    return datetime.now(BEIJING_TZ).replace(tzinfo=None)

# 数据库配置
SQLALCHEMY_DATABASE_URL = "sqlite:///./code_analyzer.db"

# 创建数据库引擎
engine = create_engine(
    SQLALCHEMY_DATABASE_URL, 
    connect_args={"check_same_thread": False}  # SQLite特需配置
)

# 创建会话工厂
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 创建基础模型类
Base = declarative_base()

# 用户模型
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(128), nullable=False)
    full_name = Column(String(100), nullable=True)
    role = Column(String(20), nullable=False, default="user")  # user, admin
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=beijing_now)
    last_login = Column(DateTime, nullable=True)
    
    # 关系
    sessions = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<User(id={self.id}, username='{self.username}', role='{self.role}')>"

# 用户会话模型
class UserSession(Base):
    __tablename__ = "user_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    token_jti = Column(String(36), unique=True, index=True, nullable=False)  # JWT ID
    created_at = Column(DateTime, default=beijing_now)
    expires_at = Column(DateTime, nullable=False)
    is_active = Column(Boolean, default=True)
    user_agent = Column(String(200), nullable=True)
    ip_address = Column(String(45), nullable=True)
    
    # 关系
    user = relationship("User", back_populates="sessions")

    def __repr__(self):
        return f"<UserSession(id={self.id}, user_id={self.user_id}, active={self.is_active})>"

# 分析历史模型（扩展功能）
class AnalysisHistory(Base):
    __tablename__ = "analysis_history"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # 可为空（匿名用户）
    project_name = Column(String(100), nullable=True)
    file_count = Column(Integer, nullable=False)
    total_issues = Column(Integer, nullable=False)
    error_count = Column(Integer, nullable=False)
    warning_count = Column(Integer, nullable=False)
    frameworks_detected = Column(Text, nullable=True)  # 逗号分隔的框架名称
    analysis_duration = Column(Integer, nullable=True)  # 秒
    analysis_result = Column(Text, nullable=True)  # 完整分析结果的JSON存储
    created_at = Column(DateTime, default=beijing_now)

    def __repr__(self):
        return f"<AnalysisHistory(id={self.id}, user_id={self.user_id}, issues={self.total_issues})>"

# 数据库依赖项
def get_db():
    """获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# 创建所有表
def create_tables():
    """创建所有数据库表"""
    Base.metadata.create_all(bind=engine)

# 删除所有表（仅用于开发）
def drop_tables():
    """删除所有数据库表"""
    Base.metadata.drop_all(bind=engine)

# 检查数据库是否存在
def database_exists():
    """检查数据库文件是否存在"""
    return os.path.exists("./code_analyzer.db")

if __name__ == "__main__":
    # 开发模式：创建表
    print("创建数据库表...")
    create_tables()
    print("数据库表创建完成！") 