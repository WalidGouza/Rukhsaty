import os
from collections.abc import Mapping
from dataclasses import dataclass

APP_ENVS = ("dev", "test", "prod")


class ConfigError(Exception):
    """Invalid or missing configuration. The app must not start."""


@dataclass(frozen=True)
class Settings:
    app_env: str
    database_url: str

    @property
    def docs_enabled(self) -> bool:
        return self.app_env != "prod"


def load_settings(environ: Mapping[str, str] = os.environ) -> Settings:
    raw_env = environ.get("APP_ENV")
    app_env = (raw_env or "").strip().lower()
    if app_env not in APP_ENVS:
        raise ConfigError(f"APP_ENV must be one of {', '.join(APP_ENVS)} (got {raw_env!r})")

    database_url = (environ.get("DATABASE_URL") or "").strip()
    if not database_url:
        raise ConfigError("DATABASE_URL is required")

    return Settings(app_env=app_env, database_url=database_url)
