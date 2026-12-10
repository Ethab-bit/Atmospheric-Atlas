import os

import pytest

# Tests that need PostGIS use ATLAS_DATABASE_URL (default: local docker compose db).
os.environ.setdefault("ATLAS_DATABASE_URL", "postgresql+psycopg://atlas:atlas@localhost:5432/atlas")


def db_available() -> bool:
    try:
        from sqlalchemy import text

        from app.db import engine
        with engine.connect() as c:
            c.execute(text("select 1"))
        return True
    except Exception:
        return False


requires_db = pytest.mark.skipif(not db_available(), reason="PostGIS not reachable")
