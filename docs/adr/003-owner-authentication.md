# 003 Single-owner authentication

## Context

The desktop API will eventually be reachable over HTTPS from the owner's phone.
Financial backups must be portable to a freshly provisioned host.

## Decision

Provision one owner through the local host terminal. Use standard-library scrypt
for password verification and random bearer sessions with an eight-hour
lifetime. Persist session digests and revoke sessions on sign-out or owner
reprovisioning. Store auth state in a separate, private SQLite file. Limit sign-in
attempts to five per rolling minute. Mount finance routers behind a shared
owner dependency and disable OpenAPI and interactive docs at runtime.

Android keeps the owner session in memory for the lifetime of the app process.
The shared HTTP client attaches the bearer token to requests and clears the
matching session after a 401. The owner screens' ViewModels are scoped to that
session. The remote test variant requires an HTTPS origin and disables cleartext
traffic, while the local debug variant can use USB forwarding.

## Trade-offs

The global rate limit also applies to the owner. Bearer sessions require HTTPS
for remote transport. The separate auth database requires fresh provisioning
after financial restore and keeps credentials outside the finance snapshot.
