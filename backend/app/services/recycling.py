"""学习路径回收：按学习进度设置保留期，访问时刷新，后台每日检查并软删除归档。"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from ..db import SessionLocal
from ..models import Project
from .readers import project_progress

log = logging.getLogger(__name__)


def _now_dt() -> datetime:
    return datetime.now(timezone.utc)


def to_iso(dt: datetime) -> str:
    return (
        dt.astimezone(timezone.utc)
        .isoformat(timespec="microseconds")
        .replace("+00:00", "Z")
    )


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def retention_days(percent: int) -> int | None:
    """按进度返回未完成路径保留天数；已完成返回 None（不参与过期回收）。"""
    if percent >= 100:
        return None
    if percent >= 90:
        return 180
    if percent >= 60:
        return 90
    if percent >= 30:
        return 30
    if percent >= 1:
        return 7
    return 3


def compute_expires_at(percent: int, from_dt: datetime) -> str | None:
    days = retention_days(percent)
    if days is None:
        return None
    return to_iso(from_dt + timedelta(days=days))


def ensure_project_lifecycle(
    db: Session, project: Project, at: datetime | None = None
) -> tuple[int, bool]:
    """补齐旧数据的生命周期字段（不覆盖已有的 expires_at）。"""
    now_dt = at or _now_dt()
    if not project.last_accessed_at:
        project.last_accessed_at = project.created_at or to_iso(now_dt)
    percent, completed = project_progress(db, project)
    if completed:
        project.expires_at = None
    elif not project.expires_at:
        base = _parse_iso(project.last_accessed_at) or now_dt
        project.expires_at = compute_expires_at(percent, base)
    return percent, completed


def touch_project(
    db: Session, project: Project, *, commit: bool = False, at: datetime | None = None
) -> tuple[int, bool]:
    """用户访问路径：刷新最近访问时间，并按当前进度重新计算过期时间。"""
    now_dt = at or _now_dt()
    percent, completed = project_progress(db, project)
    project.last_accessed_at = to_iso(now_dt)
    project.expires_at = None if completed else compute_expires_at(percent, now_dt)
    if commit:
        db.commit()
    return percent, completed


def archive_expired_projects(
    db: Session, at: datetime | None = None, user_id: str | None = None
) -> int:
    """把超过 expires_at 的未完成路径标记为归档（软删除），返回归档数量。"""
    now_dt = at or _now_dt()
    archived = 0
    query = db.query(Project).filter(Project.archived_at.is_(None))
    if user_id is not None:
        query = query.filter(Project.user_id == user_id)
    rows = query.all()
    for project in rows:
        percent, completed = ensure_project_lifecycle(db, project, now_dt)
        if completed:
            project.expires_at = None
            continue
        expires = _parse_iso(project.expires_at)
        if expires is None:
            project.expires_at = compute_expires_at(percent, now_dt)
            continue
        if expires <= now_dt:
            project.archived_at = to_iso(now_dt)
            archived += 1
    return archived


def run_recycling_once(at: datetime | None = None) -> int:
    with SessionLocal() as db:
        count = archive_expired_projects(db, at)
        db.commit()
        return count


async def recycling_loop() -> None:
    """每天 03:00 UTC 执行一次回收；启动时先执行一次。"""
    while True:
        try:
            await asyncio.to_thread(run_recycling_once)
        except Exception:  # noqa: BLE001 - 后台任务不能因单次失败退出
            log.exception("学习路径定时回收失败")
        now_dt = _now_dt()
        next_run = now_dt.replace(hour=3, minute=0, second=0, microsecond=0)
        if next_run <= now_dt:
            next_run += timedelta(days=1)
        await asyncio.sleep((next_run - now_dt).total_seconds())
