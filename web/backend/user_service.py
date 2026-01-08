from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
from datetime import datetime, timedelta, timezone
from typing import Optional, List
import uuid

BEIJING_TZ = timezone(timedelta(hours=8))

def convert_to_beijing_time(dt):
    """将datetime对象转换为北京时间字符串"""
    if dt is None:
        return None
    
    # 如果datetime对象没有时区信息，假设它是UTC时间
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    
    # 转换为北京时间
    beijing_dt = dt.astimezone(BEIJING_TZ)
    return beijing_dt.isoformat()

from database import User, UserSession, AnalysisHistory
from auth_utils import (
    PasswordUtil, JWTUtil, ValidationUtil, 
    UserRegister, UserLogin, UserResponse, Token,
    AuthExceptions, validate_user_register
)

class UserService:
    """用户管理服务类"""

    def __init__(self, db: Session):
        self.db = db

    def create_user(self, user_data: UserRegister) -> UserResponse:
        """创建新用户"""
        # 验证输入数据
        validation_errors = validate_user_register(user_data)
        if validation_errors:
            from fastapi import HTTPException
            raise HTTPException(status_code=400, detail="; ".join(validation_errors))

        # 检查用户是否已存在
        if self.get_user_by_username(user_data.username):
            raise AuthExceptions.USER_ALREADY_EXISTS

        if self.get_user_by_email(user_data.email):
            from fastapi import HTTPException
            raise HTTPException(status_code=400, detail="邮箱已被使用")

        # 创建用户
        hashed_password = PasswordUtil.get_password_hash(user_data.password)
        db_user = User(
            username=user_data.username,
            email=user_data.email,
            hashed_password=hashed_password,
            full_name=user_data.full_name,
            role=user_data.role
        )

        self.db.add(db_user)
        self.db.commit()
        self.db.refresh(db_user)

        return self._user_to_response(db_user)

    def authenticate_user(self, username: str, password: str) -> Optional[User]:
        """验证用户登录"""
        user = self.get_user_by_username(username)
        if not user:
            return None
        
        if not user.is_active:
            return None
            
        if not PasswordUtil.verify_password(password, user.hashed_password):
            return None
            
        return user

    def login_user(self, login_data: UserLogin, user_agent: str = None, ip_address: str = None) -> Token:
        """用户登录"""
        user = self.authenticate_user(login_data.username, login_data.password)
        if not user:
            raise AuthExceptions.INVALID_CREDENTIALS

        # 更新最后登录时间
        user.last_login = datetime.utcnow()
        self.db.commit()

        # 生成JWT令牌
        jti = str(uuid.uuid4())
        access_token_expires = timedelta(minutes=30 * 24)  # 30天
        
        token_data = {
            "sub": user.username,
            "user_id": user.id,
            "role": user.role
        }
        
        access_token = JWTUtil.create_access_token(
            data=token_data,
            expires_delta=access_token_expires,
            jti=jti
        )

        # 保存会话记录
        expires_at = datetime.utcnow() + access_token_expires
        session = UserSession(
            user_id=user.id,
            token_jti=jti,
            expires_at=expires_at,
            user_agent=user_agent,
            ip_address=ip_address
        )
        self.db.add(session)
        self.db.commit()

        return Token(
            access_token=access_token,
            token_type="bearer",
            expires_in=int(access_token_expires.total_seconds()),
            user_info=self._user_to_dict(user)
        )

    def logout_user(self, token_jti: str) -> bool:
        """用户登出"""
        session = self.db.query(UserSession).filter(
            and_(
                UserSession.token_jti == token_jti,
                UserSession.is_active == True
            )
        ).first()
        
        if session:
            session.is_active = False
            self.db.commit()
            return True
        return False

    def get_user_by_id(self, user_id: int) -> Optional[User]:
        """根据ID获取用户"""
        return self.db.query(User).filter(User.id == user_id).first()

    def get_user_by_username(self, username: str) -> Optional[User]:
        """根据用户名获取用户"""
        return self.db.query(User).filter(User.username == username).first()

    def get_user_by_email(self, email: str) -> Optional[User]:
        """根据邮箱获取用户"""
        return self.db.query(User).filter(User.email == email).first()

    def get_users_list(self, skip: int = 0, limit: int = 100, role: str = None) -> List[UserResponse]:
        """获取用户列表"""
        query = self.db.query(User)
        
        if role:
            query = query.filter(User.role == role)
        
        users = query.offset(skip).limit(limit).all()
        return [self._user_to_response(user) for user in users]

    def update_user(self, user_id: int, **kwargs) -> Optional[UserResponse]:
        """更新用户信息"""
        user = self.get_user_by_id(user_id)
        if not user:
            return None

        allowed_fields = ['full_name', 'email', 'role', 'is_active']
        for field, value in kwargs.items():
            if field in allowed_fields and value is not None:
                setattr(user, field, value)

        self.db.commit()
        self.db.refresh(user)
        return self._user_to_response(user)

    def change_password(self, user_id: int, old_password: str, new_password: str) -> bool:
        """修改密码"""
        user = self.get_user_by_id(user_id)
        if not user:
            return False

        if not PasswordUtil.verify_password(old_password, user.hashed_password):
            return False

        if not ValidationUtil.validate_password_strength(new_password):
            from fastapi import HTTPException
            raise HTTPException(status_code=400, detail="新密码强度不足")

        user.hashed_password = PasswordUtil.get_password_hash(new_password)
        self.db.commit()
        return True

    def delete_user(self, user_id: int) -> bool:
        """删除用户"""
        user = self.get_user_by_id(user_id)
        if not user:
            return False

        # 删除用户相关的会话
        self.db.query(UserSession).filter(UserSession.user_id == user_id).delete()
        
        # 删除用户
        self.db.delete(user)
        self.db.commit()
        return True

    def is_session_valid(self, token_jti: str) -> bool:
        """检查会话是否有效"""
        session = self.db.query(UserSession).filter(
            and_(
                UserSession.token_jti == token_jti,
                UserSession.is_active == True,
                UserSession.expires_at > datetime.utcnow()
            )
        ).first()
        
        return session is not None

    def cleanup_expired_sessions(self) -> int:
        """清理过期会话"""
        expired_count = self.db.query(UserSession).filter(
            UserSession.expires_at < datetime.utcnow()
        ).count()
        
        self.db.query(UserSession).filter(
            UserSession.expires_at < datetime.utcnow()
        ).delete()
        
        self.db.commit()
        return expired_count

    def get_user_stats(self) -> dict:
        """获取用户统计信息"""
        total_users = self.db.query(User).count()
        active_users = self.db.query(User).filter(User.is_active == True).count()
        admin_users = self.db.query(User).filter(User.role == 'admin').count()
        
        # 最近7天注册的用户数
        week_ago = datetime.utcnow() - timedelta(days=7)
        recent_users = self.db.query(User).filter(User.created_at > week_ago).count()
        
        # 活跃会话数
        active_sessions = self.db.query(UserSession).filter(
            and_(
                UserSession.is_active == True,
                UserSession.expires_at > datetime.utcnow()
            )
        ).count()

        return {
            "total_users": total_users,
            "active_users": active_users,
            "admin_users": admin_users,
            "recent_users": recent_users,
            "active_sessions": active_sessions
        }

    def save_analysis_history(self, user_id: Optional[int], analysis_data: dict, full_result: dict = None):
        """保存分析历史记录"""
        import json
        
        history = AnalysisHistory(
            user_id=user_id,
            project_name=analysis_data.get('project_name'),
            file_count=analysis_data.get('file_count', 0),
            total_issues=analysis_data.get('total_issues', 0),
            error_count=analysis_data.get('error_count', 0),
            warning_count=analysis_data.get('warning_count', 0),
            frameworks_detected=analysis_data.get('frameworks_detected'),
            analysis_duration=analysis_data.get('analysis_duration'),
            analysis_result=json.dumps(full_result, ensure_ascii=False) if full_result else None
        )
        
        self.db.add(history)
        self.db.commit()
        return history.id

    def get_user_analysis_history(self, user_id: int, limit: int = 10) -> List[dict]:
        """获取用户分析历史"""
        histories = self.db.query(AnalysisHistory).filter(
            AnalysisHistory.user_id == user_id
        ).order_by(AnalysisHistory.created_at.desc()).limit(limit).all()
        
        return [
            {
                "id": h.id,
                "project_name": h.project_name or f"分析_{h.id}",
                "file_count": h.file_count,
                "total_issues": h.total_issues,
                "error_count": h.error_count,
                "warning_count": h.warning_count,
                "frameworks_detected": h.frameworks_detected.split(',') if h.frameworks_detected else [],
                "analysis_duration": h.analysis_duration,
                "created_at": convert_to_beijing_time(h.created_at)
            }
            for h in histories
        ]

    def get_analysis_history_detail(self, history_id: int, user_id: int = None) -> Optional[dict]:
        """获取分析历史详细信息"""
        import json
        
        query = self.db.query(AnalysisHistory).filter(AnalysisHistory.id == history_id)
        
        # 如果指定了用户ID，则验证权限
        if user_id is not None:
            query = query.filter(AnalysisHistory.user_id == user_id)
        
        history = query.first()
        if not history:
            return None
            
        result = {
            "id": history.id,
            "project_name": history.project_name or f"分析_{history.id}",
            "file_count": history.file_count,
            "total_issues": history.total_issues,
            "error_count": history.error_count,
            "warning_count": history.warning_count,
            "frameworks_detected": history.frameworks_detected.split(',') if history.frameworks_detected else [],
            "analysis_duration": history.analysis_duration,
            "created_at": convert_to_beijing_time(history.created_at),
            "analysis_result": None
        }
        
        # 解析完整分析结果
        if history.analysis_result:
            try:
                result["analysis_result"] = json.loads(history.analysis_result)
            except json.JSONDecodeError:
                result["analysis_result"] = None
        
        return result

    def delete_analysis_history(self, history_id: int, user_id: int) -> bool:
        """删除分析历史记录"""
        history = self.db.query(AnalysisHistory).filter(
            and_(
                AnalysisHistory.id == history_id,
                AnalysisHistory.user_id == user_id
            )
        ).first()
        
        if history:
            self.db.delete(history)
            self.db.commit()
            return True
        return False

    def get_analysis_history(self, history_id: int, user_id: int = None) -> Optional[dict]:
        """
        获取分析历史记录（兼容性方法）
        这个方法是为了向后兼容，实际调用 get_analysis_history_detail
        """
        print("⚠️  警告：get_analysis_history 方法已弃用，请使用 get_analysis_history_detail")
        return self.get_analysis_history_detail(history_id, user_id)

    def _user_to_response(self, user: User) -> UserResponse:
        """将User对象转换为UserResponse"""
        return UserResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            is_active=user.is_active,
            created_at=user.created_at,
            last_login=user.last_login
        )

    def _user_to_dict(self, user: User) -> dict:
        """将User对象转换为字典"""
        return {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "is_active": user.is_active,
            "created_at": user.created_at.isoformat() if user.created_at else None,
            "last_login": user.last_login.isoformat() if user.last_login else None
        } 