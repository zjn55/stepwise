"""离线创建演示项目，支持重复执行。请在 backend 目录运行。"""

import argparse
import asyncio
import os
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


async def seed(user_id: str) -> tuple[str, str]:
    from app.ai.service import (
        generate_skill_tree,
        generate_unit_lesson,
        generate_unit_plan,
    )
    from app.config import settings
    from app.db import SessionLocal, init_db
    from app.models import Course, Project, User
    from app.services.content import add_course, add_lesson

    if settings.ai_mode != "fake":
        raise RuntimeError("演示数据仅允许离线生成")
    init_db()
    title = "Linux 运维实习生（演示）"
    description = "负责 Linux 服务器日常维护、文件权限设置、进程管理和基础故障排查。"
    project_id = "proj_demo_" + sha256(user_id.encode()).hexdigest()[:24]
    with SessionLocal() as db:
        project = db.get(Project, project_id)
        if project:
            if project.user_id != user_id:
                raise RuntimeError("演示项目 ID 冲突")
            course = (
                db.query(Course)
                .filter_by(
                    project_id=project_id, course_version=1, skill_id="sk_permissions"
                )
                .one()
            )
            return project_id, course.id

    tree = await generate_skill_tree(description)
    skill = tree.find_skill("sk_permissions")
    if not skill:
        raise RuntimeError("离线样例缺少文件权限技能")
    plan = await generate_unit_plan(
        skill.id, skill.name, skill.description, description
    )
    docs = [
        await generate_unit_lesson(skill.id, unit, skill.name, description)
        for unit in plan.units
    ]

    with SessionLocal.begin() as db:
        if db.get(User, user_id) is None:
            db.add(User(id=user_id))
            db.flush()
        db.add(
            Project(
                id=project_id,
                user_id=user_id,
                job_title=title,
                job_description=description,
                file_ids="[]",
                skill_tree_parsed=tree.model_dump_json(),
                status="ready",
            )
        )
        db.flush()
        course = add_course(db, project_id, plan)
        for doc in docs:
            add_lesson(db, course.id, doc)
    return project_id, course.id


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--user-id", default="stepwise-demo", help="浏览器中 stepwise.userId 的值"
    )
    args = parser.parse_args()
    if not args.user_id.strip():
        parser.error("--user-id 不能为空")
    os.environ["AI_MODE"] = "fake"
    project_id, course_id = asyncio.run(seed(args.user_id))
    print(f"X-User-Id: {args.user_id}\n/projects/{project_id}\n/courses/{course_id}")
