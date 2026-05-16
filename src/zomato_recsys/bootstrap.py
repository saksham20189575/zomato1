from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any


def find_repo_root(start: Path | None = None) -> Path:
    """Walk parents from this file or ``start`` until ``pyproject.toml`` is found."""
    here = start or Path(__file__).resolve()
    for p in [here, *here.parents]:
        if (p / "pyproject.toml").is_file():
            return p
    raise FileNotFoundError("Could not locate repository root (pyproject.toml).")


def load_app_config(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    return tomllib.loads(data.decode("utf-8"))
