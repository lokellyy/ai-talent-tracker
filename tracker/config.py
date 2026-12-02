"""Config loading and vault paths."""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "config.yaml"


def load_config(path: Path | str | None = None) -> dict:
    """Read config.yaml (or another YAML file) into a dict."""
    with open(path or DEFAULT_CONFIG, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def notes_dir(config: dict) -> Path:
    """Folder where notes are written. Relative paths resolve against the repo root."""
    folder = Path(config.get("paths", {}).get("notes", "Notes"))
    return folder if folder.is_absolute() else ROOT / folder
