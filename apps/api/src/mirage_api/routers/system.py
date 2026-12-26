"""System status endpoints (spec section 36)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from mirage.config.settings import MirageSettings
from mirage.ports.model import ModelAdapter, ModelHealth
from mirage_api.dependencies import get_cloud_model, get_local_model, get_settings

router = APIRouter(prefix="/api/v1/system", tags=["system"])


@router.get("/models")
async def models(
    cloud_model: ModelAdapter = Depends(get_cloud_model),
    local_model: ModelAdapter = Depends(get_local_model),
) -> dict[str, ModelHealth]:
    return {"cloud": await cloud_model.health(), "local": await local_model.health()}


@router.get("/status")
def status(settings: MirageSettings = Depends(get_settings)) -> dict[str, object]:
    return {
        "env": settings.mirage_env,
        "dev_routes_enabled": settings.mirage_dev_routes and settings.is_development,
        "cloud_model": settings.mirage_cloud_model,
        "local_model": settings.mirage_local_model,
        "database_url": settings.mirage_database_url,
    }
