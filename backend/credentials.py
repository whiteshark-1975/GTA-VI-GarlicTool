"""Garlic credentials via Windows DPAPI / Credential Manager — never plaintext in config."""
from __future__ import annotations

import json
import os
from pathlib import Path

from .config import load_config
from .paths import data_root

TARGET_NAME = "WhitesharkSaveManager/Garlic"
_FALLBACK = "garlic_cred.dpapi"


def _credential_target() -> str:
    return f"{TARGET_NAME}/{load_config()['display']['host_id']}"


def _cred_file() -> Path:
    return data_root() / _FALLBACK


def _parse_cred_blob(blob) -> dict | None:
    if isinstance(blob, str):
        try:
            data = json.loads(blob)
            return data if isinstance(data, dict) else None
        except Exception:
            blob = blob.encode("utf-16-le", errors="ignore")
    if isinstance(blob, bytes):
        for enc in ("utf-8", "utf-16-le"):
            try:
                data = json.loads(blob.decode(enc).rstrip("\x00"))
                return data if isinstance(data, dict) else None
            except Exception:
                continue
    return None


def _cred_api():
    import ctypes
    from ctypes import wintypes

    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)

    class FILETIME(ctypes.Structure):
        _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]

    class CREDENTIALW(ctypes.Structure):
        _fields_ = [
            ("Flags", wintypes.DWORD),
            ("Type", wintypes.DWORD),
            ("TargetName", wintypes.LPWSTR),
            ("Comment", wintypes.LPWSTR),
            ("LastWritten", FILETIME),
            ("CredentialBlobSize", wintypes.DWORD),
            ("CredentialBlob", ctypes.POINTER(ctypes.c_char)),
            ("Persist", wintypes.DWORD),
            ("AttributeCount", wintypes.DWORD),
            ("Attributes", ctypes.c_void_p),
            ("TargetAlias", wintypes.LPWSTR),
            ("UserName", wintypes.LPWSTR),
        ]

    return ctypes, advapi32, CREDENTIALW


def _cred_payload(worker_key: str, install_id: str, username: str = "") -> dict:
    data = {"worker_key": worker_key, "install_id": install_id}
    username = (username or "").strip()
    if username:
        data["username"] = username
    return data


def _win_cred_store_ctypes(worker_key: str, install_id: str, username: str = "") -> bool:
    ctypes, advapi32, CREDENTIALW = _cred_api()
    blob = json.dumps(_cred_payload(worker_key, install_id, username)).encode("utf-16-le")
    buf = ctypes.create_string_buffer(blob, len(blob))
    cred = CREDENTIALW()
    cred.Type = 1  # CRED_TYPE_GENERIC
    cred.TargetName = _credential_target()
    cred.CredentialBlobSize = len(blob)
    cred.CredentialBlob = ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))
    cred.Persist = 2  # CRED_PERSIST_LOCAL_MACHINE
    cred.UserName = "garlic"
    cred.Comment = "Whiteshark Save Manager Garlic credentials"
    if not advapi32.CredWriteW(ctypes.byref(cred), 0):
        raise OSError("CredWriteW failed")
    return True


def _win_cred_load_ctypes() -> dict | None:
    ctypes, advapi32, CREDENTIALW = _cred_api()
    ptr = ctypes.POINTER(CREDENTIALW)()
    if not advapi32.CredReadW(_credential_target(), 1, 0, ctypes.byref(ptr)):
        return None
    try:
        cred = ptr.contents
        size = int(cred.CredentialBlobSize or 0)
        blob = ctypes.string_at(cred.CredentialBlob, size) if size and cred.CredentialBlob else b""
        return _parse_cred_blob(blob)
    finally:
        advapi32.CredFree(ptr)


def _win_cred_delete_ctypes() -> None:
    ctypes, advapi32, _cred = _cred_api()
    advapi32.CredDeleteW(_credential_target(), 1, 0)


def _win_cred_store(worker_key: str, install_id: str, username: str = "") -> bool:
    try:
        import win32cred  # type: ignore
    except ImportError:
        return _win_cred_store_ctypes(worker_key, install_id, username)
    blob = json.dumps(_cred_payload(worker_key, install_id, username))
    win32cred.CredWrite(
        {
            "Type": win32cred.CRED_TYPE_GENERIC,
            "TargetName": _credential_target(),
            "UserName": "garlic",
            "CredentialBlob": blob,
            "Comment": "Whiteshark Save Manager Garlic credentials",
            "Persist": win32cred.CRED_PERSIST_LOCAL_MACHINE,
        },
        0,
    )
    return True


def _win_cred_load() -> dict | None:
    try:
        parsed = _win_cred_load_ctypes()
        if parsed and parsed.get("worker_key"):
            return parsed
    except Exception:
        pass
    try:
        import win32cred  # type: ignore
        cred = win32cred.CredRead(_credential_target(), win32cred.CRED_TYPE_GENERIC, 0)
        parsed = _parse_cred_blob(cred.get("CredentialBlob") or b"")
        if parsed and parsed.get("worker_key"):
            return parsed
    except Exception:
        return None
    return None


def _win_cred_delete() -> None:
    try:
        import win32cred  # type: ignore

        win32cred.CredDelete(_credential_target(), win32cred.CRED_TYPE_GENERIC, 0)
        return
    except ImportError:
        pass
    except Exception:
        pass
    try:
        _win_cred_delete_ctypes()
    except Exception:
        pass


def _dpapi_protect(data: bytes) -> bytes:
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32

    in_blob = DATA_BLOB(len(data), ctypes.create_string_buffer(data, len(data)))
    out_blob = DATA_BLOB()
    if not crypt32.CryptProtectData(
        ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)
    ):
        raise OSError("CryptProtectData failed")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def _dpapi_unprotect(data: bytes) -> bytes:
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32

    buf = ctypes.create_string_buffer(data, len(data))
    in_blob = DATA_BLOB(len(data), buf)
    out_blob = DATA_BLOB()
    if not crypt32.CryptUnprotectData(
        ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)
    ):
        raise OSError("CryptUnprotectData failed")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def save_garlic_credentials(worker_key: str, install_id: str, username: str = "") -> None:
    worker_key = (worker_key or "").strip()
    install_id = (install_id or "").strip()
    username = (username or "").strip()
    if not worker_key:
        raise ValueError("worker_key required")
    data_root().mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        try:
            _win_cred_store(worker_key, install_id, username)
        except Exception:
            pass
    payload = json.dumps(_cred_payload(worker_key, install_id, username)).encode("utf-8")
    if os.name == "nt":
        protected = _dpapi_protect(payload)
        _cred_file().write_bytes(protected)
    else:
        # non-Windows: restrictive file (dev only)
        path = _cred_file()
        path.write_bytes(payload)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass


def load_garlic_credentials() -> dict:
    """Return {worker_key, install_id, username} or empty strings. Never log these."""
    empty = {"worker_key": "", "install_id": "", "username": ""}
    if os.name == "nt":
        from_cm = _win_cred_load()
        if from_cm and from_cm.get("worker_key"):
            return {
                "worker_key": str(from_cm.get("worker_key") or ""),
                "install_id": str(from_cm.get("install_id") or ""),
                "username": str(from_cm.get("username") or ""),
            }
    path = _cred_file()
    if not path.is_file():
        return empty
    raw = path.read_bytes()
    try:
        if os.name == "nt":
            raw = _dpapi_unprotect(raw)
        data = json.loads(raw.decode("utf-8"))
        return {
            "worker_key": str(data.get("worker_key") or ""),
            "install_id": str(data.get("install_id") or ""),
            "username": str(data.get("username") or ""),
        }
    except Exception:
        return empty


def remember_garlic_username(username: str) -> None:
    """Keep the signed-in Garlic username with the stored key. Never logs the key."""
    username = (username or "").strip()
    creds = load_garlic_credentials()
    if username and creds.get("worker_key"):
        save_garlic_credentials(creds["worker_key"], creds.get("install_id") or "", username)


def clear_garlic_credentials() -> None:
    if os.name == "nt":
        _win_cred_delete()
    try:
        _cred_file().unlink(missing_ok=True)
    except OSError:
        pass


def has_garlic_credentials() -> bool:
    return bool(load_garlic_credentials().get("worker_key"))
