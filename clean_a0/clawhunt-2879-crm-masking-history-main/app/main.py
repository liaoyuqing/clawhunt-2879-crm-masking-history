"""Application factory.

create_app resolves settings first, so a missing CRM_HISTORY_HMAC_KEY aborts
startup before any request can be served.
"""

from __future__ import annotations

from fastapi import FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import api, config

APP_TITLE = "CRM contact masking and change history"
APP_VERSION = "1.0.0"


def build_engine(database_url: str):
    kwargs = {"future": True, "pool_pre_ping": True}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    return create_engine(database_url, **kwargs)


def create_app(settings: config.Settings | None = None) -> FastAPI:
    resolved = settings if settings is not None else config.load_settings()
    engine = build_engine(resolved.database_url)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    app = FastAPI(title=APP_TITLE, version=APP_VERSION)
    app.state.settings = resolved
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.include_router(api.router)

    @app.get("/healthz", include_in_schema=False)
    def healthz() -> dict:
        return {
            "status": "ok",
            "history_key_configured": config.has_history_key(),
        }

    return app
