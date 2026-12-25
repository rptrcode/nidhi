# Nidhi Wealth Feature Catalog

Master status table of all **committed** feature slices across the backend and clients.

- Execution order, architectural hardening (`A1`–`A5`), and delivery phases live in the [Project Roadmap](roadmap.md).
- Uncommitted / `Not planned` concepts and open design questions live in [Ideas & Parking Lot](ideas.md).
- Current setup, API endpoints, and build commands live in the [README](../README.md).

## Status definitions

- **Done:** Stated scope is implemented and verified.
- **In progress:** Implementation exists or is underway; remaining verification or follow-up steps are noted.
- **Planned:** Committed in scope; scheduled in the [roadmap](roadmap.md).
- **Deferred:** Paused until a prerequisite or pre-live-data gate is revisited.

Difficulty reflects implementation effort across FastAPI and Android. Dependency order in [roadmap.md](roadmap.md) takes precedence when selecting the next slice.

## Committed feature backlog

| Feature area | Difficulty | Priority | Status | Feature slice | Current scope, status notes, or dependency |
|---|---|---|---|---|---|
| Platform and owner access | Easy | Foundation | Done | Local FastAPI baseline | Verified health, OpenAPI, and Swagger UI over HTTP on `127.0.0.1:9169`. |
| Platform and owner access | Easy | Foundation | Done | Android app shell | Built and installed the debug APK on an API 36 emulator and verified its health check. |
| Platform and owner access | Medium | Foundation | Done | SQLite foundation and account create/list API | Verified an INR account survives an API process restart. |
| Platform and owner access | Hard | Release gate | Done | Authentication and OCI remote HTTPS | Owner sign-in, protected routes, HTTPS, and authenticated remote access are deployed and verified. |
| Accounts and overview | Easy | Core | Done | List and add bank accounts on Android | Verified on an Android phone against FastAPI on port 9169. |
| Accounts and overview | Easy | Core | Done | Remove accounts with transaction cleanup | Authenticated delete removes expenses, SMS receipts and links, and card payments atomically. Remote route and Caddy allowlist deployed. Backend route checks and remote build passed. |
| Accounts and overview | Medium | Core | Done | Overview account groups and account detail | Separate Banks/Credit cards groups, `AccountDetailScreen` paginated activity, and accurate `Income`/`Expense`/`Purchase`/`Payment` type labels verified over OCI HTTPS on the Galaxy A35 (`AccountDetailLabelTest` + live phone check). |
| Accounts and overview | Medium | Core | Planned | Add wallet and cash account types | Add typed storage and balance behavior, account creation, and Overview groups. |
| Accounts and overview | Medium | Core | Done | Credit-card accounts and payments | `C1`–`C5` complete: typed cards, limits, atomic payments, OCI Caddy allowlist deployed & probed `401`, on-phone over-limit rejection (`₹600` vs `₹500` limit) verified over OCI HTTPS, and card validation error clearing fixed. |
| Transactions and balances | Easy | Core | Done | Record and list manual expenses | Verified on Android against FastAPI on port 9169. |
| Transactions and balances | Medium | Core | Done | Extend the manual ledger | Verified over OCI HTTPS on the Galaxy A35: manual income create/edit (`+₹50.00 → ₹75.00`) with atomic reconciliation, plus SMS paste/review for HDFC income (`+₹150.00`), RTGS outgoing expense (`-₹100.00`), and ATM withdrawal (`-₹50.00`) on a temporary synthetic account (deleted afterward). |
| Transactions and balances | Medium | Core | Planned | Bank balance snapshots | Save dated observations from supported bank balance SMS as reviewable snapshots, never as income or expense. Match the account before saving and do not silently overwrite ledger-derived balances. |
| Transactions and balances | Medium | Core | Planned | EPF balance tracking | Add EPF accounts and dated total-balance and last-contribution snapshots. Parse only those values from supported EPFO alerts and discard UAN, Aadhaar, PAN, date of birth, and raw SMS text. |
| Transactions and balances | Medium | Core | Done | Categories and tags | YAML-configured defaults & merchant keyword rules (`config/categories.yaml`, `NIDHI_CONFIG_DIR` override), `/api/categories` CRUD + `/api/categories/suggest`, `category_id`/`tags` on expenses, incomes & SMS imports, and Android category picker, `+ New` dialog, and color-coded category pills with `Uncategorized` fallback. |
| Transactions and balances | Medium | Core | Done | Dashboard, trends, and spending quotas | Server-calculated INR totals, `1W`/`1M`/`3M`/`6M` trend buckets, category breakdown (`GET /api/analytics/summary`), and YAML-seeded monthly spending quotas (`config/quotas.yaml`, `GET`/`PUT /api/analytics/quotas`), rendered on Android Overview (`U4` cashflow card, aqua area chart, category bars, and quota progress bars). |
| Transactions and balances | Medium | Core | Planned | Card payments, bank transfers, and recurring bills | Show due dates and use server-side balance updates for card payments and internal bank transfers. |
| Transactions and balances | Medium | Core | Planned | Vehicles and renewals | Show vehicle details, linked spending, and insurance, PUC, and service dates. |
| SMS and statement import | Easy | Prototype | Done | SMS and statement parsing fixtures | Existing sample parsing and importer tests passed. Android import is tracked in the relevant SMS slices below. |
| SMS and statement import | Easy | Core | Done | Manual paste of a supported bank alert | Preview the alert, confirm the account, and submit idempotently so a repeated paste does not debit twice. |
| SMS and statement import | Medium | Core | Done | Card statement SMS reminders | Backend (`app/modules/reminders/`, `test_statement_reminders.py`) and Android **Reminders** UI verified over OCI HTTPS on the Galaxy A35 (both empty state and live saved synthetic reminder `AXIS •••• 9901`, `Due 2027-01-15`, `₹4,250.00 / ₹250.00`, cleaned up afterward). |
| SMS and statement import | Medium | Core | Done | Historical SMS import | Scan a chosen inbox date range on the owner's Galaxy and review supported bank debits and card purchases before posting. |
| SMS and statement import | Medium | Core | Planned | Manual bank SMS and statement import | Use server preview and commit flows, review ambiguous matches, and retain CSV/Excel export. |
| SMS and statement import | Hard | Core | Planned | Automatic Android bank SMS import | Complete durable queue behavior, safe retries, and duplicate detection while keeping manual review available. |
| SMS and statement import | Hard | Core | Planned | Bank-to-bank transfer SMS import | Recognize alerts that debit one account and credit another, match both accounts, and require review when either side is ambiguous. Record both balance effects atomically and deduplicate retries. |
| Calendar and reminders | Easy | Good to have | Done | Add reminders to Calendar | Verified over OCI HTTPS on the Galaxy A35: tapping **Add to Calendar** on a saved statement reminder launched Samsung Calendar prefilled with `AXIS card payment due · ending 9901` on `Fri, 15 Jan, 2027 · 9:00 am → 9:30 am`. |
| Calendar and reminders | Easy | Core | Done | Monthly combined finance calendar | Implemented in the **Reminders** tab (`FinanceCalendarModel.kt`, `FinanceCalendarSection.kt`, `FinanceCalendarModelTest.kt`): month navigation (`<`/`>`/`Today`), color-coded Expense/Income/Reminder day dots, tap-a-day event list, and Upcoming card statements. Verified live on the Galaxy A35 over OCI HTTPS (`com.nidhiwealth.remote`). |
| Calendar and reminders | Medium | Core | Planned | Calendar filters and spending summaries | Filter transactions, income, bills, renewals, and reminders. Show daily and monthly income and spending totals, and use colors and labels to distinguish income, spending, due-soon, overdue, and paid items. |
| Calendar and reminders | Hard | Core | In progress | Projected and actionable calendar events | Recurring bills, subscriptions & renewals (`config/reminders.yaml`, `/api/reminders/bills`, one-click Mark Paid + expense commit + cadence advancement + Calendar handoff) live on FastAPI and Android Timeline; salary projections & pending SMS links remain. |
| Calendar and reminders | Hard | Core | Done | Android bill notifications and reminder sync | Server-owned snoozes (`POST /api/reminders/bills/{id}/snooze`), YAML notification hour (`GET /api/reminders/config`), opt-in Settings toggle (`POST_NOTIFICATIONS`), ordinary AlarmManager scheduling (`BillNotificationScheduler`), and `BOOT_COMPLETED` rescheduling reconciled across edits, snoozes, payments, and deletions. |
| Android UI & UX | Medium | Core | Done | Android design system & core screen revamp (`U1`) | Custom Light/Dark `NidhiTheme` (indigo/aqua/emerald card system), floating indigo pill bottom nav, branded Sign-In hero, Overview balance hero + quick actions + visual credit cards, Finance 3×2 operations grid, card-style Tasks/Settings, and direct suggested-account navigation from Bank Alerts. Verified on Galaxy A35 (`com.nidhiwealth.remote`). |
| Android UI & UX | Medium | Core | Done | Android detail & form screen revamp (`U2`) | Revamped `AccountsScreen` (live credit card preview + rounded form cards), `AccountDetailScreen` (hero balance + color-coded `+₹`/`-₹` transaction cards), `ExpensesScreen` (horizontal mode tiles, quick-amount chips, From → To card payment layout), `BankSmsScreen` (status-badged group cards + 2-line alert cards), and `ConnectionScreen`. Verified on Galaxy A35 (`com.nidhiwealth.remote`). |
| Android UI & UX | Easy | Good to have | Planned | Android UX polish (`U3`) | Add `PullToRefreshBox` across finance lists, swipeable horizontal credit-card carousel on Overview, ledger search bar on `ExpensesScreen` / `AccountDetailScreen`, floating snackbar confirmations, and an upcoming credit-card due-date banner on Overview with 1-tap Pay Card. |
| Android UI & UX | Medium | Good to have | Planned | Android localization — Kannada default + English switcher (`U5`) | Bilingual Kannada (`kn`, default) and English (`en`) UI resources (`res/values/strings.xml` + `res/values-en/strings.xml`) with a persisted language toggle in Settings while keeping FastAPI contracts and SMS parsing language-agnostic. |
| Desktop web | Medium | Core | Done | Desktop web finance interface | Slice 3.1 complete: FastAPI `/` & `/static/*` shell, PWA manifest, Light/Dark Material 3 CSS, and ES modules (`apiClient.js`, `auth`, `overview`, `accounts`, `transactions`) verified via `test_web_shell.py`, `test_caddy_routes.py`, and live local `nidhi-api.service`. |
| Desktop web | Medium | Core | Done | Desktop web finance parity | Slice 3.2 complete: `static/js/modules/reminders/` (`remindersApi.js`, `calendarModel.js`, `remindersView.js`, `remindersController.js`) with Monthly Combined Finance Calendar (filters + day details + monthly totals), Recurring Bills CRUD, Mark Paid, Snooze, Card Statements, and `.ics` calendar export. OCI Caddy sync ready when desired. |
| Backup and recovery | Medium | Core | Done | Local backup and restore | Versioned finance snapshots restored into an isolated instance, including rejection-path checks. |
| Backup and recovery | Medium | Good to have | Planned | Sync and backup status | Show pending uploads and last verified backup after those jobs exist. |
| Backup and recovery | Hard | Recovery | Deferred | Google Drive backup and restore | Staging upload/restore works (`1.5`/`1.6` deferred). Independent recovery key custody, desktop-loss restore proof, OAuth publishing status, and full Galaxy rehearsal remain before relying on live personal data. |
