# Milestone 1 — Deployment skeleton

**Status:** Local checks passed. Manual Railway deployment and acceptance are pending.

## Implementation and local checks

| TODO | Contract | Acceptance check |
|---|---|---|
| [x] Serve a minimal browser page | `GET /` serves HTML and links to local CSS and JavaScript | Local browser displayed the styled page and live PostgreSQL status without failed requests or page errors |
| [x] Verify database readiness | `GET /api/health` returns 200 when a real PostgreSQL query succeeds, or 503 when unavailable | Verified with disposable PostgreSQL, a missing URL and an unreachable address; no connection details in responses |
| [x] Prepare secure local and Railway config | App uses `DATABASE_URL` server-side and binds to Railway’s `PORT` | Setup, placeholders and secret exclusions documented; Railway and the optional Docker setup were not run locally |
| [x] Run and record automated tests | Tests cover the page, static assets, and both health outcomes | `TEST_DATABASE_URL=… python -m pytest -q`: 4 passed with real PostgreSQL |

Local verification used Python 3.9.6 and a temporary native PostgreSQL server supplied by `pgserver`. Neither that tool nor local database files are part of the app.

## Manual Railway verification — project owner

- [ ] Provision PostgreSQL in the same Railway environment and reference its `DATABASE_URL` from the app service. Keep the connection string out of Git and browser output.
- [ ] Deploy the intended Milestone 1 commit from the linked GitHub branch. Check that the deployment shows the expected commit SHA and reaches a healthy state.
- [ ] Monitor build and runtime logs: dependencies install, FastAPI starts on the assigned port, and there are no startup errors, restart loops, or exposed credentials.
- [ ] Open the public HTTPS domain in a fresh browser session. Confirm the page is styled, the live database status is displayed, and DevTools shows successful HTML, CSS and JS requests with no console errors.
- [ ] Open `/api/health` on the same domain. Confirm HTTP 200 and an explicit PostgreSQL success status, with no connection details in the response.
- [ ] Share the deployed URL, commit SHA and pass/fail results (redact any secrets from logs). Resolve and recheck failures before marking the milestone complete.

No GNews or OpenAI calls in this milestone. Search and analysis implementation starts only after the deployed skeleton is accepted.
