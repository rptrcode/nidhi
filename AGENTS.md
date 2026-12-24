# Project Rules for Nidhi Wealth

Extends the global architecture and coding standards in `/home/sptr/.codex/AGENTS.md`. These rules describe how they apply to this project.

## Tech stack and layout

- **Backend:** Python, FastAPI, Pydantic, and SQLite. Put feature code under `app/modules/<feature>/`, cross-cutting infrastructure under `app/core/`, and application wiring in `app/main.py`. Use thin routers, `Annotated` dependencies, service-owned business rules, and repository protocols. Access another feature through its public `__init__.py` contract.
- **Android:** Kotlin and Jetpack Compose under `android/`. Organize by feature and keep shared HTTP and configuration code in the Android core package. Composables render screen state and emit intents. ViewModels coordinate API calls, pending actions, and screen state. Use FastAPI for saved records and financial calculations.
- **Desktop web:** Treat `frontend/` as a prototype reference. Apply the global native ES module, API client, and PWA rules when building desktop screens in the standard `static/js/modules/` and template layout.

## Project workflow

- Read `docs/roadmap.md` before selecting a slice. Complete the local FastAPI foundation before the Android pilot. Start with accounts, then manual transactions. Deliver each client-facing slice through its FastAPI contract and verify it on Android once the shell exists.
- Treat `backend/`, the current API, and the prototype database schema as references for behavior and fixtures. Establish the long-term implementation one slice at a time. Prototype endpoints, startup scripts, and schemas carry no compatibility commitment. Keep prototype data intact by using a separate development database for the new application. Once an API or schema has been shipped, use explicit migrations or contract changes for supported clients.
- Use Google Android CLI for Android builds, tests, deployment, and device inspection. Keep the checked-in Gradle wrapper as the build system behind the CLI. Use ADB for USB reverse forwarding and other operations the CLI does not expose. Prefer an authorized Android phone for app smoke tests, with disposable backend data and USB forwarding for local development.
- Keep Android’s USB stay-awake setting enabled on the authorized test phone between sessions. Preserve other charging modes when setting it and leave the USB setting enabled after smoke tests.
- Document affected modules and files before editing. Run the relevant existing tests, and update the roadmap when delivery order or scope changes. Update `README.md` when setup or public interfaces change. Consult `TROUBLESHOOTING.md` for documented issues and record reusable fixes there.
- Add a short ADR under `docs/adr/` when implementing a significant architectural change, such as authentication, remote access, attachment storage, or Drive backup.
- After each coherent batch of changes, explain it in a progress update before moving on. This applies to source code, tests, documentation, configuration, agent rules, and operational changes. Name the affected files, modules, or settings, say what changed and why, and identify the specific global or project rules the changes follow.
- End every planning or implementation response with an **Agent rule compliance** section. For plans, state the intended modules, files, boundaries, and acceptance checks. For implementations, cite the changed files and summarize what each change does, why it was needed, and how it follows the applicable rules. Report verification results and disclose deviations, pending checks, and blockers.

## Runtime and data

- Keep the existing local development port `9169`. Use an isolated SQLite database and bundled sample data for development checks. Keep the local Android debug server URL configurable. Require authentication and HTTPS before providing remote access to personal records.
- Keep credentials, production databases, personal SMS, statements, and attachments out of source control, fixtures, and logs. Supply credentials through environment variables or host-managed configuration.
- The server owns committed transactions, balance updates, account matching, and duplicate detection. Confirm writes using returned server state. Android may retain explicitly pending imports or captures until the server confirms them. Use idempotent submission where background retries are possible.
- Exercise restores against a separate database before replacing live records. Preserve attachment references when media enters the backup format.
