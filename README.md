# Browse Topic AI

A shared workspace for discovering recent news and requesting AI article analyses. The standard app searches GNews, generates analyses with OpenAI, and stores and retrieves them in PostgreSQL. An optional local demo runs the same interface with fictional data and no provider credentials.

## Try the local UI demo

After installing the dependencies below, run:

```sh
python -m uvicorn demo.main:app --port 8012
```

Open <http://127.0.0.1:8012/> and search for `rail`. Select an article, pick a perspective, and click **Analyse Article**. Previously completed analyses can be reopened from matching search results. Click **Save Analysis** on a completed result to bookmark it in **Saved Analyses**. Reloading the page retains the demo results; restarting the server resets them. All articles, links and assessments are fictional examples. No database or API keys are needed for the demo workflows.

To check other states, set `DEMO_SCENARIO` before running the same command: `analysis-error` fails the first analysis per article (retry succeeds), `search-error` returns a search error, and `archive` explicitly preloads an older analysis for API checks outside the search window. See [design.md](design.md) for the HTTP contract and acceptance checks.

Search News only shows analyses explicitly requested in that tab session. The same tab can restore its results after a reload. **Save Analysis** is a separate action: it adds a persistent bookmark to **Saved Analyses** for the current browser profile. Bookmarks do not sync across devices; removing one does not delete the shared analysis. After a demo server restart, a bookmark may point to an analysis that is no longer available.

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
python -m backend.db.schema
python -m uvicorn backend.main:app
```

Replace the example URL if using another database. Alternatively, add `DATABASE_URL` to your existing local `.env` without overwriting other settings; see [.env.example](.env.example). Environment variables take precedence over that file. Schema setup creates the initial table if missing; it does not migrate existing tables.

Set `GNEWS_API_KEY` in the server environment or local `.env` for real search. If you previously stored it as `GNNEWS_API_KEY`, rename that variable locally. `GET /api/news?q=…` returns English-language articles from the last 30 days, newest first, and looks up each article's `search_state` without saving results or calling AI. A search makes one GNews request, with no automatic retries. Do not expose the configured provider-backed endpoint publicly before reviewer access protection is in place.

Open <http://127.0.0.1:8000/> for the frontend and <http://127.0.0.1:8000/api/health> for the database connectivity check. The health endpoint runs `SELECT 1`, returns 200 when connected and 503 otherwise, and never returns connection details.

To smoke-test real search, submit `energy` once and select a result. Check newest-first timestamps, the 30-day and 12-hour disclosures, the excerpt, and the original publisher link. The [API docs](http://127.0.0.1:8000/docs) also expose the search route. GNews's free tier allows 100 requests per day; use mocks for routine tests instead of repeating live searches.

Set `OPENAI_API_KEY` server-side to enable generation. `OPENAI_MODEL` is optional and defaults to `gpt-6-luna`. Analyse Article submits only the article ID. The adapter sends the stored headline and excerpt as untrusted source material, separately from the analysis instructions, with no tools. One request returns a summary and all three perspectives; only a complete, validated result is saved. Generation has a 30-second deadline and no automatic retries.

**Analysis API:** POST returns 201 for a new result, 200 for reuse, or 202 while another request is processing it. The UI polls the read-only `GET /api/analyses/{id}`, which also reopens bookmarks without generating again. For a first analysis, search again if the snapshot expired or the server restarted. See [design.md](design.md) and [current_progress.md](current_progress.md) for the contract and verification status.

## Tests

```sh
TEST_DATABASE_URL="$DATABASE_URL" python -m pytest -q
```

Use a disposable PostgreSQL database with permission to create schemas. The persistence tests create and remove their own isolated schemas. Without `TEST_DATABASE_URL`, pytest skips the PostgreSQL-dependent checks. No provider keys are needed.

## Deploy on Railway

1. Use the linked GitHub app service at the repository root. Add PostgreSQL in the same environment.
2. In the **app service** variables, set `DATABASE_URL` to `${{Postgres.DATABASE_URL}}` (use the actual database service name). Set `REVIEWER_USERNAME` (no colon) and `REVIEWER_PASSWORD` (a strong, unique password). Supply credentials privately, not in URLs or source control. Railway automatically requires the gate; if either credential is missing or invalid, the app returns 503 on protected routes. Ordinary localhost is open when both variables are unset or empty. To test the gate locally, set both variables and use only the loopback address.
3. Deploy the intended commit from the linked branch. [railway.toml](railway.toml) starts Uvicorn on Railway’s port and uses `/api/health` for readiness. For a fresh database, verify that the `analyses` and `provider_usage` tables exist before testing search or analysis. If either is missing, run `/app/.venv/bin/python -m backend.db.schema` from the Railway app shell. The health endpoint checks connectivity, not schema readiness.
4. Use the app's public **HTTPS** domain. In a fresh browser, confirm the Basic Auth prompt appears on the homepage and correct credentials load the UI. Unauthenticated requests to the UI, assets, docs and APIs should return 401; only `GET /api/health` is exempt. Verify the gate before adding `GNEWS_API_KEY` and `OPENAI_API_KEY` (and optionally `OPENAI_MODEL`) to the app service. Follow the [manual verification checklist](current_progress.md) before marking the milestone complete.

On Railway (and when reviewer access is enabled locally), the app shares daily budgets of **80 GNews requests** and **30 OpenAI analysis attempts** across reviewers. PostgreSQL tracks attempts across processes and restarts. Failed provider attempts count; reads and reuse of stored analyses do not. When a budget is exhausted, the relevant action returns HTTP 429 until midnight UTC. These limits leave GNews quota headroom and bound analysis calls; they are not provider-wide quotas or a guarantee about OpenAI spend.

The current Railway database was initialized manually and both app tables were verified. Automatic schema setup on a fresh Railway database is outside this project's scope. A pre-deploy hook is configured, but its effectiveness has not been verified; manual initialization is the supported procedure.
