"""v1.3 热门学习目标接口。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..db import get_db
from ..schemas import (
    GoalPopularListOut,
    GoalPopularOut,
    GoalTrackIn,
    GoalTrackOut,
)
from ..services.analytics import popular_goals, track_goal
from .deps import require_user

router = APIRouter(prefix="/api/goals", tags=["goals"])


@router.get(
    "/popular",
    response_model=GoalPopularListOut,
    summary="热门学习目标排行（按累计次数从高到低）",
)
def get_popular_goals(
    limit: int = Query(default=10, ge=1, le=30),
    user_id: str = Depends(require_user),
    db: Session = Depends(get_db),
):
    del user_id
    rows = popular_goals(db, limit)
    return GoalPopularListOut(
        items=[
            GoalPopularOut(
                goal=row.goal,
                count=row.count,
                template_id=row.template_id,
                updated_at=row.updated_at,
            )
            for row in rows
        ]
    )


@router.post(
    "/track",
    response_model=GoalTrackOut,
    status_code=201,
    summary="上报一次学习目标搜索 / 点击，用于热门目标气泡大小与排序",
)
def report_goal(
    body: GoalTrackIn,
    user_id: str = Depends(require_user),
    db: Session = Depends(get_db),
):
    row = track_goal(db, body.goal)
    db.commit()
    return GoalTrackOut(goal=row.goal, count=row.count)
