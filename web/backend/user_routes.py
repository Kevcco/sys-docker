from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from database import get_db
from user_service import UserService
from auth_utils import UserResponse, TokenData
from auth_routes import get_current_user, require_admin

# 创建路由器
router = APIRouter(prefix="/api/users", tags=["User Management"])

@router.get("/", response_model=List[UserResponse])
async def get_users_list(
    skip: int = Query(0, ge=0, description="跳过的记录数"),
    limit: int = Query(100, ge=1, le=1000, description="返回的记录数"),
    role: Optional[str] = Query(None, description="按角色筛选 (user/admin)"),
    admin_user: TokenData = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    获取用户列表（管理员）
    
    返回系统中所有用户的列表，支持分页和角色筛选。
    """
    try:
        user_service = UserService(db)
        users = user_service.get_users_list(skip=skip, limit=limit, role=role)
        return users
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取用户列表失败: {str(e)}"
        )

@router.get("/{user_id}", response_model=UserResponse)
async def get_user_by_id(
    user_id: int,
    current_user: TokenData = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    根据ID获取用户信息
    
    用户只能获取自己的信息，管理员可以获取任意用户信息。
    """
    try:
        user_service = UserService(db)
        
        # 检查权限：用户只能查看自己的信息，管理员可以查看任意用户
        if current_user.role != "admin" and current_user.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="权限不足：只能查看自己的信息"
            )
        
        user = user_service.get_user_by_id(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )
        
        return user_service._user_to_response(user)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取用户信息失败: {str(e)}"
        )

@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    update_data: dict,
    current_user: TokenData = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    更新用户信息
    
    用户可以更新自己的部分信息，管理员可以更新任意用户的信息。
    """
    try:
        user_service = UserService(db)
        
        # 检查权限
        if current_user.role != "admin" and current_user.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="权限不足：只能修改自己的信息"
            )
        
        # 普通用户不能修改某些字段
        if current_user.role != "admin":
            restricted_fields = ['role', 'is_active']
            for field in restricted_fields:
                if field in update_data:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail=f"权限不足：无法修改 {field} 字段"
                    )
        
        updated_user = user_service.update_user(user_id, **update_data)
        if not updated_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )
        
        return updated_user
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"更新用户信息失败: {str(e)}"
        )

@router.delete("/{user_id}")
async def delete_user(
    user_id: int,
    admin_user: TokenData = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    删除用户（管理员）
    
    删除指定用户及其相关数据。管理员不能删除自己。
    """
    try:
        if admin_user.user_id == user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="不能删除自己的账号"
            )
        
        user_service = UserService(db)
        success = user_service.delete_user(user_id)
        
        if success:
            return {"message": "用户删除成功"}
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"删除用户失败: {str(e)}"
        )

@router.post("/{user_id}/toggle-active")
async def toggle_user_active(
    user_id: int,
    admin_user: TokenData = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    切换用户激活状态（管理员）
    
    启用或禁用用户账号。管理员不能禁用自己。
    """
    try:
        if admin_user.user_id == user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="不能禁用自己的账号"
            )
        
        user_service = UserService(db)
        user = user_service.get_user_by_id(user_id)
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )
        
        new_status = not user.is_active
        updated_user = user_service.update_user(user_id, is_active=new_status)
        
        status_text = "激活" if new_status else "禁用"
        return {
            "message": f"用户已{status_text}",
            "user_id": user_id,
            "is_active": new_status
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"切换用户状态失败: {str(e)}"
        )

@router.post("/{user_id}/change-role")
async def change_user_role(
    user_id: int,
    role_data: dict,
    admin_user: TokenData = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    修改用户角色（管理员）
    
    将用户角色在 user 和 admin 之间切换。
    """
    try:
        new_role = role_data.get("role")
        if new_role not in ["user", "admin"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="角色必须是 'user' 或 'admin'"
            )
        
        user_service = UserService(db)
        updated_user = user_service.update_user(user_id, role=new_role)
        
        if not updated_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )
        
        return {
            "message": f"用户角色已更改为 {new_role}",
            "user_id": user_id,
            "role": new_role
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"修改用户角色失败: {str(e)}"
        )

@router.get("/{user_id}/analysis-history")
async def get_user_analysis_history(
    user_id: int,
    limit: int = Query(10, ge=1, le=100, description="返回的记录数"),
    current_user: TokenData = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取用户分析历史
    
    返回指定用户的代码分析历史记录。
    """
    try:
        # 检查权限
        if current_user.role != "admin" and current_user.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="权限不足：只能查看自己的分析历史"
            )
        
        user_service = UserService(db)
        history = user_service.get_user_analysis_history(user_id, limit)
        
        return {"history": history}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取分析历史失败: {str(e)}"
        )

@router.get("/search/by-username/{username}")
async def search_user_by_username(
    username: str,
    admin_user: TokenData = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    根据用户名搜索用户（管理员）
    
    精确匹配用户名，返回用户信息。
    """
    try:
        user_service = UserService(db)
        user = user_service.get_user_by_username(username)
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )
        
        return user_service._user_to_response(user)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"搜索用户失败: {str(e)}"
        )

@router.get("/search/by-email/{email}")
async def search_user_by_email(
    email: str,
    admin_user: TokenData = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    根据邮箱搜索用户（管理员）
    
    精确匹配邮箱地址，返回用户信息。
    """
    try:
        user_service = UserService(db)
        user = user_service.get_user_by_email(email)
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )
        
        return user_service._user_to_response(user)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"搜索用户失败: {str(e)}"
        ) 