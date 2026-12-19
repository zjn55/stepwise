"""v1.2 账号接口，访客用户不持有登录会话。"""

from uuid import uuid4

from fastapi import APIRouter, Depends, Header
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..errors import ApiError
from ..models import (
    AuthSession,
    Course,
    Project,
    ReviewItem,
    StudyEvent,
    UploadedFile,
    User,
    UserAchievement,
    now,
)
from ..schemas import (
    AuthSessionOut,
    AuthUserOut,
    CredentialsIn,
    LogoutOut,
    MergeGuestIn,
    MergeGuestOut,
)
from ..services.auth import (
    bearer_token,
    hash_password,
    issue_session,
    token_hash,
    verify_password,
)
from .deps import require_account

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", status_code=201, response_model=AuthSessionOut)
def register(body: CredentialsIn, db: Session = Depends(get_db)):
    user = User(
        id=f"user_{uuid4().hex}",
        username=body.username,
        password_hash=hash_password(body.password.get_secret_value()),
    )
    try:
        with db.begin():
            db.add(user)
            db.flush()
            return issue_session(db, user)
    except IntegrityError:
        if db.scalar(select(User.id).where(User.username == body.username)):
            raise ApiError("USERNAME_TAKEN", 409, "用户名已被占用") from None
        raise


@router.post("/login", response_model=AuthSessionOut)
def login(body: CredentialsIn, db: Session = Depends(get_db)):
    with db.begin():
        user = db.scalar(select(User).where(User.username == body.username))
    if not verify_password(
        body.password.get_secret_value(), user.password_hash if user else None
    ):
        raise ApiError("INVALID_CREDENTIALS", 401, "用户名或密码错误")
    with db.begin():
        return issue_session(db, user)


@router.post("/logout", response_model=LogoutOut)
def logout(
    authorization: str | None = Header(default=None), db: Session = Depends(get_db)
):
    token = bearer_token(authorization)
    if token:
        with db.begin():
            db.execute(
                update(AuthSession)
                .where(
                    AuthSession.token_hash == token_hash(token),
                    AuthSession.revoked_at.is_(None),
                )
                .values(revoked_at=now())
            )
    return LogoutOut()


@router.get("/me", response_model=AuthUserOut)
def me(user: User = Depends(require_account)):
    return AuthUserOut.model_validate(user, from_attributes=True)


@router.post("/merge-guest", response_model=MergeGuestOut)
def merge_guest(
    body: MergeGuestIn,
    user: User = Depends(require_account),
    db: Session = Depends(get_db),
):
    guest = db.get(User, body.guest_user_id)
    if guest is None or guest.id == user.id or guest.username is not None:
        return MergeGuestOut()
    # 仅统计本事务实际迁移的行，避免两个并发合并请求都报告成功。
    moved = db.scalars(
        update(Project)
        .where(Project.user_id == guest.id)
        .values(user_id=user.id)
        .returning(Project.id)
    ).all()
    courses = (
        db.scalar(
            select(func.count()).select_from(Course).where(Course.project_id.in_(moved))
        )
        if moved
        else 0
    )
    # v1.3：新表也随访客合并迁移到账号，避免登录后附件、统计、复习记录丢失。
    for model in (UploadedFile, StudyEvent, ReviewItem):
        db.execute(
            update(model)
            .where(model.user_id == guest.id)
            .values(user_id=user.id)
        )
    guest_achievements = (
        db.query(UserAchievement)
        .filter(UserAchievement.user_id == guest.id)
        .all()
    )
    if guest_achievements:
        owned = {
            row.achievement_id
            for row in db.query(UserAchievement)
            .filter(UserAchievement.user_id == user.id)
            .all()
        }
        for row in guest_achievements:
            if row.achievement_id in owned:
                db.delete(row)
            else:
                row.user_id = user.id
                owned.add(row.achievement_id)
    db.commit()
    return MergeGuestOut(merged_projects=len(moved), merged_courses=courses)
