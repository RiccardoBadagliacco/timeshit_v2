from fastapi.testclient import TestClient

from app.main import create_app
from app.settings import ApiSettings


def test_health_returns_ok():
    client = TestClient(create_app(ApiSettings(_env_file=None, ENV="dev")))
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
