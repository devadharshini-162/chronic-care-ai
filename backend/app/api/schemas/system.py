from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Health check response schema."""

    status: str
    environment: str


class VersionResponse(BaseModel):
    """Version metadata response schema."""

    app_name: str
    app_version: str
    protocol_version: str
