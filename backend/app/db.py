from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


engine = create_engine(get_settings().database_url, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create extensions and tables. Alembic migrations are planned (see ROADMAP.md)."""
    from app import models  # noqa: F401  (register models)

    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
    Base.metadata.create_all(engine)
    # Additive column changes until Alembic is introduced (ROADMAP Phase 2).
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE stations ADD COLUMN IF NOT EXISTS extra JSON DEFAULT '{}'::json"))
