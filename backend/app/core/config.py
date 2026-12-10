import os
from collections.abc import Mapping
from dataclasses import dataclass

APP_ENVS = ("dev", "test", "prod")
DEV_ONLY_SECRET_PREFIX = "dev-only"


class ConfigError(Exception):
    """Invalid or missing configuration. The app must not start."""


@dataclass(frozen=True)
class Settings:
    app_env: str
    database_url: str
    auth_url: str
    auth_jwt_secret: str
    # Where people open the app: emailed links point here
    app_url: str = "http://localhost:5173"
    # Outgoing email. The defaults reach Mailpit, the local test inbox (docker compose)
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    mail_from: str = "Rukhsaty <no-reply@rukhsaty.example>"

    @property
    def docs_enabled(self) -> bool:
        return self.app_env != "prod"

    @property
    def secure_cookies(self) -> bool:
        return self.app_env == "prod"


def _required(environ: Mapping[str, str], name: str) -> str:
    value = (environ.get(name) or "").strip()
    if not value:
        raise ConfigError(f"{name} is required")
    return value


def _optional(environ: Mapping[str, str]) -> dict:
    """The settings that have a dev default, when set."""
    names = ("APP_URL", "SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "MAIL_FROM")
    values: dict = {n.lower(): v for n in names if (v := (environ.get(n) or "").strip())}
    if "app_url" in values:
        values["app_url"] = values["app_url"].rstrip("/")
    if "smtp_port" in values:
        if not values["smtp_port"].isdigit():
            raise ConfigError("SMTP_PORT must be a number")
        values["smtp_port"] = int(values["smtp_port"])
    return values


def load_settings(environ: Mapping[str, str] = os.environ) -> Settings:
    raw_env = environ.get("APP_ENV")
    app_env = (raw_env or "").strip().lower()
    if app_env not in APP_ENVS:
        raise ConfigError(f"APP_ENV must be one of {', '.join(APP_ENVS)} (got {raw_env!r})")

    settings = Settings(
        app_env=app_env,
        database_url=_required(environ, "DATABASE_URL"),
        auth_url=_required(environ, "AUTH_URL").rstrip("/"),
        auth_jwt_secret=_required(environ, "AUTH_JWT_SECRET"),
        **_optional(environ),
    )
    if app_env == "prod":
        # Their dev defaults would email links that lead nowhere
        for name in ("APP_URL", "SMTP_HOST", "MAIL_FROM"):
            _required(environ, name)
    if len(settings.auth_jwt_secret) < 32:
        raise ConfigError("AUTH_JWT_SECRET must be at least 32 characters")
    if app_env == "prod" and settings.auth_jwt_secret.startswith(DEV_ONLY_SECRET_PREFIX):
        raise ConfigError("AUTH_JWT_SECRET is the dev-only default; set a real secret in prod")
    return settings
