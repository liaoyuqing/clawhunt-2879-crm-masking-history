"""Import target for the ASGI server: uvicorn app.asgi:app."""

from __future__ import annotations

from app.main import create_app

app = create_app()
