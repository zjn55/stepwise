"""v1.3 学习统计与成就接口。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from ..schemas import AchievementsOut, LearningStatsOut
from ..services.analytics import evaluate_achievements, learning_stats
from .deps import require_user

router = APIRouter(prefix="/api", tags=["profile"])


@router.get(
    "/me/learning-stats",
    response_model=LearningStatsOut,
    summary="学习记录统计、连续学习天数与最近学习事件",
)
def get_learning_stats(
    user_id: str = Depends(require_user), db: Session = Depends(get_db)
):
    return learning_stats(db, user_id)


@router.get(
    "/achievements",
    response_model=AchievementsOut,
    summary="读取全部成就及解锁进度（首次达成会自动记录解锁时间）",
)
def get_achievements(
    user_id: str = Depends(require_user), db: Session = Depends(get_db)
):
    return evaluate_achievements(db, user_id)
