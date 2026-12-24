# Nidhi Wealth Project Roadmap

Nidhi Wealth will be a single-user personal finance and organization app for India, with a desktop web interface and one Android app. Both clients will view and organize the same person's records. Android will add bank SMS import, device reminders, calendar actions, receipt and item photos, and voice notes. The desktop will host FastAPI, SQLite, attachments, and background processing. OCI will provide remote HTTPS access and temporary storage for selected Colab inputs. Google Drive will hold backups that can restore the app after loss of the desktop.

## Starting point

The [project README](../README.md) documents a single-user FastAPI and SQLite app with a responsive web frontend. It already covers INR dashboards, bank accounts, credit cards, wallets, cash, budgets, vehicle records, utilities and other due dates, statement import, manual SMS paste and parsing, and JSON export and restore. Use the prototype to learn the workflows and reuse useful parser fixtures and test cases. Phase 0 can define fresh API contracts and a fresh SQLite schema. Use a separate development database so prototype data stays available.

## Target architecture

| Component | Responsibility |
|---|---|
| Desktop web | View and organize finances, tasks, bills, diary entries, and attachments. Record voice notes through the browser. |
| Android | Native Kotlin and Jetpack Compose for the initial finance flows and device workflows. Use the same FastAPI endpoints for normal reads and edits. |
| Local desktop | Run FastAPI and SQLite, store attachments, and perform background work such as transcription and backups. The server is the source of truth for shared records. |
| OCI VM | Serve the public HTTPS hostname through Caddy. Forward traffic to a loopback-bound reverse SSH port opened by the desktop. Run the desktop app and tunnel as restartable services. |
| OCI Object Storage and Colab | Stage selected samples privately, give notebooks short-lived access, and bring results back as drafts for review. |
| Google Drive | Store downloadable, versioned backup files in the user's Drive. Back up records and media together and support restoring them from a fresh install. |

Keep the backend a modular monolith. Build one slice at a time under `app/modules/`. Use matching modules under `static/js/modules/` when the desktop web client enters delivery. Keep routers thin and business rules in services, with repository protocols around persistence. Modules should use public contracts for cross-feature reads and actions. Put SMS deduplication, account matching, saved edits, and validation behind shared server contracts. Add brief ADRs when implementing significant decisions such as remote access and auth, attachment storage, or Google Drive backup.

## Feature backlog by difficulty

Difficulty estimates cover the work needed for the target backend and Android app. **Done** means the stated scope exists and has been verified. **Planned** means the work is in scope for a delivery phase. **Deferred** means work is paused while the next phase proceeds. **Not planned** means a candidate has no delivery commitment. Easy covers a small read, form, or wiring change. Medium covers a stateful workflow or multiple components. Hard covers security, operating-system permissions, offline recovery, multi-record consistency, or external services. The table is sorted by difficulty. Phase dependencies determine delivery order.

| Difficulty | Priority | Status | Feature | First usable scope or dependency |
|---|---|---|---|---|
| Easy | Prototype | Done | SMS and statement parsing fixtures | Existing sample parsing and importer tests passed. Android import is tracked below. |
| Easy | Foundation | Done | Local FastAPI baseline | Verified health, OpenAPI, and Swagger UI over HTTP on `127.0.0.1:9169`. |
| Easy | Foundation | Done | Android app shell | Built and installed the debug APK with Android CLI. Verified the app’s FastAPI health check on an API 36 emulator. |
| Easy | Core | Done | List and add bank accounts on Android | Verified on an Android phone against FastAPI on port 9169. |
| Easy | Core | Planned | List cards, cash, and wallets | Extend the account list to these account types after the pilot. |
| Easy | Core | Planned | Categories and tags | Use saved categories and tags in transaction forms. |
| Easy | Good to have | Planned | Add to Calendar | Open a prefilled calendar entry for one due item. |
| Easy | Good to have | Not planned | Android text share target | Share text into the manual SMS review flow. |
| Medium | Foundation | Done | SQLite foundation and account create/list API | Verified a saved INR bank account survives an API process restart. |
| Medium | Core | Done | Record and list manual expenses | Verified on the Android phone against FastAPI on port 9169. |
| Medium | Core | Planned | Extend the manual ledger | Add income and editing after the initial expense flow is verified. |
| Medium | Core | Planned | Dashboard, trends, and spending quotas | Show server-calculated INR totals and quota usage. Add charts and date filters after the first summary works. |
| Medium | Core | Planned | Card payments, cash transfers, and recurring bills | Show due dates and record payments or transfers using server-side balance updates. |
| Medium | Core | Planned | Vehicles and renewals | Show vehicle details, linked spending, and insurance, PUC, and service dates. |
| Medium | Core | Planned | Tasks and upcoming items | Add due dates and completion first. Add recurrence and combine with existing dues. |
| Medium | Core | Planned | Habits under Tasks | Add daily check-ins and a seven-day history in Phase 3. Defer charts and home-screen widgets. |
| Medium | Core | Planned | Manual bank SMS and statement import | Implement server preview and commit flows using prototype fixtures. Review ambiguous matches and keep CSV/Excel export available. |
| Medium | Core | Done | Local backup and restore | Versioned finance snapshots restore into an isolated instance. Automated checks verified the restored ledger and rejection paths. |
| Medium | Core | Planned | Diary and item records | Save dated notes and tagged items, with basic search. |
| Medium | Good to have | Not planned | Item warranty and renewal tracking | Link an item, receipt, and reminder after those workflows ship. |
| Medium | Good to have | Planned | Sync and backup status | Show pending uploads and the last verified backup when the corresponding jobs exist. |
| Hard | Release gate | Planned | Authentication and OCI remote HTTPS | Protect records and administrative actions before exposing the server remotely. |
| Hard | Core | Planned | Automatic Android bank SMS import | Add permission handling, a persistent queue, safe retries, and duplicate detection. Keep manual import available. |
| Hard | Core | Planned | Android notifications and reminder sync | Reschedule after edits, completion, and device restarts. |
| Hard | Core | Planned | Receipt and item photos | Capture and upload attachments and keep record links intact after retries. |
| Hard | Core | Planned | Voice notes and transcription | Save recordings, process locally, and let users review and edit the transcript. |
| Hard | Recovery | Planned | Google Drive backup and restore | Back up records and supported media and verify a restore on a fresh instance. |
| Hard | Later | Planned | OCI sample staging and Colab | Stage selected samples temporarily and return notebook results as reviewable drafts. |
| Hard | Good to have | Not planned | Historical SMS import | Evaluate distribution eligibility and backfill deduplication after incoming SMS is stable. |
| Hard | Good to have | Not planned | Quick capture inbox and media sharing | Accept shared photos or documents and hold drafts for review. |
| Hard | Good to have | Not planned | Statement reconciliation | Compare imports and surface potential duplicates, missing entries, and transfers. |
| Hard | Good to have | Not planned | Receipt OCR and transaction matching | Suggest receipt fields and matching transactions for review. |
| Hard | Good to have | Not planned | Two-way calendar sync | Evaluate only after the prefilled calendar action is usable. |

## Delivery phases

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

After scaffolding, run `./gradlew assembleDebug`, `./gradlew testDebugUnitTest`, and `./gradlew installDebug` from `android/`. Confirm a target with `adb devices`, inspect failures with `adb logcat`, and run `./gradlew connectedDebugAndroidTest` after adding the instrumented smoke test. For the local Android Emulator, use `http://10.0.2.2:9169` in the debug configuration to reach FastAPI on the host loopback. [Command-line builds](https://developer.android.com/build/building-cmdline) · [Command-line tests](https://developer.android.com/studio/test/command-line) · [Emulator networking](https://developer.android.com/studio/run/emulator-networking-address)

**Exit check:** Start with a fresh SQLite database. From Android, create an account with ₹1,000 and record a ₹125 expense. Confirm the ledger shows ₹125 and the API and Android both show ₹875 after the app and server restart. Verify invalid input returns a validation error and leaves the balance and ledger intact. Remote access, desktop parity, imports, and automatic SMS start in later phases.

### 1 Secure remote access and recovery

The single owner can use Nidhi Wealth from the Galaxy over mobile data and recover the Phase 0 records from Google Drive into a fresh FastAPI instance. The desktop remains the source of truth and serves FastAPI on `127.0.0.1:9169`. Use synthetic data throughout the deployment and recovery rehearsal.

| Step | Status | Implementation | Acceptance check |
|---|---|---|---|
| 1.1 | Done | Add owner sign-in and route protection in `app/modules/auth/` and `app/main.py`. | Verified sign-in, protected reads, and sign-out on live port 9169. Integration tests cover expiry, revocation, sign-in throttling, and disabled public docs. |
| 1.2 | Done | Add Android owner sign-in and an HTTPS-only remote test variant. | On the Galaxy over USB to port 9169, verified wrong-password and server-unavailable states, authenticated account and ledger reads, sign-out, and a new sign-in prompt after process relaunch. Built the remote variant and verified its HTTPS origin and disabled cleartext traffic. Live OCI HTTPS is tracked in 1.3. |
| 1.3 | Done | Deploy secure remote access using desktop services, a restricted SSH tunnel, and Caddy on the OCI VM. | Public HTTPS is live with a trusted certificate. Health returned 200, unauthenticated accounts and expenses returned 401, and docs and unexpected paths returned 404. The OCI tunnel listener binds to loopback. Systemd reconnect was verified, and the owner reported the Galaxy mobile-data smoke test worked. |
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
- Extend automatic capture to supported card alerts after bank debits. Keep manual paste and statement imports available. Historical inbox import remains optional after incoming capture is stable and permission eligibility is confirmed. If scheduled, start with an owner-initiated, date-filtered import and a review step.
- Store unsent candidates locally with retry status. Make submissions idempotent and check for duplicates across SMS, manual entry, and statement imports. Review ambiguous account matches and transfers before posting.
- Prepare Google Play's SMS permission declaration around finance import as a core feature. Keep it opt-in, explain the requested access, and verify permission revocation works.
- **Exit check:** Import a supported alert while the app screen is closed. Replay a pending upload after reconnecting and confirm a single entry appears on both clients.

### 3 Tasks, recurring bills, and reminders

- Use one compact Tasks list grouped into Today, Upcoming, and Someday. Each row has a completion control, title, and due time or reminder indicator when set. Use one Add task action and put extra fields in task details.
- Add tasks with due dates, completion, and simple recurrence. Reuse existing bill, card, utility, and vehicle due dates in a unified upcoming view. Keep bill payment status linked to finance records.
- Store reminder preferences on the server and sync them to Android for local scheduling. Reconcile edits, snoozes, completions, and device restarts. Use ordinary notifications for bill reminders. Evaluate exact alarms only for a workflow that requires precise timing.
- Offer a prefilled Add to Calendar action first. Treat reading the device calendar and two-way calendar sync as separate opt-in features.
- Add **Habits** within the Tasks destination after basic tasks and reminders. Show one compact row per habit with its name, a one-tap check-in for today, and seven date markers for today and the previous six days. Use a checkmark for each completed day. Save check-ins through FastAPI and show the confirmed state on Android. Leave charts and home-screen widgets for a later slice.
- **Habits acceptance check:** Check in on Android, verify that today's marker is checked, and relaunch the app. Confirm the checkmark persists and the row still shows seven days. Repeating the same check-in must leave one saved record for that habit and date.
- **Exit check:** Edit a reminder on desktop, receive the updated notification on Android after sync, and confirm the earlier reminder has been canceled.

### 4 Diary, item photos, and voice notes

- Start Journal with a New note action for dated entries and ideas. Add item records with tags, search, and photo attachments. Let users attach the same kind of media to a transaction or task. Capture photos natively on Android and support upload from desktop.
- Once Journal can save notes, prioritize **Create task from a note** as its first follow-on. Create the task in Tasks with the note title and a link back to the source note.
- Record voice notes using Android's microphone and the desktop browser over HTTPS. Save audio before processing, show transcription status, and let users edit the transcript before saving an entry or creating a task.
- Run transcription in a local worker. Keep audio available after processing failures. Preserve pending captures on Android while the desktop is unavailable. Extend backup and restore to cover photos, recordings, and their record links.
- **Exit check:** Capture a receipt and an offline voice note on Android. Reconnect, complete transcription, and verify the files and links on desktop and in a test restore.

### 5 OCI samples and Colab processing

- Add an explicit Send Sample action. Preview the files and fields to be transferred, redact personal details where possible, and upload only the selected assets to a private bucket.
- Give the notebook short-lived read access to the selected objects. Track the sample, source record, processing status, and expiry. Apply a retention period and delete staged files when the processing window ends.
- Import outputs as drafts. Validate the output format and let the user review proposed changes such as OCR fields, suggested tags, or corrected transcripts before updating records. Keep routine transcription local because Colab runtimes can disconnect.
- **Exit check:** Send one sample, process it in Colab, review and import the result, and verify access expires.

## Follow-on feature details

These are candidate entry points. The backlog status determines which items are scheduled.

### Short-term candidates

Use the existing Overview, Finance, Tasks, and Journal destinations.

| Idea | Where it fits | First usable scope |
|---|---|---|
| Create task from a note | Journal → Tasks | First follow-on after Journal can save notes. Copy the title into a new task and preserve the link back to the original note. Verify on Android that the action creates one task and its link opens the source note. |
| Remind me later | Tasks | Snooze a reminder until tomorrow, next week, or a chosen date. Keep the task open and replace the scheduled reminder. |
| Weekly check-in | Overview | Once Finance, Tasks, and Habits have useful data, show upcoming bills and tasks, habits checked in this week, and bank alerts awaiting review. Open each item in its existing view. |
| Find past expenses | Finance | Search ledger descriptions and filter by account or date. |

### Long-term candidates

| Idea | Where it fits | First usable scope |
|---|---|---|
| Subscriptions and renewals | Finance + Tasks | Track the amount, next charge or renewal date, and reminder for subscriptions, insurance, and memberships. |
| Savings goals | Finance | Set a target amount and date. Show progress from recorded contributions. |
| Link related records | Journal + Finance + Tasks | Connect related records, such as a purchase expense, receipt, note, and warranty reminder. Build on the note-to-task link and attachment support. |
| Home-screen shortcuts | Android → Journal or Tasks | Once the core flows are stable, add shortcuts to New note, Add task, and Check in to a habit. |

### Other follow-on candidates

| Feature | Value | When to consider it |
|---|---|---|
| Quick capture and a review inbox | Collect a receipt, voice memo, or unclassified transaction immediately and organize it later in one place. | Phase 4, once tasks and attachments share a reliable workflow. |
| Android share target | Send a user-selected bank alert, screenshot, or document to Nidhi Wealth. Gives users a capture path when automated SMS import is unavailable. | Phase 2 for shared text and Phase 4 for media. |
| Receipt OCR with transaction matching | Suggest dates, merchants, totals, and links to existing payments. Let the user confirm before saving. | Pilot in Phase 5 using selected receipts. |
| Statement reconciliation | Flag missing imports, duplicate entries, card payments, and ambiguous transfers for review. | After automatic SMS import and statement deduplication are stable. |
| Item warranty and renewal tracking | Link a purchase, receipt, warranty date, and reminder to the same item. | After item photos and recurring reminders are available. |
| Sync and backup status | Surface pending uploads, last successful backup, and restore verification so failures are visible. | Start with backups in Phase 1 and expand to Android sync in Phase 2. |

## Decisions to confirm during implementation

- **Uptime:** Decide whether the desktop can stay on reliably or should move to an always-on local machine. OCI provides the public entry point. When the local host is unavailable, Android can queue supported captures until it reconnects.
- **Distribution:** Confirm Google Play eligibility for the actual SMS import workflow. Use current incoming alerts as the initial scope and assess whether historical access is worth adding.
- **Backup:** Set an automatic backup schedule, retention window, and restore verification cadence. Decide how to protect sensitive archives and recover access after a device loss.
- **Voice:** Test local transcription on representative audio, including the languages, accents, and mixed-language notes you expect to record. Measure processing time on the desktop before choosing a model.
- **Colab:** Set a default expiry and choose the fields that can leave the desktop for each processing task. Keep production records and credentials out of notebook inputs.

## References

- [Google Play SMS permissions](https://support.google.com/googleplay/android-developer/answer/10208820)
- [Android alarm scheduling](https://developer.android.com/develop/background-work/services/alarms/schedule) and [Calendar Provider](https://developer.android.com/identity/providers/calendar-provider)
- [Android WebView guide](https://developer.android.com/develop/ui/views/layout/webapps/webview) and [browser microphone access](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia)
- [Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https) and [OpenSSH remote forwarding](https://man.openbsd.org/ssh#R)
- [Google Drive API scopes](https://developers.google.com/workspace/drive/api/guides/api-specific-auth), [OCI Object Storage security](https://docs.oracle.com/en-us/iaas/Content/Security/Reference/objectstorage_security.htm), and [Colab runtime limits](https://research.google.com/colaboratory/faq.html)
