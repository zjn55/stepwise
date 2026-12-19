"""FastAPI 入口。启动时自动建表（第一版不用迁移工具）。"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import (
    auth,
    courses,
    files,
    goals,
    plan_templates,
    profile,
    projects,
    review,
)
from .config import settings
from .db import init_db
from .errors import install_handlers


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="拾级 Stepwise API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

install_handlers(app)
app.include_router(auth.router)
app.include_router(files.router)
app.include_router(projects.router)
app.include_router(courses.router)
app.include_router(review.router)
app.include_router(plan_templates.router)
app.include_router(goals.router)
app.include_router(profile.router)


@app.get("/healthz", tags=["ops"], summary="健康检查")
def healthz():
    return {"status": "ok", "aiMode": settings.ai_mode}
