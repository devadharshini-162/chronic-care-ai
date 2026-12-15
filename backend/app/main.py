from fastapi import FastAPI

from app.api.routes.applicability import router as applicability_router
from app.api.routes.co_applicability import router as co_applicability_router
from app.api.routes.patients import router as patients_router
from app.api.routes.system import router as system_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
    )

    register_exception_handlers(app)
    app.include_router(system_router)
    app.include_router(patients_router, prefix=settings.api_prefix)
    app.include_router(applicability_router, prefix=settings.api_prefix)
    app.include_router(co_applicability_router, prefix=settings.api_prefix)
    return app


app = create_app()
