import os
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _import_app(**env_overrides):
    env = {k: v for k, v in os.environ.items() if k not in ("APP_ENV", "DATABASE_URL")}
    env.update(env_overrides)
    return subprocess.run(
        [sys.executable, "-c", "import app.main"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_startup_exits_with_clear_error_on_invalid_app_env():
    result = _import_app(APP_ENV="staging", DATABASE_URL="postgresql+psycopg://u:p@h/db")
    assert result.returncode != 0
    assert "APP_ENV must be one of dev, test, prod (got 'staging')" in result.stderr
    assert "Traceback" not in result.stderr


def test_startup_exits_with_clear_error_on_missing_app_env():
    result = _import_app(DATABASE_URL="postgresql+psycopg://u:p@h/db")
    assert result.returncode != 0
    assert "APP_ENV must be one of dev, test, prod" in result.stderr
