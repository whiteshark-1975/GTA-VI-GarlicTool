"""Binary ACCOUNT_ID verification from param.sfo — never UTF-8 string search."""
from __future__ import annotations

import struct
from pathlib import Path


def read_sfo_account(path: Path | str) -> str | None:
    """Return 16-hex account id from param.sfo binary offsets, or None."""
    p = Path(path)
    if not p.is_file():
        return None
    data = p.read_bytes()
    if len(data) < 0x1c0:
        return None
    for off in (0x1B8, 0x15C):
        v = data[off : off + 8]
        if any(v):
            return v.hex()
    return None


def find_param_sfos(root: Path) -> list[Path]:
    root = Path(root)
    if not root.is_dir():
        return []
    return sorted(root.rglob("param.sfo"))


def verify_account_in_tree(root: Path, expected_hex: str) -> tuple[bool, str]:
    """Check every param.sfo under root matches expected 16-hex account id."""
    expected = (expected_hex or "").strip().lower()
    if len(expected) != 16 or any(c not in "0123456789abcdef" for c in expected):
        return False, f"invalid expected account_id: {expected_hex!r}"
    sfos = find_param_sfos(root)
    if not sfos:
        return False, "no param.sfo found for ACCOUNT_ID verification"
    mismatches = []
    for sfo in sfos:
        got = read_sfo_account(sfo)
        if got is None:
            mismatches.append(f"{sfo}: unreadable")
        elif got.lower() != expected:
            mismatches.append(f"{sfo}: got {got}, want {expected}")
    if mismatches:
        return False, "; ".join(mismatches)
    return True, f"verified {len(sfos)} slot(s)"


def account_id_from_int(value: int) -> str:
    """metadata.db user_info_tbl.account_id (big-endian u64) → 16-hex."""
    return f"{int(value) & 0xFFFFFFFFFFFFFFFF:016x}"


def parse_sfo_fields(path: Path | str) -> dict:
    """Minimal SFO key reader (text keys + _account)."""
    p = Path(path).read_bytes()
    out: dict = {}
    magic, ver, kt, dt, n = struct.unpack_from("<4sIIII", p, 0)
    if magic != b"\x00PSF":
        return out
    for i in range(n):
        ko, fmt, ln, mx, do = struct.unpack_from("<HHIII", p, 20 + 16 * i)
        end = p.index(b"\0", kt + ko)
        k = p[kt + ko : end].decode("ascii", "replace")
        raw = p[dt + do : dt + do + ln]
        out[k] = raw.rstrip(b"\0").decode("utf-8", "replace") if fmt == 0x204 else raw
    out["_account"] = read_sfo_account(path)
    return out