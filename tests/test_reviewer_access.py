import pytest
from fastapi.testclient import TestClient

from backend.main import create_app


@pytest.fixture(autouse=True)
def railway_environment(monkeypatch):
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_ID", "test-environment")
    for name in ("REVIEWER_USERNAME", "REVIEWER_PASSWORD", "DATABASE_URL",
                 "OPENAI_API_KEY", "GNEWS_API_KEY"):
        monkeypatch.setenv(name, "")


@pytest.mark.parametrize("username,password", [
    ("", ""), ("reviewer", ""), ("", "test-password"),
    ("reviewer", " "), ("invalid:name", "test-password"),
])
def test_railway_fails_closed_with_incomplete_or_invalid_credentials(monkeypatch, username, password):
    monkeypatch.setenv("REVIEWER_USERNAME", username)
    monkeypatch.setenv("REVIEWER_PASSWORD", password)
    with TestClient(create_app()) as client:
        for path in ("/", "/api/news?q=energy", "/docs"):
            response = client.get(path)
            assert response.status_code == 503
            assert response.json() == {"detail": "Reviewer access is not configured."}
        assert client.get("/api/health").json()["postgresql"] == "unavailable"


def test_reviewer_gate_covers_ui_assets_and_api(monkeypatch):
    monkeypatch.setenv("REVIEWER_USERNAME", "reviewer")
    monkeypatch.setenv("REVIEWER_PASSWORD", "test-password")
    with TestClient(create_app()) as client:
        for method, path in (
            ("GET", "/"), ("GET", "/static/workspace.js"), ("GET", "/docs"),
            ("GET", "/openapi.json"), ("GET", "/api/news?q=energy"),
            ("POST", "/api/analyses"), ("GET", "/api/analyses/invalid-id"),
            ("GET", "/api/health/"), ("POST", "/api/health"),
        ):
            response = client.request(method, path)
            assert response.status_code == 401
            assert response.headers["www-authenticate"].startswith("Basic ")
            assert response.headers["cache-control"] == "no-store"

        assert client.get("/", auth=("reviewer", "wrong")).status_code == 401
        assert client.get("/", headers={"Authorization": "Basic !!!"}).status_code == 401

        auth = ("reviewer", "test-password")
        for path in ("/", "/static/workspace.js", "/openapi.json"):
            response = client.get(path, auth=auth)
            assert response.status_code == 200
            assert response.headers["cache-control"] == "no-store"
        # Validation runs after authentication, without any provider requests.
        assert client.get("/api/news?q=", auth=auth).status_code == 422
        assert client.post("/api/analyses", json={}, auth=auth).status_code == 422
        assert client.get("/api/analyses/invalid-id", auth=auth).status_code == 422
        assert client.get("/api/health").json()["postgresql"] == "unavailable"


def test_local_can_opt_in_and_demo_stays_open(monkeypatch):
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_ID", "")
    monkeypatch.setenv("REVIEWER_USERNAME", "reviewer")
    monkeypatch.setenv("REVIEWER_PASSWORD", "test-password")
    with TestClient(create_app()) as client:
        assert client.get("/").status_code == 401
    with TestClient(create_app(demo=True)) as client:
        assert client.get("/").status_code == 200
