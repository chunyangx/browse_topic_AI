from datetime import datetime, timedelta, timezone

import httpx
from pydantic import ValidationError

from backend.services.contracts import Article


SEARCH_URL = "https://gnews.io/api/v4/search"


class NewsProviderError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


def search_news(query: str, api_key: str):
    now = datetime.now(timezone.utc).replace(microsecond=0)
    cutoff = now - timedelta(days=30)
    try:
        response = httpx.get(
            SEARCH_URL,
            params={
                "q": query,
                "lang": "en",
                "max": 10,
                "from": cutoff.isoformat().replace("+00:00", "Z"),
                "to": now.isoformat().replace("+00:00", "Z"),
                "sortby": "publishedAt",
            },
            headers={"X-Api-Key": api_key},
            timeout=8.0,
        )
        if response.status_code in (403, 429):
            raise NewsProviderError(503, "News search is temporarily unavailable or has reached its provider limit.")
        response.raise_for_status()
        payload = response.json()
        rows = payload.get("articles") if isinstance(payload, dict) else None
        if not isinstance(rows, list):
            raise ValueError("Expected a list of articles")
    except httpx.TimeoutException:
        raise NewsProviderError(504, "News search timed out. Try again.") from None
    except (httpx.HTTPError, ValueError):
        raise NewsProviderError(502, "The news provider returned an unavailable or invalid response.") from None

    articles = []
    for row in rows:
        try:
            article = Article(
                title=row["title"],
                source=row["source"]["name"],
                published_at=row["publishedAt"],
                excerpt=row.get("content") or row.get("description") or "",
                url=row["url"],
            )
        except (KeyError, TypeError, ValidationError):
            continue
        articles.append(article)
    if rows and not articles:
        raise NewsProviderError(502, "The news provider returned no usable articles.")
    # Prefer the newest snapshot if the provider repeats the same publisher URL.
    ordered = sorted(articles, key=lambda article: article.published_at, reverse=True)
    unique = {}
    for article in ordered:
        if cutoff <= article.published_at <= now:
            unique.setdefault(article.id, article)
    return list(unique.values())
