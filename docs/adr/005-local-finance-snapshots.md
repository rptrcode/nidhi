# Local finance snapshots

The finance tables share one SQLite database. A snapshot must capture the
balance and its ledger entries at a consistent point while FastAPI is running.
The owner and sessions live in a separate authentication database.

Use SQLite's online backup API. Version 1 of the local archive is a ZIP with
two stored entries, `manifest.json` and `finance.sqlite3`. The manifest
records the format identifier, version, database entry, and UTC creation time.
The finance image includes accounts and expenses. The current schema has no
persisted finance settings. Authentication, OAuth tokens, and host configuration
are outside the archive.

Restore stages the database, checks the archive and manifest, and checks the
database against the schema created by the current release and SQLite's integrity
checks. It publishes into an empty directory with an atomic hard link and
requires a filesystem that supports hard links. The archive is plaintext and
supports local recovery. Encryption and Drive transport belong to step 1.5.
While Nidhi Wealth is in pre-release development (unpublished, no customers),
restore validates strictly against the current release schema without maintaining
backward-compatibility matrices for older development snapshots. Explicit schema
migrations and cross-version restore compatibility will be introduced only once
the app is published for live use.
