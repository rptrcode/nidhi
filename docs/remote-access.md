# Remote access on colorcode-vm

The public endpoint is `https://nidhi.siritech.cc`. The Spaceship A record
for `nidhi` resolves to `129.225.100.249` and Caddy serves a trusted certificate.
Use synthetic data for deployment verification and the Galaxy smoke test.
For a browser check, open `https://nidhi.siritech.cc/` (Desktop Web shell) or
`https://nidhi.siritech.cc/api/health`. All `/api/*` data endpoints remain
owner-protected (`401` without sign-in), while `/docs`, `/openapi.json`, and
unlisted paths return `404`.

## Desktop

1. Point `~/.local/share/nidhi/app` at the tested checkout with its Python
   environment. Set `NIDHI_DB_PATH` in `~/.config/nidhi/api.env` to a dedicated
   validation database outside the checkout. Provision the local owner using
   that same path, following the project README.
2. Create a dedicated SSH key under `~/.config/nidhi/` and copy only its public
   key to the OCI tunnel account. Install `deploy/desktop/ssh_config.example`
   as `~/.config/nidhi/ssh_config` and verify the VM host key against the
   established `colorcode-vm` connection.
3. Install the two units in `~/.config/systemd/user/`. Run
   `systemctl --user daemon-reload` and
   `systemctl --user enable --now nidhi-api.service nidhi-tunnel.service`.
   A user manager must remain running for access after logout. Check the host's
   lingering configuration if unattended access is required.

### Updating the development API

The Android remote build and the development API use the same checkout. After
changing an API request model or route, run the focused backend tests, then
restart the API so Uvicorn loads the current code:

```bash
systemctl --user restart nidhi-api.service
systemctl --user is-active nidhi-api.service
curl --fail http://127.0.0.1:9169/api/health
```

Before installing the matching Android build, verify the changed protected
route is present through the public HTTPS endpoint. An unauthenticated request
should return `401`, which confirms the route exists and remains protected. A
`404` indicates either the running API has not loaded the expected route or
`deploy/oci/Nidhi.Caddyfile` does not allowlist the new path yet — update
`deploy/oci/Nidhi.Caddyfile` and reload Caddy on `colorcode-vm` whenever a new
FastAPI route is added. Use the same checkout for the API and Android build
during development. No separate client versioning is needed for this
single-user development workflow.

## OCI

1. Create the dedicated `nidhi-tunnel` account with a non-login shell. Install
   its authorized key with `restrict,port-forwarding,permitlisten="127.0.0.1:19169"`.
   Install the SSH drop-in, run `sshd -t`, and verify the effective match
   before reloading sshd. Keep the admin connection open during reload.
2. Ensure the host and OCI ingress rules admit TCP 80 and 443 for Caddy and
   SSH from approved sources. Leave 9169 and 19169 private.
3. Import `deploy/oci/Nidhi.Caddyfile` as a standalone site in the existing
   Caddy configuration. Validate the merged Caddyfile before reloading Caddy.
   Check the existing sites as well as Nidhi after reload.

## Acceptance checks

- Check each host's listener locally. FastAPI serves only `127.0.0.1:9169`,
  and sshd serves the reverse forward only on `127.0.0.1:19169`.
- From outside OCI, verify the public certificate with a regular HTTPS client.
  Confirm health returns 200, accounts without credentials return 401, and
  docs and unexpected paths return 404.
- Install the HTTPS-only Android test variant using the public hostname. With
  Wi-Fi off and no ADB reverse mapping, sign in and read the synthetic account
  and ledger. Stop the tunnel process with
  `systemctl --user kill --signal=TERM nidhi-tunnel.service` and observe the
  failure and automatic recovery. Confirm the same ledger and balance after
  refresh.
- To withdraw public access, remove the Nidhi Caddy import, validate and reload
  Caddy, then stop the desktop tunnel. The other sites and their configuration
  remain in place.

[OpenSSH server configuration](https://man.openbsd.org/sshd_config) ·
[Caddy reverse proxy](https://caddyserver.com/docs/quick-starts/reverse-proxy) ·
[OCI network security groups](https://docs.oracle.com/en-us/iaas/Content/Network/Concepts/networksecuritygroups.htm)
