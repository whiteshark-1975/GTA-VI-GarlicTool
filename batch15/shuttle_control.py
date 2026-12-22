"""Read-only job monitor and a narrowly scoped stop for a pending download retry."""
from threading import Lock
from time import monotonic
import batch as b
from connection import sh
import garlic_status


def preflight(progress):
    progress("Checking Garlic before contacting the PS5…")
    status, detail = garlic_status.before_transfer()
    if status != "online":
        raise b.Blocked(f"{detail}. Transfer not started. Enable Queue while unavailable to wait.")


def duration(seconds):
    m, s = divmod(max(0, int(seconds)), 60)
    return f"{m}:{s:02d}"


def priority(state):
    account = state.get("garlic") or {}
    if not account.get("signedIn"):
        return "Garlic signed out"
    if account.get("devKey"):
        return "Developer credential · Priority unverified"
    # The current API normally omits this information. Never infer a tier from speed.
    job = state.get("job") or {}
    if job.get("status") == "running" and (job.get("queue") or {}).get("priority") is True:
        return "Priority confirmed for this job"
    return "Signed in · Priority unverified"


def _pending(state):
    j = state.get("job") or {}
    q = j.get("queue") or {}
    if ((state.get("console") or {}).get("hostId") != b.CONSOLE
            or j.get("kind") != "download" or j.get("status") != "running"
            or j.get("stage") != "key_queue_wait" or j.get("needPower")
            or q.get("status") != "retry" or type(j.get("id")) is not int
            or type(q.get("tries")) is not int or (q.get("retryIn") or 0) < 4):
        return None
    return (j["id"], q["tries"])


def _line(j):
    stage = j.get("stage") or "starting"
    if j.get("status") != "running":
        if j.get("status") == "error":
            return "Last attempt · " + b.transfer_failure(j)
        if j.get("status") == "done":
            return "Last job completed"
        return "No active transfer"
    q = j.get("queue") or {}
    title = {"key_queue_wait":"Waiting for Garlic", "key_retry":"Retry delay",
             "key_rate_wait":"Garlic rate limit", "waiting_console":"Open Data Transfer on PS5",
             "choose_account":"Selecting profile", "waiting_receipts":"Confirming transfer",
             "connecting":"Connecting"}.get(stage,stage.replace("_"," ").capitalize())
    if j.get("kind")=="upload" and stage=="console_connected":
        if j.get("keyBusy"):
            title="PS5 connected · Garlic key delayed · Waiting for Garlic only"
        elif b.transfer_receipt(j):
            title="Garlic key received · Waiting for PS5 file requests"
        else:
            title="PS5 connected · Waiting for Garlic key"
    if j.get("kind")=="download":
        title = b.DOWNLOAD_STAGES.get(stage,title)
        if stage=="reading_list" and b.transfer_receipt(j):
            title="2/2 · Data key received · Reading save list"
        elif stage=="decrypting":
            events=[e.get("m","") for e in j.get("log") or [] if isinstance(e,dict)]
            if any("no answer from GarlicSaves" in m for m in events):
                title="Downloaded · Garlic not responding · Decryption pending"
    parts = [title]
    if j.get("elapsed") is not None:
        parts.append(duration(j["elapsed"])+" elapsed")
    if q.get("position") is not None:
        parts.append(f"Queue #{q['position']}")
    if q.get("eta") is not None:
        parts.append("ETA "+duration(q["eta"]))
    if q.get("tries"):
        parts.append(f"{q['tries']} attempts made")
    if q.get("retryIn") is not None:
        parts.append("Retry in "+duration(q["retryIn"]))
    if q.get("limit"):
        parts.append(f"{q['limit']} min limit")
    if j.get("stageElapsed") is not None and stage in ("reading_list","decrypting"):
        parts.append(duration(j["stageElapsed"])+" this step")
    if b.transfer_receipt(j) and stage in ("connecting","need_power"):
        parts.append("Keys received")
    return " · ".join(parts)


class Monitor:
    def __init__(self):
        self.lock = Lock()
        self.sent = None
        self.observed = None
        self.last_active = False

    def snapshot(self):
        result = dict(line="Shuttle idle", priority="Priority unverified",
                      cancel_token=None, active=False, receipt=False, need_power=False)
        try:
            if not sh.engine_listening():
                self.observed = None
                self.last_active = False
                return result
            state = sh.api("GET","/api/state")
            j = state.get("job") or {}
            self.last_active = j.get("status") == "running"
            key = _pending(state)
            token = None
            if key and key != self.sent:
                if not self.observed or self.observed[0] != key:
                    self.observed = (key, monotonic())
                token = self.observed
            else:
                self.observed = None
            result.update(line=_line(j), priority=priority(state), active=self.last_active,
                          need_power=self.last_active and bool(j.get("needPower")),
                          receipt=self.last_active and b.transfer_receipt(j) is True,
                          cancel_token=token)
        except (Exception,SystemExit):
            self.observed = None
            result.update(line="Shuttle status unavailable · check history",active=self.last_active)
        return result

    def cancel(self, token):
        # The engine endpoint is global. Never call it for a live transfer or stale job.
        with self.lock:
            if not token or token != self.observed or self.sent == token[0]:
                return "Wait changed. Nothing cancelled."
            try:
                state = sh.api("GET","/api/state")
                if _pending(state) != token[0] or token != self.observed:
                    return "Wait changed. Nothing cancelled."
                self.sent = token[0]
                self.observed = None
                answer = sh.api("POST","/api/cancel",{})
                if answer.get("ok") is True:
                    return "Stop requested · waiting for Shuttle to confirm."
            except (Exception,SystemExit):
                pass
            return "Stop unconfirmed. Check Shuttle history."
