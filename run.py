#!/usr/bin/env python3
"""Local launcher for ನಿಧಿ (Nidhi) (FastAPI + SQLite)."""

from __future__ import annotations

import argparse
import os
import socket
import subprocess

import uvicorn


def _detect_lan_ips() -> list[str]:
    """Best-effort detection of non-loopback IPv4 addresses for LAN access."""
    ips: list[str] = []
    # Method 1: UDP route probe (no packet sent)
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            if ip and not ip.startswith("127."):
                ips.append(ip)
    except OSError:
        pass

    # Method 2: hostname -I (Linux)
    try:
        out = subprocess.check_output(["hostname", "-I"], text=True, stderr=subprocess.DEVNULL)
        for token in out.split():
            if "." in token and not token.startswith("127.") and token not in ips:
                ips.append(token)
    except Exception:
        pass

    return ips


def main() -> None:
    parser = argparse.ArgumentParser(description="Run ನಿಧಿ (Nidhi) local finance server.")
    parser.add_argument(
        "--host",
        default=os.environ.get("NIDHI_HOST", "0.0.0.0"),
        help="Host interface to bind (default: 0.0.0.0 for localhost + LAN IP access).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("NIDHI_PORT", "9169")),
        help="Port to serve on (default: 9169).",
    )
    parser.add_argument(
        "--reload",
        action="store_true",
        help="Enable auto-reload for development.",
    )
    args = parser.parse_args()

    print("Starting ನಿಧಿ (Nidhi):")
    if args.host == "0.0.0.0":
        print(f"  Local:   http://127.0.0.1:{args.port}")
        lan_ips = _detect_lan_ips()
        if lan_ips:
            for ip in lan_ips:
                print(f"  Network: http://{ip}:{args.port}")
        else:
            print(f"  Network: http://<your-lan-ip>:{args.port}")
    else:
        print(f"  URL:     http://{args.host}:{args.port}")

    uvicorn.run(
        "backend.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
    )


if __name__ == "__main__":
    main()
