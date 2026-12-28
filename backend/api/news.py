from os import getenv
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, computed_field
from sqlalchemy.exc import SQLAlchemyError

from backend.db.analyses import AnalysisRepository
from backend.db.quota import GNEWS_DAILY_LIMIT, ProviderQuotaExceeded, reserve_provider_call
from backend.providers.gnews import NewsProviderError, search_news
from backend.services.contracts import Article


router = APIRouter()


class SearchState(BaseModel):
    id: str
    status: Literal["processing", "failed", "completed"]


class SearchArticle(Article):
    search_state: Optional[SearchState]

    @computed_field
    @property
    def id(self) -> str:
        return super().id


class SearchResponse(BaseModel):
    articles: list[SearchArticle]


@router.get("/api/news", response_model=SearchResponse)
def news(q: str, request: Request, response: Response):
    query = q.strip()
    if not 1 <= len(query) <= 120:
        raise HTTPException(422, "Enter a topic or keyword between 1 and 120 characters.")

    database = request.app.state.database
    api_key = getenv("GNEWS_API_KEY", "").strip()
    if database is None or not api_key:
        raise HTTPException(503, "News search is not configured.")

    try:
        if request.app.state.reviewer_access_required:
            with database.begin() as connection:
                reserve_provider_call(connection, "gnews", GNEWS_DAILY_LIMIT)
        articles = search_news(query, api_key)
        statuses = AnalysisRepository(database).statuses([article.id for article in articles]) if articles else {}
    except NewsProviderError as error:
        raise HTTPException(error.status_code, str(error)) from None
    except ProviderQuotaExceeded:
        raise HTTPException(429, "The demo's daily search limit has been reached. Try again after midnight UTC.") from None
    except SQLAlchemyError:
        raise HTTPException(503, "Could not read saved article status. Try again.") from None

    request.app.state.snapshots.remember(articles)
    response.headers["Cache-Control"] = "no-store"
    return {
        "articles": [
            {**article.model_dump(), "search_state": statuses.get(article.id)}
            for article in articles
        ]
    }
