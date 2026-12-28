# Milestone 2 UI checkpoint

The [technical specification](TECHNICAL_SPEC.md) defines the product and final acceptance criteria. This checkpoint exercises both workflows against an opt-in, fictional-data FastAPI app. The frontend uses the same relative REST URLs regardless of how the backend is run.

| Requirement | User action and API | Check |
| --- | --- | --- |
| Discover recent news | Search News → submit topic; GET /api/news?q=… | Search for `rail`; two recent articles appear newest first. The coverage and ordering notices are visible. An unmatched topic gives an empty state; whitespace-only input is rejected. |
| Inspect without inference | Select a result and choose a perspective; GET /api/analyses/{id} only if a reference exists | Search stays visible; excerpt, source, publication date and publisher link are shown. No POST on selection or a perspective change. |
| Explicit analysis and reuse | Click Analyse Article; POST /api/analyses; poll GET /api/analyses/{id} on 202 | Only the chosen article is busy. On success the chosen perspective appears first, the result is marked analysed and all three views reuse one summary. Retrying a failed analysis works; an existing record is returned as-is. |
| Read shared history | Open Shared History; GET /api/analyses | History starts empty by default and lists only successfully requested analyses, newest analysis first. Reload and reopen a result; verify the default public estimate, alternative perspectives, excerpt disclaimer and distinct publication/analysis dates. No POST from history. Use the opt-in `archive` scenario to verify older saved results remain visible outside the search window. |
| Usability and failures | Open either view on a narrow screen; exercise demo scenarios | Results and detail stack without horizontal scrolling. Loading, empty and error states remain actionable. A failed analysis offers Retry analysis; a read failure only retries the read. |
| Real deployment, persistence, concurrency and reviewer access | Repeat both workflows against real services locally and on Railway | Not established by the demo. Verify live providers, PostgreSQL invariants and restart persistence, fresh-browser authentication, quota protection and README reproducibility before calling Milestone 2 complete. |

## HTTP contract exercised

- **GET /api/news?q=…** → `{articles: Article[]}`. Each search article adds `analysis: null | {id, status}`. Queries are trimmed and bounded to 120 characters. Articles carry `id`, `title`, `source`, `published_at`, `excerpt` and `url`.
- **POST /api/analyses** takes `{article_id}`, the opaque handle returned by search. Returns 201 for a new completed record, 200 for an existing completed record, or 202 for a processing record. Perspective choice is client-side and does not affect the request. A real integration must resolve the handle to server-controlled article material without fetching a client-supplied URL.
- **GET /api/analyses/{id}** returns a record with `id` and `status` (processing, failed, or completed). A failed record can include a readable `message`; a completed record adds `article`, `analysed_at`, `summary` and `perspectives`.
- **GET /api/analyses** → `{analyses: CompletedAnalysis[]}` in descending analysis-date order. A history row can display its existing payload immediately on selection.
- `perspectives` contains `public_perception`, `article_tone` and `business_impact`, each with a `label` and `rationale`. For business impact, an applicable result carries a `target`; an inapplicable result uses null for both label and target. Dates are timezone-aware ISO 8601 strings.
- HTTP errors provide a human-readable `detail` where possible. The UI handles read and generation failures separately and bounds processing polls instead of automatically repeating a POST.

The demo stores records only in one process; browser reloads retain them, but restarting the server resets them. Demo coordination does not establish the final PostgreSQL concurrency guarantees. The ordinary Railway entry point does not load the demo API or fixtures.

## Personal bookmarks (optional enhancement brought forward)

Keep shared analyses and personal bookmarks separate. **Analyse Article** still creates or reuses the shared record; **Save Analysis** explicitly bookmarks that record for the current browser profile. The personal list retrieves bookmarked records through `GET /api/analyses/{id}`; the shared history remains separately accessible. Saving or removing a bookmark updates only browser storage, without triggering inference or deleting a shared record.

Acceptance: generate a result and confirm the personal list stays empty until Save is clicked. Reload to confirm the bookmark persists, then open a separate browser profile to confirm the bookmark is absent there while the shared result remains available. Remove the bookmark and confirm the shared result still opens. No accounts or cross-device sync are proposed. This does not change the Milestone 2 workflow or acceptance checks above.
