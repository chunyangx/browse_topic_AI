from contextlib import asynccontextmanager
from os import getenv
from pathlib import Path

from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError


ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_dotenv(ROOT / ".env")
    app.state.database = None
    try:
        url = make_url(getenv("DATABASE_URL", ""))
        if url.get_backend_name() in {"postgres", "postgresql"}:
            app.state.database = create_engine(
                url.set(drivername="postgresql+psycopg"),
                connect_args={"connect_timeout": 3},
                pool_pre_ping=True,
                pool_timeout=3,
            )
    except (SQLAlchemyError, ValueError):
        # Do not log a malformed URL: it may contain a password.
        pass
    try:
        yield
    finally:
        if app.state.database is not None:
            app.state.database.dispose()


router = APIRouter()


@router.get("/", include_in_schema=False)
def home(request: Request):
    if request.app.state.demo:
        html = (FRONTEND / "index.html").read_text(encoding="utf-8")
        return HTMLResponse(html.replace("<!-- demo-notice -->", (
            '<p class="demo-notice">Local demo · Fictional articles and simulated analysis. '
            'History resets when the server restarts.</p>'
        )))
    return FileResponse(FRONTEND / "index.html")


@router.get("/api/health", responses={503: {"description": "PostgreSQL unavailable"}})
def health(request: Request):
    database = request.app.state.database
    if database is not None:
        try:
            with database.connect() as connection:
                connection.execute(text("SELECT 1"))
            return {"status": "ok", "postgresql": "reachable"}
        except SQLAlchemyError:
            pass
    return JSONResponse(
        status_code=503,
        content={"status": "unavailable", "postgresql": "unavailable"},
    )


def create_app(*, demo=False):
    app = FastAPI(lifespan=lifespan)
    app.state.demo = demo
    app.mount("/static", StaticFiles(directory=FRONTEND / "static"), name="static")
    app.include_router(router)
    return app


app = create_app()
