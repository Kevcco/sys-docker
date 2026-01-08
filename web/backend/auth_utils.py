from datetime import datetime, timedelta
from typing import Optional, Union
import uuid
import secrets

from jose import JWTError, jwt
from passlib.context import CryptContext
from passlib.hash import bcrypt
from fastapi import HTTPException, status
from pydantic import BaseModel

# JWT配置
SECRET_KEY = "your-secret-key-change-this-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30 * 24  # 30天

# 密码加密配置
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Pydantic模型
class Token(BaseModel):
    access_token: str
    token_type: str
    expires_in: int
    user_info: dict

class TokenData(BaseModel):
    username: Optional[str] = None
    user_id: Optional[int] = None
    role: Optional[str] = None
    jti: Optional[str] = None

class UserRegister(BaseModel):
    username: str
    email: str
    password: str
    full_name: Optional[str] = None
    role: str = "user"

class UserLogin(BaseModel):
    username: str
    password: str

class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    full_name: Optional[str] = None
    role: str
    is_active: bool
    created_at: datetime
    last_login: Optional[datetime] = None

class PasswordUtil:
    """密码工具类"""
    
    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """验证密码"""
        return pwd_context.verify(plain_password, hashed_password)
    
    @staticmethod
    def get_password_hash(password: str) -> str:
        """生成密码哈希"""
        return pwd_context.hash(password)
    
    @staticmethod
    def generate_random_password(length: int = 12) -> str:
        """生成随机密码"""
        return secrets.token_urlsafe(length)

class JWTUtil:
    """JWT工具类"""
    
    @staticmethod
    def create_access_token(
        data: dict, 
        expires_delta: Optional[timedelta] = None,
        jti: Optional[str] = None
    ) -> str:
        """创建访问令牌"""
        to_encode = data.copy()
        
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        
        # 添加JWT标准声明
        to_encode.update({
            "exp": expire,
            "iat": datetime.utcnow(),
            "jti": jti or str(uuid.uuid4())
        })
        
        encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
        return encoded_jwt
    
    @staticmethod
    def verify_token(token: str) -> TokenData:
        """验证并解析令牌"""
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            username: str = payload.get("sub")
            user_id: int = payload.get("user_id")
            role: str = payload.get("role")
            jti: str = payload.get("jti")
            
            if username is None or user_id is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="无效的认证凭据",
                    headers={"WWW-Authenticate": "Bearer"},
                )
            
            token_data = TokenData(
                username=username,
                user_id=user_id,
                role=role,
                jti=jti
            )
            return token_data
            
        except JWTError as e:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"令牌验证失败: {str(e)}",
                headers={"WWW-Authenticate": "Bearer"},
            )
    
    @staticmethod
    def extract_token_from_header(authorization: str) -> str:
        """从Authorization头提取令牌"""
        if not authorization:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="缺少认证头",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="无效的认证方案",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        return token

class ValidationUtil:
    """验证工具类"""
    
    @staticmethod
    def validate_password_strength(password: str) -> bool:
        """验证密码强度"""
        if len(password) < 6:
            return False
        
        # 可以添加更多密码强度验证规则
        return True
    
    @staticmethod
    def validate_email_format(email: str) -> bool:
        """验证邮箱格式"""
        import re
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return re.match(pattern, email) is not None
    
    @staticmethod
    def validate_username(username: str) -> bool:
        """验证用户名格式"""
        if len(username) < 3 or len(username) > 50:
            return False
        
        # 只允许字母、数字、下划线
        import re
        pattern = r'^[a-zA-Z0-9_]+$'
        return re.match(pattern, username) is not None

def validate_user_register(user_data: UserRegister) -> list:
    """验证用户注册数据"""
    errors = []
    
    if not ValidationUtil.validate_username(user_data.username):
        errors.append("用户名格式无效（3-50字符，仅限字母数字下划线）")
    
    if not ValidationUtil.validate_email_format(user_data.email):
        errors.append("邮箱格式无效")
    
    if not ValidationUtil.validate_password_strength(user_data.password):
        errors.append("密码强度不足（至少6位字符）")
    
    if user_data.role not in ["user", "admin"]:
        errors.append("角色必须是 'user' 或 'admin'")
    
    return errors

# 常用的HTTP异常
class AuthExceptions:
    INVALID_CREDENTIALS = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="用户名或密码错误",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    TOKEN_EXPIRED = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="令牌已过期",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    INSUFFICIENT_PERMISSIONS = HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="权限不足",
    )
    
    USER_NOT_FOUND = HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="用户不存在",
    )
    
    USER_ALREADY_EXISTS = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="用户已存在",
    )
    
    INVALID_INPUT = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="输入数据无效",
    ) 