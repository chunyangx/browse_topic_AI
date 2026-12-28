import asyncio

from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient

from demo import main


def test_search_does_not_create_saved_history():
    with TestClient(main.app) as client:
        assert "Local demo" in client.get("/").text
        assert client.get("/api/news", params={"q": "   "}).status_code == 422
        assert client.get("/api/news", params={"q": "unmatched"}).json() == {"articles": []}

        articles = client.get("/api/news", params={"q": "rail"}).json()["articles"]
        assert [article["id"] for article in articles] == ["rail", "consultation"]
        assert articles[0]["published_at"] > articles[1]["published_at"]
        assert all(article["search_state"] is None and "analysis" not in article for article in articles)
        assert client.get("/api/analyses").json() == {"analyses": []}


def test_analysis_failure_retry_and_reuse(monkeypatch):
    monkeypatch.setattr(main, "analyses", {})
    monkeypatch.setattr(main, "scenario", "analysis-error")

    async def verify():
        async with AsyncClient(transport=ASGITransport(app=main.app), base_url="http://demo") as client:
            body = {"article_id": "rail"}
            failed = await client.post("/api/analyses", json=body)
            assert failed.status_code == 503
            assert (await client.get("/api/analyses")).json() == {"analyses": []}

            creation = asyncio.create_task(client.post("/api/analyses", json=body))
            await asyncio.sleep(0)
            existing = await client.post("/api/analyses", json=body)
            assert existing.status_code == 202
            location = f"/api/analyses/{existing.json()['id']}"
            assert (await client.get(location)).json()["status"] == "processing"

            completed = await creation
            assert completed.status_code == 201
            record = completed.json()
            assert set(record["perspectives"]) == {"public_perception", "article_tone", "business_impact"}
            repeated = await client.post("/api/analyses", json=body)
            assert repeated.status_code == 200
            assert repeated.json() == (await client.get(location)).json() == record
            assert (await client.get("/api/analyses")).json()["analyses"] == [record]
            articles = (await client.get("/api/news", params={"q": "rail"})).json()["articles"]
            assert articles[0]["search_state"] == {"id": record["id"], "status": "completed"}

    asyncio.run(verify())
