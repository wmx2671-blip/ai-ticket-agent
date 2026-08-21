"""ASGI entry point used by Uvicorn."""

from app.api import app

__all__ = ["app"]
