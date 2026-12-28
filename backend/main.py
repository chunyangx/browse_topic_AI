from contextlib import asynccontextmanager
from os import getenv
from pathlib import Path

from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.api.analyses import router as analyses_router
from backend.api.news import router as news_router
from backend.db.connection import open_database
from backend.services.snapshots import RecentSnapshots


ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_dotenv(ROOT / ".env")
    app.state.database = None
    try:
        app.state.database = open_database(getenv("DATABASE_URL", ""))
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


def create_app(*, demo=False, infer=None):
    app = FastAPI(lifespan=lifespan)
    app.state.demo = demo
    app.mount("/static", StaticFiles(directory=FRONTEND / "static"), name="static")
    app.include_router(router)
    if not demo:
        app.state.snapshots = RecentSnapshots()
        app.state.infer = infer
        app.include_router(news_router)
        app.include_router(analyses_router)
    return app


app = create_app()
