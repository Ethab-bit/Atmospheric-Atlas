"""Small on-disk cache for remote data.

Tabular data is stored as Parquet with a JSON sidecar holding provenance (URL, retrieval
time, sha256 of the raw payload, dataset version). Raw binaries (zip/tif) are stored as-is.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pandas as pd

from app.config import get_settings


def _safe(key: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", key)


def cache_path(namespace: str, key: str, suffix: str) -> Path:
    d = get_settings().cache_dir / namespace
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{_safe(key)}{suffix}"


def is_fresh(path: Path, ttl_hours: float | None) -> bool:
    if not path.exists():
        return False
    if ttl_hours is None:
        return True
    return (time.time() - path.stat().st_mtime) < ttl_hours * 3600


def http_get(url: str, params: dict | None = None) -> httpx.Response:
    s = get_settings()
    with httpx.Client(timeout=s.http_timeout_s, follow_redirects=True,
                      headers={"User-Agent": s.http_user_agent}) as c:
        r = c.get(url, params=params)
        r.raise_for_status()
        return r


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def write_frame(namespace: str, key: str, df: pd.DataFrame, meta: dict) -> None:
    p = cache_path(namespace, key, ".parquet")
    df.to_parquet(p)
    meta = {**meta, "retrieved_at": meta.get("retrieved_at", now_utc()).isoformat()
            if isinstance(meta.get("retrieved_at"), datetime) else meta.get("retrieved_at")}
    p.with_suffix(".json").write_text(json.dumps(meta, indent=2, default=str))
    log_retrieval(namespace, key, {**meta, "retrieved_at": datetime.fromisoformat(meta["retrieved_at"])
                                   if isinstance(meta.get("retrieved_at"), str) else meta.get("retrieved_at")},
                  n_records=len(df), path=str(p))


def read_frame(namespace: str, key: str, ttl_hours: float | None) -> tuple[pd.DataFrame, dict] | None:
    p = cache_path(namespace, key, ".parquet")
    if not is_fresh(p, ttl_hours) or not p.with_suffix(".json").exists():
        return None
    meta = json.loads(p.with_suffix(".json").read_text())
    meta["retrieved_at"] = datetime.fromisoformat(meta["retrieved_at"])
    return pd.read_parquet(p), meta


def fetch_binary(namespace: str, key: str, url: str, ttl_hours: float | None, suffix: str) -> tuple[Path, dict]:
    p = cache_path(namespace, key, suffix)
    side = p.with_name(p.name + ".json")
    if is_fresh(p, ttl_hours) and side.exists():
        meta = json.loads(side.read_text())
        meta["retrieved_at"] = datetime.fromisoformat(meta["retrieved_at"])
        return p, meta
    r = http_get(url)
    p.write_bytes(r.content)
    meta = {"url": url, "retrieved_at": now_utc(), "sha256": sha256(r.content), "bytes": len(r.content)}
    side.write_text(json.dumps({**meta, "retrieved_at": meta["retrieved_at"].isoformat()}))
    log_retrieval(namespace, key, meta, path=str(p))
    return p, meta


NAMESPACE_SOURCE = {"nclimdiv": "noaa-nclimdiv", "prism": "prism-normals", "gsom": "noaa-ghcnd", "ghcnd": "noaa-ghcnd",
                    "igra": "noaa-igra2", "census": "census-cb"}


def log_retrieval(namespace: str, key: str, meta: dict, n_records: int = 0, path: str = "") -> None:
    """Append an upstream fetch to the dataset_retrievals provenance log (best effort)."""
    try:
        from app.db import SessionLocal
        from app.models import DatasetRetrieval
        with SessionLocal() as db:
            db.add(DatasetRetrieval(source_id=NAMESPACE_SOURCE.get(namespace, namespace), request_key=f"{namespace}/{key}",
                                    url=meta.get("url", ""), retrieved_at=meta.get("retrieved_at") or now_utc(),
                                    dataset_version=str(meta.get("dataset_version", "")),
                                    original_units=str(meta.get("original_units", "")), n_records=n_records,
                                    sha256=meta.get("sha256", ""), cache_path=path))
            db.commit()
    except Exception:  # logging must never break a data request
        pass
