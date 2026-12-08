from fastapi.testclient import TestClient

from app.main import app


def test_app_starts_and_serves_openapi():
    response = TestClient(app).get("/openapi.json")
    assert response.status_code == 200
    assert response.json()["info"]["title"] == "Rukhsaty API"
