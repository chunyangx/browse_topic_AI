import asyncio
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text, update

from backend.api import news
from backend.db import analyses as analysis_db
from backend.db.analyses import AnalysisRepository
from backend.db.connection import open_database
from backend.db.quota import ProviderQuotaExceeded, reserve_provider_call
from backend.db.schema import analyses, metadata
from backend.main import create_app
from backend.services.analysis import AnalysisService
from backend.services.contracts import Article, article_identity


def article(url="https://example.com/news/rail"):
    return Article(
        title="Rail work begins",
        source="Example News",
        published_at=datetime.now(timezone.utc) - timedelta(days=45),
        excerpt="Work began on Monday.",
        url=url,
    )


def output():
    return {
        "summary": "Work on the railway began.",
        "perspectives": {
            "public_perception": {"label": "positive", "rationale": "Work is underway."},
            "article_tone": {"label": "neutral", "rationale": "The excerpt states a fact."},
            "business_impact": {
                "label": None, "target": None, "rationale": "No business is identified."
            },
        },
    }


@pytest.fixture
def database():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a real PostgreSQL database")
    schema = f"test_analyses_{uuid4().hex}"
    admin = open_database(url)
    with admin.begin() as connection:
        connection.execute(text(f"CREATE SCHEMA {schema}"))
    scoped_url = admin.url.update_query_dict({"options": f"-csearch_path={schema}"})
    try:
        yield scoped_url
    finally:
        with admin.begin() as connection:
            connection.execute(text(f"DROP SCHEMA {schema} CASCADE"))
        admin.dispose()


def test_url_identity_normalizes_without_merging_distinct_resources():
    assert article_identity("HTTPS://EXAMPLE.COM:443/news/rail#story") == article().id
    assert article_identity("https://example.com/news/rail?edition=2") != article().id


def test_quota_is_atomic_across_connections(database):
    engine = open_database(database)
    metadata.create_all(engine)

    def try_reserve(_):
        try:
            with engine.begin() as connection:
                reserve_provider_call(connection, "gnews", 3)
            return True
        except ProviderQuotaExceeded:
            return False

    with ThreadPoolExecutor(max_workers=6) as pool:
        assert sum(pool.map(try_reserve, range(8))) == 3
    engine.dispose()


def test_protected_api_limits_provider_calls_but_keeps_reuse_available(database, monkeypatch):
    engine = open_database(database)
    metadata.create_all(engine)
    engine.dispose()
    monkeypatch.setenv("DATABASE_URL", database.render_as_string(hide_password=False))
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_ID", "test")
    monkeypatch.setenv("REVIEWER_USERNAME", "reviewer")
    monkeypatch.setenv("REVIEWER_PASSWORD", "test-password")
    monkeypatch.setenv("GNEWS_API_KEY", "unused-test-key")
    monkeypatch.setattr(news, "GNEWS_DAILY_LIMIT", 1)
    monkeypatch.setattr(analysis_db, "OPENAI_DAILY_LIMIT", 1)
    first = article()
    second = article("https://example.com/news/other")
    searches = []
    inferences = []

    def search(query, _key):
        searches.append(query)
        return [first, second]

    async def infer(snapshot):
        inferences.append(snapshot.id)
        return output()

    monkeypatch.setattr(news, "search_news", search)
    auth = ("reviewer", "test-password")
    with TestClient(create_app(infer=infer)) as client:
        client.auth = auth
        assert client.get("/api/news?q=").status_code == 422
        assert client.get("/api/news?q=rail").status_code == 200
        assert client.post("/api/analyses", json={"article_id": first.id}).status_code == 201
        assert client.post("/api/analyses", json={"article_id": second.id}).status_code == 429
        assert client.get(f"/api/analyses/{second.id}").status_code == 404

    with TestClient(create_app(infer=infer)) as restarted:
        restarted.auth = auth
        assert restarted.get("/api/news?q=rail").status_code == 429
        assert restarted.get(f"/api/analyses/{first.id}").status_code == 200
        assert restarted.post("/api/analyses", json={"article_id": first.id}).status_code == 200
    assert searches == ["rail"]
    assert inferences == [first.id]
    assert article_identity("https://example.com/News/rail") != article().id


def test_analysis_request_retries_durable_snapshot_and_reuses_after_restart(database, monkeypatch):
    engine = open_database(database)
    metadata.create_all(engine)
    repository = AnalysisRepository(engine)
    original = article()
    token = repository.claim(original, timedelta(seconds=60))
    assert repository.finish(original.id, token)
    engine.dispose()
    monkeypatch.setenv("DATABASE_URL", database.render_as_string(hide_password=False))
    body = {"article_id": original.id}
    detail_path = f"/api/analyses/{original.id}"
    received = []

    async def infer(snapshot):
        received.append(snapshot)
        return output()

    with TestClient(create_app(infer=infer)) as client:
        assert client.app.state.snapshots.get(original.id) is None
        failed = client.get(detail_path)
        assert failed.status_code == 200
        assert failed.json()["status"] == "failed"
        assert received == []
        response = client.post("/api/analyses", json=body)
        assert response.status_code == 201
        completed = response.json()
        assert completed["article"]["excerpt"] == original.excerpt
    assert received == [original]

    with TestClient(create_app()) as restarted:
        retrieved = restarted.get(detail_path)
        assert retrieved.status_code == 200
        assert retrieved.json() == completed
        assert retrieved.headers["Cache-Control"] == "no-store"
        response = restarted.post("/api/analyses", json=body)
        assert response.status_code == 200
        assert response.json() == completed


def test_active_analysis_returns_202_on_post_and_is_read_only_on_get(database, monkeypatch):
    engine = open_database(database)
    metadata.create_all(engine)
    repository = AnalysisRepository(engine)
    selected = article()
    token = repository.claim(selected, timedelta(seconds=60))
    assert token is not None
    monkeypatch.setenv("DATABASE_URL", database.render_as_string(hide_password=False))

    async def unexpected_inference(_):
        pytest.fail("Reading or reusing an active claim must not start inference")

    with TestClient(create_app(infer=unexpected_inference)) as client:
        state = {"id": selected.id, "status": "processing"}
        submitted = client.post("/api/analyses", json={"article_id": selected.id})
        assert submitted.status_code == 202
        assert submitted.json() == state
        read = client.get(f"/api/analyses/{selected.id}")
        assert read.status_code == 200
        assert read.json() == state
        missing = str(uuid4())
        assert client.get(f"/api/analyses/{missing}").status_code == 404
        assert client.get("/api/analyses/not-a-uuid").status_code == 422
        assert repository.get(missing) is None
        assert repository.finish(selected.id, token, output())
        assert client.get(f"/api/analyses/{selected.id}").json()["status"] == "completed"
    engine.dispose()


def test_search_reads_existing_postgresql_status_without_creating_rows(database, monkeypatch):
    engine = open_database(database)
    repository = AnalysisRepository(engine)
    existing = article()
    unknown = article("https://example.com/news/unknown")
    metadata.create_all(engine)
    token = repository.claim(existing, timedelta(seconds=60))
    assert repository.finish(existing.id, token, output())
    monkeypatch.setenv("DATABASE_URL", database.render_as_string(hide_password=False))
    monkeypatch.setenv("GNEWS_API_KEY", "fixture-key")
    monkeypatch.setattr(news, "search_news", lambda query, key: [existing, unknown])

    try:
        with TestClient(create_app()) as client:
            response = client.get("/api/news", params={"q": "rail"})
            assert response.status_code == 200
            stored, unprocessed = response.json()["articles"]
            assert stored["search_state"] == {"id": existing.id, "status": "completed"}
            assert unprocessed["search_state"] is None
        with engine.connect() as connection:
            assert connection.execute(select(analyses.c.id)).scalars().all() == [existing.id]
    finally:
        engine.dispose()


def test_same_article_has_one_owner_other_articles_proceed_and_restart_reuses(database):
    engine = open_database(database)
    second_engine = open_database(database)
    metadata.create_all(engine)
    metadata.create_all(engine)
    first_repo = AnalysisRepository(engine)
    second_repo = AnalysisRepository(second_engine)
    first = article()
    alias = article("https://EXAMPLE.com:443/news/rail#story")
    other = article("https://example.com/news/bus")

    async def exercise():
        entered = asyncio.Event()
        release = asyncio.Event()
        calls = []

        async def infer(item):
            calls.append(item.id)
            if item.id == first.id:
                entered.set()
                await release.wait()
            return output()

        first_service = AnalysisService(first_repo, infer)
        second_service = AnalysisService(second_repo, infer)
        owner = asyncio.create_task(first_service.analyse(first))
        try:
            await asyncio.wait_for(entered.wait(), 5)
            code, record = await asyncio.wait_for(second_service.analyse(alias), 5)
            assert (code, record) == (202, {"id": first.id, "status": "processing"})
            assert second_repo.statuses([first.id, other.id]) == {first.id: record}
            assert (await asyncio.wait_for(second_service.analyse(other), 5))[0] == 201
        finally:
            release.set()
            code, record = await owner

        assert code == 201
        assert record["article"]["url"] == first.url
        engine.dispose()
        second_engine.dispose()
        restarted_engine = open_database(database)
        try:
            restarted = AnalysisService(AnalysisRepository(restarted_engine), infer)
            assert await restarted.analyse(alias) == (200, record)
            assert calls == [first.id, other.id]
            assert record["summary"] == output()["summary"]
            assert record["perspectives"] == output()["perspectives"]
            assert record["analysed_at"].tzinfo is not None
        finally:
            restarted_engine.dispose()

    try:
        asyncio.run(exercise())
    finally:
        engine.dispose()
        second_engine.dispose()


def test_uncommitted_write_does_not_block_reads_or_writes_to_another_row(database):
    first_engine = open_database(database)
    second_engine = open_database(database.update_query_dict({
        "options": database.query["options"] + " -clock_timeout=2s -cstatement_timeout=3s",
    }))
    first = article()
    other = article("https://example.com/news/bus")
    first_repo = AnalysisRepository(first_engine)
    second_repo = AnalysisRepository(second_engine)
    lease = timedelta(seconds=60)

    try:
        metadata.create_all(first_engine)
        first_token = first_repo.claim(first, lease)
        other_token = second_repo.claim(other, lease)
        assert second_repo.finish(other.id, other_token)

        with first_engine.begin() as connection:
            # Hold PostgreSQL's write lock on the first row until all other-row checks finish.
            locked_id = connection.execute(
                update(analyses)
                .where(analyses.c.id == first.id)
                .values(updated_at=datetime.now(timezone.utc))
                .returning(analyses.c.id)
            ).scalar_one()
            assert locked_id == first.id

            assert second_repo.get(other.id)["status"] == "failed"
            assert second_repo.statuses([other.id])[other.id]["status"] == "failed"
            retry_token = second_repo.claim(other, lease)
            assert retry_token and retry_token != other_token
            assert second_repo.finish(other.id, retry_token, output())
            assert second_repo.get(other.id)["status"] == "completed"

        assert first_repo.get(first.id)["status"] == "processing"
        assert first_repo.finish(first.id, first_token, output())
    finally:
        first_engine.dispose()
        second_engine.dispose()


@pytest.mark.parametrize("failure", ["provider", "invalid", "timeout"])
def test_failure_is_not_completed_and_can_retry(database, failure, monkeypatch):
    engine = open_database(database)
    metadata.create_all(engine)
    repository = AnalysisRepository(engine)
    item = article()
    monkeypatch.setattr("backend.services.analysis.PROVIDER_TIMEOUT_SECONDS", 0.05)

    async def fail(_article):
        if failure == "provider":
            raise RuntimeError("private provider details")
        if failure == "timeout":
            await asyncio.sleep(30)
        invalid = output()
        invalid["perspectives"]["business_impact"]["label"] = "positive"
        return invalid

    async def succeed(_article):
        return output()

    try:
        code, failed = asyncio.run(AnalysisService(repository, fail).analyse(item))
        assert code == 503
        assert failed == repository.get(item.id)
        assert set(failed) == {"id", "status", "message"}
        assert failed["status"] == "failed"
        assert "private provider details" not in failed["message"]
        code, completed = asyncio.run(AnalysisService(repository, succeed).analyse(item))
        assert code == 201
        assert completed["id"] == item.id
        assert completed["status"] == "completed"
    finally:
        engine.dispose()


def test_expired_owner_cannot_finish_or_overwrite_retry(database):
    engine = open_database(database)
    metadata.create_all(engine)
    repository = AnalysisRepository(engine)
    item = article()
    try:
        expired = repository.claim(item, timedelta(seconds=-1))
        assert expired
        assert repository.get(item.id)["status"] == "failed"
        assert not repository.finish(item.id, expired, output())
        current = repository.claim(item, timedelta(seconds=60))
        assert current and current != expired
        assert not repository.finish(item.id, expired)
        assert repository.finish(item.id, current, output())
        assert not repository.finish(item.id, expired, output())
        assert repository.get(item.id)["status"] == "completed"
    finally:
        engine.dispose()
