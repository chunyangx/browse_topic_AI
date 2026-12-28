import asyncio
from datetime import timedelta

from starlette.concurrency import run_in_threadpool

from backend.services.contracts import AnalysisOutput, Article


PROVIDER_TIMEOUT_SECONDS = 30
CLAIM_LEASE = timedelta(seconds=60)


class AnalysisService:
    """Runs an injected async inference provider after the claim commits."""

    def __init__(self, repository, infer):
        self.repository = repository
        self.infer = infer

    async def analyse(self, article: Article):
        token = await run_in_threadpool(self.repository.claim, article, CLAIM_LEASE)
        written = False
        if token is not None:
            result = None
            try:
                raw_output = await asyncio.wait_for(self.infer(article), PROVIDER_TIMEOUT_SECONDS)
                result = AnalysisOutput.model_validate(raw_output)
            except Exception:
                # An inference/validation failure must not expose provider details or save output.
                pass
            written = await run_in_threadpool(
                self.repository.finish, article.id, token, result
            )
        record = await run_in_threadpool(self.repository.get, article.id)
        if record["status"] == "completed":
            return (201 if written else 200), record
        if record["status"] == "processing":
            return 202, record
        return 503, record
