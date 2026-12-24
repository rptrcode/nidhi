# Encrypted Google Drive backups

The host already produces consistent finance snapshots. Losing the desktop
requires a remote copy and an independently held restore identity.

Use age with a public recipient on the desktop and keep the private identity
with the owner. Use rclone with host-managed Google OAuth credentials and the
dedicated `drive.file` scope behind the encrypted archive storage protocol.
Transfer immutable, uniquely named ciphertext. A persistent systemd user
timer runs daily, rclone bounds retries and wait times, and the owner API
reads atomically written status without access to OAuth credentials.

This adds two host tools and requires OAuth setup and restore-key custody.
When a renewed file-scoped grant cannot read an older file, the owner can
download it from Drive and use the same local decryption and validation flow.
Version retention is manual for this slice.
