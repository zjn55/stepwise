"""密码与会话凭据。数据库中只持有加盐密码哈希和令牌摘要。"""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import AuthSession, User
from ..schemas import AuthSessionOut, AuthUserOut


def _derive(password: str, salt: bytes) -> str:
    return hashlib.scrypt(
        password.encode(), salt=salt, n=2**14, r=8, p=5, dklen=32
    ).hex()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"scrypt-v1${salt.hex()}${_derive(password, salt)}"


def verify_password(password: str, stored: str | None) -> bool:
    # 用户不存在时也执行一次相同的派生计算。
    if not stored:
        _derive(password, bytes(16))
        return False
    version, salt, expected = stored.split("$")
    return version == "scrypt-v1" and secrets.compare_digest(
        _derive(password, bytes.fromhex(salt)), expected
    )


def bearer_token(header: str | None) -> str | None:
    parts = (header or "").split(maxsplit=1)
    if not parts or parts[0].lower() != "bearer":
        return None
    # 空 Bearer 与未提供 Bearer 不同，前者禁止降级到访客。
    return parts[1] if len(parts) == 2 else ""


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def account_for_token(db: Session, token: str | None) -> User:
    session = db.get(AuthSession, token_hash(token)) if token else None
    if (
        session
        and not session.revoked_at
        and datetime.fromisoformat(session.expires_at) > datetime.now(timezone.utc)
    ):
        user = db.get(User, session.user_id)
        if user and user.username is not None:
            return user
    raise ApiError("AUTH_TOKEN_INVALID", 401, "登录已失效，请重新登录")


def issue_session(db: Session, user: User) -> AuthSessionOut:
    token = secrets.token_urlsafe(32)
    expiry = datetime.now(timezone.utc) + timedelta(days=30)
    db.add(
        AuthSession(
            token_hash=token_hash(token),
            user_id=user.id,
            expires_at=expiry.isoformat().replace("+00:00", "Z"),
        )
    )
    return AuthSessionOut(
        token=token, user=AuthUserOut.model_validate(user, from_attributes=True)
    )
