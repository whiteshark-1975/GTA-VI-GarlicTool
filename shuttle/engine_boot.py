#!/usr/bin/env python3
"""Start the Whiteshark transfer engine."""
from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import config as C  # noqa: E402


def manager_root() -> Path:
    return HERE.parent


def main() -> None:
    engine = Path(getattr(C, "ENGINE_DIR", None) or (Path(C.RUNTIME_DIR) / "engine"))
    if not (engine / "app.py").is_file():
        raise SystemExit(f"missing engine: {engine / 'app.py'}")
    sys.path.insert(0, str(engine))
    sys.path.append(str(manager_root()))
    import app
    app.main()


if __name__ == "__main__":
    main()
