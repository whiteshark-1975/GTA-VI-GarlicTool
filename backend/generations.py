"""Generation ID helpers: D-0001 downloads, E-0001 edits."""
from __future__ import annotations

import re
import uuid

_D = re.compile(r"^D-(\d+)$")
_E = re.compile(r"^E-(\d+)$")


def next_download(prev: str | None) -> str:
    n = 0
    if prev:
        m = _D.match(prev)
        if m:
            n = int(m.group(1))
    return f"D-{n + 1:04d}"


def next_edit(prev: str | None) -> str:
    n = 0
    if prev:
        m = _E.match(prev)
        if m:
            n = int(m.group(1))
    return f"E-{n + 1:04d}"


def new_session_id() -> str:
    return f"SESSION_{uuid.uuid4().hex[:8].upper()}"


def generation_number(gen: str | None) -> int:
    """UI-friendly numeric generation from E- or D- id."""
    if not gen:
        return 0
    m = _E.match(gen) or _D.match(gen)
    return int(m.group(1)) if m else 0