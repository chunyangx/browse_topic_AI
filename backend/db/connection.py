from sqlalchemy import create_engine
from sqlalchemy.engine import make_url


def open_database(database_url: str):
    url = make_url(database_url)
    if url.get_backend_name() not in {"postgres", "postgresql"}:
        raise ValueError("A PostgreSQL DATABASE_URL is required.")
    return create_engine(
        url.set(drivername="postgresql+psycopg"),
        connect_args={"connect_timeout": 3},
        pool_pre_ping=True,
        pool_timeout=3,
        hide_parameters=True,
    )
