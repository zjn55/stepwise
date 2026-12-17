"""项目相关接口：创建（生成技能树）、读取。"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..ai.service import generate_skill_tree
from ..db import get_db
from ..errors import not_found
from ..models import Project
from ..schemas import CreateProjectIn, ProjectOut
from ..services.readers import project_out
from ..services.utils import new_id
from .deps import require_user

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.post("", response_model=ProjectOut, status_code=201, summary="创建岗位项目并生成技能树")
async def create_project(body: CreateProjectIn, user_id: str = Depends(require_user),
                         db: Session = Depends(get_db)):
    doc = await generate_skill_tree(body.job_title, body.job_description)
    project = Project(
        id=new_id("proj"), user_id=user_id,
        job_title=body.job_title, job_description=body.job_description,
        skill_tree_parsed=doc.model_dump_json(), status="ready",
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project_out(project)


@router.get("/{project_id}", response_model=ProjectOut, summary="读取项目与已保存技能树")
def get_project(project_id: str, user_id: str = Depends(require_user),
                db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if project is None or project.user_id != user_id:
        raise not_found("项目")
    return project_out(project)
