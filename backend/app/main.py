import sys

from fastapi import FastAPI

from app.core import health
from app.core.config import ConfigError, Settings, load_settings
from app.core.database import make_engine


def create_app(settings: Settings) -> FastAPI:
    docs = settings.docs_enabled
    app = FastAPI(
        title="Rukhsaty API",
        docs_url="/docs" if docs else None,
        redoc_url="/redoc" if docs else None,
        openapi_url="/openapi.json" if docs else None,
    )
    app.state.settings = settings
    app.state.engine = make_engine(settings.database_url)
    app.include_router(health.router)
    return app


try:
    _settings = load_settings()
except ConfigError as error:
    sys.exit(f"Configuration error: {error}")

app = create_app(_settings)
