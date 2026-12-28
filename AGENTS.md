# AGENTS.md — Aries engineering case study

## 1. Sources of truth and collaboration

- Read `engineering_case_study.md` in full before implementation. It defines the assignment and required handover. Read `TECHNICAL_SPEC.md` when supplied; it defines agreed product and technical decisions.
- The human owns the product, architecture and acceptance decisions. Codex accelerates implementation and verification. Ask before materially changing the agreed stack, user workflows, scope or deployment architecture; make routine implementation decisions independently.
- Identify explicit requirements, assumptions, ambiguities and dependencies. Maintain a concise requirements-to-acceptance map in the technical specification or `design.md`; record important implementation decisions and limitations as they arise.
- Do not treat the 23-hour deadline as a reason to add scope. Do not impose per-task time allocations. Prioritise a complete, dependable product before optional enhancements.
- Preserve existing repository instructions and unrelated work. Avoid broad rewrites or unnecessary changes.
- **Greenfield: no backward-compatibility obligation for temporary interfaces.** This project starts from scratch. Follow the current agreed design even when resuming work in a new Codex thread. Do not preserve obsolete routes, schemas, interfaces, fixture formats, or temporary behaviour introduced during earlier milestones merely because they already exist. Update callers and tests to match the current design; remove superseded code and obsolete tests rather than adding compatibility layers, fallback paths or tests for retired behaviour. Preserve current requirements and intentional data invariants, not historical implementation details.

## 2. Implementation workflow

- **Milestone 1 — deployment skeleton:** establish local and cloud execution early. Verify that the frontend serves HTML/CSS/JavaScript, a backend HTTP endpoint responds, PostgreSQL connectivity works, and required configuration can be supplied securely. Report actual observations and any remaining deployment blockers.
- Describe the complete user-visible workflow before implementing substantive features. Map each explicit requirement to a user-visible action or result, its API contract, and a concrete acceptance check. Review this with the human before building the full workflow.
- Validate the UI against that map: assuming the backend works, can a user actually perform every required action? Do not confuse a backend capability with a delivered product feature.
- Build in small vertical slices, connecting UI, API, business logic and persistence. Verify each meaningful increment before extending it. Prioritise the primary search/analysis workflow and retrieval of saved analyses over optional features.
- **Milestone 2 — complete product:** all required workflows work using real services and PostgreSQL, locally and in the deployed application. Verify this before expanding scope or polishing optional features.
- **Milestone mocks must respect the final architecture.** Each milestone will be checked through automated tests and the human operating the actual application. If a dependency is not yet implemented, mock it at the appropriate stable API, service, provider or repository boundary using the agreed contract. For example, stub the news or AI provider behind its adapter, or mock an agreed HTTP endpoint while developing the UI. Keep fixtures and mock-specific behaviour in test/demo adapters or controlled development configuration, not embedded in frontend components, route handlers or production business logic. Do not hardcode example-specific responses, conditions or workflow branches in application code to make a milestone pass. Design mocks so replacing them with real integrations requires minimal changes at the boundary, not refactoring the UI or domain logic. Clearly label mock/demo modes; never silently substitute fake data for real integrations in the final app.
- Make focused commits at meaningful verified checkpoints where permitted. Do not overwrite unrelated work or claim a commit, deployment or test succeeded without evidence.
- **Git execution environment:** Codex should run Git itself from the working local macOS shell. Use the terminal execution tool with `shell: "/bin/zsh"` and `sandbox_permissions: "require_escalated"` to run on the local host outside the Codex sandbox. This path was verified with `git status` and the Milestone 1 commit. It does not require the human to open a terminal or type commands. Use it for Git reads and writes, including incremental commits; push only when authorized. Only hand off exact commands to the human if this local execution path is unavailable or fails. Do not retry Git inside the Codex sandbox or change Xcode or system Git configuration to work around the known issue.

## 3. Engineering standards

- Optimise for readability, familiar technologies and maintainability. The human will be asked to modify this codebase in a subsequent live coding interview without AI. Prefer straightforward code over clever abstractions, unnecessary dependencies or framework-specific magic.
- Keep presentation, REST handlers, business logic, persistence and external API integrations appropriately separated; avoid overengineering and speculative infrastructure.
- Define clear REST contracts and validate inputs and outputs. GET retrieves state; POST explicitly initiates analysis. Use appropriate HTTP status codes and clear error responses.
- Design for concurrent users. Different articles should be processable independently; concurrent requests for the same article should reuse a single stored analysis and avoid redundant inference during normal operation. Enforce invariants in durable storage rather than relying only on frontend controls or process-local locks. Do not hold database transactions open during network calls. Document failure and recovery semantics; do not claim exactly-once external execution.
- Use reasonable external API timeouts, bounded retries where safe, and clear handling of failures. Validate the model response against a schema including the allowed sentiment labels. Do not persist incomplete output as a successful analysis.
- Keep all secrets server-side and outside version control. Use environment variables, an example configuration with placeholders, and appropriate `.gitignore` rules. Never print API keys in logs, tests, UI or documentation. Consider demo access restrictions and API quota protection before public deployment.
- Treat external article content as untrusted data. Render it safely, do not let it override AI instructions, and be transparent about limitations of available article content.

## 4. Verification and acceptance

- Derive tests from requirements and agreed acceptance criteria, not solely from the current implementation. Test normal behaviour, invalid input, empty states, external API failures, repeat requests, persistence across reloads and concurrent requests for the same article.
- Mock external services for routine automated tests. Use real PostgreSQL for checks that depend on database constraints, concurrency or persistence semantics. Never silently substitute a different database engine for those checks.
- Include a small live smoke test for the news and OpenAI integrations using available credentials. Avoid unnecessary API calls. A successful integration smoke test is not evidence of model quality.
- **GNews quota:** This project uses the free tier, with only 100 requests per day. Use mocked responses for routine tests and debugging, and make only the minimum live requests needed for smoke checks. Retries also consume the request budget; do not automatically retry quota-limit responses. Prefer staying on the free tier and ask the human before switching to a free trial or another plan.
- Verify the actual UI in a running browser, not just backend tests. Exercise each required user workflow from its visible entry point, including retrieval of saved analyses and loading/error states. Inspect the deployed application as well.
- After implementation, perform a separate acceptance review against the original brief and the agreed workflow. Where permitted, use an independent review pass or a fresh testing context, not only the assumptions of the implementation process. Flag missing behaviour even if all existing tests pass.
- Report what was actually run, what passed or failed, and what remains unverified. The human should be able to reproduce acceptance checks independently.

## 5. Handover and definition of done

- Provide a concise README with the product purpose, local setup, required environment variables, database setup, test commands, deployment instructions, API overview and key design decisions/trade-offs.
- Verify reproducibility from documented setup instructions. Keep the repository clean: no secrets, local database files, caches, generated dependency folders or unnecessary artefacts.
- Confirm the live app works from an external browser session and the GitHub repository contains the intended version. If private, ensure the three required reviewers can be invited; do not expose credentials or grant broader access than intended.
- Check every explicit assignment requirement and handover item. Provide the repository URL, deployed app URL, and optional walkthrough video only if actually available. Do not submit on the human's behalf without direction.
- Clearly disclose incomplete work, known limitations and unverified checks. Never fabricate results, conceal deficiencies, or present optional enhancements as core delivery.

**Core principle:** Understand requirements → expose the complete user workflow → implement a maintainable vertical slice → verify independently → deliver.
