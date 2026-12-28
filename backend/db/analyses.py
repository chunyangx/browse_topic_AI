from datetime import timedelta
from uuid import uuid4

from sqlalchemy import case, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert

from backend.db.quota import OPENAI_DAILY_LIMIT, reserve_provider_call
from backend.db.schema import analyses
from backend.services.contracts import AnalysisOutput, Article


FAILED_MESSAGE = "Analysis temporarily failed. Try again."


def visible_status():
    return case(
        (analyses.c.lease_until <= func.clock_timestamp(), "failed"),
        else_=analyses.c.status,
    ).label("visible_status")


def analysis_record(row):
    record = {"id": row.id, "status": row.visible_status}
    if row.visible_status == "completed":
        record.update(article=row.article, analysed_at=row.analysed_at, **row.result)
    elif row.visible_status == "failed":
        record["message"] = FAILED_MESSAGE
    return record


class AnalysisRepository:
    def __init__(self, database, *, protect_quota=False):
        self.database = database
        self.protect_quota = protect_quota

    def get(self, analysis_id: str):
        row = self._get_row(analysis_id)
        return analysis_record(row) if row is not None else None

    def get_for_request(self, analysis_id: str):
        row = self._get_row(analysis_id)
        if row is None:
            return None, None
        retry_article = Article.model_validate(row.article) if row.visible_status == "failed" else None
        return analysis_record(row), retry_article

    def _get_row(self, analysis_id: str):
        with self.database.connect() as connection:
            return connection.execute(
                select(analyses, visible_status()).where(analyses.c.id == analysis_id)
            ).one_or_none()

    def statuses(self, article_ids):
        with self.database.connect() as connection:
            rows = connection.execute(
                select(analyses.c.id, visible_status()).where(analyses.c.id.in_(article_ids))
            ).all()
        return {row.id: {"id": row.id, "status": row.visible_status} for row in rows}

    def claim(self, article: Article, lease: timedelta):
        """Atomically insert or reclaim; return an ownership token only to the winner."""
        token = str(uuid4())
        values = {
            "article": {"id": article.id, **article.model_dump(mode="json")},
            "status": "processing",
            "claim_token": token,
            "lease_until": func.clock_timestamp() + lease,
            "updated_at": func.clock_timestamp(),
        }
        statement = insert(analyses).values(id=article.id, **values)
        statement = statement.on_conflict_do_update(
            index_elements=[analyses.c.id],
            set_=values,
            where=or_(
                analyses.c.status == "failed",
                analyses.c.lease_until <= func.clock_timestamp(),
            ),
        ).returning(analyses.c.claim_token)
        with self.database.begin() as connection:
            owner = connection.execute(statement).scalar_one_or_none()
            if owner is not None and self.protect_quota:
                # A full budget rolls back the claim; no provider call or stale lease.
                reserve_provider_call(connection, "openai", OPENAI_DAILY_LIMIT)
            return owner

    def finish(self, analysis_id: str, token: str, result=None):
        """Write only while the caller still owns the current, unexpired attempt."""
        if result is None:
            values = {"status": "failed", "result": None, "analysed_at": None}
        else:
            output = AnalysisOutput.model_validate(result)
            values = {
                "status": "completed",
                "result": output.model_dump(mode="json"),
                "analysed_at": func.clock_timestamp(),
            }
        statement = (
            update(analyses)
            .where(
                analyses.c.id == analysis_id,
                analyses.c.status == "processing",
                analyses.c.claim_token == token,
                analyses.c.lease_until > func.clock_timestamp(),
            )
            .values(**values, claim_token=None, lease_until=None, updated_at=func.clock_timestamp())
            .returning(analyses.c.id)
        )
        with self.database.begin() as connection:
            return connection.execute(statement).scalar_one_or_none() is not None
