"""数据库：引擎、会话、建表。第一版不用迁移工具，create_all 足够。"""

from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings


def database_url(value: str):
    url = make_url(value)
    if url.drivername in {"postgres", "postgresql"}:
        return url.set(drivername="postgresql+psycopg")
    return url


url = database_url(settings.database_url)
sqlite = url.get_backend_name() == "sqlite"
engine = create_engine(
    url,
    connect_args={"check_same_thread": False} if sqlite else {},
    pool_pre_ping=not sqlite,
)

if sqlite:

    @event.listens_for(engine, "connect")
    def _foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    from . import models  # noqa: F401  确保模型已注册

    Base.metadata.create_all(engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
