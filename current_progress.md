# Project progress and deployment checklist

Sources: the Aries engineering case study brief (provided separately), the [technical specification](TECHNICAL_SPEC.md), and the [UI/API acceptance map](design.md).

## Resume in the next thread

- **OpenAI integration is implemented and verified locally.** Real search, analysis POST, and read-only GET are wired. The live Luna smoke and the owner's real browser workflow used the personal key for interim testing. Run one generation smoke with the assignment credential once Aries replaces it or restores quota.
- **Railway:** The protected, provider-backed app is deployed. A hosted smoke test with the owner's temporary personal OpenAI key confirmed real news search, new analysis, read-only retrieval, and reuse.
- **Remaining before handover:** verify reviewer access and the handover links. Replace the temporary personal key before reviewer handover and verify generation with the Aries credential once its project spend limit is resolved. See steps 3 and 4 for test evidence and limitations.
- The standard entrypoint is `backend.main:app`; see the [local setup](README.md#run-locally). The separate `demo.main:app` is for fictional-data checks with no provider calls.
- The technical specification is included in the repository. The original assignment brief is kept separately.

## Milestone 1 — deployment skeleton (complete)

- **Local:** FastAPI served HTML, CSS and JavaScript. The health endpoint returned 200 with real PostgreSQL and 503 when the database was missing or unreachable, without exposing connection details. Four tests passed with a disposable native PostgreSQL server.
- **Railway:** The owner confirmed the app's private PostgreSQL reference, the running revision `22fdfc3d730681e10871e3203fbafd2ea36937ae`, and the skeleton in a fresh browser. The [live health endpoint](https://browsetopicai-production.up.railway.app/api/health) independently returned HTTP 200 and confirmed PostgreSQL connectivity. The supplied logs showed Uvicorn listening on the platform port and serving the page and assets.
- No GNews or OpenAI calls were made. These checks established the deployment skeleton, not the live product.

## Milestone 2 — core product complete; reviewer credential verification pending

**Implemented and smoke-tested on Railway:** Real search, explicit OpenAI analysis, perspective switching, and browser-local bookmarks work on the standard app. The hosted smoke used the owner's temporary OpenAI key, and the owner verified bookmark isolation and shared reuse in a fresh authenticated browser. The Aries key has not generated successfully because its project spend limit was exceeded. The remaining verification limits are recorded below.

**Deployment decision:** Start with PostgreSQL because durable article identity and analysis ownership are the foundation for search status, reuse and retry. Build and verify each slice locally. Deploy the first working provider-backed version to protected Railway once the local deployment gate below passes; do not deploy the mock as the reviewer app.

### 1. PostgreSQL persistence and concurrency (complete locally)

Implementation: `5f233f5`. Additional cross-row isolation test: `09e0f3b`.

- [x] Define identity, article snapshot and validated analysis data. See [the persistence design](design.md#postgresql-persistence-and-ownership).
- [x] Add initial schema setup and PostgreSQL-backed ownership, status lookup, individual retrieval and reuse. Inference runs outside database transactions. The schema command ran twice successfully on disposable local PostgreSQL; the Railway pre-deploy hook has not run.
- [x] Use a 30-second inference timeout, a 60-second lease and token-guarded finalization. Failed attempts can be retried; expired owners cannot overwrite retries. No exactly-once provider guarantee.
- [x] Verify this slice with fake inference and real PostgreSQL: 13 pytest checks passed, including same-article reuse during concurrent requests, unrelated-article progress, reads and writes on a second row while the first has an uncommitted write, invalid output and provider failure/timeout followed by retry, stale-owner rejection, and completed-record retrieval through a fresh service and database engine. An HTTP app restart with real routes remains for step 3.

### 2. Real recent-news search

- [x] Verify GNews access with a small live smoke test. On 2026-12-28, one direct `GET /api/v4/search` for `energy` with `lang=en`, `max=3`, explicit rolling 30-day bounds and `sortby=publishedAt` returned HTTP 200. All three articles had the expected fields, were newest-first, and were within the window and at least 12 hours old. No retries. The [published free-tier limits](https://gnews.io/pricing) were checked separately; the test did not attempt to exhaust the quota. This verifies provider access, not the app integration.
- [x] Implement read-only `GET /api/news?q=…`: validate trimmed input, query explicit rolling 30-day publication bounds, request newest-first sorting, and return source, publication time, excerpt and original link. Attach per-article `search_state` (`null` when no PostgreSQL record exists, otherwise `{id, status}`) without writing to PostgreSQL or initiating inference.
  - The real route uses the same contract as the demo (`8123e32`). The full suite passed 23 tests with disposable PostgreSQL 16, including an HTTP check that reads a completed status without inserting a row for an unanalysed article.
- [x] Render provider titles and excerpts as plain text; publisher links open in the browser and are restricted to HTTP(S).
- [x] Verify real results in the browser: one live search for `energy` returned 10 articles newest first, with the coverage and delay notices visible. Selecting the first article showed its excerpt and publisher link without losing the results or initiating inference.
- [x] Exercise empty, invalid, timeout and quota/provider responses in automated HTTP tests with mocked provider responses. Browser error-state checks against real quota exhaustion were not run.

### 3. Real analysis, retrieval and bookmarks

**Local manual acceptance:** The owner confirmed a real search and analysis, then tested switching perspectives, saving and reopening a bookmark after reload, and removing the bookmark without deleting the shared analysis. Separate-browser bookmark isolation and the remaining browser checks below are not yet verified.

**UI revision:** Search does not advertise shared analysis status. An explicit Analyse Article click persists or reuses the shared result and displays it in Search News. The requesting tab remembers the ID in session storage across reloads. A fresh session does not display a result merely because it exists in PostgreSQL. A separate Save Analysis click adds the persistent browser bookmark.

**Revised-flow acceptance:** The owner confirmed that an existing analysis was not shown automatically in an incognito browser and reported that the other behavior matched expectations. A separate fixture-backed browser check verified that the requesting tab restores the result after reload with a GET only. This does not by itself verify that clicking Analyse Article in incognito reuses the real database result.

- [x] Resolve the article ID submitted to `POST /api/analyses` to server-controlled article material obtained from GNews. Reject client-provided URLs and excerpts; never fetch publisher pages or repeat search from POST. New analyses use a bounded process-local cache; retries use the original PostgreSQL snapshot. All 24 tests passed with disposable PostgreSQL 16 and mocked providers, including unknown/expired IDs and reuse after a fresh app instance. No live provider calls were made.
- [x] Integrate the OpenAI SDK with configurable model (default `gpt-6-luna`). Send headline and excerpt separately from fixed instructions, without tools. Use a 30-second deadline, no automatic retries, and reject refusals, incomplete or malformed output and provider failures.
- [x] Make one request for the factual summary plus Public perception, Article tone and Business impact. Validate output independently before persistence, including rationales and business-impact applicability. All 31 tests passed with disposable PostgreSQL 16 and mocked provider responses.
- [x] Confirm live OpenAI generation and response shape. One synthetic request through the application adapter using the owner's personal key returned a complete summary and all three validated perspectives from `gpt-6-luna`. This verifies connectivity and response shape, not model quality. The personal key was used only for that process; saved configuration was not changed and no GNews requests were made.
- [ ] Verify the assignment key (or its replacement) after the project spend limit is resolved. The assignment key passed model metadata lookup but generation returned HTTP 429 with `project_spend_limit_exceeded` (type `insufficient_quota`). An earlier HTTP 401 came from a different inherited value shadowing the local dotenv file.
  - A follow-up smoke through the application adapter used the credential directly from the local dotenv file (not the inherited environment). One `gpt-6-luna` generation attempt again returned HTTP 429, `project_spend_limit_exceeded` / `insufficient_quota`. No retries, GNews calls or Railway variable changes.
- [x] Wire `POST /api/analyses` to return 201 for a newly completed result, 200 for reuse, or 202 for an in-progress claim. Wire read-only `GET /api/analyses/{id}` for retrieval and existing bounded polling. The UI still separates reads from generation retries. All 32 tests passed with disposable PostgreSQL 16 and mocked providers, including active, failed, missing, and completed retrieval after a fresh app instance.
- **Edge-case acceptance:** Use automated checks for empty search results, provider failures and analysis retry rather than trying to trigger them against the hosted providers. Automated HTTP and persistence checks cover those behaviours; this does not establish a separate desktop/mobile browser pass for those states.
- [x] Verify that a fresh browser session can reuse a shared analysis via search without seeing the regular profile's bookmarks. The owner confirmed this on the hosted app in incognito mode.
- [ ] Verify browser retrieval of a bookmark for an article that has aged out of the search window.

### 4. Protected Railway deployment and acceptance

**Before submission — remove the personal OpenAI key.** The owner plans to use a personal key only for the protected Railway smoke test. Before submitting or sharing reviewer access, replace the Railway app service's `OPENAI_API_KEY` with the Aries-issued key, deploy the variable change, and confirm the new deployment is active. If Aries quota is still unavailable, disclose that new analyses are blocked by the assignment project's spend limit; do not leave the personal key active for reviewers.

**Local deployment gate:** The real search → analyse → bookmark → reopen workflow works locally; targeted provider smoke tests and PostgreSQL persistence/concurrency checks are recorded; production configuration protects provider-backed endpoints.

- [x] Implement the reviewer gate locally. Railway requires shared HTTP Basic credentials for the frontend, assets, docs and APIs; only `GET /api/health` is exempt. Missing or invalid deployment credentials return 503 rather than opening access. Local HTTP smoke with providers disabled confirmed a 401 Basic challenge, 200 for the authenticated homepage and JavaScript, and a public health response reporting the intentionally unavailable database. The automated suite passed 29 tests; 10 requiring PostgreSQL were skipped.
- [x] Add shared UTC-day budgets for protected deployments: 80 GNews attempts and 30 OpenAI attempts. PostgreSQL enforces the caps across concurrent requests and restarts, without charging for retrieval or reuse. Schema setup succeeded on disposable PostgreSQL 16 and all 41 tests passed with no live provider calls.
- [x] Configure and verify the reviewer gate over HTTPS on Railway. The owner confirmed login with the app service variables. An independent HTTPS check returned 401 with a Basic challenge on the homepage, 401 on unauthenticated search and analysis POST, and 200 with PostgreSQL reachable on the public health endpoint. No provider calls were made.
- [x] Verify the active Railway revision. The owner reported `RAILWAY_GIT_COMMIT_SHA=fa810b893fa8d7e02b862158e4acd543e9e91bce` from the running app, matching the quota protection commit.
- [x] Verify the hosted schema before testing the providers. The initial read-only check found neither table despite a healthy connection. The owner ran `/app/.venv/bin/python -m backend.db.schema` in the running app container and confirmed that both `analyses` and `provider_usage` were present afterward.
- **Deployment limitation (out of scope):** Automatic schema setup on a fresh Railway database is not verified or required for this project. The supported procedure is manual initialization, which succeeded on the current Railway database and created both tables. See the [README](README.md#deploy-on-railway).
- **Hosted browser acceptance:** The owner tried the hosted app and reported no issues on the normal path.
  - Hosted smoke with the owner's temporary personal OpenAI key: the owner performed a browser search and explicitly requested an analysis. Railway logs showed `GET /api/news?q=pig` → 200 and `POST /api/analyses` → 201, confirming a newly generated analysis was saved. Follow-up logs showed read-only retrieval of the saved analysis → 200 and a repeat analysis POST after a new search → 200 (reuse, not new generation). Restart persistence and the remaining UI/error checks are not established by these logs.
  - The owner confirmed in a fresh authenticated incognito session that regular-profile bookmarks were absent and that explicitly analysing the same article reused the stored result. Retrieval after a hosted restart remains unverified; local PostgreSQL-backed HTTP tests cover reuse and retrieval through a fresh app instance.
- [ ] Do a separate acceptance pass against the original brief and technical spec. Record tests run, actual results, and anything unverified. Reproduce setup from the README and ensure it covers environment variables, PostgreSQL/schema setup, tests, deployment, API contracts and trade-offs.
- [x] Confirmed through GitHub's public API that the [repository](https://github.com/chunyangx/browse_topic_AI) is public. Reviewer invitations are not required.
- [ ] Verify the intended GitHub revision for handover. Provide hosted reviewer credentials separately and keep the app available for review. No submission on the owner's behalf without direction.

### End-of-Milestone 2 design review (optional)

- [ ] Revisit the single-table design versus two PostgreSQL tables: one for durable article snapshots and completed analyses, and one for temporary processing claims (`claim_token` and `lease_until`). Keep the implemented single-table design until core Milestone 2 acceptance passes. Decide whether separating claim state is worth the extra schema and transaction complexity; either design must preserve atomic ownership, stale-owner protection and completed-result reuse. This is a review item, not a requirement to migrate.

**Deferred:** Custom perspectives, extra filters and visual polish, and the optional walkthrough. No individual accounts, scraping, or shared-history view.
