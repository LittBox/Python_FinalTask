from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from python.app.utils.security import decode_access_token
from app.dao.userDao import UserDAO
from app.db.database import get_db
from app.db.models.user import User

# 创建 HTTPBearer 实例，用于处理 Bearer Token 认证
security = HTTPBearer(auto_error=False)

# 根据认证获取当前用户的依赖项，如用户名、用户 ID 等信息
async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")

    payload = decode_access_token(credentials.credentials)
    if not payload or "sub" not in payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    user = await UserDAO.get_by_id(db, int(payload["sub"]))
    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    return user
