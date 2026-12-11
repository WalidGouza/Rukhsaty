import sys

from fastapi import FastAPI

from app import models as _models  # noqa: F401  (registers every table before the first query)
from app.core import health
from app.core.config import ConfigError, Settings, load_settings
from app.core.database import make_engine
from app.core.errors import register_error_handlers
from app.core.mail import Mailer
from app.modules.accounts import router as accounts_router
from app.modules.auth import router as auth_router
from app.modules.auth.provider import SupabaseAuth
from app.modules.auth.rate_limit import RateLimiter
from app.modules.dashboard import router as dashboard_router
from app.modules.delegations import router as delegations_router
from app.modules.employees import router as employees_router
from app.modules.leave import router as leave_router
from app.modules.notifications import router as notifications_router
from app.modules.organizations import router as organizations_router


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
    app.state.auth_provider = SupabaseAuth(settings.auth_url, settings.auth_jwt_secret)
    app.state.login_limiter = RateLimiter()
    app.state.reset_limiter = RateLimiter(max_attempts=3, window_seconds=900)
    app.state.mailer = Mailer(settings)
    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(auth_router.router)
    app.include_router(accounts_router.router)
    app.include_router(employees_router.router)
    app.include_router(delegations_router.router)
    app.include_router(organizations_router.router)
    app.include_router(leave_router.router)
    app.include_router(notifications_router.router)
    app.include_router(dashboard_router.router)
    return app


try:
    _settings = load_settings()
except ConfigError as error:
    sys.exit(f"Configuration error: {error}")

app = create_app(_settings)
