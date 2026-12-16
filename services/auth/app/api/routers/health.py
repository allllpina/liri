"""Liveness and readiness probes (Docker healthchecks, smoke test)."""

import logging

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Health"])


@router.get("/health")
async def health():
    """Liveness: the process is up. Deliberately checks no dependencies."""
    return {"status": "ok"}


@router.get("/ready")
async def ready(db: AsyncSession = Depends(get_db)):
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        logger.warning(
            "Readiness check failed: PostgreSQL is unreachable", exc_info=True
        )
        return JSONResponse(
            status_code=503,
            content={"status": "unavailable", "checks": {"postgres": "error"}},
        )
    return {"status": "ready", "checks": {"postgres": "ok"}}
