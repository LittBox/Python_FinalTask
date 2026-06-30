from fastapi import Depends, HTTPException

from app.db.models.user import User
from app.dependencies.auth import get_current_user

# 获取当前用户的 ID 依赖项
async def get_current_user_id(
    current_user: User = Depends(get_current_user),
) -> int:
    return current_user.user_id

# 确保当前用户有权限访问指定的用户数据
def ensure_user_access(current_user: User, user_id: int) -> None:
    if current_user.user_id != user_id:
        raise HTTPException(
            status_code=403,
            detail="Not allowed to access this user's data",
        )
