"""Offline Garlic mock for acceptance tests (WHITESHARK_GARLIC_MOCK=1)."""
from __future__ import annotations

import os
import struct
import zipfile
from pathlib import Path


def enabled() -> bool:
    return os.environ.get("WHITESHARK_GARLIC_MOCK", "").strip() in ("1", "true", "yes")


def _write_minimal_sfo(path: Path, account_hex: str) -> None:
    """Write a tiny param.sfo-like blob with account bytes at 0x1B8."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = bytearray(0x200)
    data[0:4] = b"\x00PSF"
    struct.pack_into("<IIII", data, 4, 1, 0x14, 0x100, 1)
    # key table / data table stubs — enough for parse not to crash badly
    acct = bytes.fromhex(account_hex.ljust(16, "0")[:16])
    data[0x1B8 : 0x1B8 + 8] = acct
    path.write_bytes(bytes(data))


def mock_decrypt(image_path: Path, out_dir: Path) -> Path:
    out_dir = Path(out_dir)
    top = out_dir / Path(image_path).name
    top.mkdir(parents=True, exist_ok=True)
    # invent decrypted layout
    _write_minimal_sfo(top / "sce_sys" / "param.sfo", "0000000000000000")
    (top / "save.dat").write_bytes(b"MOCK_SAVE_V1" + Path(image_path).read_bytes()[:64])
    return top


def mock_encrypt(workspace_zip: Path, account_id_hex: str, out_path: Path) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # produce a sealed-looking blob embedding account for later mock decrypt
    payload = bytearray(0x2000)
    payload[0:4] = b"SDMG"
    acct = bytes.fromhex(account_id_hex.lower())
    payload[0x100 : 0x100 + 8] = acct
    # stash zip contents hash marker
    payload[0x200:0x20C] = b"MOCKENCRYPT"
    with zipfile.ZipFile(workspace_zip, "r") as zf:
        names = zf.namelist()
        payload[0x300 : 0x300 + min(200, len(repr(names)))] = repr(names).encode()[:200]
    out_path.write_bytes(bytes(payload))
    return out_path


def mock_resign(image_path: Path, account_id_hex: str, out_path: Path) -> Path:
    data = bytearray(Path(image_path).read_bytes())
    if len(data) < 0x110:
        data.extend(b"\x00" * (0x110 - len(data)))
    acct = bytes.fromhex(account_id_hex.lower())
    data[0x100 : 0x100 + 8] = acct
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(bytes(data))
    return out_path


def mock_decrypt_with_account(image_path: Path, out_dir: Path) -> Path:
    """Decrypt mock sealed image and stamp ACCOUNT_ID from embedded bytes."""
    raw = Path(image_path).read_bytes()
    acct = raw[0x100 : 0x100 + 8].hex() if len(raw) >= 0x108 else "0000000000000000"
    if acct == "0000000000000000" and raw[:4] != b"SDMG":
        return mock_decrypt(image_path, out_dir)
    out_dir = Path(out_dir)
    top = out_dir / Path(image_path).name
    top.mkdir(parents=True, exist_ok=True)
    _write_minimal_sfo(top / "sce_sys" / "param.sfo", acct)
    (top / "save.dat").write_bytes(b"MOCK_SAVE:" + raw[:128])
    return top