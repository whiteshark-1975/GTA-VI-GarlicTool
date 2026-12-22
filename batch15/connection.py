"""PS5 readiness for the fixed Whiteshark console. Never triggers a download or a send."""
from dataclasses import dataclass
import ipaddress
import re
import sys
import time
import batch as b

sys.path.insert(0,str(b.SHUTTLE))
sys.path.insert(0,str(b.SHUTTLE/"runtime/vendor"))
import shuttle as sh
from poc.dt_discovery import discover_routes


@dataclass(frozen=True)
class Status:
    firmware: str
    paired: bool
    saved: bool
    issue: str

    @property
    def ready(self):
        return self.paired and not self.issue


@dataclass(frozen=True)
class ConsoleObservation:
    state: str
    note: str = ""
    saved: bool = False


class ConsoleOffline(b.Blocked):
    pass


def valid(p):
    return not p.is_symlink() and p.is_file() and p.stat().st_size==32


def discover_console():
    configured=(sh.C.CONSOLE_ID or b.CONSOLE or "").upper()
    routes=[("", "255.255.255.255")]
    hosts=[getattr(sh.C, "PS5_HOST", "")]
    try:
        hosts.append(b.json.loads((sh.data_dir()/"last_console.json").read_bytes())["host"])
    except (OSError,ValueError,TypeError,KeyError):
        pass
    for host in hosts:
        try:
            ip=ipaddress.IPv4Address(host)
        except ValueError:
            continue
        if ip.is_private and not ip.is_loopback and ("",str(ip)) not in routes:
            routes.append(("",str(ip)))
    found=discover_routes(routes,2)
    private=[c for c in found if ipaddress.IPv4Address(c["host"]).is_private]
    matches=[c for c in private if not configured or c.get("hostId")==configured]
    if not matches:
        raise ConsoleOffline("Waiting for your PS5. Wake it and connect it to the same network.")
    if not configured:
        ids={c.get("hostId") for c in matches}
        b.require(len(ids)==1,"More than one PS5 is on this network. Pair the console you want to use.")
    b.require(len({c["host"] for c in matches})==1,"Multiple addresses for this PS5. Check the network.")
    fw=matches[0].get("firmware","")
    b.require(re.fullmatch("[0-9A-Fa-f]{8}",fw),"Unknown PS5 firmware.")
    console=matches[0]
    b.require(re.fullmatch("[0-9A-Fa-f]{12}",console.get("hostId","")),"Unknown PS5 identity.")
    return console["hostId"].upper(),fw,console["host"]


def live():
    host_id,fw,host=discover_console()
    b.remember_console(host_id,host)
    return fw,host


def matching_console(state,host_id,fw,host):
    console=state.get("console") or {}
    return bool(host_id and fw and host and console.get("hostId")==host_id
                and console.get("firmware")==fw and console.get("host")==host)


def saved_pairings(host_id):
    if not re.fullmatch("[0-9A-Fa-f]{12}",host_id or ""):
        return set()
    folder=sh.data_dir()/"consoles"/host_id
    if folder.is_symlink() or folder.is_junction():
        return set()
    return {match[1].upper() for item in folder.glob("pairing-*.bin")
            if (match:=re.fullmatch(r"pairing-([0-9A-Fa-f]{8})\.bin",item.name)) and valid(item)}


def observe_console(state):
    """Compare live discovery with local evidence without selecting or pairing a console."""
    try:
        host_id,fw,host=discover_console()
    except ConsoleOffline as exc:
        saved=saved_pairings((sh.C.CONSOLE_ID or b.CONSOLE or "").upper())
        return ConsoleObservation("offline",str(exc),bool(saved))
    except b.Blocked as exc:
        return ConsoleObservation("unknown",str(exc))
    saved=saved_pairings(host_id)
    state=state if isinstance(state,dict) else {}
    matched=matching_console(state,host_id,fw,host)
    if matched and state.get("paired") is True:
        return ConsoleObservation("paired",saved=fw.upper() in saved)
    if fw.upper() in saved:
        return ConsoleObservation("saved","A pairing is saved for this firmware.",True)
    previous=state.get("console") or {}
    previous_fw=previous.get("firmware")
    if saved or (previous.get("hostId")==host_id and previous.get("host")==host
                 and isinstance(previous_fw,str) and re.fullmatch("[0-9A-Fa-f]{8}",previous_fw)
                 and previous_fw.upper()!=fw.upper()):
        return ConsoleObservation("needs_pairing","PS5 firmware changed. Pair again for this firmware.")
    if not matched or state.get("paired") is not False:
        return ConsoleObservation("online_unknown","PS5 found. Shuttle pairing could not be verified.")
    return ConsoleObservation("needs_pairing","PS5 found. Select Pair PS5 to start pairing.")


def idle(state):
    b.require((state.get("job") or {}).get("status")!="running" and not state.get("localEdit"),
              "Shuttle is busy. Finish its current job and check again.")


def select(fw,host,refresh=False):
    if not sh.engine_listening():
        sh.start_engine_process()
    state=sh.api("GET","/api/state")
    idle(state)
    def matches(s):
        return matching_console(s,b.CONSOLE,fw,host)
    if refresh or not matches(state):
        b.require(not state.get("readyToUpload") or (state.get("console") or {}).get("hostId")==b.CONSOLE,
                  "Another console has an open Shuttle batch.")
        state=sh.api("POST","/api/console",{"host":host})
    b.require(matches(state),"Shuttle console or firmware changed. Check again.")
    idle(state)
    return state


def status(fw,state,source):
    paired=bool(state.get("paired"))
    folder=sh.console_dir()
    saved=bool(state.get("rememberPairing") and folder.name==b.CONSOLE
               and not folder.is_junction() and not folder.is_symlink() and valid(folder/f"pairing-{fw}.bin"))
    issue=""
    try:
        owner=b.profile(source)[0]
        if owner in sh._forbidden():
            issue="Shuttle does not allow this profile."
    except Exception:
        try:
            import quick
            owner=quick._download_identity(source)[0]
            if owner in sh._forbidden():
                issue="Shuttle does not allow this profile."
        except Exception:
            issue="Select a downloaded session."
    garlic=state.get("garlic") or {}
    if not issue and (not garlic.get("signedIn") or garlic.get("refused")):
        issue="Sign in to Garlic in Shuttle."
    if not issue and not (state.get("keyService") or {}).get("ready"):
        issue="Transfer service unavailable. Check again later."
    return Status(fw,paired,saved,issue)


def garlic_ready(state):
    garlic=state.get("garlic") or {}
    return garlic.get("signedIn") is True and garlic.get("refused") is not True


def ensure_garlic(progress,*,retry=False):
    """Detect a missing or revoked Garlic sign-in and start this user's own device authorization."""
    if not sh.engine_listening():
        sh.start_engine_process()
    state=sh.api("GET","/api/state")
    # A missing or incomplete status is not evidence that the user signed out.
    account=state.get("garlic") if isinstance(state,dict) else None
    b.require(isinstance(account,dict) and not account.get("error") and
              (account.get("refused") is True or type(account.get("signedIn")) is bool),
              "Garlic account check unavailable. Try Refresh in Setup.")
    if garlic_ready(state):
        return state
    sign_in=account.get("signin")
    if sign_in is None:
        sign_in={}
    b.require(isinstance(sign_in,dict),"Garlic account check unavailable. Try Refresh in Setup.")
    phase=sign_in.get("status")
    pending=phase in ("starting","waiting","cooling")
    if not pending:
        retry_in=sign_in.get("retryIn")
        b.require(retry_in is None or (type(retry_in) is int and retry_in==0),
                  "Garlic sign-in is cooling down. Wait before trying again.")
        if account.get("refused") is True:
            b.require(retry,"Garlic rejected the saved authorization. Use Sign in in Setup to reconnect.")
        else:
            b.require(account.get("signedIn") is False and account.get("stored") is False,
                      "Garlic account check unavailable. Try Refresh in Setup.")
        b.require(phase in (None,"idle") or (phase=="error" and retry),
                  "Garlic sign-in needs attention. Use Sign in in Setup to try again.")
    progress("Garlic sign-in required. Approve this computer on GarlicSaves.")
    if not pending:
        sh.api("POST","/api/signin",{})
    deadline=time.monotonic()+620
    while time.monotonic()<deadline:
        state=sh.api("GET","/api/state")
        if garlic_ready(state):
            return state
        signin=((state.get("garlic") or {}).get("signin") or {})
        b.require(signin.get("status")!="error","Garlic sign-in failed. Check again.")
        progress("Waiting for GarlicSaves approval…")
        time.sleep(2)
    raise b.Blocked("Garlic sign-in timed out.")


def download_status(fw,state):
    paired=bool(state.get("paired"))
    folder=sh.console_dir()
    saved=bool(state.get("rememberPairing") and folder.name==b.CONSOLE
               and not folder.is_junction() and not folder.is_symlink() and valid(folder/f"pairing-{fw}.bin"))
    issue=""
    garlic=state.get("garlic") or {}
    if not garlic.get("signedIn") or garlic.get("refused"):
        issue="Sign in to Garlic in Shuttle."
    if not issue and not (state.get("keyService") or {}).get("ready"):
        issue="Transfer service unavailable. Check again later."
    return Status(fw,paired,saved,issue)


PAIR_WAIT=("On PS5 open Settings → System → System Software → Data Transfer. "
           "Select the pairing host shown by Whiteshark Shuttle.")
SAVED_PAIRING_UNAVAILABLE=("Saved PS5 pairing could not be loaded. Wake your PS5, then retry your action "
                           "to load the saved pairing.")


def recorded_pairing(fw,read_status,*,host):
    """Confirm a recorded pairing belongs to the console found by live discovery."""
    state=sh.api("GET","/api/state")
    if not matching_console(state,b.CONSOLE,fw,host):
        return None
    result=read_status(fw,state)
    return result if result.paired else None


def wait_pair(fw,host,progress,read_status):
    started=b.job_id(sh.api("POST","/api/pair",{})["job"])
    deadline=time.monotonic()+330
    while time.monotonic()<deadline:
        state=sh.api("GET","/api/state")
        job=state.get("job") or {}
        recorded=recorded_pairing(fw,read_status,host=host)
        if recorded:
            return recorded
        if job.get("kind")=="pair" and job.get("id")==started:
            if job.get("status")=="done":
                recorded=recorded_pairing(fw,read_status,host=host)
                b.require(recorded,"Pairing did not finish. Check the PS5 and try again.")
                return recorded
            b.require(job.get("status")=="running","Pairing failed. Check the PS5 and try pairing again.")
            progress(PAIR_WAIT if job.get("stage")!="pair_reading" else "Reading PS5 pairing…")
        time.sleep(2)
    recorded=recorded_pairing(fw,read_status,host=host)
    if recorded:
        return recorded
    raise b.Blocked("Pairing timed out. Check PS5 again.")


def ensure_pairing(fw,host,progress,read_status):
    """Reuse a saved pairing when this console already has one; otherwise start pairing.

    Check and monitor stay inspect-only. Only an explicit transfer action calls this.
    """
    state=select(fw,host)
    result=read_status(fw,state)
    if result.paired:
        return result
    if result.saved:
        return reload_saved_pairing(fw,host,state,read_status)
    b.require(not result.issue,result.issue or "Pairing required. Check PS5. Encrypted files are kept.")
    progress(PAIR_WAIT)
    result=wait_pair(fw,host,progress,read_status)
    b.require(result.paired,"Pairing did not finish. Check the PS5 and try again.")
    return result


def reload_saved_pairing(fw,host,state,read_status):
    b.require(not state.get("readyToUpload"),"Finish the open Shuttle batch first.")
    try:
        result=read_status(fw,select(fw,host,True))
    except (Exception,SystemExit):
        return Status(fw,False,True,SAVED_PAIRING_UNAVAILABLE)
    if result.paired:
        return result
    return Status(fw,False,True,SAVED_PAIRING_UNAVAILABLE)


def inspect_pairing(progress):
    """Detect this console and load a saved pairing when one exists. Does not start a new pairing."""
    ensure_garlic(progress)
    progress("Checking the PS5 on your local network…")
    fw,host=live()
    recorded=recorded_pairing(fw,download_status,host=host)
    if recorded:
        return recorded
    state=select(fw,host)
    result=download_status(fw,state)
    if not result.paired and result.saved:
        return reload_saved_pairing(fw,host,state,download_status)
    return result


def prepare_pairing(progress):
    """Detect pairing after sign-in. Reuse a saved pairing, otherwise start pairing."""
    result=inspect_pairing(progress)
    if result.paired or result.saved or result.issue:
        return result
    progress(PAIR_WAIT)
    fw,host=live()
    return ensure_pairing(fw,host,progress,lambda current,state:download_status(current,state))


def require_download_ready(progress):
    """Garlic sign-in and PS5 pairing only. The download user list is fetched from the PS5."""
    result=prepare_pairing(progress)
    b.require(result.ready,result.issue or "Pairing required. Check PS5. Encrypted files are kept.")
    return result


def check(source,progress,action="check"):
    ensure_garlic(progress)
    progress("Checking the PS5 on your local network…")
    fw,host=live()
    state=select(fw,host)
    result=status(fw,state,source)
    if action=="reuse" and not result.paired:
        b.require(result.saved,"No matching Shuttle pairing. Choose Pair PS5.")
        return reload_saved_pairing(fw,host,state,lambda current,selected:status(current,selected,source))
    elif action=="pair" and not result.paired:
        if result.saved:
            return reload_saved_pairing(fw,host,state,lambda current,selected:status(current,selected,source))
        b.require(not result.issue,result.issue)
        return wait_pair(fw,host,progress,lambda current,state:status(current,state,source))
    return result


def require_ready(source,progress):
    ensure_garlic(progress)
    progress("Checking the PS5 on your local network…")
    fw,host=live()
    result=ensure_pairing(fw,host,progress,lambda current,state:status(current,state,source))
    b.require(result.ready,result.issue or "Pairing required. Check PS5. Encrypted files are kept.")
    return result
