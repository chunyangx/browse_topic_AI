# Milestone 2 UI checkpoint

The [technical specification](TECHNICAL_SPEC.md) defines the product and final acceptance criteria. This checkpoint exercises both workflows against an opt-in, fictional-data FastAPI app. The frontend uses the same relative REST URLs regardless of how the backend is run.

| Requirement | User action and API | Check |
| --- | --- | --- |
| Discover recent news | Search News → submit topic; GET /api/news?q=… | Search for `rail`; two recent articles appear newest first. The coverage and ordering notices are visible. An unmatched topic gives an empty state; whitespace-only input is rejected. |
| Inspect without inference | Select a result and choose a perspective; GET /api/analyses/{id} only if a reference exists | Search stays visible; excerpt, source, publication date and publisher link are shown. No POST on selection or a perspective change. |
| Explicit analysis and reuse | Click Analyse Article; POST /api/analyses; poll GET /api/analyses/{id} on 202 | Only the chosen article is busy. On success the chosen perspective appears first, the result is marked analysed and all three views reuse one summary. Retrying a failed analysis works; an existing record is returned as-is. |
| Read personal bookmarks | Open Saved Analyses; GET /api/analyses/{id} per bookmark | The list starts empty and shows only explicitly bookmarked results. Reload and reopen a bookmark; verify the default public estimate, alternative perspectives, excerpt disclosure and distinct publication/analysis dates. No POST from Saved Analyses. |
| Usability and failures | Open either view on a narrow screen; exercise demo scenarios | Results and detail stack without horizontal scrolling. Loading, empty and error states remain actionable. A failed analysis offers Retry analysis; a read failure only retries the read. |
| Real deployment, persistence, concurrency and reviewer access | Repeat both workflows against real services locally and on Railway | Not established by the demo. Verify live providers, PostgreSQL invariants and restart persistence, fresh-browser authentication, quota protection and README reproducibility before calling Milestone 2 complete. |

## HTTP contract exercised

- **GET /api/news?q=…** → `{articles: Article[]}`. Each search article adds `search_state: null | {id, status}`. This is response-only metadata: `null` means no stored record; otherwise the reference describes an existing record, not AI-generated content. Queries are trimmed and bounded to 120 characters. Articles carry `id`, `title`, `source`, `published_at`, `excerpt` and `url`.
- **POST /api/analyses** takes `{article_id}`, the opaque handle returned by search. Returns 201 for a new completed record, 200 for an existing completed record, or 202 for a processing record. Perspective choice is client-side and does not affect the request. A real integration must resolve the handle to server-controlled article material without fetching a client-supplied URL.
- **GET /api/analyses/{id}** returns a record with `id` and `status` (processing, failed, or completed). A failed record can include a readable `message`; a completed record adds `article`, `analysed_at`, `summary` and `perspectives`.
- **GET /api/analyses** → `{analyses: CompletedAnalysis[]}` in descending analysis-date order. A history row can display its existing payload immediately on selection.
- `perspectives` contains `public_perception`, `article_tone` and `business_impact`, each with a `label` and `rationale`. For business impact, an applicable result carries a `target`; an inapplicable result uses null for both label and target. Dates are timezone-aware ISO 8601 strings.
- HTTP errors provide a human-readable `detail` where possible. The UI handles read and generation failures separately and bounds processing polls instead of automatically repeating a POST.

The demo stores records only in one process; browser reloads retain them, but restarting the server resets them. Demo coordination does not establish the final PostgreSQL concurrency guarantees. The ordinary Railway entry point does not load the demo API or fixtures.

## Personal bookmarks (optional enhancement brought forward)

Keep shared analyses and personal bookmarks separate. **Analyse Article** still creates or reuses the shared record; **Save Analysis** explicitly bookmarks that record for the current browser profile. The personal list retrieves bookmarked records through `GET /api/analyses/{id}`; previously completed analyses remain reusable through search. Saving or removing a bookmark updates only browser storage, without triggering inference or deleting a shared record.

Acceptance: generate a result and confirm the personal list stays empty until Save is clicked. Reload to confirm the bookmark persists, then open a separate browser profile to confirm the bookmark is absent there while the shared result remains available through search. Remove the bookmark and confirm the shared result still opens. No accounts or cross-device sync are proposed. This does not change the Milestone 2 workflow or acceptance checks above.

## PostgreSQL persistence and ownership

- **Identity:** Derive a stable opaque ID from the HTTP(S) publisher URL. Lowercase scheme/host, remove default ports and fragments, and use `/` for an empty path. Preserve path case and query parameters; these may identify different articles. Redirects, tracking variants, and syndicated copies are not merged. The article ID and analysis ID are the same; the ID is not a credential. The future search integration needs to resolve it to server-controlled material before claiming a new analysis.
- **Storage:** One row per identity keeps the exact article snapshot used for analysis (title, source, published time, excerpt and publisher URL), validated summary and three perspectives, processing status, and timestamps. The repository exposes read-only bulk statuses and individual retrieval regardless of article age. The API's HTTP wiring and article-handle resolution are later slices.
- **Ownership:** One PostgreSQL upsert inserts or reclaims a row and commits before inference starts. Active claims and completed rows cannot be replaced by a competing request. A claim carries a unique token and a 60-second lease on the database clock. Inference has a 30-second application timeout; the real adapter must enforce its own transport deadline.
- **Recovery:** Failed or invalid output stores no result. Reads report expired claims as failed without mutating storage; an explicit retry can claim the same ID. Finalization requires the matching token and an unexpired lease, so a slow prior owner cannot complete or fail a newer attempt. A crash or ambiguous timeout can lead to another provider call after retry; the database guarantees one reusable completed result, not exactly-once inference.

The claim token and lease are temporary coordination state, not served analysis data. Keeping them on the same row lets PostgreSQL check ownership and store the result in one atomic update. Both fields are cleared on normal completion or failure. The [optional end-of-Milestone 2 review](current_progress.md#end-of-milestone-2-design-review-optional) will compare this with a separate claims table once core acceptance passes.

Acceptance at this boundary: run the [PostgreSQL tests](tests/test_persistence.py) with fake inference and independent database connections. Verify same-article reuse, unrelated-article progress while inference is pending, reads and writes on another row while the first holds an uncommitted write lock, failed/invalid/expired attempt recovery, stale-owner rejection, and retrieval of an older completed snapshot after reopening the database connection. See [current progress](current_progress.md#1-postgresql-persistence-and-concurrency-complete-locally) for observed results and remaining integration checks.
