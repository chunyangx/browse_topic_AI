from sqlalchemy import Date, cast, func
from sqlalchemy.dialects.postgresql import insert

from backend.db.schema import provider_usage


GNEWS_DAILY_LIMIT = 80
OPENAI_DAILY_LIMIT = 30


class ProviderQuotaExceeded(Exception):
    pass


def reserve_provider_call(connection, provider, limit):
    """Reserve one UTC-day slot atomically before attempting a provider request."""
    day = cast(func.timezone("UTC", func.statement_timestamp()), Date)
    statement = insert(provider_usage).values(provider=provider, day=day, requests=1)
    statement = statement.on_conflict_do_update(
        index_elements=[provider_usage.c.provider, provider_usage.c.day],
        set_={"requests": provider_usage.c.requests + 1},
        where=provider_usage.c.requests < limit,
    ).returning(provider_usage.c.requests)
    if connection.execute(statement).scalar_one_or_none() is None:
        raise ProviderQuotaExceeded
