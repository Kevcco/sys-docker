from fastapi import APIRouter, Depends, HTTPException, status, Header, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from typing import Optional

from database import get_db
from user_service import UserService
from auth_utils import (
    UserRegister, UserLogin, UserResponse, Token, TokenData,
    JWTUtil, AuthExceptions
)

# 创建路由器
router = APIRouter(prefix="/api/auth", tags=["Authentication"])
security = HTTPBearer()

# 依赖项：获取当前用户
async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> TokenData:
    """获取当前登录用户"""
    try:
        token = credentials.credentials
        token_data = JWTUtil.verify_token(token)
        
        # 验证会话是否有效
        user_service = UserService(db)
        if not user_service.is_session_valid(token_data.jti):
            raise AuthExceptions.TOKEN_EXPIRED
        
        return token_data
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="认证失败",
            headers={"WWW-Authenticate": "Bearer"},
        )

# 依赖项：要求管理员权限
async def require_admin(
    current_user: TokenData = Depends(get_current_user)
) -> TokenData:
    """要求管理员权限"""
    if current_user.role != "admin":
        raise AuthExceptions.INSUFFICIENT_PERMISSIONS
    return current_user

# 获取请求信息的辅助函数
def get_client_info(request: Request) -> tuple:
    """获取客户端信息"""
    user_agent = request.headers.get("user-agent", "Unknown")
    
    # 获取真实IP地址（考虑代理）
    ip_address = request.headers.get("x-forwarded-for")
    if ip_address:
        ip_address = ip_address.split(',')[0].strip()
    else:
        ip_address = request.headers.get("x-real-ip") or str(request.client.host)
    
    return user_agent, ip_address

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    user_data: UserRegister,
    db: Session = Depends(get_db)
):
    """
    用户注册
    
    创建新用户账号。默认角色为普通用户，管理员账号需要手动设置。
    """
    try:
        user_service = UserService(db)
        user = user_service.create_user(user_data)
        return user
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"注册失败: {str(e)}"
        )

@router.post("/login", response_model=Token)
async def login(
    login_data: UserLogin,
    request: Request,
    db: Session = Depends(get_db)
):
    """
    用户登录
    
    验证用户凭据并返回访问令牌。令牌有效期为30天。
    """
    try:
        user_service = UserService(db)
        user_agent, ip_address = get_client_info(request)
        
        token = user_service.login_user(
            login_data=login_data,
            user_agent=user_agent,
            ip_address=ip_address
        )
        
        return token
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"登录失败: {str(e)}"
        )

@router.post("/logout")
async def logout(
    current_user: TokenData = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    用户登出
    
    使当前访问令牌失效。
    """
    try:
        user_service = UserService(db)
        success = user_service.logout_user(current_user.jti)
        
        if success:
            return {"message": "登出成功"}
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="登出失败"
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"登出失败: {str(e)}"
        )

@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: TokenData = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取当前用户信息
    
    返回当前登录用户的详细信息。
    """
    try:
        user_service = UserService(db)
        user = user_service.get_user_by_id(current_user.user_id)
        
        if not user:
            raise AuthExceptions.USER_NOT_FOUND
        
        return user_service._user_to_response(user)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取用户信息失败: {str(e)}"
        )

@router.post("/change-password")
async def change_password(
    request_data: dict,
    current_user: TokenData = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    修改密码
    
    用户修改自己的密码。需要提供旧密码和新密码。
    """
    try:
        old_password = request_data.get("old_password")
        new_password = request_data.get("new_password")
        
        if not old_password or not new_password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="请提供旧密码和新密码"
            )
        
        user_service = UserService(db)
        success = user_service.change_password(
            user_id=current_user.user_id,
            old_password=old_password,
            new_password=new_password
        )
        
        if success:
            return {"message": "密码修改成功"}
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="旧密码错误"
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"修改密码失败: {str(e)}"
        )

@router.get("/verify")
async def verify_token(
    current_user: TokenData = Depends(get_current_user)
):
    """
    验证令牌
    
    验证当前访问令牌是否有效。
    """
    return {
        "valid": True,
        "user_id": current_user.user_id,
        "username": current_user.username,
        "role": current_user.role
    }

@router.get("/sessions")
async def get_user_sessions(
    current_user: TokenData = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取用户会话列表
    
    返回当前用户的所有活跃会话。
    """
    try:
        from database import UserSession
        from datetime import datetime
        
        sessions = db.query(UserSession).filter(
            UserSession.user_id == current_user.user_id,
            UserSession.is_active == True,
            UserSession.expires_at > datetime.utcnow()
        ).all()
        
        session_list = []
        for session in sessions:
            session_list.append({
                "id": session.id,
                "created_at": session.created_at,
                "expires_at": session.expires_at,
                "user_agent": session.user_agent,
                "ip_address": session.ip_address,
                "is_current": session.token_jti == current_user.jti
            })
        
        return {"sessions": session_list}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取会话列表失败: {str(e)}"
        )

# 管理员接口
@router.get("/admin/stats")
async def get_user_stats(
    admin_user: TokenData = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    获取用户统计信息（管理员）
    
    返回系统用户的统计数据。
    """
    try:
        user_service = UserService(db)
        stats = user_service.get_user_stats()
        return stats
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取统计信息失败: {str(e)}"
        )

@router.post("/admin/cleanup-sessions")
async def cleanup_expired_sessions(
    admin_user: TokenData = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    清理过期会话（管理员）
    
    删除所有过期的用户会话记录。
    """
    try:
        user_service = UserService(db)
        cleaned_count = user_service.cleanup_expired_sessions()
        return {"message": f"已清理 {cleaned_count} 个过期会话"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"清理会话失败: {str(e)}"
        )

@router.delete("/delete-account")
async def delete_own_account(
    request_data: dict,
    current_user: TokenData = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    注销用户账号
    
    用户删除自己的账号。需要输入密码确认。
    """
    try:
        password = request_data.get("password")
        
        if not password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="请输入密码确认"
            )
        
        user_service = UserService(db)
        
        # 验证密码
        user = user_service.get_user_by_id(current_user.user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )
        
        from auth_utils import PasswordUtil
        if not PasswordUtil.verify_password(password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="密码错误"
            )
        
        # 删除用户账号
        success = user_service.delete_user(current_user.user_id)
        
        if success:
            return {"message": "账号注销成功"}
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="账号注销失败"
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"账号注销失败: {str(e)}"
        ) 