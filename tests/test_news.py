from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.api.news import AnalysisRepository
from backend.main import create_app
from backend.providers import gnews
from backend.services.contracts import article_identity


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://unused@localhost/unused")
    monkeypatch.setenv("GNEWS_API_KEY", "fixture-key")
    with TestClient(create_app()) as client:
        yield client


def test_search_attaches_status_without_fetching_publisher(client, monkeypatch):
    now = datetime.now(timezone.utc)
    older_url = "https://example.com/older"
    older_id = article_identity(older_url)

    def provider(url, *, params, headers, timeout):
        assert url == "https://gnews.io/api/v4/search"
        assert params["q"] == "clean energy"
        assert params["sortby"] == "publishedAt"
        assert params["max"] == 10
        lower = datetime.fromisoformat(params["from"].replace("Z", "+00:00"))
        upper = datetime.fromisoformat(params["to"].replace("Z", "+00:00"))
        assert upper - lower == timedelta(days=30)
        assert abs(upper - now) < timedelta(seconds=5)
        assert headers == {"X-Api-Key": "fixture-key"}
        assert timeout == 8.0
        rows = [
            {"url": publisher, "title": "Title", "source": {"name": "Publisher"},
             "publishedAt": (now - timedelta(days=age)).isoformat(), "description": "Excerpt"}
            for publisher, age in [
                (older_url, 2), ("https://example.com/newer", 1),
                ("https://example.com/expired", 31), ("javascript:alert(1)", 1),
            ]
        ]
        return httpx.Response(200, json={"articles": rows}, request=httpx.Request("GET", url))

    def statuses(repository, ids):
        assert ids == [article_identity("https://example.com/newer"), older_id]
        return {older_id: {"id": older_id, "status": "completed"}}

    monkeypatch.setattr(gnews.httpx, "get", provider)
    monkeypatch.setattr(AnalysisRepository, "statuses", statuses)
    response = client.get("/api/news", params={"q": "  clean energy  "})
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    newer, older = response.json()["articles"]
    assert newer["id"] == article_identity("https://example.com/newer")
    assert newer["search_state"] is None
    assert older["url"] == older_url
    assert older["source"] == "Publisher"
    assert older["excerpt"] == "Excerpt"
    assert older["search_state"] == {"id": older_id, "status": "completed"}


@pytest.mark.parametrize("query", ["  ", "x" * 121])
def test_invalid_queries_do_not_call_provider(client, monkeypatch, query):
    def unexpected(*args, **kwargs):
        pytest.fail("Provider should not be called")

    monkeypatch.setattr(gnews.httpx, "get", unexpected)
    assert client.get("/api/news", params={"q": query}).status_code == 422


@pytest.mark.parametrize("provider_status, payload, expected", [
    (200, {"articles": []}, 200),
    (200, {"unexpected": []}, 502),
    (429, {"errors": ["fixture-key"]}, 503),
    (403, {"errors": ["fixture-key"]}, 503),
    (401, {"errors": ["fixture-key"]}, 502),
    (None, None, 504),
])
def test_provider_outcomes_are_safe_and_not_retried(client, monkeypatch, provider_status, payload, expected):
    calls = []

    def provider(url, **kwargs):
        calls.append(url)
        if provider_status is None:
            raise httpx.ReadTimeout("fixture-key")
        return httpx.Response(provider_status, json=payload, request=httpx.Request("GET", url))

    monkeypatch.setattr(gnews.httpx, "get", provider)
    response = client.get("/api/news", params={"q": "energy"})
    assert response.status_code == expected
    assert len(calls) == 1
    assert "fixture-key" not in response.text
    if expected == 200:
        assert response.json() == {"articles": []}
