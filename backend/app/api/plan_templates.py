"""v1.3 预设学习计划模板接口。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from ..schemas import PlanTemplateOut, PlanTemplatesOut
from ..services.analytics import template_usage_counts
from ..services.plan_templates import list_plan_templates
from .deps import require_user

router = APIRouter(prefix="/api/plan-templates", tags=["plan-templates"])


@router.get("", response_model=PlanTemplatesOut, summary="读取预设学习计划模板")
def list_templates(
    user_id: str = Depends(require_user), db: Session = Depends(get_db)
):
    del user_id  # 模板列表对所有已识别用户一致；仍要求携带身份头
    counts = template_usage_counts(db)
    return PlanTemplatesOut(
        items=[
            PlanTemplateOut(
                id=item["id"],
                title=item["title"],
                category=item["category"],
                description=item["description"],
                recommended_weeks=item["recommended_weeks"],
                usage_count=counts.get(item["id"], 0),
            )
            for item in list_plan_templates()
        ]
    )