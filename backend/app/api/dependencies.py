"""Shared API dependencies."""

from __future__ import annotations

import secrets
from typing import Annotated

from fastapi import Header, HTTPException, status

from app.core.config import settings


async def require_data_admin(
    provided_key: Annotated[str | None, Header(alias="X-Data-Admin-Key")] = None,
) -> None:
    """Protect endpoints that mutate stored datasets or trigger OSM downloads."""
    expected_key = settings.DATA_ADMIN_API_KEY
    if not expected_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Data administration is disabled; configure DATA_ADMIN_API_KEY.",
        )
    if provided_key is None or not secrets.compare_digest(provided_key, expected_key):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="A valid X-Data-Admin-Key header is required.",
        )
