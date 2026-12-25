"""Configuration directory resolution for YAML-backed application rules."""

import os
from pathlib import Path

DEFAULT_CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"


def config_file(filename: str) -> Path:
    """Resolve a YAML config file, preferring NIDHI_CONFIG_DIR when present."""
    override_dir = os.environ.get("NIDHI_CONFIG_DIR")
    if override_dir:
        candidate = Path(override_dir).expanduser().resolve() / filename
        if candidate.is_file():
            return candidate
    return DEFAULT_CONFIG_DIR / filename
