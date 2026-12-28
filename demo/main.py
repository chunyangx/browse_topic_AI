"""Opt-in local HTTP demo. The Railway entry point never imports these fixtures."""

from asyncio import sleep
from datetime import datetime, timedelta, timezone
from os import getenv

from fastapi import HTTPException, Query, Response
from pydantic import BaseModel, Field

from backend.main import create_app
from demo.fixtures import records


class AnalysisRequest(BaseModel):
    article_id: str = Field(min_length=1, max_length=256)


app = create_app(demo=True)
fixtures = records()
scenario = getenv("DEMO_SCENARIO", "normal")
analyses = {}
if scenario == "archive":
    analyses["archive"] = {
        "id": "archive",
        "status": "completed",
        "analysed_at": datetime.now(timezone.utc) - timedelta(days=40),
        **fixtures["archive"],
    }


@app.get("/api/news")
async def search(response: Response, q: str = Query(min_length=1, max_length=120)):
    response.headers["Cache-Control"] = "no-store"
    query = q.strip().casefold()
    if not query:
        raise HTTPException(422, "Enter a topic or keyword.")
    await sleep(0.35)
    if scenario == "search-error":
        raise HTTPException(503, "News search is temporarily unavailable.")
    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    articles = []
    for fixture in fixtures.values():
        article = fixture["article"]
        if article["published_at"] < cutoff:
            continue
        if query not in f"{article['title']} {article['excerpt']}".casefold():
            continue
        analysis = analyses.get(article["id"])
        articles.append({
            **article,
            "search_state": {"id": analysis["id"], "status": analysis["status"]} if analysis else None,
        })
    return {"articles": sorted(articles, key=lambda a: a["published_at"], reverse=True)}


@app.get("/api/analyses")
async def saved(response: Response):
    response.headers["Cache-Control"] = "no-store"
    await sleep(0.25)
    completed = [record for record in analyses.values() if record["status"] == "completed"]
    return {"analyses": sorted(completed, key=lambda record: record["analysed_at"], reverse=True)}


@app.get("/api/analyses/{analysis_id}")
async def detail(analysis_id: str, response: Response):
    response.headers["Cache-Control"] = "no-store"
    if analysis_id not in analyses:
        raise HTTPException(404, "Analysis not found.")
    return analyses[analysis_id]


@app.post("/api/analyses", status_code=201)
async def analyse(body: AnalysisRequest, response: Response):
    article_id = body.article_id
    if article_id not in fixtures:
        raise HTTPException(404, "Article not found.")
    previous = analyses.get(article_id)
    if previous and previous["status"] in {"completed", "processing"}:
        response.status_code = 200 if previous["status"] == "completed" else 202
        return previous

    analyses[article_id] = {"id": article_id, "status": "processing"}
    await sleep(0.8)
    if scenario == "analysis-error" and previous is None:
        analyses[article_id] = {
            "id": article_id, "status": "failed", "message": "Analysis temporarily failed. Try again."
        }
        raise HTTPException(503, analyses[article_id]["message"])
    result = {
        "id": article_id,
        "status": "completed",
        "analysed_at": datetime.now(timezone.utc),
        **fixtures[article_id],
    }
    analyses[article_id] = result
    return result
