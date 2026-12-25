# ನಿಧಿ (Nidhi) — Personal Finance Manager for India

A single-user personal finance app for India. The current release path uses a
Kotlin and Jetpack Compose Android client with a FastAPI and SQLite backend.

## Documentation

| Document | Purpose |
|---|---|
| [docs/roadmap.md](docs/roadmap.md) | Active execution plan, architectural hardening (`A1`–`A5`), and delivery phases (`0`–`4`) |
| [docs/features.md](docs/features.md) | Master status catalog of all committed features by area |
| [docs/ideas.md](docs/ideas.md) | Uncommitted / future ideas and open design decisions |
| [docs/remote-access.md](docs/remote-access.md) | OCI + Caddy HTTPS + reverse SSH tunnel runbook |
| [docs/local-backup.md](docs/local-backup.md) | Local SQLite snapshot and restore verification guide |
| [docs/drive-backup.md](docs/drive-backup.md) | Encrypted Google Drive backup and recovery runbook |
| [docs/adr/](docs/adr/) | Architectural Decision Records (`001`–`007`) |
| [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | Known issues, root causes, and verified fixes |

## Architecture

### Deployment

```mermaid
flowchart LR
    Phone["Android app · Kotlin / Compose"] -->|HTTPS| Edge["OCI VM · Caddy"]
    Edge -->|Loopback 19169| Forward["Reverse SSH forward"]
    Forward -->|Desktop loopback 9169| API["FastAPI · desktop"]
    Phone -.->|USB forwarding during local development| API
    API --> Finance[("SQLite · accounts, ledger, SMS receipts & reminders")]
    API --> Auth[("Separate SQLite · owner and sessions")]
    Finance -->|Online snapshot| Job["Desktop backup job"]
    Job -->|age ciphertext via rclone| Drive[("Google Drive")]
    Job --> Status["Host backup status file"]
    API -->|Owner-only status read| Status
```

The desktop is the source of truth. OCI terminates HTTPS and sends requests
through a loopback-only reverse SSH forward. The encrypted Drive workflow is
implemented for host setup and verification. The prototype in `frontend/` and
`backend/` remains a reference for later desktop web and import work. See the
[roadmap](docs/roadmap.md) and [remote access runbook](docs/remote-access.md).

### Application boundaries

```mermaid
flowchart LR
    Screen["Android Compose screen"] -->|User intent| VM["Feature ViewModel"]
    VM -->|Screen state| Screen
    VM --> Client["Feature API / shared HTTP client"]
    Client --> Router["FastAPI feature router"]
    Router --> Service["Feature service"]
    Service --> Port["Repository protocol"]
    Port --> Adapter["SQLite repository"]
    Adapter --> DB[("Finance database")]
```

Backend features live under `app/modules/`. FastAPI dependencies wire services
to their repositories. Features call each other through public module entry
points. Android ViewModels coordinate requests and render the server's
committed state through Compose.

### Record an expense

```mermaid
sequenceDiagram
    actor Owner
    participant Android
    participant API as FastAPI
    participant DB as SQLite
    Owner->>Android: Submit expense
    Android->>API: POST /api/transactions/expenses with owner token
    API->>API: Authenticate and validate
    API->>DB: Debit account and insert expense in one transaction
    DB-->>API: Commit
    API-->>Android: Saved expense
    Android->>API: Read updated account and ledger
    API-->>Android: Committed balance and expense list
```

### Recover from Drive

```mermaid
flowchart LR
    Drive[("Versioned encrypted archive")] --> Download["Download to recovery host"]
    Key["Separately held age identity"] --> Decrypt["Decrypt locally"]
    Download --> Decrypt
    Decrypt --> Validate["Validate manifest, schema and SQLite integrity"]
    Validate --> Restore["Restore into empty directory"]
    Restore --> Fresh["Start isolated FastAPI instance with fresh owner credentials"]
```

See the [Drive backup setup and restore guide](docs/drive-backup.md).

## Prototype features

- **Wealth Summary (Week / Month / Quarter / Year):** Net worth, income, expenses, net savings, analytics bar chart, and wealth trend curve formatted in INR (`₹`, `en-IN` numbering).
- **Multiple Banks:** Track multiple Indian bank accounts with combined transactions from manual entries, CSV/Excel statement imports, and SMS alerts.
- **Multiple Credit Cards:** Credit card usage vs max usage (credit limit), utilization %, statement & bill payment due dates, per-card transaction ledger, and one-click bill payments.
- **Wallets & Cash Handling:** Track Cash in Hand, ATM withdrawal transfers, and digital wallets (**Amazon Pay**, **Flipkart**, Paytm, PhonePe, FASTag).
- **Bill Payments & Reminders:** Manage Electricity, Gas (PNG/LPG), Broadband, and utility bills with due dates, one-click Mark Paid, and unified reminders covering bills, credit cards, vehicle renewals, and custom reminders.
- **Car / Bike Management & Spend Tagging:** Manage multiple cars/bikes (registration, odometer, insurance/PUC/service due dates) and tag spends (`Entertainment`, `Education`, `Books`, `Utility`, `Fuel`, `Car/Bike`, and custom tags).
- **Monthly Quota Management:** Configure and monitor monthly spending quotas across **Credit Cards**, **Banks**, **Cash**, and **Wallets**.
- **SMS Copy-Paste Parser (Android-Ready):** Paste single or multiple Indian bank/card/UPI/wallet SMS alerts; auto-extracts amount, type, date, merchant, last-4 digits, matches the right account, and suggests tags.
- **Import & Export:** Import `.csv`, `.xlsx`, and `.xls` statements with preview and duplicate detection; export full JSON backups (with one-click restore), Excel `.xlsx`, and CSV.

## FastAPI core (Phase 0)

From the repository root, create a virtual environment and install the project
dependencies if needed.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Provision the single owner on the host before signing in. Use the same
`NIDHI_DB_PATH` for provisioning and startup when using disposable data.

```bash
.venv/bin/python -m app.modules.auth
```

The host command prompts for the password and revokes existing sessions if run
again. Authentication state is stored in the sibling `.auth.db` file. Keep
that file outside financial backups.

Start the core on loopback.

```bash
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 9169
```

Check liveness at [`/api/health`](http://127.0.0.1:9169/api/health).
Send the owner password to `POST /api/auth/sign-in` as a JSON `password`
field, then pass the returned token as `Authorization: Bearer <token>` on
finance requests. `POST /api/auth/sign-out` revokes the current token. The
runtime API disables OpenAPI and interactive docs. The Android app prompts for
the owner password. The owner can opt in to saving the expiring bearer session
on the phone. Android Keystore encrypts the token and requires device
authentication to use the key. The app accepts a strong biometric or the phone's
screen-lock credential where supported. Sign-out, server rejection, and token
expiry clear the saved session. The owner password is never stored by Android.

The core and prototype use the same default port, so run one at a time.

The core initializes `data/nidhi_core.db` on startup and requires SQLite 3.37 or
newer. Set `NIDHI_DB_PATH` to another SQLite file to run with disposable data.
Because the app is still in pre-release development (unpublished, no customers),
schema updates carry no backward-compatibility guarantee — recreate disposable
development databases after schema changes.

### Local finance snapshots

On the host, run the snapshot command from the checkout using the same
`NIDHI_DB_PATH` as the API. The API can keep serving requests during the snapshot.
Use an existing parent directory and a new archive filename.

```bash
NIDHI_DB_PATH=/path/to/finance.db .venv/bin/python -m app.modules.backups snapshot /path/to/finance.zip
mkdir /path/to/restore
.venv/bin/python -m app.modules.backups restore /path/to/finance.zip /path/to/restore
```

Restore produces `finance.sqlite3` in the empty directory. Set
`NIDHI_DB_PATH` to that file, provision a fresh owner with
`.venv/bin/python -m app.modules.auth`, and start an isolated API instance.
Verify the restored records before using them for recovery. The local archive
contains finance data in plaintext. Store it in a private directory. See the
[manual recovery checks](docs/local-backup.md).

Set `NIDHI_SESSION_TOKEN` to your current session token, then create and list a sample bank account.

```bash
curl -H "Authorization: Bearer $NIDHI_SESSION_TOKEN" --json '{"name":"Demo Bank","opening_balance_paise":100000}' \
  http://127.0.0.1:9169/api/accounts
curl -H "Authorization: Bearer $NIDHI_SESSION_TOKEN" http://127.0.0.1:9169/api/accounts
```

`opening_balance_paise` defaults to zero and accepts nonnegative whole paise.
The API returns the saved account with `balance_paise`, `account_type`, and
`currency`.

Remove an account with its ID only after confirming the permanent deletion in
the Android app. This also deletes that account's expenses, SMS receipts and
links, and card-payment records involving it. Supported alerts can be imported
again from SMS, while deleted ledger history cannot be restored from the app.

```bash
curl -X DELETE -H "Authorization: Bearer $NIDHI_SESSION_TOKEN" \
  http://127.0.0.1:9169/api/accounts/1
```

The endpoint returns HTTP 204 after deletion and HTTP 404 when the account ID
does not exist.

Record an expense against a saved account. For this example, use the account ID
returned by the create request.

```bash
curl -H "Authorization: Bearer $NIDHI_SESSION_TOKEN" --json '{"account_id":1,"description":"Groceries","amount_paise":12500}' \
  http://127.0.0.1:9169/api/transactions/expenses
curl -H "Authorization: Bearer $NIDHI_SESSION_TOKEN" http://127.0.0.1:9169/api/transactions/expenses
```

Expense amounts are positive integer paise. The API returns HTTP 409 if the
expense exceeds the account balance.

Record and list income with `POST` and `GET /api/transactions/incomes`. Income
credits a bank account and is rejected for credit cards. `PUT
/api/transactions/expenses/{id}` and `PUT /api/transactions/incomes/{id}` edit
the description and amount while reconciling the account balance atomically.
Reducing an income cannot debit more than the bank balance, and increasing a
purchase still checks funds or the card limit.

Account activity is available as a bounded page. It combines expenses and
credit-card payments, including payment entries on both the bank and card
accounts. `limit` defaults to 20 and is capped at 100. `offset` starts at zero.

```bash
curl -H "Authorization: Bearer $NIDHI_SESSION_TOKEN" \
  "http://127.0.0.1:9169/api/transactions/expenses/by-account/1?limit=20&offset=0"
```

Each activity item includes `transaction_type` (`expense`, `income`, or `card_payment`),
and the response includes `has_more` for pagination. The Android Overview
groups bank and credit-card accounts separately. Selecting an account opens its
detail view with the paginated activity table. Wallet and cash account types
remain on the roadmap.

### Manual bank and credit-card SMS import

In the Android remote build, open **Finance → Bank alerts → Paste SMS**. Paste
one supported bank debit, ATM withdrawal, HDFC bank-credit, HDFC RTGS payment,
or credit-card purchase alert and review its amount, direction, date, and
account details. A
unique saved-account match is preselected when the alert includes a masked
account suffix. With no
match, the app offers a new account draft using the detected bank or card type
and suffix. Credit limit and payment due day still need to be entered by the
owner before saving the card.

HDFC deposit alerts such as salary and NEFT credits are reviewed as income and
credit the selected bank account after confirmation. An HDFC RTGS message of
the form `RTGS Money Deposited~…~To …` is treated as an outgoing expense. Since
that format does not include a masked source-account number, choose the bank
account to debit during review. It never creates an income entry or posts
automatically.

An ATM withdrawal is reviewed as an expense. Balance-only alerts are ignored
because they report a snapshot rather than a new transaction. A message that
reports both an account debit and another account credit, such as the Citi
IMPS example, is left unimported until bank-to-bank transfer records are
supported. It is not recorded as an expense or income.

```text
Rs.125.50 debited from A/c XX4521 to DEMO STORE via UPI Ref 634891230122.
```

Both endpoints require owner sign-in. Send `{"message":"…"}` to
`POST /api/transactions/expenses/sms/preview` to receive `amount_paise`,
`account_suffix`, `account_type`, issuer `bank`, a unique `suggested_account_id`
when available, `account_match_count`, `transaction_type`, and parsed
description/date fields for income alerts without a write. A zero match enables
the Android new-account draft. Send the same message and the selected
`account_id` to `POST /api/transactions/expenses/sms` to receive the committed
expense. Repeating the same alert for the same account returns the existing
expense. The duplicate check ignores case and repeated or surrounding whitespace in
the paste. The server stores a fingerprint and the expense without storing the SMS.
Paste preview recognizes supported masked bank debit, ATM withdrawal, HDFC
income-credit, HDFC RTGS outgoing-payment, and credit-card purchase formats.
Historical income and RTGS alerts join the review queue and require account
confirmation before recording. Income alerts never use unattended posting.
Cross-source matching against manually entered expenses is future work.

### Incoming bank SMS

In **Overview → Settings**, turn on **Incoming bank SMS capture** and grant
Android SMS permission. Supported new debit alerts can be captured when the
screen is closed. The phone's private queue stores the parsed amount, last
four digits, a recognized bank code when available, and a duplicate fingerprint.
Open **Finance → Bank alerts** and tap a pending alert to review it. A failed save leaves the alert queued for retry.

Open an alert from a supported AXIS or HDFC sender, choose an existing account,
then tap **Remember bank SMS link**. This replaces the account's previous SMS
link. New alerts can post automatically when exactly one confirmed link matches
the sender bank and account suffix. Unknown and ambiguous alerts stay in
**Finance → Bank alerts** for explicit review.

Android tries to post queued alerts while the owner is signed in, including
when the app is in the background and its process is still running. If the
process stops, the queue survives and posting resumes at the next sign-in.
Connection failures retry with backoff. Unmatched alerts and rejected postings
remain available for review. Turn capture off in Settings or revoke Android SMS
permission to pause unattended posting.

The owner-only `POST /api/accounts/{account_id}/sms-link` saves the confirmed
`bank` and `suffix`. For new alerts, the Android app submits those fields along
with `amount_paise` and `receipt` to
`POST /api/transactions/expenses/sms/captured/auto`. FastAPI returns
`{"expense": null}` when no unique confirmed link exists. A successful post
returns the committed expense. Manual review uses
`POST /api/transactions/expenses/sms/captured` with the selected `account_id`.
Unattended posting, manual review, and paste share the same duplicate receipt.

### Historical bank SMS inbox import

Install the private APK on your Galaxy using Android CLI. In **Finance → Bank
alerts → Import past bank alerts**, choose the first and last received dates
in local time. The default is the last 30 days, including today. Tap **Scan
inbox** and allow Android SMS access when prompted. Historical import works
independently of the incoming SMS capture switch.

The device scans supported bank debit, HDFC salary-credit, and card-purchase
formats and queues the structured candidates with their SMS-received dates.
Raw messages stay on the phone. Choose an alert, confirm its bank account, and
tap the matching save action. FastAPI
uses the existing captured-alert endpoint and receipt to prevent a second
debit, including when the alert was previously posted from another device.
Income alerts keep their parsed transaction date. They require explicit account
confirmation and never use unattended posting. An unmatched alert offers a
per-alert account draft. Multiple new accounts are not created automatically.

Historical scans also recognize supported card statement alerts containing a
masked card suffix, due date, total, and minimum amount. The app creates a
server-owned reminder only when that suffix uniquely matches a saved card.
Repeated scans of the same message return the existing reminder. Unmatched or
ambiguous statements are reported in the scan summary and are not attached to
a card. Saved statement reminders appear under **Timeline**. Raw SMS text stays on
the phone.

The protected `POST /api/reminders/statements` contract accepts `bank`,
`account_suffix`, ISO `due_date`, `total_amount_paise`,
`minimum_amount_paise`, and a SHA-256 `receipt`. It returns `created`, `existing`,
or `unmatched`. `GET /api/reminders/statements` returns saved reminders ordered
by due date. This slice stores and displays due reminders. Android notification
scheduling and reminder sync remain in the Phase 4 reminders roadmap work.

Revoke SMS access in Android settings to stop further inbox scans. Pending
alerts can still be reviewed, saved, or discarded. Manual SMS paste remains
available.

## Android shell

The signed-in navigation has four finance destinations. **Overview** shows
account balances and opens Settings. **Finance** groups accounts, cards,
expenses, income, and card payments. **Alerts** opens Bank SMS review, paste,
and historical inbox import. **Timeline** shows Day/Week/Month/Quarter/Year
cashflow summaries, the interactive finance calendar, and saved card statement
reminders with Calendar handoff.

Install the [Android CLI](https://developer.android.com/tools/agents/android-cli),
a JDK (17 or later), Android SDK Platform 36, Build Tools 35.0.0, and Platform
Tools. The project uses the checked-in Gradle 8.13 wrapper and Android Gradle
Plugin 8.11.1. Set `JAVA_HOME` and `ANDROID_HOME` to the installed tool paths.
The Phase 0.3 build used Android CLI 1.1.17205650 and OpenJDK 17.0.21.1. The
smoke-test target was an API 36 x86_64 AOSP virtual device on Emulator 37.3.10.

Start FastAPI on `127.0.0.1:9169` with the command above. Set `NIDHI_DB_PATH`
to a disposable database file for device testing. With an emulator booted, run
from the repository root:

```bash
cd android
android build :app@debug
android run --apks=app/build/outputs/apk/debug/app-debug.apk
adb logcat -d -s NidhiConnection:I
```

The screen should display **Connected to FastAPI**. The device log should contain
`FastAPI health check passed`, and Uvicorn should log `GET /api/health` with HTTP
200. Use **Check connection** to retry after starting the server.
[Android CLI build](https://developer.android.com/tools/agents/android-cli/commands/build) ·
[Android CLI run](https://developer.android.com/tools/agents/android-cli/commands/run)

Android app tests must use an HTTPS API endpoint. Do not install or run an
Android build configured with HTTP, including a loopback URL over ADB reverse
forwarding. Use the HTTPS-only remote variant and the public OCI endpoint for
phone smoke tests. Keep loopback FastAPI and USB forwarding for backend or
transport diagnostics that do not launch the Android app.

To test on the owner's phone, enable **USB debugging** in Developer options,
connect the unlocked phone, and accept the debugging prompt. Run these commands
from `android/`:

```bash
adb devices
android build :app@remote -- -PnidhiRemoteApiBaseUrl=https://nidhi.siritech.cc
android run --apks=app/build/outputs/apk/remote/app-remote.apk
```

Confirm `adb devices` shows the phone as `device` before installation. If
multiple targets are present, choose the phone with `adb -s SERIAL` and
`android run --device=SERIAL`.

The Gradle fallback must use the shared cross-project lock:
`flock /tmp/android-projects-gradle.lock ./gradlew :app:assembleRemote` with
the same `-PnidhiRemoteApiBaseUrl` option. The remote variant uses normal TLS
certificate validation and disables cleartext traffic.

The wrapper uses the shared user-level Gradle cache when it is writable. In a
restricted session where that cache is read-only, `gradlew` automatically uses
the ignored `android/.gradle-user-home/` fallback for the pinned distribution
and build caches. No wrapper or Gradle version changes are made.

### Historical Phase 0 phone smoke test (pre-auth reference)

The script below predates owner sign-in and the HTTPS-only physical-phone rule.
Keep it for reference only; physical-phone tests now use the HTTPS-only
`remote` variant above. From the repository root:

```bash
.venv/bin/python -m pytest -q
.venv/bin/python android/tests/phone_smoke.py record
```

The test requires the phone to stay unlocked. It creates a ₹1,000 account,
checks form validation, records a ₹125 expense, and verifies a ₹875 balance
after relaunch. Restart FastAPI with the same disposable database and run:

```bash
.venv/bin/python android/tests/phone_smoke.py verify
```

## Legacy Prototype Reference (`backend/` & `frontend/`)

The commands and endpoints below apply only to the original prototype under
`backend/` and `frontend/` (kept as a workflow and parser-fixture reference).
Production Android SMS flows use `/api/transactions/expenses/sms*` documented above.

### Prototype quickstart

```bash
# 1. Create and activate Python virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start the local server (default: 0.0.0.0:9169 — accessible on localhost & LAN IP)
python run.py
```

Open **http://127.0.0.1:9169** on this machine, or **http://&lt;your-lan-ip&gt;:9169** from your phone or another device on the same Wi-Fi network (startup prints the exact LAN URL automatically). Interactive FastAPI docs are available at **`/docs`**.

To restrict access to this machine only (loopback):

```bash
python run.py --host 127.0.0.1 --port 9169
```

## Database & Sample Files

- The SQLite database initializes **empty** at `data/nidhi_wealth.db` (pre-seeded only with standard category tags).
- Optional one-click **"Load Sample Indian Demo Data"** and **"Reset Database to Empty"** tools are available under **Settings & Backup**.
- Sample files for quick testing are in `sample_data/`:
  - [`sample_data/sample_hdfc_statement.csv`](sample_data/sample_hdfc_statement.csv)
  - [`sample_data/sample_sms_messages.txt`](sample_data/sample_sms_messages.txt)

## Android Port Readiness (Future SMS Auto-Read)

The SMS parser (`backend/sms_parser.py`) is isolated behind a clean JSON REST contract:

- `POST /api/sms/parse` — `{ "text": "<sms body>", "sender": "VM-HDFCBK", "received_at": "2026-12-14" }`
- `POST /api/sms/commit` — commits reviewed/auto-matched transactions into SQLite.

When porting to Android (Kotlin `BroadcastReceiver` for `android.provider.Telephony.SMS_RECEIVED` or a Capacitor plugin wrapping `frontend/`), forward incoming financial SMS payloads directly to `/api/sms/parse` (or port the pure regex rules in `backend/sms_parser.py`).

## Running Tests

```bash
.venv/bin/pytest -v
```

## Troubleshooting

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for known issues, root causes, and fixes.
