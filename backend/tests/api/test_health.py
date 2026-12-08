from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import make_settings

UNREACHABLE_DB = "postgresql+psycopg://nobody:nothing@127.0.0.1:1/none"


def test_health_reports_database_down_with_503():
    client = TestClient(create_app(make_settings(app_env="test", database_url=UNREACHABLE_DB)))
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"api": "ok", "database": "down"}


def test_docs_enabled_in_dev():
    client = TestClient(create_app(make_settings(app_env="dev", database_url=UNREACHABLE_DB)))
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200


def test_docs_disabled_in_prod():
    client = TestClient(create_app(make_settings(app_env="prod", database_url=UNREACHABLE_DB)))
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404
    assert client.get("/openapi.json").status_code == 404
