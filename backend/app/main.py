import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.config import get_settings
from app.routers import climate, layers, market, projects, regions, reports, soundings, sources, stations, water

log = logging.getLogger("atlas")
settings = get_settings()


@asynccontextmanager
async def lifespan(_app):
    from app.bootstrap import seed_registry
    from app.db import SessionLocal, init_db
    init_db()
    with SessionLocal() as db:
        seed_registry(db)
    yield


app = FastAPI(title=f"{settings.brand_name} API", version="0.1.0", lifespan=lifespan,
              description="Atmospheric intelligence API. Every analytical response carries provenance.")
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"])
for r in (regions, climate, stations, soundings, layers, sources, projects, market, reports, water):
    app.include_router(r.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "brand": settings.brand_name}


@app.get("/api/config")
def config():
    return {"brand_name": settings.brand_name, "brand_org": settings.brand_org, "demo_states": settings.demo_states}
