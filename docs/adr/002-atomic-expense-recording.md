# 002 Atomic expense recording

**Context**  
Recording an expense changes both the transaction ledger and the selected bank
account. The accounts module owns its balance rules and table.

**Decision**  
The expense repository opens one SQLite transaction and uses the accounts
module's public balance contract on that connection. Accounts checks and applies
the debit with one conditional update. The expense repository inserts the ledger
entry before committing. An expense above the available balance returns HTTP 409.

**Trade-offs**  
A shared SQLite transaction rolls back both changes when either operation fails
and serializes concurrent debits. The public balance wiring depends on a
caller-owned SQLite connection. Services and their repository protocols remain
independent of SQLite and FastAPI.
