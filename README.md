# Browse Topic AI

A shared workspace for discovering recent news and retrieving AI article analyses. Milestone 1 only verifies that FastAPI serves the frontend and can reach PostgreSQL. It does not use news or AI credentials.

## Run locally

Use Python 3.12 and an existing local PostgreSQL server, or start a disposable PostgreSQL container with Docker:

```sh
docker run --rm --name browse-topic-postgres -p 127.0.0.1:5432:5432 \
  -e POSTGRES_USER=browse -e POSTGRES_PASSWORD=local-password \
  -e POSTGRES_DB=browse postgres:16
```

In a separate terminal:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
export DATABASE_URL='postgresql://browse:local-password@127.0.0.1:5432/browse'
python -m uvicorn backend.main:app
```

Replace the example URL if using another database. Alternatively, add `DATABASE_URL` to your existing local `.env` without overwriting other settings; see [.env.example](.env.example). Environment variables take precedence over that file. No schema setup is required yet.

Open <http://127.0.0.1:8000/>. The page should report “PostgreSQL is reachable.” `GET /api/health` checks connectivity with `SELECT 1`, returns 200 when connected and 503 otherwise, and never returns connection details.

## Tests

```sh
TEST_DATABASE_URL="$DATABASE_URL" python -m pytest -q
```

Without `TEST_DATABASE_URL`, pytest skips the real PostgreSQL check; the static asset and unavailable-database tests still run.

## Deploy on Railway

1. Use the linked GitHub app service at the repository root. Add PostgreSQL in the same environment.
2. In the **app service** variables, set `DATABASE_URL` to `${{Postgres.DATABASE_URL}}` (use the actual database service name). No provider keys are needed.
3. Deploy the intended commit from the linked branch. [railway.toml](railway.toml) starts Uvicorn on Railway’s port and uses `/api/health` for readiness.
4. Generate a public HTTPS domain for the app service if one is not already assigned. Follow the [manual verification checklist](current_progress.md) before marking the milestone complete.
