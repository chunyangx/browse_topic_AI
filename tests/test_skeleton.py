import os

import pytest
from fastapi.testclient import TestClient

from backend.main import app


def test_home_serves_static_assets(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")
    with TestClient(app) as client:
        home = client.get("/")
        assert home.status_code == 200
        assert "text/html" in home.headers["content-type"]
        for asset, media_type in [
            ("/static/styles.css", "text/css"),
            ("/static/workspace.js", "javascript"),
        ]:
            assert asset in home.text
            response = client.get(asset)
            assert response.status_code == 200
            assert media_type in response.headers["content-type"]


@pytest.mark.parametrize("database_url", [
    "",
    "postgresql://test:do-not-disclose@127.0.0.1:1/test",
])
def test_health_reports_unavailable_database(monkeypatch, database_url):
    monkeypatch.setenv("DATABASE_URL", database_url)
    with TestClient(app) as client:
        response = client.get("/api/health")
        assert response.status_code == 503
        assert response.json() == {"status": "unavailable", "postgresql": "unavailable"}


def test_health_queries_real_postgresql(monkeypatch):
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set TEST_DATABASE_URL to a real PostgreSQL database")
    monkeypatch.setenv("DATABASE_URL", database_url)
    with TestClient(app) as client:
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "postgresql": "reachable"}
