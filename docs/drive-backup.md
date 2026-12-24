# Encrypted Google Drive backup

The desktop creates a local finance snapshot, encrypts it with age, and uploads
it with rclone to `NidhiWealthBackups`. The backup job needs the public age
recipient. Keep the private identity separately from the desktop and Drive.

## Configure the desktop

1. Install [age](https://github.com/FiloSottile/age) and
   [rclone](https://rclone.org/install/) on the desktop. The systemd unit
   checks `~/.local/share/nidhi/bin` before the standard system binary paths.
2. Run `age-keygen -o /secure/offline/location/nidhi.agekey` in your recovery
   environment. Keep the identity file there and copy its public recipient to
   the desktop.
3. Run `rclone --config ~/.config/nidhi/rclone.conf config`. Create a dedicated
   Google Drive remote named `nidhi-drive`, select only `drive.file`, and
   authorize it with the owner account. Use a dedicated config with mode 600.
   Keep the OAuth client configuration and its credentials available for
   recovery. Use a fresh remote when provisioning so that the grant matches
   the chosen scope. [rclone Drive setup](https://rclone.org/drive/)
4. In `~/.config/nidhi/backup.env` set `NIDHI_BACKUP_RECIPIENT` to the public
   recipient. The default config is `~/.config/nidhi/rclone.conf`. Override it
   with `NIDHI_RCLONE_CONFIG` if needed. The API and job share
   `~/.local/state/nidhi/drive-backup.json` by default. If overriding
   `NIDHI_BACKUP_STATUS_PATH`, set it in the shared `api.env`.
5. Install `deploy/desktop/nidhi-drive-backup.service` and its matching timer
   under `~/.config/systemd/user/`. Reload the user manager, start the service
   once with a disposable `NIDHI_DB_PATH` for the rehearsal, and inspect
   `journalctl --user -u nidhi-drive-backup.service`. Enable the daily timer
   with `systemctl --user enable --now nidhi-drive-backup.timer` when ready.
   The user manager must stay available for unattended runs.

Use the authenticated `GET /api/backups/status` to view the last attempt,
last successful upload and versioned filename, and any current failure.
Apply the updated Nidhi Caddy site file to use this endpoint over public HTTPS.
The job serializes uploads and uses bounded transfer timeouts and retries.
Each upload gets a new name, and failed uploads preserve previous versions.
Retention is manual.

## Staging rehearsal

On December 23, 2026, a synthetic archive was uploaded to Google Drive and
restored into an isolated FastAPI instance. Fresh owner sign-in confirmed
one ₹125 expense and a ₹875 balance. The timer is enabled for the staging
database and its first service run succeeded. The public status route
returned 401 without owner credentials.

The rehearsal uses an owner-only desktop-local age identity. Copy that same
identity to independent storage and prove recovery without the original
desktop before relying on these archives for desktop-loss recovery.
Confirm the OAuth app publishing status before relying on unattended refresh.

## Google sign-in rate limit

If Google's sign-in page reports that the app reached its sign-in rate limit
while using rclone's shared client, create a dedicated OAuth client in a Google
Cloud project you own. Enable the Google Drive API, configure Google Auth
Platform, and create a **Desktop app** client. Use only the
`https://www.googleapis.com/auth/drive.file` Drive scope. For a personal Google
account, use the External audience. Testing is suitable for a short rehearsal.
Use In production before relying on the daily job because Google generally
expires External Testing refresh tokens after seven days for Drive access.

In the interactive rclone configuration, create or edit `nidhi-drive` with the
new client ID and secret, select `drive.file`, and complete browser authorization
again. Enter credentials only in the local rclone prompt and keep its config
private. Preserve the OAuth client for recovery because rclone's file-scoped
access is tied to the client that created the archives.
[rclone client setup](https://rclone.org/drive/#making-your-own-client-id) ·
[Google OAuth refresh token expiry](https://developers.google.com/identity/protocols/oauth2#expiration)

## Restore on an isolated host

Configure rclone with the same OAuth application and Drive owner on the
recovery host. Select a versioned filename from the Drive folder and create
an empty restore directory. From the checkout, run:

```bash
.venv/bin/python -m app.modules.backups drive-restore \
  --archive "$NIDHI_ARCHIVE_NAME" \
  --identity /secure/location/nidhi.agekey /path/to/empty-restore
```

Set `NIDHI_ARCHIVE_NAME` to the exact filename chosen from Drive.

If the renewed `drive.file` grant cannot see an older file, download the
ciphertext through the owner’s Drive web interface and pass
`--local-file /path/to/download.zip.age` in place of `--archive`. Recovering
through the browser still requires the separately held identity.

Point `NIDHI_DB_PATH` at the restored `finance.sqlite3`, provision a fresh
owner, and start an isolated FastAPI instance. Compare the ledger and account
balance with the rehearsal fixture. The [local restore checks](local-backup.md)
cover the expected finance records and rejection cases.
