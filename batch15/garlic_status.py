"""Passive readiness checks. Never open a console session or request a transfer."""
import json
import re
import subprocess
from threading import Lock
from time import monotonic
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

from connection import sh


_resume = 0
_probe_lock = Lock()
_last = None


def _wait(seconds):
    global _resume
    _resume = max(_resume, monotonic() + max(0, seconds))


def _stats():
    result = subprocess.run(
        ["curl.exe", "-q", "--silent", "--max-time", "10", "--max-filesize", "1048576",
         "--header", "Cache-Control: no-cache", "--include", "--write-out", "%{http_code}",
         "https://garlicsaves.com/api/v1/stats"],
        capture_output=True, timeout=12, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode == 28:
        return "offline", "Garlic stats API timed out after 10 seconds"
    if result.returncode:
        return "unknown", "Unable to reach Garlic stats API"
    code = int(result.stdout[-3:])
    if code in (429, 503):
        delay = 60
        header = re.search(rb"(?im)^retry-after:[ \t]*([^\r\n]+)", result.stdout)
        if header:
            value = header[1].decode("ascii", "ignore").strip()
            try:
                delay = int(value) if value.isdecimal() else (
                    parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds()
            except (TypeError, ValueError, OverflowError):
                pass
        _wait(delay)
        return "busy", "Garlic temporarily unavailable"
    if not 200 <= code < 300:
        return "offline", f"Garlic returned HTTP {code}"
    body = result.stdout[:-3]
    while body.startswith(b"HTTP/"):
        body = body.partition(b"\r\n\r\n")[2]
    try:
        stats = json.loads(body)
    except (ValueError, UnicodeError):
        return "unknown", "Invalid Garlic stats response"
    if not isinstance(stats, dict) or not stats or stats.get("error") or stats.get("success") is False:
        return "unknown", "Garlic stats unavailable"
    return None


def before_transfer():
    return probe(reuse=True)


def probe(*, reuse=False):
    global _last
    with _probe_lock:
        if reuse and _last and monotonic() - _last[0] < 15:
            return _last[1]
        result = _probe()
        _last = (monotonic(), result)
        return result


def _probe():
    """Run on a single background poller. Return only safe, short UI messages."""
    try:
        if monotonic() < _resume:
            return "busy", "Waiting for service cooldown"
        running = sh.engine_listening()
        if running:
            state = sh.api("GET", "/api/state")
            recent = state.get("garlicHealth") or {}
            job = state.get("job") or {}
            if job.get("status") == "running" or state.get("localEdit"):
                return "busy", ("Shuttle in use · Garlic recently slow"
                                if recent.get("state") == "slow" else "Shuttle in use")
            if recent.get("state") == "limited":
                return "busy", "Garlic rate limit"
            # A configured fallback can report ready even after a timeout.
            if recent.get("state") == "busy" and int(recent.get("minutes", 0)) < 3:
                return "busy", ("Transfer keys timed out · waiting before next check"
                                if recent.get("kind") == "keys" else "Recent Garlic timeout or delay")
            check = sh.api("GET", "/api/key-check")
            if check.get("ready") is not True:
                if check.get("why") in ("limited", "paused", "busy"):
                    _wait(int(check.get("seconds") or 0))
                    return "busy", "Shuttle reports a service delay"
                return "offline", "Shuttle service check failed"
        failed = _stats()
        if failed:
            return failed
        if running and (recent.get("state") == "busy" or
                        (job.get("status") == "error" and any(
                            "no keys after" in str(entry).lower() for entry in job.get("log") or []))):
            return "online", "Last service timeout · recovery unconfirmed · queued action will try once"
        if running and recent.get("state") == "slow":
            return "online", "Last response slow · transfer availability unconfirmed"
        return "online", ("Shuttle precheck passed · transfer availability unconfirmed" if running else
                          "Shuttle checks on start · transfer availability unconfirmed")
    except (Exception, SystemExit):
        return "unknown", "Unable to check service"
