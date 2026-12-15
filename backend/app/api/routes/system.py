from fastapi import APIRouter, Depends

from app.api.schemas.system import HealthResponse, VersionResponse
from app.core.config import Settings, get_settings

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return service health status."""
    return HealthResponse(status="ok", environment=settings.environment)


@router.get("/version", response_model=VersionResponse)
def version_info(settings: Settings = Depends(get_settings)) -> VersionResponse:
    """Return application and frozen protocol version metadata."""
    return VersionResponse(
        app_name=settings.app_name,
        app_version=settings.app_version,
        protocol_version=settings.protocol_version,
    )
