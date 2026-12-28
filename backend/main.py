from contextlib import asynccontextmanager
from os import getenv
from pathlib import Path

from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from openai import AsyncOpenAI
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.access import reviewer_access
from backend.api.analyses import router as analyses_router
from backend.api.news import router as news_router
from backend.db.connection import open_database
from backend.providers.openai_analysis import DEFAULT_MODEL, OpenAIAnalysis
from backend.services.analysis import PROVIDER_TIMEOUT_SECONDS
from backend.services.snapshots import RecentSnapshots


ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_dotenv(ROOT / ".env")
    username = getenv("REVIEWER_USERNAME", "")
    password = getenv("REVIEWER_PASSWORD", "")
    app.state.reviewer_access_required = not app.state.demo and bool(
        getenv("RAILWAY_ENVIRONMENT_ID") or username or password
    )
    app.state.reviewer_credentials = None
    if username.strip() and password.strip() and ":" not in username:
        app.state.reviewer_credentials = f"{username}:{password}".encode("utf-8")

    app.state.database = None
    try:
        app.state.database = open_database(getenv("DATABASE_URL", ""))
    except (SQLAlchemyError, ValueError):
        # Do not log a malformed URL: it may contain a password.
        pass
    openai_client = None
    try:
        api_key = getenv("OPENAI_API_KEY", "").strip()
        if not app.state.demo and app.state.infer is None and api_key:
            openai_client = AsyncOpenAI(
                api_key=api_key,
                timeout=PROVIDER_TIMEOUT_SECONDS,
                max_retries=0,
            )
            model = getenv("OPENAI_MODEL", "").strip() or DEFAULT_MODEL
            app.state.infer = OpenAIAnalysis(openai_client, model)
        yield
    finally:
        if openai_client is not None:
            app.state.infer = None
            await openai_client.close()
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


def create_app(*, demo=False, infer=None):
    app = FastAPI(lifespan=lifespan)
    app.state.demo = demo
    app.middleware("http")(reviewer_access)
    app.mount("/static", StaticFiles(directory=FRONTEND / "static"), name="static")
    app.include_router(router)
    if not demo:
        app.state.snapshots = RecentSnapshots()
        app.state.infer = infer
        app.include_router(news_router)
        app.include_router(analyses_router)
    return app


app = create_app()
