from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_health_ok_when_database_reachable(test_database_url):
    client = TestClient(create_app(Settings(app_env="test", database_url=test_database_url)))
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"api": "ok", "database": "ok"}
