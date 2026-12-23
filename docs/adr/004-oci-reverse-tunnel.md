# 004 OCI HTTPS reverse tunnel

## Context

The Galaxy needs remote access while the finance database and FastAPI stay on
the desktop. The OCI VM already hosts other Caddy sites.

## Decision

Use a dedicated Caddy site for Nidhi Wealth, a restricted reverse OpenSSH
forward, and restartable desktop user services. Both ends of the forwarded
connection bind to loopback. Caddy forwards an explicit list of API paths and
FastAPI enforces single-owner authentication on finance endpoints.

## Trade-offs

The desktop and its outbound SSH connection must remain available. Caddy owns
public TLS, and the tunnel account has no shell or forwarding outside its
assigned listener. New remote routes require a deliberate Caddy allowlist change.
