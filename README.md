# ನಿಧಿ (Nidhi) — Personal Finance Manager for India

A single-user personal finance app for India. The current release path uses a
Kotlin and Jetpack Compose Android client with a FastAPI and SQLite backend.

## Architecture

### Deployment

```mermaid
flowchart LR
    Phone["Android app · Kotlin / Compose"] -->|HTTPS| Edge["OCI VM · Caddy"]
    Edge -->|Loopback 19169| Forward["Reverse SSH forward"]
    Forward -->|Desktop loopback 9169| API["FastAPI · desktop"]
    Phone -.->|USB forwarding during local development| API
    API --> Finance[("SQLite · accounts and expenses")]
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
the owner password and keeps the session in memory until sign-out, expiry, or
process exit.

The core and prototype use the same default port, so run one at a time.

The core initializes `data/nidhi_core.db` on startup and requires SQLite 3.37 or
newer. Set `NIDHI_DB_PATH` to another SQLite file to run with disposable data.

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

Record an expense against a saved account. For this example, use the account ID
returned by the create request.

```bash
curl -H "Authorization: Bearer $NIDHI_SESSION_TOKEN" --json '{"account_id":1,"description":"Groceries","amount_paise":12500}' \
  http://127.0.0.1:9169/api/transactions/expenses
curl -H "Authorization: Bearer $NIDHI_SESSION_TOKEN" http://127.0.0.1:9169/api/transactions/expenses
```

Expense amounts are positive integer paise. The API returns HTTP 409 if the
expense exceeds the account balance.

### Manual bank SMS import

In the Android debug build, open **Finance → Bank alerts → Paste SMS**. Paste one
supported bank debit alert, review its amount and masked account suffix, select
the saved bank account, and save. Try this synthetic alert against a disposable
account with at least ₹125.50.

```text
Rs.125.50 debited from A/c XX4521 to DEMO STORE via UPI Ref 634891230122.
```

Both endpoints require owner sign-in. Send `{"message":"…"}` to
`POST /api/transactions/expenses/sms/preview` to receive `amount_paise` and
`account_suffix` without a write. Send the same message and the selected
`account_id` to `POST /api/transactions/expenses/sms` to receive the committed
expense. Repeating the same alert for the same account returns the existing
expense. The duplicate check ignores case and repeated or surrounding whitespace in
the paste. The server stores a fingerprint and the expense without storing the SMS.
This initial slice supports specific masked bank debit formats, including UPI.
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

## Android shell

The signed-in navigation has four destinations. **Overview** shows bank
balances and opens Settings. **Finance** groups accounts, expenses, and
bank alerts. **Tasks** and **Journal** are landing screens for later features.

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

The emulator uses `http://10.0.2.2:9169` by default. Use an Android phone for
routine device testing. Enable **USB debugging** in Developer options, connect
the unlocked phone with a USB data cable, and accept the debugging prompt.
Keep FastAPI on host loopback port 9169 and use ADB to forward the phone's
loopback port. Run these commands from `android/`:

```bash
adb devices
adb reverse tcp:9169 tcp:9169
android build :app@debug -- -PnidhiApiBaseUrl=http://127.0.0.1:9169
android run --apks=app/build/outputs/apk/debug/app-debug.apk
```

Confirm `adb devices` shows the phone as `device` before forwarding. If
multiple targets are present, choose the phone with `adb -s SERIAL` and
`android run --device=SERIAL`.

The Gradle fallback is `./gradlew assembleDebug`; it accepts the same
`-PnidhiApiBaseUrl` option. HTTP cleartext support is scoped to debug builds.

### HTTPS-only remote test build

From `android/`, build a separate remote test APK once the HTTPS hostname is ready:

```bash
android build :app@remote -- -PnidhiRemoteApiBaseUrl=https://nidhi.example.com
```

The remote variant uses Android's normal certificate validation and disables
cleartext HTTP. For local testing, use the USB-forwarded debug build above.
The Phase 0 phone script predates owner sign-in; its seeded finance flow is
documented below for the Phase 0 build.

### Phase 0 phone smoke test

With one authorized USB phone connected, start FastAPI on port 9169 with
`NIDHI_DB_PATH` pointing to a fresh disposable database. Build and install the
phone debug APK using the USB commands above. From the repository root, run:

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

## Prototype quickstart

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
