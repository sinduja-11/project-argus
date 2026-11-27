"""Simple API-key authentication dependency for /api routes."""
import secrets
from fastapi import Header, HTTPException, status

from argus.config import settings


def require_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    authorization: str | None = Header(default=None),
) -> None:
    """
    Validate API key when ARGUS_API_KEY is configured.
    Accepts either `X-API-Key: <key>` or `Authorization: Bearer <key>`.
    If ARGUS_API_KEY is empty, authentication is skipped (local dev mode).
    """
    expected = settings.ARGUS_API_KEY
    if not expected:
        return

    provided = x_api_key
    if not provided and authorization and authorization.lower().startswith("bearer "):
        provided = authorization[7:].strip()

    if not provided or not secrets.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key.",
            headers={"WWW-Authenticate": "Bearer"},
        )
