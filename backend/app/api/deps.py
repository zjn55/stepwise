"""路由公共依赖：数据库会话、当前用户。"""

from fastapi import Depends, Header
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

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
    # 在生成前结束查询事务，避免等待模型时占用连接。
    try:
        with db.begin():
            if db.get(User, x_user_id) is None:
                db.add(User(id=x_user_id))
    except IntegrityError:
        # 并发首次访问时，另一个请求可能刚刚写入了同一用户。
        with db.begin():
            if db.get(User, x_user_id) is None:
                raise
    return x_user_id
