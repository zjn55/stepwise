"""项目创建（统一学习输入）、历史列表与技能树读取。"""

import json
from hashlib import sha256

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..ai.service import generate_skill_tree
from ..db import get_db
from ..errors import ApiError, not_found
from ..models import Project, now
from ..schemas import CreateProjectIn, ProjectDeleteOut, ProjectOut
from ..services.analytics import record_event, track_goal
from ..services.files import (
    attachments_from_files,
    get_user_files,
)
from ..services.locks import generation
from ..services.plan_templates import get_plan_template
from ..services.readers import project_out
from ..services.recycling import ensure_project_lifecycle, touch_project
from ..services.utils import new_id
from .deps import require_user

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.post(
    "",
    response_model=ProjectOut,
    status_code=201,
    summary="根据一段话（可选附件或预设模板）生成学习目标与技能树",
)
async def create_project(
    body: CreateProjectIn,
    user_id: str = Depends(require_user),
    db: Session = Depends(get_db),
):
    fingerprint = sha256(body.model_dump_json().encode()).hexdigest()
    async with generation(f"project:{user_id}:{fingerprint}"):
        return await _create_project(db, user_id, body)


async def _create_project(db: Session, user_id: str, body: CreateProjectIn):
    template = None
    if body.template_id:
        template = get_plan_template(body.template_id)
        if template is None:
            raise ApiError(
                "VALIDATION_FAILED",
                422,
                "预设学习计划不存在",
                {"reason": "TEMPLATE_NOT_FOUND"},
            )

    if template is not None:
        effective_input = template["prompt"]
        if body.user_input:
            effective_input = f"{effective_input}\n\n用户补充说明：\n{body.user_input}"
    elif body.user_input:
        effective_input = body.user_input
    else:
        raise ApiError(
            "VALIDATION_FAILED",
            422,
            "请输入你想学的内容，或选择一个预设学习计划",
            {"reason": "INPUT_REQUIRED"},
        )

    files = get_user_files(db, user_id, body.file_ids)

    # 结束只读事务再 await AI，避免慢请求占用数据库连接。
    db.commit()
    attachments = attachments_from_files(files)
    doc = await generate_skill_tree(effective_input, attachments)

    title = (doc.title or "").strip()[:80] or effective_input[:80]
    project = Project(
        id=new_id("proj"),
        user_id=user_id,
        job_title=title,
        job_description=effective_input,
        file_ids=json.dumps([f.id for f in files], ensure_ascii=False),
        skill_tree_parsed=doc.model_dump_json(),
        status="ready",
    )
    db.add(project)
    touch_project(db, project)
    detail = {"templateId": body.template_id} if body.template_id else {}
    record_event(db, user_id, "project_created", project.id, title, detail)
    track_goal(
        db,
        template["title"] if template is not None else title,
        template_id=body.template_id,
    )
    db.commit()
    db.refresh(project)
    return project_out(db, project)


@router.get(
    "",
    response_model=list[ProjectOut],
    summary="按创建时间倒序读取我的项目（不含已归档）",
)
def list_projects(user_id: str = Depends(require_user), db: Session = Depends(get_db)):
    projects = (
        db.query(Project)
        .filter(Project.user_id == user_id, Project.archived_at.is_(None))
        .order_by(Project.created_at.desc(), Project.id.desc())
        .all()
    )
    for project in projects:
        ensure_project_lifecycle(db, project)
    db.commit()
    return [project_out(db, project) for project in projects]


@router.get(
    "/{project_id}", response_model=ProjectOut, summary="读取项目与已保存技能树"
)
def get_project(
    project_id: str, user_id: str = Depends(require_user), db: Session = Depends(get_db)
):
    project = db.get(Project, project_id)
    if project is None or project.user_id != user_id or project.archived_at:
        raise not_found("项目")
    touch_project(db, project, commit=True)
    return project_out(db, project)


@router.delete(
    "/{project_id}",
    response_model=ProjectDeleteOut,
    summary="删除学习路径（软删除归档）",
)
def delete_project(
    project_id: str, user_id: str = Depends(require_user), db: Session = Depends(get_db)
):
    project = db.get(Project, project_id)
    if project is None or project.user_id != user_id or project.archived_at:
        raise not_found("项目")
    project.archived_at = now()
    db.commit()
    return ProjectDeleteOut(ok=True, project_id=project.id)


@router.post(
    "/{project_id}/restore", response_model=ProjectOut, summary="恢复已归档的学习路径"
)
def restore_project(
    project_id: str, user_id: str = Depends(require_user), db: Session = Depends(get_db)
):
    project = db.get(Project, project_id)
    if project is None or project.user_id != user_id or not project.archived_at:
        raise not_found("已归档项目")
    project.archived_at = None
    touch_project(db, project, commit=True)
    return project_out(db, project)
