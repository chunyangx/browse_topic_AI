# Technical specification — Browse Topic AI

## 1. Objective and scope

Build a small, usable shared news research workspace that allows a user to discover recent news, explicitly request AI-generated analysis for a selected article, and retrieve persisted analyses. The assignment brief in `engineering_case_study.md` defines the mandatory requirements; `AGENTS.md` defines the development and verification discipline.

The subsequent interview involves live coding in this codebase without AI. Prioritise a readable, modular, independently maintainable solution. Do not introduce unnecessary complexity or compatibility layers for temporary greenfield implementations.

## 2. Agreed technology stack

| Component | Choice |
|---|---|
| Frontend | HTML, CSS, vanilla JavaScript |
| Backend | Python, FastAPI |
| Database | PostgreSQL, SQLAlchemy |
| News provider | GNews API (subject to successful access verification) |
| AI provider | OpenAI SDK, supplied `gpt-6-luna` access; model configurable |
| Automated tests | pytest |
| Deployment | Railway: one application serving frontend and REST API, plus PostgreSQL |
| Version control | GitHub |

Use the provided API key only for this exercise. Keep all credentials server-side. Confirm actual provider access and deployment platform configuration early; consult the human before materially changing the stack.

GNews’s free plan currently permits searches across the last 30 days, with a 12-hour publication delay, and limits daily requests and content length. **Recent-news search policy:** search an explicit rolling 30-day window using the provider’s publication-date bounds and return matching articles in descending publication-date order (`sortby=publishedAt` for GNews). Display publication timestamps and a concise notice explaining the provider’s current coverage/delay; do not promise immediate real-time or older historical news. The date window applies to discovery only, not retrieval of previously saved analyses. See [GNews article availability](https://gnews.io/docs/article-availability) and [search endpoint](https://gnews.io/docs/search-endpoint). Analyse only the available title, description and article text, and clearly indicate when the analysis is based on excerpts rather than full text. Do not invent missing article facts. No article-scraping pipeline is required. Search relevance optimisation is out of scope; use the provider's search capabilities with reasonable defaults.

## 3. Product and user workflows

The product is a **shared news research workspace**. No individual user accounts are required. Personal bookmarks are stored locally in the browser and are separate from shared history. Previously generated standard analyses (one factual summary and three standard perspectives) are visible and reusable by all authorised reviewers. Any optional custom perspective is private to the requesting browser session and not part of shared history.

### Workflow A — Search and analyse

1. Open the Search News view.
2. Enter a topic or keyword and submit the search. Search only the rolling recent-news window defined above, newest matching articles first.
3. View matching articles, including title, source, publication date/time, an available excerpt and a link to the original article. Do not show shared analysis availability in the search results.
4. Select an article while retaining the search context. Show a visible sentiment perspective selector: Public perception (default), Article tone, or Business impact. A fresh tab session does not see a stored analysis just because one exists in PostgreSQL.
5. Explicitly click **Analyse Article** after choosing a standard perspective (or accepting the default). The action reuses a completed shared record or generates the factual summary and all three assessments in one request. The chosen perspective determines which assessment is shown first. Searching, selecting an article, or switching perspectives never starts inference.
6. Display a clear processing state while analysis is being generated.
7. Automatically persist the article metadata, validated AI summary and all standard sentiment assessments and their rationales in PostgreSQL before returning a successful analysis response, then display the stored result. No separate Save button or user confirmation is required. This ensures the analysis is reusable and avoids unnecessary repeated OpenAI calls.
8. After an explicit request succeeds, show the result in Search News. Keep its ID in tab session storage so the same tab can restore it after reload by read-only GET. Only a separate **Save Analysis** click adds a persistent browser bookmark. If analysis fails, display an understandable error and offer retry.

### Workflow B — Retrieve saved analyses

1. Open the explicitly visible **Saved Analyses** navigation view, independently of search.
2. Retrieve only explicitly bookmarked analyses, with article metadata and analysis information, newest bookmark first.
3. Select or expand a saved article to read its shared factual summary, choose any of the three stored sentiment perspectives (public perception default), and access the original news source. Switching perspectives is retrieval/display only. If the optional custom feature is implemented, the user may separately request a private custom assessment for the saved article.
4. Reloading the page or returning later must retrieve the same stored analysis from PostgreSQL, without generating it again.

### UI expectations

- Two clearly accessible views: Search News and browser-local Saved Analyses. A simple master-detail layout is preferred for search; the saved view may use a list with details or expandable entries.
- Article analysis states: not analysed (action available), processing (progress indicator), completed (stored analysis visible), failed (error and retry).
- Each interaction should remain usable on ordinary desktop and mobile screen sizes. Provide helpful loading, empty and error states. Disable redundant clicks while a particular request is in progress, but enforce concurrency guarantees on the backend as well.
- Keep the interface visually clean, focused on the news and analysis. No charts, account pages, broad dashboard features or decorative metrics are required.

### Required UI disclosures and placement

The reviewer must understand the scope without reading the README or opening an information tooltip. Use short, visible text at the point where each limitation matters. The following wording is recommended for the current GNews free-tier integration; equivalent concise wording is acceptable, but the meaning and placement are required.

| UI location | Required information / suggested copy |
|---|---|
| Search News, immediately below the search controls (visible even before searching) | “Search news from the last 30 days. News is provided with a 12-hour publication delay.” |
| Search results heading | “Newest first · Ordered by publication date, not relevance.” Explain that matching articles are displayed chronologically, not ranked by importance or relevance. |
| Search result list and selected article detail | Label the available text “Article excerpt”. Provide a clear “Read original article ↗” link to the original publisher. Do not label an excerpt as the full article. A concise notice near the results may state “Only article excerpts are available in this app.” |
| Selected article, adjacent to the Analyse Article button before inference | “AI analysis is based on the available article excerpt, not the full article.” Show the standard perspective selector (public perception selected by default). Explain that one analysis saves all three standard perspectives, while the selected perspective determines the initial result shown. These must be visible before the user requests analysis. |
| Completed analysis, including when opened from Saved Analyses | Label the summary “AI summary” and keep the excerpt-basis disclosure visible next to the analysis (e.g. “Based on the available article excerpt, not the full article.”). Show “Estimated public sentiment” as the default perspective, with equally accessible Article tone and Business impact alternatives. Show the label and short rationale for each selected perspective; communicate that these are AI assessments, not measured opinion or guaranteed outcomes. Switching perspectives must not call OpenAI. |
| Saved Analyses view | Distinguish saved analysis date from original publication date; explain that bookmarks are local to this browser. The 30-day discovery limit does not remove saved analyses. |

Do not hide these essential disclosures in tooltips, a collapsed help panel, or documentation alone. Do not imply full-text access, real-time coverage, measured public opinion or relevance ranking. Retain the disclosure alongside persisted results, not just while the article is being searched. Avoid duplicating lengthy notices in every result card; use a list-level note and a concise excerpt label on selected details.

### Indicative UI wireframes for implementation

These text wireframes describe information hierarchy, visible user actions and states, not pixel-perfect styling. Use the actual article/provider data, not the illustrative examples or hardcoded production UI state. The desktop design preserves search context while inspecting an article. On narrow screens, stack the results and details in a sensible order. Use clear navigation and a restrained, readable professional visual style.

**A. Search News — selected unanalysed article**

```text
+------------------------------------------------------------------------+
| Browse Topic AI                 [Search News]    [Saved Analyses]       |
+------------------------------------------------------------------------+
| Search news                                                            |
| [ Enter a topic or keyword                                  ] [Search] |
| Search news from the last 30 days. Provider has a 12-hour publication delay.   |
+-----------------------------------+------------------------------------+
| Search results                    | Selected article                   |
| Newest first · By publication     | [Article headline]                 |
| date, not relevance               | Publisher · Publication date/time  |
| Only excerpts are available.      |                                    |
|                                   | Article excerpt                    |
| > [Article headline A]            | [Available article excerpt...]      |
|   Publisher · Publication time    | Read original article ↗                |
|   [Brief article excerpt...]       |                                    |
|                                   | AI analysis is based on the        |
|                                   | available excerpt, not the full     |
|   [Article headline B]            | article.                           |
|   Publisher · Publication time    |                                    |
|   [Brief article excerpt...]       | Sentiment perspective              |
|                                   | (●) Public perception              |
|                                   | ( ) Article tone                   |
|                                   | ( ) Business impact                |
|                                   | All three perspectives are saved.  |
|                                   | [Analyse Article]                  |
+-----------------------------------+------------------------------------+
```

**B. Search News — selected article with completed analysis**

Keep the same header, search controls, result ordering notice and result list as in A. The selected article detail panel retains the article headline, source, publication date, excerpt and original publisher link. Below it, present:

```text
+----------------------------------------+
| Article analysis                       |
| Based on the available article excerpt,|
| not the full article.                   |
|                                        |
| AI summary                             |
| [Concise grounded summary...]          |
|                                        |
| Sentiment perspectives                 |
| [Public perception] [Tone] [Business]  |
| Estimated public sentiment   Positive  |
| [Brief rationale for this perspective]  |
| AI estimate, not measured opinion.     |
|                                        |
| [Save Analysis]     |
| Analysed: [date/time]                   |
+----------------------------------------+
```

Show a completed analysis after the user explicitly requests it or returns to it within the same tab session. Do not mark search results based on shared analysis availability. While the explicit request is processing, show “Analysing article…” and prevent repeated submission for that article; keep other articles usable. On failure, offer retry. With no selected article, show a simple instruction to select one. Provide initial, loading, empty-results and search-error states.

**C. Saved Analyses — retrieve previously completed analysis**

```text
+------------------------------------------------------------------------+
| Browse Topic AI                 [Search News]    [Saved Analyses]       |
+------------------------------------------------------------------------+
| Saved analyses                                                         |
| Saved on this browser · Most recently bookmarked first                  |
+-----------------------------------+------------------------------------+
| [Article headline A]              | [Article headline A]               |
| Publisher · Published [date/time] | Publisher · Published [date/time]  |
| Public sentiment: Positive        | Article excerpt                    |
| Analysed [date/time] · View        | [Available excerpt...]             |
|                                   | Read original article ↗                |
| [Article headline B]              |                                    |
| Publisher · Published [date/time] | AI summary                         |
| Public sentiment: Neutral         | [Stored summary...]                |
| Analysed [date/time] · View        | Based on available excerpt, not    |
|                                   | the full article.                  |
|                                   |                                    |
|                                   | Sentiment perspectives             |
|                                   | [Public] [Tone] [Business impact]  |
|                                   | Positive · AI estimate (Public)    |
|                                   | [Brief rationale]                  |
|                                   | Analysed: [date/time]              |
+-----------------------------------+------------------------------------+
```

A list with expandable details in the saved view is also acceptable. Bookmarked analyses remain reachable regardless of their original publication date. If there are no saved analyses, communicate the empty state and offer navigation back to Search News. This view is a retrieval workflow; opening an analysis must not call OpenAI.

## 4. AI analysis contract

### Core shared analysis (required by Milestone 2)

Generate one factual summary and all three standard sentiment perspectives together in one OpenAI request where feasible. A summary is broadly reusable, while sentiment depends on the audience or analytical perspective. The goal is to demonstrate useful AI-assisted interpretation, not only generic text classification.

- **AI summary:** concise factual summary grounded in the provided article material; shared across all perspectives.
- **Estimated public sentiment (default):** how the reported event would likely be perceived by a general audience, not the author's tone or the effect on a specific company. This estimates perception, not measured public opinion.
- **Article tone:** the author's framing of the event or subject, based on the available language. Distinguish how the article is written from the likely public reaction.
- **Business impact:** the potential effect of the reported event on a focal business or organisation identifiable from the article. Identify the target and qualify uncertainty; do not imply a stock-price prediction or investment recommendation. If there is no meaningful identifiable business target or evidence for an assessment, return an explicit not-applicable state rather than a misleading neutral label.

For each applicable perspective, return exactly one label (`positive`, `neutral`, `negative`) and a concise rationale grounded in the excerpt. Neutral represents a balanced or unclear assessment. Inapplicable business impact is a separate state, not a fourth sentiment score. Avoid speculative claims unsupported by the excerpt. Keep all standard results shared, persisted, and reusable; default to public sentiment everywhere. Allow the user to choose a standard perspective before clicking Analyse Article, with public perception preselected; display that chosen assessment first when the combined result returns. Allow switching among the three views without extra API calls or regenerating the summary, both from Search News and Saved Analyses. Clearly identify which perspective and (for business impact) target the label refers to. Saved-list badges, if shown, use the default public assessment with an explicit label.

Illustrative example: workforce reductions may generate negative public sentiment, neutral article tone, and potentially positive business impact for the employer (cost reduction), subject to uncertainty. They need not agree. No target-specific market forecast is required.

### Optional custom perspective (only after Milestone 2)

Allow the user to explicitly request a short custom perspective, such as the potential impact on a named supplier, a competitor or consumers in a particular market. If implemented, provide a clearly labelled input and Analyse Perspective action after the standard analysis. Use the existing article material, generate only the custom assessment and short rationale, and do not regenerate or modify the shared factual summary or standard assessments. Validate bounded input and output, handle uncertainty and inapplicability, and apply the same excerpt-limit disclosure and quota protections. Treat the user's description as data, not unrestricted system instructions.

Custom output is private to the requesting browser session, not saved to PostgreSQL or the shared history, not accessible to other users and not used as a shared cache entry. Use session-local transient UI state and avoid logging custom text or results. No user identity, persistent personalised history or cross-session access control is needed. Use a separate explicit request/endpoint if implemented; no core workflow should depend on it. If sufficient time or reliable verification is unavailable, omit the entire optional feature.

Validate model output independently against the agreed schema. Treat source content as untrusted data. Handle invalid outputs, timeouts and provider failures explicitly; do not save invalid or incomplete results as completed analyses. Model-quality optimisation is not an assessment focus.

## 5. REST API and concurrency behaviour

The following is an indicative API contract; Codex should refine details alongside the implementation and document them.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/news?q=...` | Search articles and include per-article `search_state` |
| POST | `/api/analyses` | Explicitly request analysis of a selected article |
| GET | `/api/analyses/{id}` | Retrieve individual analysis or processing state |
| GET | `/api/health` | Deployment/health verification |

Make search and retrieval safe, read-only operations. POST initiates analysis. Return the newly created analysis, the already-completed analysis, or a processing-state response (e.g. HTTP 201, 200, or 202 respectively). Use reasonable polling or another simple agreed mechanism to observe an in-progress result.

Each search result includes `search_state`: `null` if no PostgreSQL record exists for the article, otherwise `{id, status}` referencing the existing record. The UI does not use this metadata to show results or trigger retrieval. See [design.md](./design.md) for the response contract.

The analysis POST resolves the `article_id` to a server-controlled snapshot before starting inference. Do not accept client-provided URLs or excerpts as analysis input or fetch publisher pages from the backend. A publisher link is for browser navigation only. Search is read-only with respect to PostgreSQL, and missing article material cannot start inference.

### Concurrent users

- Different articles can be analysed independently.
- Requests for the same article reuse one stored result and avoid duplicate AI calls during normal concurrent operation.
- Use a stable article identity (e.g. provider ID or normalised canonical URL) and PostgreSQL-backed atomic coordination/uniqueness. The first successful claim owns processing; other requests observe the same record and its state.
- Do not keep a database transaction open for the duration of an external API call. Define bounded timeouts and a recovery policy for failed or stale processing attempts.
- Do not claim exactly-once external API execution under every crash/recovery scenario. Document the relevant limitations.
- The database schema, repository methods and precise HTTP request/response schemas are implementation decisions for Codex to develop in accordance with these behaviours, not prescribed here.

## 6. Repository structure and code organisation

Use a compact, conventional hierarchy; adapt the exact names and dependencies to the codebase rather than create empty directories or needless layers.

```text
browse-topic-ai/
├── backend/
│   ├── main.py          # Application entrypoint and wiring
│   ├── api/             # REST endpoints and validation
│   ├── services/        # Business logic and analysis orchestration
│   ├── providers/       # News and OpenAI integrations
│   └── db/              # Persistence, models and database operations
├── frontend/
│   ├── index.html
│   ├── css/
│   └── js/
├── tests/
├── requirements.txt    # Or equivalent Python dependency manifest
├── .env.example
├── .gitignore
├── README.md
├── AGENTS.md
├── engineering_case_study.md
└── TECHNICAL_SPEC.md
```

Do not accumulate unrelated features in the entrypoint or one giant frontend script. Separate responsibilities in a way that makes it easy to locate and modify key behaviour without AI. Conversely, avoid speculative abstractions, excessive tiny modules and additional deployable services. Use mock implementations only behind stable boundaries, as prescribed in `AGENTS.md`.

## 7. Deployment and reviewer access

Deploy the frontend and FastAPI backend together to Railway and provision PostgreSQL. Configure secrets and database connection via server-side environment variables. Verify the deployment works before building substantive features.

Use a lightweight shared demo credential (HTTP Basic Authentication over HTTPS or a comparably simple server-side protection) for the hosted application to protect the supplied OpenAI and news API keys from anonymous consumption. Protect both UI and analysis/search API endpoints. A minimal non-sensitive health endpoint may remain accessible if required by hosting. No individual accounts, login system or user-specific data are needed. Avoid credentials in URLs, frontend bundles, logs and source control. Consider bounded request/rate limits appropriate to the API quotas.

The human will provide the app URL and demo username/password through the private assignment submission where practical, or via direct email to the reviewers. Include a clear note that credentials are supplied separately; never publish the actual credentials in the repository. Test access in a fresh/incognito browser session, including authenticated API use and rejection of unauthenticated protected requests. Document platform usage limits and any cold-start or availability constraints. Keep the demo available for the review period, subject to quota/hosting limitations.

## 8. Milestones and acceptance criteria

No individual task time allocations. The project deadline is specified in the assignment brief.

### Milestone 1 — Deployment skeleton

- Minimal frontend is served successfully on Railway; HTML, CSS and JavaScript load.
- A basic FastAPI endpoint is reachable.
- PostgreSQL is provisioned and connectivity is demonstrated.
- Local and hosted configuration are documented, with secrets managed safely.
- Human verifies the deployed skeleton before substantive feature development. Any temporary/mock functionality is isolated behind the appropriate boundary.

### Milestone 2 — Complete product

| Acceptance criterion | Observable evidence |
|---|---|
| Real recent-news search | Enter query in UI; receive real matching API results within the rolling 30-day window, newest first, with publication metadata and provider freshness limits communicated |
| Article selection is useful | Details and analysis status visible, search context retained |
| Explicit AI analysis | User can choose a standard perspective before the Analyse button triggers real OpenAI generation for an unanalysed article; public perception is selected by default. Search, article selection and perspective selection alone do not trigger inference. The chosen result is displayed first after generation |
| Valid analysis | One factual summary and three standard perspectives (public perception default, article tone, business impact), each with a valid label and concise rationale; business impact identifies its target or is marked not applicable |
| Perspective reuse | Switch among stored standard perspectives in Search News and Saved Analyses without further OpenAI calls; shared summary and all standard results persist across sessions |
| UI transparency | Search page visibly explains the last-30-days window, 12-hour delay and publication-date ordering (not relevance); article text is labelled as an excerpt and links to the original; analysis displays its excerpt basis before generation and on completed/retrieved results, with sentiment labelled an AI estimate |
| Durable persistence/retrieval | A successful analysis is automatically saved before returning success, without a separate Save action; it remains reusable in search and, if bookmarked, appears in Saved Analyses after reload or application restart, including after the article ages out of the search window |
| Duplicate prevention | Repeated requests to the same article reuse existing result without new AI inference |
| Concurrent requests | Two concurrent requests for same article share one completed result during normal execution; different articles are independent |
| Failure handling | Invalid searches, no results, provider errors and analysis failure produce usable feedback and appropriate retry behaviour |
| Shared workspace | A fresh tab does not automatically show an existing analysis. Clicking Analyse Article reuses the same stored result; bookmarks remain local to the browser profile |
| Reviewer access | Live app works in a fresh browser with supplied credentials; unauthorised requests blocked |
| Reproducibility | README setup and test instructions verified; clean GitHub repository with no credentials |

Verify through automated tests (including PostgreSQL-dependent invariants), targeted live API smoke tests and human interaction with the actual deployed application. Do not rely solely on passing backend tests as evidence of complete user workflows. Record actual evidence and remaining limitations honestly.

## 9. Scope boundaries and handover

**Required:** core search, explicit analysis (one summary plus three standard sentiment perspectives with rationales), persistence and retrieval, meaningful UX and REST contract, concurrent request handling, live deployment and GitHub repository.

**Optional only after required functionality is verified:** session-private custom perspectives (highest-priority AI enhancement), history search/filtering, additional article filters, short walkthrough video, extra visual polish.

**Personal bookmarks (optional enhancement brought forward for UI review):** Keep generating and persisting standard analyses as shared records. Add a separate **Save Analysis** action to bookmark a completed result, including one generated by another user. The personal **Saved Analyses** view lists only explicitly bookmarked results; shared results are reusable through search, without a separate shared-history view. Removing a bookmark would not delete the shared result or trigger inference. The proposed no-account implementation stores only analysis IDs in browser storage and labels the list **Saved on this browser**. Bookmarks survive reloads in the same browser profile but do not sync across devices or distinguish people sharing a profile. Account-level saves are out of scope. The shared records still persist independently of bookmarks.

**Not required:** individual accounts, full article scraping, news relevance optimisation, agent frameworks, vector databases, message queues, microservices, stock-price forecasting, personalised persistent analysis history or model evaluation infrastructure.

Deliver the GitHub repository link and live app link through the specified assignment process. If the repository is private, invite `nicholas-greenwood`, `mohammad-chaudry`, and `JakeMartin-ICL`. Provide demo credentials privately and optionally a short walkthrough video. The README should explain setup, architecture, API contracts, decisions, tests, and known trade-offs.
