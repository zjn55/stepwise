r"""真实模型模式下的端到端冒烟：HTTP 接口 → C 服务 → B generate_* → DeepSeek → parser/validators → C 落库。

只读/写独立的 sqlite 文件 ./e2e_smoke.db（跑完删除），不碰主库。
用法（需 backend/.env 已配置 AI_MODE=real 与 LLM_API_KEY）：
    .\.venv\Scripts\python.exe scripts\check_e2e_real.py
"""

import os
import pathlib
import sys

BACKEND = pathlib.Path(__file__).resolve().parents[1]
DB_FILE = BACKEND / "e2e_smoke.db"
os.environ["DATABASE_URL"] = f"sqlite:///{DB_FILE.as_posix()}"
os.environ["AI_MODE"] = "real"
sys.path.insert(0, str(BACKEND))

from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

JD = "负责 Linux 服务器日常维护、基础故障排查与 Shell 脚本自动化，需要熟悉文件权限与进程管理。"


def main() -> int:
    if DB_FILE.exists():
        DB_FILE.unlink()
    Base.metadata.create_all(engine)
    headers = {"X-User-Id": "smoke-user"}
    try:
        with TestClient(app) as c:
            r = c.post(
                "/api/projects",
                headers=headers,
                json={"jobTitle": "Linux 运维实习生", "jobDescription": JD},
            )
            print(f"① POST /api/projects -> {r.status_code}")
            if r.status_code != 201:
                print(r.text[:800])
                return 1
            project = r.json()
            skills = [
                n
                for cat in project["skillTree"]["nodes"]
                for n in cat["children"]
                if n["kind"] == "skill"
            ]
            print(
                f"   技能树: treeId={project['skillTree'].get('treeId')} 分类={len(project['skillTree']['nodes'])} 技能={len(skills)}"
            )
            print(f"   技能: {[s['name'] for s in skills]}")
            skill = skills[0]

            r = c.post(
                f"/api/projects/{project['id']}/skills/{skill['id']}/course",
                headers=headers,
                json={},
            )
            print(f"② POST .../skills/{skill['id']}/course -> {r.status_code}")
            if r.status_code != 201:
                print(r.text[:800])
                return 1
            course = r.json()
            print(
                f"   课程: id={course['id']} 版本={course['courseVersion']} 单元数={len(course['units'])}"
            )
            for u in course["units"]:
                print(
                    f"   - {u['unitId']} {u['title']} ({u.get('estimatedMinutes')} 分钟)"
                )
            unit_id = course["units"][0]["unitId"]

            r = c.post(
                f"/api/courses/{course['id']}/units/{unit_id}/lesson",
                headers=headers,
                json={},
            )
            print(f"③ POST .../units/{unit_id}/lesson -> {r.status_code}")
            if r.status_code != 200:
                print(r.text[:800])
                return 1
            lesson = r.json()
            for comp in lesson["components"]:
                extra = (
                    f" 题数={len(comp['questions'])} 及格线={comp.get('passScore')}"
                    if comp["type"] == "quiz"
                    else ""
                )
                print(
                    f"   - {comp['componentId']} [{comp['type']}] {comp['title']}{extra}"
                )
            raw = r.text
            leaked = "accepted_answers" in raw or "acceptedAnswers" in raw
            print(f"   答案是否泄漏到响应: {leaked}")
            print("端到端冒烟通过")
            return 0
    finally:
        engine.dispose()
        if DB_FILE.exists():
            DB_FILE.unlink()


if __name__ == "__main__":
    raise SystemExit(main())
