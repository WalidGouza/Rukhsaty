from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import make_settings


def test_health_ok_when_database_reachable(test_database_url):
    client = TestClient(create_app(make_settings(database_url=test_database_url)))
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"api": "ok", "database": "ok"}
