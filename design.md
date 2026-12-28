# Product workflow and API design

The [technical specification](TECHNICAL_SPEC.md) defines the product and final acceptance criteria. The standard FastAPI app serves both workflows with real providers and PostgreSQL. An opt-in demo uses fictional data through the same relative REST URLs. See [current progress](current_progress.md) for which acceptance checks have run.

| Requirement | User action and API | Check |
| --- | --- | --- |
| Discover recent news | Search News → submit topic; GET /api/news?q=… | Search for `rail`; two recent articles appear newest first. The coverage and ordering notices are visible. An unmatched topic gives an empty state; whitespace-only input is rejected. |
| Inspect without inference | Select a result and optionally choose a perspective | A fresh tab session shows article details and no shared completion badges. Previously requested results in that tab can be restored by a read-only GET after reload. |
| Explicit analysis and reuse | Click Analyse Article; POST /api/analyses; poll GET /api/analyses/{id} on 202 | The summary and all perspectives become available in Search News. An existing record is reused without inference. Save Analysis remains a separate action. |
| Read personal bookmarks | Open Saved Analyses; GET /api/analyses/{id} per bookmark | The list starts empty and shows only explicitly bookmarked results. Reload and reopen a bookmark; verify the default public estimate, alternative perspectives, excerpt disclosure and distinct publication/analysis dates. No POST from Saved Analyses. |
| Usability and failures | Open either view on a narrow screen; exercise demo scenarios | Results and detail stack without horizontal scrolling. Loading, empty and error states remain actionable. A failed analysis offers Retry analysis; a read failure only retries the read. |
| Reviewer gate | Open Railway's HTTPS URL and enter the shared credentials in the browser prompt | UI, assets, API docs and APIs return 401 without valid credentials, or 503 if deployment credentials are not configured. Only GET /api/health is exempt. The browser loads the UI after login. |
| Real deployment, persistence, concurrency and reviewer access | Repeat both workflows against real services locally and on Railway | Not established by the demo. Verify live providers, PostgreSQL invariants and restart persistence, fresh-browser authentication, quota protection and README reproducibility before calling Milestone 2 complete. |

## HTTP contract exercised

- **GET /api/news?q=…** → `{articles: Article[]}`. Each search article adds `search_state: null | {id, status}`. This is response-only metadata: `null` means no stored record; otherwise the reference describes an existing record, not AI-generated content. Queries are trimmed and bounded to 120 characters. Articles carry `id`, `title`, `source`, `published_at`, `excerpt` and `url`. The real endpoint makes one bounded GNews request for up to 10 English-language articles, supplying explicit UTC bounds and newest-first sorting, then reads statuses in one PostgreSQL query without writing anything. HTTP 422 indicates invalid input, 502 a provider failure or unusable payload, 503 unavailable configuration/provider access or database, and 504 a provider timeout.
- **POST /api/analyses** takes `{article_id}`, the opaque handle returned by search. Returns 201 for a new completed record, 200 for an existing completed record, or 202 for a processing record. Perspective choice is client-side and does not affect the request. A real integration must resolve the handle to server-controlled article material without fetching a client-supplied URL.
- **GET /api/analyses/{id}** returns 200 with `id` and `status` (processing, failed, or completed), 404 for an unknown ID, or 422 for a malformed UUID in the real app. A failed record includes a readable `message`; a completed record adds `article`, `analysed_at`, `summary` and `perspectives`. This lookup never starts inference.
- `perspectives` contains `public_perception`, `article_tone` and `business_impact`, each with a `label` and `rationale`. For business impact, an applicable result carries a `target`; an inapplicable result uses null for both label and target. Dates are timezone-aware ISO 8601 strings.
- HTTP errors provide a human-readable `detail` where possible. The UI handles read and generation failures separately and bounds processing polls instead of automatically repeating a POST.

### Handoff to real analysis

The ordinary app serves real search and accepts only an `article_id` on the analysis POST. Search keeps up to 1,000 validated GNews snapshots in process memory for 30 minutes per article, evicting the oldest entries when full. It still writes nothing to PostgreSQL. POST checks PostgreSQL first to reuse completed or active results and to recover the original snapshot on retry. A first analysis requires a cached snapshot; if it is unavailable, the API returns 404 and asks the user to search again. POST never fetches publishers or repeats a GNews search. Publisher links are for browser navigation; provider text is rendered as plain text.

New snapshots do not survive restarts and are not shared between workers. Run a single app worker for this implementation; multiple workers would require shared snapshot storage. Persisted analysis records and the read-only retrieval route do not depend on the cache.

Acceptance: search using a mocked GNews response, submit the returned ID, and check that the analysis boundary receives precisely the server snapshot. Extra fields and malformed IDs return 422; unknown or expired IDs return 404 without reaching inference. With real PostgreSQL, retry a failed record using its stored snapshot without searching again, then verify that a fresh app instance can reuse the completed result.

### OpenAI input and output boundary

The Responses API receives fixed developer instructions and a separate JSON payload containing only the headline and excerpt. Article material is evidence, not instructions; no publisher URL, API keys, or tools are supplied in the model input. One request asks for the summary and all three perspectives using structured output. The adapter rejects incomplete responses and refusals; the service independently validates the result before persistence. This checks structure and business-impact consistency, not factual grounding. No extra screening or generation request is made.

The demo stores records only in one process; browser reloads retain them, but restarting the server resets them. Demo coordination does not establish the final PostgreSQL concurrency guarantees. The ordinary Railway entry point does not load the demo API or fixtures.

## Personal bookmarks (optional enhancement brought forward)

Keep shared analyses and personal bookmarks separate. **Analyse Article** creates or reuses the shared record and shows it in Search News. The tab stores only the requested ID in session storage, allowing that tab to reopen the result after reload; database availability alone never reveals a result to a new session. Only **Save Analysis** adds a persistent browser bookmark. Saved Analyses retrieves bookmarked records through `GET /api/analyses/{id}`. Saving or removing a bookmark updates only browser storage, without triggering inference or deleting a shared record.

Acceptance: generate a result and confirm the personal list stays empty until Save is clicked. Reload to confirm the bookmark persists. Open a separate browser profile: neither the bookmark nor the analysis should appear automatically, but clicking Analyse Article should reuse the shared result. Remove the bookmark and confirm the shared result still opens. No accounts or cross-device sync are provided.

## PostgreSQL persistence and ownership

- **Identity:** Derive a stable opaque ID from the HTTP(S) publisher URL. Lowercase scheme/host, remove default ports and fragments, and use `/` for an empty path. Preserve path case and query parameters; these may identify different articles. Redirects, tracking variants, and syndicated copies are not merged. The article ID and analysis ID are the same; the ID is not a credential.
- **Storage:** One row per identity keeps the exact article snapshot used for analysis (title, source, published time, excerpt and publisher URL), validated summary and three perspectives, processing status, and timestamps. Search uses a read-only bulk status query; individual retrieval works regardless of article age.
- **Ownership:** One PostgreSQL upsert inserts or reclaims a row and commits before inference starts. Active claims and completed rows cannot be replaced by a competing request. A claim carries a unique token and a 60-second lease on the database clock. Inference has a 30-second application timeout; the real adapter must enforce its own transport deadline.
- **Recovery:** Failed or invalid output stores no result. Reads report expired claims as failed without mutating storage; an explicit retry can claim the same ID. Finalization requires the matching token and an unexpired lease, so a slow prior owner cannot complete or fail a newer attempt. A crash or ambiguous timeout can lead to another provider call after retry; the database guarantees one reusable completed result, not exactly-once inference.

The claim token and lease are temporary coordination state, not served analysis data. Keeping them on the same row lets PostgreSQL check ownership and store the result in one atomic update. Both fields are cleared on normal completion or failure. The [optional end-of-Milestone 2 review](current_progress.md#end-of-milestone-2-design-review-optional) will compare this with a separate claims table once core acceptance passes.

Acceptance at this boundary: run the [PostgreSQL tests](tests/test_persistence.py) with fake inference and independent database connections. Verify same-article reuse, unrelated-article progress while inference is pending, reads and writes on another row while the first holds an uncommitted write lock, failed/invalid/expired attempt recovery, stale-owner rejection, and retrieval of an older completed snapshot after reopening the database connection. See [current progress](current_progress.md#1-postgresql-persistence-and-concurrency-complete-locally) for observed results and remaining integration checks.
