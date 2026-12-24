# Manual local backup and restore checks

Use a disposable source database and a separate empty restore directory. Run
the commands from the checkout with its Python environment. Use a private
scratch directory for the archive.

1. Start the source API on loopback port 9169 with a disposable
   `NIDHI_DB_PATH` and a provisioned test owner. Create a synthetic account
   starting at ₹1,000 and record a ₹125 expense. Confirm the ledger has one
   expense and the balance is ₹875.
2. While the source API is running, take a snapshot using the same
   `NIDHI_DB_PATH` and the command in the [README](../README.md#local-finance-snapshots).
   Confirm it reports the archive path. Open the ZIP in an archive viewer and
   check it contains exactly `manifest.json` and `finance.sqlite3`.
3. Restore the ZIP into an empty directory. Confirm the directory contains only
   `finance.sqlite3` before provisioning the owner. Point `NIDHI_DB_PATH` at
   that file and start a separate loopback instance on port 9169 after stopping
   the disposable source instance. Provision a fresh owner for the restored
   database and sign in. Confirm the account name, one ₹125 expense, and ₹875
   balance match the snapshot. If port 9169 is occupied by the deployed API,
   use a separate local host for this rehearsal.
4. Retry restore into the populated restore directory. Expect a nonzero exit
   and the empty-directory error. Refresh the restored ledger and verify the
   same balance and expense. Retry snapshot to the existing archive filename
   and expect rejection with the original archive still readable.
5. Copy the archive and truncate the copy to make it unreadable. Restore it
   into a new empty directory. Expect a nonzero exit and an empty destination.
   For a compatibility check, use an archive editor to make a second copy with
   the manifest version set to `999`. Keep both entries at the ZIP root and
   use the Store compression setting. Restore into another empty directory.
   Expect an unsupported manifest error and an empty destination.
6. Restart the disposable source API with its original `NIDHI_DB_PATH` and
   confirm the source still has its owner, ₹125 expense, and ₹875 balance.
