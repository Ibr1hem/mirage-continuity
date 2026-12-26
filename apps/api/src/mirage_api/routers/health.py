"""Health endpoint (spec section 36)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from mirage.config.settings import MirageSettings
from mirage_api.dependencies import get_settings

router = APIRouter(prefix="/api/v1", tags=["health"])


@router.get("/health")
def health(settings: MirageSettings = Depends(get_settings)) -> dict[str, str]:
    return {"status": "ok", "env": settings.mirage_env}
