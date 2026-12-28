from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from backend.db.analyses import AnalysisRepository
from backend.db.quota import ProviderQuotaExceeded
from backend.services.analysis import AnalysisService


router = APIRouter()


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    article_id: UUID


@router.post("/api/analyses", status_code=201, responses={
    200: {"description": "Existing completed analysis"},
    202: {"description": "Analysis in progress"},
})
async def request_analysis(body: AnalysisRequest, request: Request, response: Response):
    state = request.app.state
    if state.database is None:
        raise HTTPException(503, "Analysis storage is not available.")

    article_id = str(body.article_id)
    repository = AnalysisRepository(state.database, protect_quota=state.reviewer_access_required)
    response.headers["Cache-Control"] = "no-store"
    try:
        record, retry_article = await run_in_threadpool(repository.get_for_request, article_id)
        if record is not None and record["status"] in {"completed", "processing"}:
            response.status_code = 200 if record["status"] == "completed" else 202
            return record

        article = retry_article or state.snapshots.get(article_id)
        if article is None:
            raise HTTPException(404, "Article no longer available. Search again to refresh it.")
        if state.infer is None:
            raise HTTPException(503, "AI analysis is not configured.")

        status, record = await AnalysisService(repository, state.infer).analyse(article)
    except ProviderQuotaExceeded:
        raise HTTPException(429, "The demo's daily analysis limit has been reached. Try again after midnight UTC.") from None
    except SQLAlchemyError:
        raise HTTPException(503, "Could not access analysis storage. Try again.") from None
    if status == 503:
        raise HTTPException(status, record["message"])
    response.status_code = status
    return record


@router.get("/api/analyses/{analysis_id}", responses={
    404: {"description": "Analysis not found"},
    503: {"description": "Analysis storage unavailable"},
})
def read_analysis(analysis_id: UUID, request: Request, response: Response):
    database = request.app.state.database
    if database is None:
        raise HTTPException(503, "Analysis storage is not available.")
    try:
        record = AnalysisRepository(database).get(str(analysis_id))
    except SQLAlchemyError:
        raise HTTPException(503, "Could not access analysis storage. Try again.") from None
    if record is None:
        raise HTTPException(404, "Analysis not found.")
    response.headers["Cache-Control"] = "no-store"
    return record
