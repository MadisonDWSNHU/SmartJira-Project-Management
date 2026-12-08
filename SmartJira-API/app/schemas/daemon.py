"""
Schemas for daemon-related API responses.
"""
from pydantic import BaseModel


class DaemonConfigureResponse(BaseModel):
    """
    Response model for sync configuration creation.
    """
    detail: str
    responses: dict[str, object] | None = None
