"""路由公共依赖：数据库会话、当前用户。"""
from fastapi import Depends, Header
from sqlalchemy.orm import Session

from ..db import get_db
from ..errors import ApiError
from ..models import User


def require_user(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    db: Session = Depends(get_db),
) -> str:
    """缺少 X-User-Id → 401；首次出现自动建用户行。"""
    if not x_user_id:
        raise ApiError("USER_ID_REQUIRED", 401, "缺少 X-User-Id 请求头")
    if db.get(User, x_user_id) is None:
        db.add(User(id=x_user_id))
        db.commit()
    return x_user_id
