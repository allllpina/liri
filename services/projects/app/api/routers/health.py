"""Liveness and readiness probes (Docker healthchecks, smoke test)."""

import logging

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.db.mongo import get_database

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Health"])


@router.get("/health")
async def health():
    """Liveness: the process is up. Deliberately checks no dependencies."""
    return {"status": "ok"}


@router.get("/ready")
async def ready(db=Depends(get_database)):
    """Readiness: the dependencies this service needs are reachable."""
    try:
        await db.command("ping")
    except Exception:
        # A probe must report failure, not crash: any error means "not ready".
        logger.warning("Readiness check failed: MongoDB is unreachable", exc_info=True)
        return JSONResponse(
            status_code=503,
            content={"status": "unavailable", "checks": {"mongo": "error"}},
        )
    return {"status": "ready", "checks": {"mongo": "ok"}}
