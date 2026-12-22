"""Read the current stored Garlic account's Priority without changing Shuttle."""
from datetime import date, datetime, timezone
from pathlib import Path
import json
import os
import re
import shutil
import subprocess

import batch as b
from connection import sh


ACCOUNT_URL = "https://garlicsaves.com/api/v1/account"
KEY = re.compile(r"[!#-\[\]-~]{16,512}")
INSTALLATION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}")
UNAVAILABLE = ("unavailable", "Priority unavailable")
INACTIVE = ("inactive", "Priority inactive")
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _curl():
    found = shutil.which("curl")
    if found:
        return found
    if os.name == "nt":
        sys32 = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "curl.exe"
        if sys32.is_file():
            return str(sys32)
    raise FileNotFoundError("curl")


def _credentials():
    if not sh.engine_listening():
        return None
    state = sh.api("GET", "/api/state").get("garlic")
    if (not isinstance(state, dict) or state.get("signedIn") is not True
            or state.get("stored") is not True or state.get("devKey") is not False
            or state.get("credentialSource") != "whiteshark-manager"):
        return None
    cfg = b.credentials.load_garlic_credentials()
    key, installation = cfg.get("worker_key"), cfg.get("install_id")
    username = cfg.get("username") or state.get("username") or ""
    if type(key) is not str or KEY.fullmatch(key) is None:
        return None
    if type(installation) is not str or INSTALLATION.fullmatch(installation) is None:
        return None
    if type(username) is not str:
        return None
    return key, installation, username.strip()


def _account_rows(value):
    if not isinstance(value, dict) or value.get("success") is False or value.get("error"):
        return
    if "username" in value and "supporter" in value:
        yield value
    for name in ("data", "user", "account"):
        if name in value:
            yield from _account_rows(value[name])


def _expiry(value, now):
    if type(value) is not str:
        raise ValueError("Invalid expiry")
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        expiry = date.fromisoformat(value)
        return expiry, now.date() <= expiry
    expiry = datetime.fromisoformat(value)
    if expiry.tzinfo is None:
        raise ValueError("Missing timezone")
    return expiry.date(), now < expiry


def _username(body):
    accounts = list(_account_rows(body))
    if len(accounts) != 1:
        return ""
    returned = accounts[0].get("username")
    return returned.strip() if type(returned) is str else ""


def _status(body, username, now):
    accounts = list(_account_rows(body))
    if len(accounts) != 1:
        return UNAVAILABLE
    account = accounts[0]
    returned = account["username"]
    if (type(returned) is not str or not returned.strip() or returned.strip() != username
            or type(account["supporter"]) is not bool):
        return UNAVAILABLE
    until = account.get("supporter_until")
    if not account["supporter"] and until is None:
        return INACTIVE
    expiry, current = _expiry(until, now)
    if not account["supporter"] or not current:
        return INACTIVE
    return "active", "Priority active until " + expiry.strftime("%d/%m/%Y")


def _account(key, installation):
    request_headers = (
        "User-Agent: " + b.USER_AGENT + "\n"
        "Accept: application/json\n"
        "X-Worker-Key: " + key + "\n"
        "X-Installation-Id: " + installation + "\n").encode("utf-8")
    cmd = [_curl(), "-q", "-sS", "--max-time", "25", "--max-filesize", "1048576",
           "-w", "\n%{http_code}", "-H", "@-", ACCOUNT_URL]
    if os.name == "nt":
        cmd.insert(1, "--ssl-revoke-best-effort")
    result = subprocess.run(cmd, input=request_headers, capture_output=True, timeout=30, creationflags=NOWIN)
    if result.returncode:
        return None, None
    body, separator, code = result.stdout.rpartition(b"\n")
    if not separator or not re.fullmatch(rb"[1-5][0-9]{2}", code):
        return None, None
    return int(code), json.loads(body.decode("utf-8"))


def dashboard_probe():
    """Return only the priority state, display label and verified account name."""
    unknown = (*UNAVAILABLE, "")
    try:
        credentials = _credentials()
        if credentials is None:
            return unknown
        key, installation, username = credentials
        status, payload = _account(key, installation)
        if status != 200 or not isinstance(payload, dict):
            return unknown
        known = _username(payload)
        if not known or not known.isprintable() or known in (key, installation):
            return unknown
        if username and known != username:
            return unknown
        result = _status(payload, known, datetime.now(timezone.utc))
        current = _credentials()
        if not current or current[:2] != (key, installation) or current[2] not in ("", known):
            return unknown
        return (*result, known)
    except (Exception, SystemExit):
        return unknown


def probe():
    """Keep the original two-field status API for other callers."""
    return dashboard_probe()[:2]

def account_display_only():
    """Read-only Windows account badge. No session changes or transfer readiness."""
    unknown = ("", False, UNAVAILABLE)
    name = ""
    try:
        stored = b.credentials.load_garlic_credentials()
        key = stored.get("worker_key", "")
        installation = stored.get("install_id", "")
        if not KEY.fullmatch(key) or not INSTALLATION.fullmatch(installation):
            return unknown
        name = (stored.get("username") or "").strip()
        if not name.isprintable() or key in name or len(name)>80:
            return unknown
        code, payload = _account(key, installation)
        if stored != b.credentials.load_garlic_credentials():
            return unknown
        verified = _username(payload) if code == 200 else ""
        if (not verified or (name and name != verified) or key in verified
                or not verified.isprintable() or len(verified)>80):
            return name, False, UNAVAILABLE
        return verified, True, _status(payload, verified, datetime.now(timezone.utc))
    except (Exception, SystemExit):
        return unknown
