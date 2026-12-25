# Nidhi Wealth Project Roadmap

Nidhi Wealth (**ನಿಧಿ**) will be a single-user personal finance and bill-obligation app for India, with a desktop web interface and one Android app. Both clients will view and organize the same person's financial records. Android will add bank and card SMS import, bill/renewal reminders, and calendar actions. The desktop will host FastAPI, SQLite, and background backup processing. OCI will provide remote HTTPS access. Google Drive will hold encrypted backups that can restore the app after loss of the desktop.

> **Scope note:** Personal journaling, habits, general non-finance tasks, item photos, voice notes, and OCI/Colab workflows have been moved to the separate **ಸ್ಮೃತಿ (Smruthi)** project (`/home/sptr/code/smruthi-journal/`). Nidhi Wealth stays focused strictly on personal finance and finance-related obligations (bills, card statements, utilities, subscriptions, and vehicle renewals).

## Starting point

The [project README](../README.md) documents a single-user FastAPI and SQLite app with a responsive web frontend. It already covers INR dashboards, bank accounts, credit cards, wallets, cash, budgets, vehicle records, utilities and other due dates, statement import, manual SMS paste and parsing, and JSON export and restore. Use the prototype to learn the workflows and reuse useful parser fixtures and test cases. Phase 0 can define fresh API contracts and a fresh SQLite schema. Use a separate development database so prototype data stays available.

## Target architecture

| Component | Responsibility |
|---|---|
| Desktop web | View and organize accounts, transactions, budgets/quotas, bills, renewals, and finance calendar views. |
| Android | Native Kotlin and Jetpack Compose for personal finance workflows, bank/card SMS import, bill/renewal reminders, and Calendar handoff. Use the same FastAPI endpoints for normal reads and edits. |
| Local desktop | Run FastAPI and SQLite, and perform background work such as encrypted backups. The server is the source of truth for shared records. |
| OCI VM | Serve the public HTTPS hostname through Caddy. Forward traffic to a loopback-bound reverse SSH port opened by the desktop. Run the desktop app and tunnel as restartable services. |
| Google Drive | Store downloadable, versioned, age-encrypted backup files in the user's Drive and support restoring them from a fresh install. |

Keep the backend a modular monolith. Build one slice at a time under `app/modules/`. Use matching modules under `static/js/modules/` when the desktop web client enters delivery. Keep routers thin and business rules in services, with repository protocols around persistence. Modules should use public contracts for cross-feature reads and actions. Put SMS deduplication, account matching, saved edits, and validation behind shared server contracts. Add brief ADRs under `docs/adr/` when implementing significant decisions such as remote access and auth, attachment storage, or Google Drive backup.

- **Master feature status:** See [docs/features.md](features.md) for the complete committed feature backlog by area (`Done`, `In progress`, `Planned`, `Deferred`).
- **Uncommitted ideas & open questions:** See [docs/ideas.md](ideas.md) for `Not planned` concepts, short-term/long-term follow-on candidates, and decisions to confirm during implementation.
- **Runbooks:** [Remote access](remote-access.md) · [Local backup](local-backup.md) · [Drive backup](drive-backup.md)

## Architectural hardening

Address these structural cleanup slices in order before or alongside upcoming feature phases so module boundaries, remote routing, backups, and Android screens stay maintainable as the app grows.

| Step | Status | Scope | Why / Risk if skipped | Acceptance check |
|---|---|---|---|---|
| A1 | Done | Sync `deploy/oci/Nidhi.Caddyfile` with all registered FastAPI routes (including `/api/transactions/incomes`, `/api/transactions/incomes/*`, and `/api/reminders/statements`) and add a pytest check preventing route-allowlist drift. | Caddy on `colorcode-vm` fails closed (`404`) for unlisted paths. Because physical-phone builds only use OCI HTTPS, newly added FastAPI routes (currently incomes and statement reminders) silently return `404` on the phone even when local tests pass. An automated check prevents drift on every future slice. | Verified: `tests/test_caddy_routes.py` passes; deployed to `colorcode-vm` (backup `Nidhi.Caddyfile.before-a1-routes`), `caddy validate` passed, Caddy `active`, sibling sites `vaani`/`taranga` return `200`, and `https://nidhi.siritech.cc` returns `200` health, `401` on accounts/card-payments/incomes/reminders, and `404` on `/docs`, `/openapi.json`, and `/unknown`. |
| A2 | Done | Remove the 17-permutation `legacy_*_schema` backup validation helpers in `app/modules/backups/repository.py` and ad-hoc legacy `ALTER TABLE` shims; validate snapshots strictly against the current release schema plus SQLite integrity/FK checks (no pre-release backward-compatibility matrix). | Because the app is unpublished and in pre-release development with no customers, carrying 17 hand-coded legacy schema permutations adds pure complexity and doubles with every new table or column (wallets, snapshots, tasks, habits, journal). Validating only the current schema keeps backups clean and linear until first release. | Verified: zero `legacy_*_schema` or `ALTER TABLE` shims remain; `test_backups.py` verifies current-schema snapshot/restore and incompatible-schema rejection; full pytest suite passes and `nidhi-api.service` is healthy after restart. |
| A3 | Done | Remove the `accounts` ↔ `transactions` circular import in `app/modules/accounts/dependencies.py` and standardize cross-module foreign-key and deletion ownership across `expenses`, `incomes`, and `card_payments`. | `accounts` currently hides a circular dependency via a runtime inline import of `transactions`, and deletion rules are split (`incomes` uses `ON DELETE CASCADE` while `expenses` and `card_payments` rely on manual SQL deletes). Left unfixed, adding transfers or snapshots risks orphaned records and fragile module wiring. | Verified: `app/main.py` wires `account_delete_hooks`, zero `transactions` imports remain in `app/modules/accounts/` (`test_accounts_module_has_no_transactions_import`), `incomes` has no cross-module FK, full pytest passes, and `nidhi-api.service` is healthy after restart. |
| A4 | Done | Decompose Android `MainActivity.kt` into a thin entry point (extracting navigation shell, biometric helper, and calendar intent launcher) and split oversized ViewModels (`BankSmsViewModel`, `ExpensesViewModel`) by cohesive flow. | `MainActivity.kt` (452 lines) mixes lifecycle, biometric prompts, fullscreen setup, Calendar intents, session `ViewModelStore` management, and 11-screen routing, while `BankSmsViewModel` (406 lines) and `ExpensesViewModel` (317 lines) exceed the ~250–300 line cohesion limit. Splitting now avoids regressions before Tasks, Calendar, Habits, and Journal add more screens. | Verified: `MainActivity.kt` (88 lines), `OwnerAppShell.kt` (281), `BankSmsViewModel.kt` (222), `ExpensesViewModel.kt` (213), `DeviceAuthHelper.kt` (53), `CalendarReminderLauncher.kt` (42), `BankSmsState.kt` (89), `BankSmsQueueCoordinator.kt` (124), `ExpensesState.kt` (85), `AccountHistoryLoader.kt` (83). `testRemoteUnitTest` and `android build :app@remote` passed; `com.nidhiwealth.remote` delta-installed and launched cleanly on `SM_A356E` over wireless ADB (PID active, zero `AndroidRuntime:E` crashes). |
| A5 | Done | Remove the direct `sqlite3` import from `app/modules/backups/service.py` (translate `sqlite3.Error` inside `SQLiteSnapshotStorage`) and split `app/modules/transactions/repository.py` by concern (ledger writes vs. SMS receipts / paginated activity queries). | `backups/service.py` leaks a storage-layer `sqlite3` dependency into the service layer, and `transactions/repository.py` (349 lines) combines five distinct concerns in one file. Cleaning both keeps the backend aligned with pure-service and file-cohesion standards before more ledger types arrive. | Verified: AST test confirms zero `sqlite3` import in `backups/service.py`; `transactions` split into `repository.py` (252 lines), `sms_repository.py` (143), and `queries.py` (52) with zero direct `FROM accounts` queries; `62 passed, 1 skipped` and `nidhi-api.service` healthy after restart. |

### Recommended execution order

1. **Unblock remote routes & simplify schema validation (`A1` → `A2`):** Align `deploy/oci/Nidhi.Caddyfile` with registered FastAPI routes + automated route-coverage test (`A1`), then remove the 17-permutation `legacy_*_schema` helpers and ad-hoc legacy `ALTER TABLE` shims (`A2`) so backups validate cleanly against the current schema before adding new tables or columns.
2. **Close `In progress` milestones:** Finish Credit-card milestone (`C1`, `C4`, `C5`), Overview account groups/detail, extended manual ledger & SMS review, and card statement reminders + Calendar handoff.
3. **Complete structural cleanup (`A3` → `A4` → `A5`):** Remove the `accounts` ↔ `transactions` circular import (`A3`), decompose Android `MainActivity.kt` and oversized ViewModels (`A4`) before adding new Android screens, and clean up `backups/service.py` and `transactions/repository.py` (`A5`).
4. **Complete Android UI revamp (`U2` → `U3`):** Finish revamping the remaining Android detail/form screens (`U2`) and UX polish (`U3`) on top of the `U1` design system.
5. **Deliver next `Planned` slices in dependency order:** Finance & SMS extensions (wallet/cash accounts, expense search, bank/EPF snapshots, categories/tags, dashboard/trends/quotas + `U4` analytics/category UI, transfers/recurring bills, vehicles & renewals), Phase 3 Desktop web (`static/js/modules/`), and Phase 4 Finance bills, renewals, calendar & notifications. Complete deferred Phase `1.5` and `1.6` (independent key custody, desktop-loss Drive restore proof, OAuth publishing, and full Galaxy rehearsal) before storing real personal records.

## Delivery phases

### Credit-card milestone

Implement this milestone in ordered slices. Keep card balances and payment writes server-owned. Android tests must use the HTTPS-only remote build and OCI endpoint.

| Step | Status | Scope | Acceptance check |
|---|---|---|---|
| C1 | Done | Add typed bank and credit-card accounts, card limit, outstanding balance, and payment due day in `app/modules/accounts/`. (No pre-release legacy DB upgrade required.) | Verified in `tests/test_accounts.py` and `tests/test_card_transactions.py` (`49 passed`). |
| C2 | Done | Record card purchases and atomic bank-to-card payments in `app/modules/transactions/`. | Focused SQLite tests verify outstanding and bank balances, over-limit purchase rejection, overpayment rejection, wrong account-type rejection, and unchanged balances after failures. |
| C3 | Done | Add Android card account, purchase, and payment flows, including separate Finance and Credit cards screens. | HTTPS-only remote build installed. On the phone, created a synthetic card, recorded a ₹100 purchase, and paid ₹40. The UI showed server-confirmed balances. |
| C4 | Done | Deploy the tested API and updated `deploy/oci/Nidhi.Caddyfile` route allowlist to OCI (tracked with `A1`). | Verified over `https://nidhi.siritech.cc`: valid TLS, health `200`, protected card/income/reminder endpoints `401` without sign-in, `/docs`, `/openapi.json`, and `/unknown` `404`, sibling sites `vaani`/`taranga` return `200`. |
| C5 | Done | Run synthetic card purchase and payment acceptance flows on the connected phone through OCI HTTPS. | Verified ₹100 purchase, ₹40 payment, and ₹61 overpayment rejection on phone, plus ₹600 over-limit purchase rejection against a ₹500-limit temporary `Smoke Test Card` (HTTP 409 error shown, outstanding remained ₹0.00, temporary card deleted afterward). |

### Android UI revamp

Adopt a unified Material 3 card-and-pill design language (`#F4F6FB` canvas, white rounded cards, royal indigo `#4B5EC0`, aqua `#7AD7E2`, emerald `#16A34A` positive, coral `#DC2626` debit, tabular INR numerals) across all Android screens without altering server-owned business logic.

| Step | Status | Scope | Acceptance check |
|---|---|---|---|
| U1 | Done | Add `NidhiTheme` (Light + Dark), `NidhiComponents`, lightweight vector drawables, floating indigo pill bottom nav, branded Sign-In hero, Overview balance hero + quick actions + visual credit cards, Finance 3×2 operations grid, card-style Tasks/Journal/Settings, and direct suggested-account navigation from Bank Alerts. | Verified: `testRemoteUnitTest`, `lintVitalRemote`, and `assembleRemote` passed; `com.nidhiwealth.remote` installed and launched cleanly on Galaxy A35 (`RZCX917C3HD`) with zero `AndroidRuntime:E` crashes. |
| U2 | Done | Revamp the remaining 5 Android detail/form screens: `AccountsScreen` (live credit card preview + rounded form cards), `AccountDetailScreen` (hero balance + color-coded `+₹`/`-₹` 2-line transaction cards), `ExpensesScreen` (3 horizontal mode tiles, centered `₹` amount + quick chips, From → To card payment layout), `BankSmsScreen` (status-badged group cards + 2-line alert cards + highlighted top review card), and `ConnectionScreen`. | Verified: `testRemoteUnitTest`, `lintVitalRemote`, and `assembleRemote` passed (`https://nidhi.siritech.cc`); `com.nidhiwealth.remote` installed and launched cleanly on Galaxy A35 (`RZCX917C3HD`) with zero `AndroidRuntime:E` crashes. |
| U3 | Planned | Add Android UX polish: `PullToRefreshBox` across finance lists, swipeable horizontal credit-card carousel on Overview, ledger search bar on `ExpensesScreen` and `AccountDetailScreen`, floating snackbar confirmations for writes/deletes, and an upcoming credit-card due-date banner on Overview with 1-tap Pay Card. | Pull-to-refresh, card carousel, search filter, snackbars, and due-date banner verified on Galaxy A35 over OCI HTTPS. |
| U4 | Done | Add data-backed analytics & categorization UI: Overview monthly Income (`+₹`) vs. Spending (`-₹`) summary card + aqua-tinted Canvas area chart with `1W`/`1M`/`3M`/`6M` timeframe chips, category spending breakdown, monthly quota progress bars, and color-coded category pills with `"Uncategorized"` fallback. *(Distinct Wallet/Cash cards follow with the planned wallet/cash slice.)* | Verified against server-calculated FastAPI totals, YAML-configured categories & quotas on Galaxy A35 over OCI HTTPS (`testRemoteUnitTest`, `lintVitalRemote`, `assembleRemote`). |
| U5 | Planned | Add bilingual Android localization for **Kannada (`kn`) and English (`en`)** with **Kannada as the default language** (`res/values/strings.xml` in Kannada + `res/values-en/strings.xml` in English) and a persisted language switcher in Settings, keeping FastAPI contracts and SMS parsing language-agnostic. | Fresh install launches in Kannada by default; switching between Kannada and English in Settings updates all screens and persists across app restarts; `testRemoteUnitTest` and `assembleRemote` pass on Galaxy A35. |

### 0 Local FastAPI foundation and Android pilot

The pilot runs locally with synthetic data. The first workflow is creating an INR bank account and recording an expense. Start with the FastAPI core and connect Android once the account API is usable.

| Order | Status | Work item | Expected files or modules | Acceptance check |
|---|---|---|---|---|
| 0.1 | Done | Start the modular FastAPI app | `app/main.py`, `app/core/`, `README.md` | Verified `/api/health`, `/openapi.json`, and `/docs` on loopback port 9169. Verified domain error mappings to HTTP 404 and 409. |
| 0.2 | Done | Initialize the database and build accounts | `app/core/`, `app/main.py`, `app/modules/accounts/`, `tests/test_accounts.py`, `README.md` | Verified typed create/list responses, input validation, and persistence after restarting Uvicorn on port 9169 with the same disposable database. |
| 0.3 | Done | Prepare Android tooling and connect the app shell | `android/`, `README.md`, `TROUBLESHOOTING.md`, `docs/adr/001-android-shell.md` | Android CLI built and installed the debug APK on an API 36 x86_64 emulator. The app logged a successful health check, and FastAPI returned HTTP 200 to the emulator’s `GET /api/health` on port 9169. |
| 0.4 | Done | List and add bank accounts on Android | `android/` accounts feature | Installed with Android CLI on an authorized Galaxy A35 using USB forwarding to FastAPI on port 9169. Verified loading, empty, validation, saved, and connection error states. Created a ₹1,000.25 demo account and confirmed the exact balance after refresh and relaunch. |
| 0.5 | Done | Deliver one expense workflow | `app/modules/transactions/`, public accounts contract, Android transactions feature, `tests/test_expenses.py` | Verified atomic debit and ledger rollback. On the Galaxy A35, a blank expense left the ledger and balance intact, and a valid ₹125 expense reduced the balance from ₹1,000 to ₹875. |
| 0.6 | Done | Rehearse a clean run | `README.md`, `tests/test_expenses.py`, `android/tests/phone_smoke.py` | All 15 backend tests passed and Android CLI built and installed the APK. From a fresh SQLite database, verified the account and expense over USB forwarding to port 9169. After restarting FastAPI and relaunching Android, both showed the ₹125 expense and ₹875 balance. Verified the phone UI visually with ADB when the accessibility dump returned no tree. |

Use the global router, service, repository, and dependency wiring layout for each backend slice. Keep the Android screen logic in ViewModels and fetch committed state after writes. Record significant implementation decisions in `docs/adr/` as they are made.

#### Android command-line workflow

Google's Android CLI can scaffold a Compose project, set up the SDK, manage emulators, deploy builds, and inspect screens. Use Gradle wrapper tasks to build and test the project from a terminal, and `adb` to verify connected targets and collect device logs. See the [Android shell setup](../README.md#android-shell) for the project commands. [Android CLI overview](https://developer.android.com/tools/agents/android-cli)

| Option | Pros | Cons | Caveats | Recommendation |
|---|---|---|---|---|
| Google Android CLI | Speeds up project scaffolding, emulator management, and screen inspection. | Adds a host tool to install and update. | Verify the installed command set and host support during setup. | Use it for interactive prototype work. |
| Gradle wrapper and Android SDK tools | Provides repeatable build and test commands for local use and CI. | Device provisioning and screen inspection take extra steps. | Instrumented tests need a booted emulator or a connected phone. | Use as the project's documented verification path. |

After scaffolding, serialize every Gradle wrapper invocation with the shared cross-project lock (`flock /tmp/android-projects-gradle.lock ./gradlew assembleDebug`, `flock /tmp/android-projects-gradle.lock ./gradlew testDebugUnitTest`, and `flock /tmp/android-projects-gradle.lock ./gradlew installDebug`) from `android/`. Confirm a target with `adb devices`, inspect failures with `adb logcat`, and run `flock /tmp/android-projects-gradle.lock ./gradlew connectedDebugAndroidTest` after adding the instrumented smoke test. For the local Android Emulator, use `http://10.0.2.2:9169` in the debug configuration to reach FastAPI on the host loopback (physical phones always use the HTTPS-only `remote` variant). [Command-line builds](https://developer.android.com/build/building-cmdline) · [Command-line tests](https://developer.android.com/studio/test/command-line) · [Emulator networking](https://developer.android.com/studio/run/emulator-networking-address)

**Exit check:** Start with a fresh SQLite database. From Android, create an account with ₹1,000 and record a ₹125 expense. Confirm the ledger shows ₹125 and the API and Android both show ₹875 after the app and server restart. Verify invalid input returns a validation error and leaves the balance and ledger intact. Remote access, desktop parity, imports, and automatic SMS start in later phases.

### 1 Secure remote access and recovery

The single owner can use Nidhi Wealth from the Galaxy over mobile data and recover the Phase 0 records from Google Drive into a fresh FastAPI instance. The desktop remains the source of truth and serves FastAPI on `127.0.0.1:9169`. Use synthetic data throughout the deployment and recovery rehearsal.

| Step | Status | Implementation | Acceptance check |
|---|---|---|---|
| 1.1 | Done | Add owner sign-in and route protection in `app/modules/auth/` and `app/main.py`. | Verified sign-in, protected reads, and sign-out on live port 9169. Integration tests cover expiry, revocation, sign-in throttling, and disabled public docs. |
| 1.2 | Done | Add Android owner sign-in and an HTTPS-only remote test variant. | On the Galaxy over USB to port 9169, verified wrong-password and server-unavailable states, authenticated account and ledger reads, sign-out, and a new sign-in prompt after process relaunch. Built the remote variant and verified its HTTPS origin and disabled cleartext traffic. Live OCI HTTPS is tracked in 1.3. |
| 1.3 | Done | Deploy secure remote access using desktop services, a restricted SSH tunnel, and Caddy on `colorcode-vm`. | Public HTTPS is live with a trusted certificate. Health returned 200, unauthenticated accounts and expenses returned 401, and docs and unexpected paths returned 404. The OCI tunnel listener binds to loopback. Systemd reconnect was verified, and the owner reported the Galaxy mobile-data smoke test worked. |
| 1.4 | Done | Implemented host-only snapshot and restore commands in `app/modules/backups/` using SQLite's online backup API and a versioned finance archive. | Automated CLI and isolated FastAPI checks verified a committed ₹125 expense and ₹875 balance after restoring with fresh owner credentials. Corrupt and incompatible archives were rejected, and occupied destinations were preserved. |
| 1.5 | Deferred | Deployed age-encrypted uploads with owner-authorized `drive.file`, a daily staging timer, and the owner-only status route. See the [Drive backup runbook](drive-backup.md). | Verified a real Drive upload and download, isolated restore, fresh owner sign-in, one ₹125 expense, and a ₹875 balance. The staging job succeeded and the timer is enabled. The rehearsal used a desktop-local identity by owner request. Independent key custody, recovery without the original desktop, and the OAuth publishing status remain open. |
| 1.6 | Deferred | Rehearse remote use and recovery on the phone, and record the outcome in the runbook and roadmap. Verify the real hostname over mobile data and inspect restored data on an isolated instance. | Complete the phone checks below and record the observed reconnect and restore times. |

Deploy a public endpoint only after the local route-protection checks pass. Keep the desktop database and file storage on the desktop. Use an established session management approach, a restricted loopback SSH forward, and normal platform TLS validation. [OWASP session management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) · [OpenSSH server configuration](https://man.openbsd.org/sshd_config#PermitListen) · [Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https) · [OCI network security groups](https://docs.oracle.com/en-us/iaas/Content/Network/Concepts/networksecuritygroups.htm)

Use a consistent database snapshot and an encrypted archive for the Phase 1 finance data. Extend the format and restore checks to attachment files when attachments ship. [SQLite backup API](https://www.sqlite.org/backup.html) · [Google Drive authorization scopes](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)

Phase 2 proceeds with synthetic data while 1.5 and 1.6 are deferred. Revisit independent recovery key custody, recovery without the original desktop, OAuth publishing status, and the Galaxy rehearsal before relying on the deployment for personal records.

#### Galaxy phone verification

1. **Remote sign-in.** Install the HTTPS-only test build, turn off Wi-Fi, and remove the test USB forwarding. Open Nidhi Wealth on mobile data. Confirm that protected data is unavailable before sign-in. Sign in as the owner and verify the account and expense list. Sign out and confirm access is revoked.
2. **Remote write.** Create a synthetic ₹1,000 account and record a ₹125 expense. Refresh and confirm the ₹875 balance on the phone and through the desktop API.
3. **Tunnel recovery.** Interrupt the desktop tunnel while the phone is on mobile data. Confirm the app displays an unavailable state. Let the service reconnect, refresh the phone, and confirm the ledger has one expense and the balance is still ₹875.
4. **Drive restore.** Upload a backup containing that fixture. Download and validate it into a fresh, isolated FastAPI instance. Bootstrap fresh owner credentials there, then point the phone's test build at the isolated instance and sign in. Verify the same ₹125 expense and ₹875 balance. Confirm the primary database is intact and that the restore works with the desktop's original database absent from the restore environment.

Confirm the target hostname, OCI instance and SSH ingress source, desktop service account, Google OAuth configuration, restore key custody, and backup retention before deploying. Use one daily successful backup as the initial schedule and measure recovery time in the rehearsal. Record those decisions in ADRs under `docs/adr/` as the auth, deployment, and backup slices are implemented.

**Exit check:** The Galaxy signs in and records an expense over mobile data. The tunnel recovers from interruption. A fresh instance restores an encrypted Drive snapshot and the Galaxy confirms the recovered ledger and balance.

### 2 Android finance and bank SMS import

- **First slice (done).** Paste one supported bank debit SMS, including UPI, into Android. Preview the exact INR amount and masked account suffix, explicitly choose the saved bank account, then save. Repeating the same paste must return the existing expense without debiting twice. FastAPI verification covers preview, concurrent saves, and replay after restart. Verified on the Galaxy A35 with Android CLI and a disposable FastAPI instance. Preview left the ledger empty, and saving the ₹125.50 alert twice left one expense and a ₹874.50 balance.
- **Android navigation shell (done).** Group bank accounts, expenses, and bank-alert review under Finance. Put capture preferences in Settings and show bank balances on Overview. Include Tasks and Journal as landing screens for their later features. Verified all four destinations, finance entry points, and the SMS setting on the Galaxy using Android CLI.
- **Incoming bank debit alerts (done).** Opt in to capture supported incoming bank debits, including UPI, into a durable device queue. Optionally store four digits at account creation so review preselects a unique match. Confirm the account before posting. Keep a failed submission pending for retry. Verified with Android CLI on the Galaxy using a carrier-delivered synthetic SMS while the app was in the background. The unique suffix suggested Salary Account. After disconnecting and retrying, one ₹125.50 debit posted and the balance was ₹874.50.
- **Bank sender matching (done).** Remember a reviewed AXIS or HDFC link on an existing account. On the Galaxy, verified with simulated sender payloads that alerts sharing suffix 4521 were suggested and posted to their separate AXIS and HDFC accounts after owner confirmation.
- **Unattended bank SMS posting (done).** During a signed-in owner session, post new supported debit alerts through a unique confirmed sender and suffix link. Keep unknown and ambiguous alerts in review. On the Galaxy A35, an Android CLI smoke build injected synthetic sender alerts into the capture queue while the app was in the background. After USB reconnect, the ₹125.50 debit posted once, replay preserved the ₹874.50 balance, and both review alerts stayed queued.
- **Historical inbox import (done).** The private APK scans the selected received-date range on the owner’s Galaxy and queues supported debits for explicit review. Android CLI verified that the installer allowlisted `READ_SMS` and that Android granted and revoked it. A synthetic Galaxy scan excluded alerts outside the chosen day, and a repeat scan left two review candidates and an empty ledger. Explicit confirmation posted one ₹125.50 expense, leaving ₹874.50 and the unknown alert in review.
- Extend automatic capture to supported card alerts after bank debits. Keep manual paste and statement imports available.
- Store unsent candidates locally with retry status. Make submissions idempotent and check for duplicates across SMS, manual entry, and statement imports. Review ambiguous account matches and transfers before posting.
- Distribute the app privately to the owner. Keep SMS access opt-in, explain the requested access, and verify permission revocation works.
- **Exit check:** Import a supported alert while the app screen is closed. Replay a pending upload after reconnecting and confirm a single entry appears on both clients.

### 3 Desktop web interface and parity

Build the desktop client as a responsive web app that feels consistent with the Android app while using layouts suited to desktop screens. Treat `frontend/` as a prototype reference. Put production browser code under `static/js/` and templates, with feature modules under `static/js/modules/<feature>/` using `<feature>Api.js`, `<feature>View.js`, and `<feature>Controller.js`. Route network calls through `static/js/core/apiClient.js`.

- Start with an app shell and navigation that map to Android's finance destinations (Overview, Finance, and Bills/Reminders). Support desktop and narrow viewport layouts.
- Deliver Overview, accounts, and manual expenses first using the existing FastAPI contracts. Expand to income, editing, cards, transfers, recurring bills, and imports as their shared backend contracts are delivered.
- Add finance bills, renewals, statement reminders, and the monthly finance calendar as their APIs become available.
- Use authenticated HTTPS for remote access. Keep committed records and financial calculations server-owned, and render the UI from returned server state after writes.
- Preserve device-specific behavior on Android, including SMS access and local notification scheduling. The web client may offer calendar handoff where supported.
- **Exit check:** On desktop, sign in, create an account, record an expense, and confirm the resulting balance and ledger match the API and Android. Verify refresh and relaunch preserve server state, and exercise loading, empty, validation, and connection-error states on desktop and mobile-sized layouts.

### 4 Recurring bills, renewals, calendar, and finance reminders

- Provide a unified upcoming finance view covering credit-card statement due dates, recurring bills, utilities, subscriptions, and vehicle insurance/PUC/service renewals. Keep bill payment status linked to finance records.
- Add a monthly combined finance calendar showing saved transactions and statement/bill reminders, followed by filters, daily/monthly income and spending summaries, and projected recurring bills or salary dates.
- Store bill and renewal reminder preferences on the server and sync them to Android for local scheduling. Reconcile edits, snoozes, completions, and device restarts. Use ordinary notifications for bill reminders. Evaluate exact alarms only for a workflow that requires precise timing.
- Offer a prefilled Add to Calendar action first. Treat reading the device calendar and two-way calendar sync as separate opt-in features.
- **Exit check:** Edit a bill reminder on desktop, receive the updated notification on Android after sync, and confirm the earlier reminder has been canceled.

## References

- [Android inbox permission](https://developer.android.com/reference/android/Manifest.permission#READ_SMS)
- [Android alarm scheduling](https://developer.android.com/develop/background-work/services/alarms/schedule) and [Calendar Provider](https://developer.android.com/identity/providers/calendar-provider)
- [Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https) and [OpenSSH remote forwarding](https://man.openbsd.org/ssh#R)
- [Google Drive API scopes](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)
