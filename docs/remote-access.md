# Remote access on the OCI VM

Public endpoint: `https://nidhi.example.com`. The DNS zone for
`example.com` needs an A record named `nidhi` with value `203.0.113.10`.
Check that the name resolves before expecting Caddy to issue a certificate.
Use synthetic data for the initial deployment and smoke test.

## Desktop

1. Point `~/.local/share/nidhi/app` at the tested checkout with its Python
   environment. Set `NIDHI_DB_PATH` in `~/.config/nidhi/api.env` to a dedicated
   validation database outside the checkout. Provision the local owner using
   that same path, following the project README.
2. Create a dedicated SSH key under `~/.config/nidhi/` and copy only its public
   key to the OCI tunnel account. Install `deploy/desktop/ssh_config.example`
   as `~/.config/nidhi/ssh_config` and verify the VM host key against the
   established `the OCI VM` connection.
3. Install the two units in `~/.config/systemd/user/`. Run
   `systemctl --user daemon-reload` and
   `systemctl --user enable --now nidhi-api.service nidhi-tunnel.service`.
   A user manager must remain running for access after logout. Check the host's
   lingering configuration if unattended access is required.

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
