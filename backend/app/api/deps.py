"""路由公共依赖：数据库会话、当前用户。"""

from fastapi import Depends, Header
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from ..db import get_db
from ..errors import ApiError
from ..models import User
from ..services.auth import account_for_token, bearer_token


def require_account(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    return account_for_token(db, bearer_token(authorization))


def require_user(
    authorization: str | None = Header(default=None),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    db: Session = Depends(get_db),
) -> str:
    token = bearer_token(authorization)
    if token is not None:
        with db.begin():
            return account_for_token(db, token).id
    if not x_user_id:
        raise ApiError("USER_ID_REQUIRED", 401, "缺少 X-User-Id 请求头")
    # 在生成前结束查询事务，避免等待模型时占用连接。
    try:
        with db.begin():
            guest = db.get(User, x_user_id)
            if guest is None:
                db.add(User(id=x_user_id))
    except IntegrityError:
        # 并发首次访问时，另一个请求可能刚刚写入了同一用户。
        with db.begin():
            guest = db.get(User, x_user_id)
            if guest is None:
                raise
    # 公开的账号 ID 不能作为访客凭据。
    if guest is not None and guest.username is not None:
        raise ApiError("AUTH_TOKEN_INVALID", 401, "账号需要登录")
    return x_user_id
