from os import getenv
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import CheckConstraint, Column, Date, DateTime, Integer, MetaData, String, Table, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import SQLAlchemyError

from backend.db.connection import open_database


metadata = MetaData()
provider_usage = Table(
    "provider_usage",
    metadata,
    Column("provider", String(16), primary_key=True),
    Column("day", Date, primary_key=True),
    Column("requests", Integer, nullable=False),
)
analyses = Table(
    "analyses",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("article", JSONB, nullable=False),
    Column("status", String(10), nullable=False),
    Column("claim_token", String(36)),
    Column("lease_until", DateTime(timezone=True)),
    Column("result", JSONB(none_as_null=True)),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("analysed_at", DateTime(timezone=True)),
    CheckConstraint(
        """
        (status = 'processing' AND claim_token IS NOT NULL AND lease_until IS NOT NULL
            AND result IS NULL AND analysed_at IS NULL)
        OR (status = 'failed' AND claim_token IS NULL AND lease_until IS NULL
            AND result IS NULL AND analysed_at IS NULL)
        OR (status = 'completed' AND claim_token IS NULL AND lease_until IS NULL
            AND jsonb_typeof(result) = 'object' AND result IS NOT NULL AND analysed_at IS NOT NULL)
        """,
        name="analysis_state_consistency",
    ),
)


def main():
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    try:
        database = open_database(getenv("DATABASE_URL", ""))
        try:
            metadata.create_all(database)
        finally:
            database.dispose()
    except (SQLAlchemyError, ValueError):
        raise SystemExit("PostgreSQL schema setup failed. Check DATABASE_URL and database permissions.") from None
    print("PostgreSQL schema is ready.")


if __name__ == "__main__":
    main()
