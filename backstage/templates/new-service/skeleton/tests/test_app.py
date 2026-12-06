from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_index():
    assert client.get("/").status_code == 200


def test_health():
    assert client.get("/healthz").json() == {"status": "ok"}


def test_metrics_exposed():
    client.get("/")
    body = client.get("/metrics").text
    assert "http_requests_total" in body
