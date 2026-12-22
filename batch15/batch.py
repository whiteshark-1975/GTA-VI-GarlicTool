"""Private local batches. Network access starts only on an explicit Seal or Send."""
from datetime import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import struct
import sys
import time
from uuid import uuid4
import zipfile

from local_paths import app_root, batch_root

HERE = batch_root()
_APP = PROJECT = app_root()
sys.path.insert(0,str(app_root()))
from backend import credentials
from backend.config import load_config, write_new_config
from backend.garlic_client import USER_AGENT, INSTALL_HEADER
import slots

# Keep the workbench independent of any other installation on this desktop.
SHUTTLE = _APP / "shuttle"
ANIMALS = HERE / "private/animal-workspace/Moses-Animal-Test"
SLOTS = [f"SARC{i:04}" for i in range(15)]
PREFIX = "sdimg_SAVEDATA"
GAME = "PPSA01547"


def ensure_shuttle_config():
    """Create a local Shuttle config from the public example. Never write secrets into the example."""
    dest = SHUTTLE/"config.py"
    if dest.is_file():
        return dest
    example = SHUTTLE/"config.example.py"
    text = example.read_text(encoding="utf-8")
    pattern = r'^ENGINE_TOKEN\s*=\s*(?:"(?:pick-a-token-at-least-32-chars)?"|\x27(?:pick-a-token-at-least-32-chars)?\x27)$'
    require(len(re.findall(pattern, text, flags=re.M)) == 1, "Shuttle config example needs a blank engine token.")
    token = os.urandom(24).hex()
    text = re.sub(pattern, f'ENGINE_TOKEN = "{token}"', text, flags=re.M)
    write_new_config(dest, text)
    return dest


def initialize_local_configs():
    """Initialize installation identity and Shuttle settings without network access."""
    load_config()
    ensure_shuttle_config()


def _shuttle_config():
    path = ensure_shuttle_config()
    import importlib.util
    spec = importlib.util.spec_from_file_location("whiteshark_shuttle_config", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def configured_console():
    value = str(getattr(_shuttle_config(), "CONSOLE_ID", "") or "").strip().upper()
    return value if re.fullmatch(r"[0-9A-F]{12}", value) else ""


def remember_console(host_id, host=""):
    """Keep the discovered PS5 in the local Shuttle config. Source files stay generic."""
    global CONSOLE
    host_id = str(host_id or "").strip().upper()
    require(re.fullmatch(r"[0-9A-F]{12}", host_id), "Unknown PS5 identity.")
    CONSOLE = host_id
    path = ensure_shuttle_config()
    if path.is_file():
        text = path.read_text(encoding="utf-8")
        text = re.sub(r'^CONSOLE_ID\s*=\s*".*"$', f'CONSOLE_ID = "{host_id}"', text, flags=re.M)
        if host:
            text = re.sub(r'^PS5_HOST\s*=\s*".*"$', f'PS5_HOST = "{host}"', text, flags=re.M)
        path.write_text(text, encoding="utf-8")
    try:
        from connection import sh
        sh.C.CONSOLE_ID = host_id
        if host:
            sh.C.PS5_HOST = host
    except Exception:
        pass
    return host_id


def target_name():
    """Online ID of the current download, when one is already stored locally."""
    choice = HERE/"private"/"download-choice.json"
    try:
        data = json.loads(choice.read_text(encoding="utf-8"))
        name = str(data.get("name") or "").strip()
        if name:
            return name
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return "this PS5 user"


PRESET=HERE/"private/presets/Moses-Animals-15"
BASE=PRESET/"20261218-074924"
DEFAULT=BASE
PROFILE_FILES={
    "download-entry.txt":"7a61b53701befdae0eeeffaecc73f14e20b537bb0f8b91ad7c2936dc63562b25",
    "lib/Transfer-Metadata/metadata.db":"1c1202052e169a0544cd63e35c25ce635f21e7941a1b3a1c68d0912d0830dea9",
}
BASE_HASH="eeb7d20117246213ff9dfc1db49aeb9ff2cfa739c078fdfb48447c6588b9a130"
PLAN_HASH="ce8551a7ff8d1299b91f388d0f6d5e0fad282592c02761b55324f2060e78a975"
MATRIX_HASH="db98daa05d619e51ed88c4bfb37110ff0e7963ab799419b345b0421c69b611e6"


class Blocked(Exception):
    pass


def require(ok, message):
    if not ok:
        raise Blocked(message)


CONSOLE = configured_console()
TARGET_NAME = target_name()


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def sfo_value(data, field):
    magic,_,keys,start,n = struct.unpack_from("<4sIIII",data)
    require(magic==b"\0PSF" and n<=128,"Bad SFO header")
    matches=[]
    for i in range(n):
        k,_,length,cap,p=struct.unpack_from("<HHIII",data,20+i*16)
        if data[keys+k:].split(b"\0",1)[0]==field.encode():
            require(length<=cap and start+p+cap<=len(data),"Invalid SFO field")
            matches.append(data[start+p:start+p+length])
    require(len(matches)==1,"Missing or duplicate SFO field "+field)
    return matches[0]


def session_root():
    from connection import sh

    require(sh.C.CONSOLE_ID==CONSOLE,"Check Shuttle console settings.")
    return sh.sessions_root()


def _session_profile(session):
    lib=session/"lib"
    entry=int((session/"download-entry.txt").read_text().strip())
    db=sqlite3.connect((lib/"Transfer-Metadata/metadata.db").as_uri()+"?mode=ro",uri=True)
    try:
        rows=db.execute("select path from dir_entry_info_tbl where id=?",(entry,)).fetchall()
        require(len(rows)==1 and isinstance(rows[0][0],str),"Missing or ambiguous session entry")
        parts=rows[0][0].strip("/").split("/")
        require(len(parts)>=4 and parts[-1]==GAME and re.fullmatch("[0-9a-f]{8}",parts[2]),
                "Wrong game or console profile")
        owner=parts[2]
        accounts=[((v%2**64).to_bytes(8,"little").hex(),name) for i,v,name in db.execute(
            "select user_id,account_id,online_id from user_info_tbl") if f"{i:08x}"==owner]
        require(len(accounts)==1 and accounts[0][1] and int(accounts[0][0],16),
                "Missing session profile")
        account=accounts[0][0]
    finally:
        db.close()
    return owner,account,lib/"Saves"/owner/GAME


def _trusted_account():
    # These two hashes come from the donor after verify_base checked its entire snapshot.
    require(all(_local(BASE/name) and sha(BASE/name)==digest for name,digest in PROFILE_FILES.items()),
            "Locked donor profile metadata is missing or changed.")
    return _session_profile(BASE)[1]


def profile(session):
    result=_session_profile(session)
    require(result[1]==_trusted_account(),"Session does not belong to this locked profile")
    return result


def source_session_profile(session):
    """Read the owner from the selected source session. The source is the donor."""
    from connection import sh

    result=_session_profile(session)
    require(result[0] not in sh._forbidden(),"Check the download profile and console.")
    return result


def upload_profile(session, *, single=False, source_name=None):
    if single and source_name!=BASE.name:
        return source_session_profile(session)
    return profile(session)


def check_sfo(data,key,account):
    require(sfo_value(data,"ACCOUNT_ID").hex()==account,"Account mismatch in "+key)
    for field,want in (("TITLE_ID",GAME),("SAVEDATA_DIRECTORY","SAVEDATA"+key)):
        require(sfo_value(data,field).rstrip(b"\0")==want.encode(),"Wrong slot metadata for "+key)
    return sum(int.from_bytes(sfo_value(data,f),"little") for f in ("SAVEDATA_BLOCKS","SYSTEM_BLOCKS"))*65536


def animal_plan():
    info=json.loads((ANIMALS.parent/"matrix.json").read_bytes())
    plan={}
    for key,entry in zip(SLOTS,info["files"]):
        src=ANIMALS/entry["name"]/"SARC0013"
        require(sha(src)==entry["sha256"],"Animal test file changed")
        plan[key]=(src,"Animals "+entry["name"].replace("-"," "))
    return plan


def snapshot(folder):
    result={}
    for p in folder.rglob("*"):
        require(not p.is_symlink() and not p.is_junction(),"Unexpected link in working copy")
        if p.is_file():
            result[p.relative_to(folder).as_posix()]=sha(p)
    return result


def locked_plan(folder=PRESET):
    require(sha(folder/"plan.json")==PLAN_HASH and sha(folder/"matrix.json")==MATRIX_HASH,
            "Locked preset metadata changed")
    selected=json.loads((folder/"plan.json").read_bytes())["selected"]
    require(list(selected)==SLOTS,"Incomplete preset")
    result={}
    for key,(digest,title) in selected.items():
        path=folder/"inputs"/key
        require(sha(path)==digest,"Locked input changed in "+key)
        result[key]=(path,title)
    return result


def verify_base(folder):
    digest=hashlib.sha256(json.dumps(snapshot(folder),sort_keys=True).encode()).hexdigest()
    require(digest==BASE_HASH,"Locked session changed. Preparation stopped.")


def _engine():
    path=str(SHUTTLE/"runtime/engine")
    if path not in sys.path:
        sys.path.insert(0,path)
    import encsave
    return encsave


def _header(data):
    encsave=_engine()
    x=encsave.xboxsave
    try:
        loc=encsave._slayer_asav(data)
        require(loc and loc[1]>=x.HDR and loc[0]+loc[1]<=len(data),"Invalid save container")
        start=loc[0]
        h=x.parse_header(data[start:start+x.HDR])
    except (x.XboxSaveError,struct.error,ValueError) as exc:
        raise Blocked("Unreadable save header") from exc
    require(h.checksum_ok,"Invalid save header checksum")
    return x,start,h


def read_title(data):
    return _header(data)[2].title


def with_title(data,title):
    x,start,h=_header(data)
    require(isinstance(title,str) and title.strip() and "\0" not in title,"Invalid menu title")
    raw=title.encode("utf-16-le")
    size=x.OFF_SLOT-x.OFF_TITLE
    require(len(raw)+2<=size,"Menu title too long")
    out=bytearray(data)
    out[start+x.OFF_TITLE:start+x.OFF_SLOT]=raw.ljust(size,b"\0")
    struct.pack_into("<I",out,start+x.OFF_CHECKSUM,x.header_checksum(out[start:start+x.HDR]))
    result=bytes(out)
    checked=_header(result)[2]
    require(checked.title==title and checked._replace(title=h.title,checksum=h.checksum)==h,
            "Menu header verification failed")
    return result


def titled_reference():
    encsave=_engine()
    reference=_json_object(PRESET/"plan.json",PLAN_HASH)
    for k,(src,title) in locked_plan(PRESET).items():
        path=f"dec/{PREFIX+k}/chives.dat"
        payload=encsave.roomy_chives((BASE/path).read_bytes(),src.read_bytes(),k)[0]
        require(hashlib.sha256(payload).hexdigest()==reference["files"][path],"Template changed")
        reference["files"][path]=hashlib.sha256(with_title(payload,title)).hexdigest()
    return reference


def prepare(source, assignments, progress, base=HERE/"private", *, single=False):
    source=source.resolve()
    pinned=source==BASE
    if single:
        import quick
        require(len(assignments)==1 and (pinned or source==quick._inbox().resolve()),"Review the selected download and slot.")
    else:
        require(pinned or source.parent==session_root().resolve(),"Choose a session from this console")
    if pinned:
        verify_base(source)
        if not single:
            preset=locked_plan()
    require(assignments and set(assignments)<=set(SLOTS),"Select one to fifteen slots")
    owner,account,lib=upload_profile(source,single=single,source_name=source.name)
    available={p.name for p in lib.glob(PREFIX+"SARC*")}
    if single:
        require({PREFIX+k for k in assignments}<=available,"Slot missing from session.")
    else:
        require(available=={PREFIX+k for k in SLOTS},"Need a full 15-slot session")
    for p in lib.glob("sdimg_*"):
        require(sha(p)==sha(source/"orig"/p.name),"Session already has pending image changes. Select a clean session.")
    sys.path.insert(0,str(PROJECT/"save-library/engine"))
    import featurelib
    plan={}
    for key,(path,title) in assignments.items():
        require(title.strip() and len(title.encode())<128,"Use 1–127 UTF-8 bytes for "+key)
        require(0<path.stat().st_size<=8388608,"Invalid save size for "+key)
        raw=path.read_bytes()
        parsed=featurelib.Save(raw)
        require(raw.startswith(b"JSAV") and parsed.text(featurelib.STATS),"Invalid decrypted story save")
        plan[key]=(hashlib.sha256(raw).hexdigest(),title)
    progress("Copying the full session")
    job=base/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    job.mkdir(parents=True)
    session=slots.stage(source,job/"session",assignments)
    sys.path.insert(0,str(SHUTTLE/"runtime/engine"))
    import encsave
    for key in (plan if single else SLOTS):
        top=session/"dec"/(PREFIX+key)
        size=check_sfo((top/"sce_sys/param.sfo").read_bytes(),key,account)
        require(size==(lib/top.name).stat().st_size,"Image size mismatch in "+key)
        if key in plan:
            require(sha(top/key)==plan[key][0],"Input changed during staging")
            chives=top/"chives.dat"
            payload,_,_=encsave.roomy_chives(chives.read_bytes(),(top/key).read_bytes(),key)
            require(_header(payload)[2].slot==key,"Wrong internal slot "+key)
            payload=with_title(payload,plan[key][1])
            if payload!=chives.read_bytes():
                chives.write_bytes(payload)
    require(upload_profile(session,single=single,source_name=source.name)[:2]==(owner,account),"Copied transfer profile changed")
    files=snapshot(session)
    if pinned and not single and assignments==preset:
        require(files==titled_reference()["files"],"Fresh copy differs from locked set")
        shutil.copyfile(PRESET/"matrix.json",job/"matrix.json")
    manifest={"source":source.name,"selected":plan,"files":files}
    if single:
        manifest["single"]=True
    (job/"plan.json").write_text(json.dumps(manifest,indent=2))
    progress(f"Prepared {len(plan)} slots locally. No upload.")
    return job


def workspace(top):
    data=io.BytesIO()
    with zipfile.ZipFile(data,"w",zipfile.ZIP_DEFLATED) as z:
        for path in sorted(top.rglob("*")):
            if path.is_file():
                z.write(path,path.relative_to(top.parent).as_posix())
    return data.getvalue()


class Garlic:
    def __init__(self):
        import requests
        creds=credentials.load_garlic_credentials()
        require(creds.get("worker_key") and creds.get("install_id"),"Sign in to Garlic in Whiteshark Shuttle.")
        self.http=requests.Session()
        self.http.trust_env=False
        self.http.headers.update({"User-Agent":USER_AGENT,"X-Worker-Key":creds["worker_key"],
                                  INSTALL_HEADER:creds["install_id"]})

    def call(self,method,path,**kwargs):
        with self.http.request(method,"https://garlicsaves.com/api/v1/jobs"+path,
                               allow_redirects=False,timeout=(15,300),**kwargs) as result:
            require(200<=result.status_code<300,f"Garlic HTTP {result.status_code}. Check job status before retrying.")
            return result.content

    def job(self,operation,name,data,fields):
        response=json.loads(self.call("POST","",data={"platform":"ps5","operation":operation,**fields},
                                      files={"files":(name,data,"application/octet-stream")}))
        jid=response.get("job_id","")
        require(re.fullmatch(r"[a-zA-Z0-9_-]+",str(jid)),"Missing Garlic job ID")
        path="/"+str(jid)
        end=time.monotonic()+1800
        while time.monotonic()<end:
            time.sleep(3)
            status=json.loads(self.call("GET",path)).get("status","").lower()
            require(status not in ("failed","error","cancelled","canceled"),"Garlic refused "+operation)
            if status in ("completed","complete","succeeded","success","done"):
                return self.call("GET",path+"/result")
        raise Blocked("Garlic job still uncertain. No transfer started.")

    def seal(self,top,account,size):
        result=self.job("encrypt","workspace.zip",workspace(top),{"account_id":account})
        with zipfile.ZipFile(io.BytesIO(result)) as z:
            files=[f for f in z.infolist() if not f.is_dir()]
            require(len(files)==1 and files[0].file_size==size,"Garlic returned an unexpected image size")
            return z.read(files[0])

    def reopen(self,top,image):
        result=self.job("decrypt",top.name,image,{"include_sce_sys":"true"})
        key=top.name[len(PREFIX):]
        with zipfile.ZipFile(io.BytesIO(result)) as z:
            def read(name):
                files=[f for f in z.infolist() if ("/"+f.filename).endswith("/"+name)]
                require(len(files)==1 and files[0].file_size<=8388608,"Unexpected verification archive")
                return z.read(files[0])
            return read(key),read("sce_sys/param.sfo"),read("chives.dat")


def review(job):
    manifest=json.loads((job/"plan.json").read_bytes())
    require(manifest["files"]==snapshot(job/"session"),"Staged files changed. Prepare again.")
    return manifest["selected"]


_CACHE_ERRORS=(Blocked,OSError,ValueError,KeyError,TypeError,RuntimeError,struct.error)


def _local(path, directory=False):
    return (path.is_dir() if directory else path.is_file()) and not path.is_symlink() and not path.is_junction()


def _json_object(path, digest=None):
    def unique(pairs):
        value=dict(pairs)
        require(len(value)==len(pairs),"Duplicate cache metadata field")
        return value

    require(_local(path),"Missing local cache metadata")
    raw=path.read_bytes()
    if digest is not None:
        require(hashlib.sha256(raw).hexdigest()==digest,"Locked cache metadata changed")
    value=json.loads(raw,object_pairs_hook=unique)
    require(isinstance(value,dict),"Invalid cache metadata")
    return value


def _digest_text(value):
    return isinstance(value,str) and re.fullmatch(r"[0-9a-f]{64}",value) is not None


def _title_text(value):
    return isinstance(value,str) and bool(value.strip()) and "\0" not in value and len(value.encode("utf-8"))<128


def _manifest(job):
    require(_local(job,directory=True),"Missing local batch")
    manifest=_json_object(job/"plan.json")
    selected=manifest["selected"]
    require(isinstance(manifest["source"],str) and manifest["source"] and isinstance(manifest["files"],dict),
            "Invalid cache plan")
    require(isinstance(selected,dict) and selected and set(selected)<=set(SLOTS),"Invalid cached selection")
    for pair in selected.values():
        require(isinstance(pair,list) and len(pair)==2 and _digest_text(pair[0]) and _title_text(pair[1]),
                "Invalid cached save identity")
    return manifest


def _check_cache(job, manifest):
    packages=job/"verified"
    require(_local(packages,directory=True),"Incomplete cached batch")
    selected=manifest["selected"]
    done=_json_object(job/"sealed.json")
    require(set(done)=={PREFIX+key for key in selected} and all(_digest_text(digest) for digest in done.values()),
            "Incomplete sealed cache")
    require({path.name for path in packages.iterdir()}==set(done),"Unexpected cached package")
    _checked_session(job,manifest)
    for name,digest in done.items():
        image=packages/name
        require(_local(image) and image.stat().st_size>0 and sha(image)==digest,"The cached encrypted package changed")


def _checked_session(job,manifest):
    session=job/"session"
    require(_local(session,directory=True),"Incomplete cached batch")
    files=snapshot(session)
    require(files==manifest["files"],"The cached staging session changed")
    for key,(digest,title) in manifest["selected"].items():
        path=Path("dec")/(PREFIX+key)
        require(files.get((path/key).as_posix())==digest,"The cached staged input differs from its plan")
        require(slots.read_subtitle(session/path/"sce_sys/param.sfo")==title,"The cached subtitle differs from its plan")
        require(read_title((session/path/"chives.dat").read_bytes())==title,"The cached game title differs from its plan")


def verified_cache(job):
    """Check a previously sealed batch entirely offline, independent of its transfer lock."""
    try:
        job=Path(job)
        _check_cache(job,_manifest(job))
        return True
    except _CACHE_ERRORS:
        return False


def _source_snapshot(source):
    require(_local(source,directory=True),"Missing cache source")
    entry=source/slots._DOWNLOAD_ENTRY
    require(_local(entry),"Missing session download metadata")
    files={entry.name:sha(entry)}
    for name in slots._SESSION_DIRS:
        folder=source/name
        require(_local(folder,directory=True),"Missing session source directory")
        files.update({f"{name}/{key}":digest for key,digest in snapshot(folder).items()})
    return files


def find_ready(plan,source):
    """Find the newest matching sealed, unsent working copy without contacting a service."""
    try:
        source=Path(source).resolve()
        pinned=source==BASE.resolve()
        require(pinned or source.parent==session_root().resolve(),"Unsupported cache source")
        require(isinstance(plan,dict) and plan and set(plan)<=set(SLOTS),"Invalid cache selection")
        selected={}
        for key,pair in plan.items():
            require(isinstance(pair,(list,tuple)) and len(pair)==2 and _title_text(pair[1]),"Invalid cache selection")
            path=Path(pair[0])
            require(path.is_file() and 0<path.stat().st_size<=8388608,"Invalid cache input")
            selected[key]=[sha(path),pair[1]]

        root=HERE/"private"
        if not _local(root,directory=True):
            return None
        matches=[]
        for job in sorted(root.iterdir(),reverse=True):
            if not _local(job,directory=True) or os.path.lexists(job/"send.lock") or not _local(job/"sealed.json"):
                continue
            try:
                manifest=_manifest(job)
                if manifest["source"]==source.name and manifest["selected"]==selected:
                    matches.append((job,manifest))
            except _CACHE_ERRORS:
                continue
        if not matches:
            return None

        if pinned:
            verify_base(source)
            locked_plan(PRESET)
            sys.path.insert(0,str(SHUTTLE/"runtime/engine"))
            exact=titled_reference()
            matches=[(job,manifest) for job,manifest in matches if manifest==exact]
        else:
            original=_source_snapshot(source)
            for key,(_,title) in selected.items():
                path=f"dec/{PREFIX+key}/sce_sys/param.sfo"
                staged=slots._with_subtitle((source/path).read_bytes(),title)
                original[path]=hashlib.sha256(staged).hexdigest()
            replaced={f"dec/{PREFIX+key}/{part}" for key in selected for part in (key,"chives.dat")}
            matches=[(job,manifest) for job,manifest in matches if manifest["files"].keys()==original.keys()
                     and all(manifest["files"][key]==digest for key,digest in original.items() if key not in replaced)]

        for job,manifest in matches:
            try:
                _check_cache(job,manifest)
                if not os.path.lexists(job/"send.lock"):
                    return job
            except _CACHE_ERRORS:
                continue
        return None
    except _CACHE_ERRORS:
        return None


def _unsent(job):
    require(not job.resolve().is_relative_to(PRESET.resolve()),"Prepare a working copy first")
    require(not os.path.lexists(job/"send.lock"),"This batch already started transfer. Check the console.")


def _template(files,key):
    prefix=f"dec/{PREFIX+key}/"
    return {path[len(prefix):]:digest for path,digest in files.items() if path.startswith(prefix)}


def _context(job,manifest):
    _checked_session(job,manifest)
    session=job/"session"
    owner,account,lib=upload_profile(session,single=manifest.get("single") is True,source_name=manifest.get("source"))
    bindings={}
    for key in manifest["selected"]:
        name=PREFIX+key
        files=manifest["files"]
        original=files.get(f"orig/{name}")
        require(_digest_text(original) and files.get((lib/name).relative_to(session).as_posix())==original,
                "Original image changed in "+key)
        size=(lib/name).stat().st_size
        require(size>0,"Invalid original image in "+key)
        fingerprint=[key,owner,account,original,_template(files,key)]
        binding=hashlib.sha256(json.dumps(fingerprint,sort_keys=True).encode()).hexdigest()
        bindings[key]=(binding,original,size)
    return account,lib,bindings


def _legacy_cache(job,plan):
    path=job/"sealed.json"
    if not os.path.lexists(path):
        return {}
    done=_json_object(path)
    require(set(done)=={PREFIX+key for key in plan} and all(_digest_text(d) for d in done.values()),
            "Incomplete sealed cache")
    return done


def _package(job,key,identity,digest):
    name=PREFIX+key
    packages=job/"verified"
    image=packages/name
    _,original,size=identity
    require(_local(packages,directory=True) and _local(image) and image.stat().st_size==size
            and _digest_text(digest) and digest!=original and sha(image)==digest,
            "The verified package changed in "+key)
    return image


def _ready_image(job,key,identity,legacy):
    name=PREFIX+key
    journal=job/"verified-slots"
    record=journal/(name+".json")
    if os.path.lexists(journal):
        require(_local(journal,directory=True),"Invalid verification receipts")
    if os.path.lexists(record):
        receipt=_json_object(record)
        require(receipt.get("binding")==identity[0],"Verified slot inputs changed in "+key)
        digest=receipt.get("sha256")
        require(name not in legacy or digest==legacy[name],"Conflicting verification records for "+key)
    else:
        digest=legacy.get(name)
        if digest is None:
            return None
    return _package(job,key,identity,digest),digest


def verified_keys(job):
    """Return verified slots, including verified receipts left by an interrupted seal."""
    try:
        job=Path(job).absolute()
        manifest=_manifest(job)
        _,_,bindings=_context(job,manifest)
        legacy=_legacy_cache(job,manifest["selected"])
    except (*_CACHE_ERRORS,sqlite3.Error):
        return set()
    result=set()
    for key,identity in bindings.items():
        try:
            if _ready_image(job,key,identity,legacy):
                result.add(key)
        except _CACHE_ERRORS:
            continue
    return result


def _atomic_json(path,value):
    temporary=path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        with temporary.open("x",encoding="utf-8") as file:
            json.dump(value,file)
            file.flush()
            os.fsync(file.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _record_slot(job,manifest,lib,key,identity,digest):
    _unsent(job)
    session=job/"session"
    name=PREFIX+key
    top,original,image=session/"dec"/name,session/"orig"/name,lib/name
    require(_manifest(job)==manifest and _local(top,directory=True) and snapshot(top)==_template(manifest["files"],key)
            and _local(original) and _local(image) and sha(original)==identity[1] and sha(image)==identity[1],
            "Staged slot changed during verification in "+key)
    _package(job,key,identity,digest)
    journal=job/"verified-slots"
    journal.mkdir(exist_ok=True)
    require(_local(journal,directory=True),"Invalid verification receipts")
    _atomic_json(journal/(name+".json"),{"binding":identity[0],"sha256":digest})


def _finish_seal(job,manifest,bindings):
    _unsent(job)
    require(_manifest(job)==manifest,"Selections changed during sealing")
    _checked_session(job,manifest)
    legacy=_legacy_cache(job,manifest["selected"])
    ready={key:_ready_image(job,key,identity,legacy) for key,identity in bindings.items()}
    if any(entry is None for entry in ready.values()):
        return None
    done={PREFIX+key:entry[1] for key,entry in ready.items()}
    require({path.name for path in (job/"verified").iterdir()}==set(done),"Unexpected cached package")
    _atomic_json(job/"sealed.json",done)
    return done


def reuse(job,progress,on_slot=None):
    """Copy proven encrypted packages from local batch history into an unsent job."""
    job=Path(job).absolute()
    _unsent(job)
    manifest=_manifest(job)
    _,lib,bindings=_context(job,manifest)
    legacy=_legacy_cache(job,manifest["selected"])
    pending=set(bindings)
    copied=0
    for key in bindings:
        if _ready_image(job,key,bindings[key],legacy):
            pending.remove(key)
            if on_slot:on_slot(key,"Verified")

    root=HERE/"private"
    for donor in (sorted(root.iterdir(),reverse=True) if _local(root,directory=True) else []):
        if not pending:
            break
        if not _local(donor,directory=True) or donor.resolve()==job.resolve():
            continue
        try:
            prior=_manifest(donor)
            matched=[key for key in bindings if key in pending and prior["selected"].get(key)==manifest["selected"][key]
                     and _template(prior["files"],key)==_template(manifest["files"],key)
                     and prior["files"].get(f"orig/{PREFIX+key}")==bindings[key][1]]
            if not matched or not any(os.path.lexists(donor/name) for name in ("verified-slots","sealed.json")):
                continue
            _,_,old_bindings=_context(donor,prior)
            old_legacy=_legacy_cache(donor,prior["selected"])
        except (*_CACHE_ERRORS,sqlite3.Error):
            continue
        for key in matched:
            if old_bindings[key]!=bindings[key]:
                continue
            try:
                cached=_ready_image(donor,key,old_bindings[key],old_legacy)
                if cached is None:
                    continue
                image,digest=cached
                data=image.read_bytes()
                require(hashlib.sha256(data).hexdigest()==digest,"Donor image changed during reuse")
            except _CACHE_ERRORS:
                continue
            _unsent(job)
            packages=job/"verified"
            packages.mkdir(exist_ok=True)
            require(_local(packages,directory=True),"Invalid verified package directory")
            destination=packages/image.name
            if os.path.lexists(destination):
                if not _local(destination) or sha(destination)!=digest:
                    continue
            else:
                with destination.open("xb") as file:
                    file.write(data)
                copied+=1
            _record_slot(job,manifest,lib,key,bindings[key],digest)
            pending.remove(key)
            progress(f"Reused verified package for {key}")
            if on_slot:on_slot(key,"Verified")
    if not pending:
        _finish_seal(job,manifest,bindings)
    return copied


def seal(job,client,progress,on_slot=None):
    job=Path(job).absolute()
    _unsent(job)
    manifest=_manifest(job)
    plan=manifest["selected"]
    session=job/"session"
    account,lib,bindings=_context(job,manifest)
    legacy=_legacy_cache(job,plan)
    packages=job/"verified"
    packages.mkdir(exist_ok=True)
    require(_local(packages,directory=True),"Invalid verified package directory")
    for i,(key,(digest,title)) in enumerate(plan.items(),1):
        top=session/"dec"/(PREFIX+key)
        image=packages/top.name
        identity=bindings[key]
        if _ready_image(job,key,identity,legacy):
            if on_slot:on_slot(key,"Verified")
            continue
        _unsent(job)
        _,original,size=identity
        if not os.path.lexists(image):
            if on_slot:on_slot(key,"Encrypting")
            progress(f"{i}/{len(plan)}   Garlic encrypting {key}")
            data=client.seal(top,account,size)
            require(len(data)==size and hashlib.sha256(data).hexdigest()!=original,"Unchanged or invalid image for "+key)
            with image.open("xb") as f:
                f.write(data)
        require(_local(image) and image.stat().st_size==size,"Invalid encrypted image for "+key)
        if on_slot:on_slot(key,"Checking")
        progress(f"{i}/{len(plan)}   Checking {key} and subtitle")
        data=image.read_bytes()
        raw,sfo,container=client.reopen(top,data)
        header=_header(container)[2]
        require(header.title==title and header.slot==key,"Returned game title or slot mismatch for "+key)
        require(len(data)==size and hashlib.sha256(raw).hexdigest()==digest,"Save did not round-trip for "+key)
        require(check_sfo(sfo,key,account)==size and sfo_value(sfo,"SUBTITLE").rstrip(b"\0")==title.encode(),
                "Sealed subtitle or size mismatch for "+key)
        _record_slot(job,manifest,lib,key,identity,hashlib.sha256(data).hexdigest())
        if on_slot:on_slot(key,"Verified")
    done=_finish_seal(job,manifest,bindings)
    require(done is not None,"Incomplete batch")
    return done


def confirm_destination(state,dest,owner,done,to=None):
    entry=int((dest/"download-entry.txt").read_text().strip())
    active=state.get("snapshot") or {}
    require(state.get("paired") and (state.get("console") or {}).get("hostId")==CONSOLE,
            "PS5 pairing changed. Check PS5 again.")
    require(state.get("hasSession") and active.get("date")==dest.name,
            "Shuttle has a different session open. Expected "+dest.name+".")
    require(active.get("sent") is False and not active.get("recovery"),
            "Shuttle session is already sent or marked as recovery.")
    require(state.get("entryId")==entry and state.get("title")==GAME,
            "Shuttle selected a different transfer entry or game.")
    require((state.get("user") or {}).get("id")==owner
            and sum(u.get("id")==owner for u in state.get("users") or [])==1,
            "Shuttle profile does not match this session. Send stopped.")
    require(state.get("readyToUpload") and not state.get("localEdit")
            and (state.get("job") or {}).get("status")!="running",
            "Shuttle is busy or has no changes ready to send.")
    actual={s["file"] for s in state.get("slots",[]) if s.get("modified")}
    require(actual==set(done),f"Shuttle slot mismatch. {len(set(done)-actual)} missing, {len(actual-set(done))} unexpected.")
    if to and str(to).lower()!=str(owner).lower():
        dest_user=str(to).lower()
        require(sum(str(u.get("id") or "").lower()==dest_user for u in state.get("users") or [])==1,
                "The selected upload user is not on this PS5.")
        return {"to":dest_user}
    return {"to":owner}


def stage_transfer(job,sh,progress,to=None):
    require(not job.resolve().is_relative_to(PRESET.resolve()),"Prepare a working copy first")
    plan=review(job)
    session=job/"session"
    manifest=_json_object(job/"plan.json")
    single=manifest.get("single") is True
    owner,account,lib=upload_profile(session,single=single,source_name=manifest.get("source"))
    require(not single or (len(plan)==1 and set(plan)<=set(SLOTS)),"Invalid single upload.")
    for key in (plan if single else SLOTS):
        check_sfo((session/"dec"/(PREFIX+key)/"sce_sys/param.sfo").read_bytes(),key,account)
    require(owner not in sh._forbidden() and sh.C.CONSOLE_ID==CONSOLE,"Shuttle profile check failed")
    done=json.loads((job/"sealed.json").read_bytes())
    require(set(done)=={PREFIX+k for k in plan},"Incomplete batch")
    for name,digest in done.items():
        require(sha(job/"verified"/name)==digest,"Encrypted package changed")
    require(not (job/"send.lock").exists(),"This batch already started transfer. Check the console.")
    if not sh.engine_listening():
        progress("Starting Shuttle")
        sh.start_engine_process()
    state=sh.ensure_console()
    require(state.get("paired") and state.get("console",{}).get("hostId")==CONSOLE,"Check Shuttle pairing")
    require((state.get("job") or {}).get("status")!="running" and not state.get("localEdit"),"Shuttle busy")
    progress("Installing a separate Shuttle history copy")
    stash=sh.sessions_root()
    stamp=datetime.now().strftime("%Y%m%d-%H%M%S")
    dest=stash/stamp
    temp=stash/(".batch-"+job.name+"-"+stamp)
    shutil.copytree(session,temp)
    target=temp/lib.relative_to(session)
    for name,digest in done.items():
        shutil.copyfile(job/"verified"/name,target/name)
        require(sha(target/name)==digest,"Transfer copy mismatch")
    expected=json.loads((job/"plan.json").read_bytes())["files"]
    for name,digest in done.items():
        expected[(target/name).relative_to(temp).as_posix()]=digest
    require(snapshot(temp)==expected,"Transfer session changed")
    progress("Checking the transfer manifest and original backup")
    sys.path.insert(0,str(SHUTTLE/"runtime/vendor"))
    from poc import dt_metadata as dt
    entry=int((temp/"download-entry.txt").read_text().strip())
    actual,metadata=dt.load_manifest(temp/"lib",entry)
    rows={r["file"]:r for r in metadata["files"]}
    require(actual==entry and all(rows.get(n,{}).get("sha256")==h for n,h in done.items()),
            "Shuttle manifest does not match the encrypted files.")
    dt.persist_manifest_entry(temp/"lib",entry,metadata)
    for path in (dt.root_manifest(temp/"lib"),dt.entry_manifest(temp/"lib",entry)):
        expected[path.relative_to(temp).as_posix()]=sha(path)
    require(snapshot(temp)==expected,"Unexpected transfer changes after manifest refresh.")
    temp.rename(dest)
    sh.api("POST","/api/open-history",{"session":stamp})
    require(upload_profile(dest,single=single,source_name=manifest.get("source"))[:2]==(owner,account),"Transfer profile changed. Send stopped.")
    state=sh.api("GET","/api/state")
    destination=confirm_destination(state,dest,owner,done,to=to)
    require(state.get("backupReady") is True,"Shuttle rejected the backup. No upload started.")
    return stamp,destination


RECEIPT = "Transfer keys received"
LIST_WAIT = "2/2 · Opening data connection · Waiting for key"
DOWNLOAD_STAGES = {
    "connecting":"1/2 · Connecting to PS5",
    "reading_list":LIST_WAIT,
    "downloading":"Downloading save files from PS5",
    "listing_slots":"Downloaded · Listing available saves",
    "decrypting":"Downloaded · Waiting for decryption",
}


def transfer_receipt(job):
    """Only use explicit service messages from the currently verified job."""
    for entry in reversed(job.get("log") or []):
        msg = entry.get("m") if isinstance(entry, dict) else entry
        if not isinstance(msg, str):
            continue
        if msg in ("stage: reading_list", "stage: connecting"):
            return None
        if msg.startswith(("Key service: answered in ", "Key service: your PS5 answered")):
            return True
        if msg.startswith("Key service:") and ("no keys after" in msg or "answered too late" in msg):
            return False
    return None


def transfer_failure(job):
    code = job["error"].get("code") if isinstance(job.get("error"),dict) else None
    known = {
        "cancelled": "Wait cancelled.",
        "key_queue_cap": "Garlic queue wait limit reached.",
        "key_rate_limited": "Garlic rate limit reached.",
        "power_closed": "PS5 disconnected during the power prompt.",
        "console_rejected": "PS5 declined the power request.",
        "not_paired": "Check the PS5 pairing.",
        "not_signed_in": "Sign in to Garlic.",
        "no_gta_save": "No matching GTA save found.",
    }
    if code in known:
        return known[code]
    stage = job.get("stage") or "starting"
    if stage == "decrypting" and job.get("kind")=="download":
        return "Files downloaded · Decryption stopped. Check the pending session."
    if stage == "reading_list":
        if transfer_receipt(job) is False or code == "key_timeout":
            return "Save list stopped · Garlic key timed out. No download started."
        return "PS5 save list unavailable. No download started."
    if stage == "connecting":
        receipt = transfer_receipt(job)
        if receipt is True:
            return "Transfer keys received, but the connection failed."
        if receipt is False or code == "key_timeout":
            return "Garlic timed out supplying transfer keys."
    return "Shuttle stopped at " + stage.replace("_"," ") + "."


def job_id(started):
    value=started.get("id") if isinstance(started,dict) else started
    require(type(value) is int,"Shuttle returned an unknown job ID. Check the console.")
    return value


def upload(job,sh,progress,to=None):
    stamp,destination=stage_transfer(job,sh,progress,to=to)
    with (job/"send.lock").open("x") as f:
        f.write(stamp)
    progress("Starting one PS5 transfer. Follow the console prompts.")
    started=job_id(sh.api("POST","/api/upload",destination)["job"])
    reported=False
    deadline=time.monotonic()+1200
    while time.monotonic()<deadline:
        state=sh.api("GET","/api/state")
        current=state.get("job") or {}
        require(current.get("kind")=="upload" and current.get("id")==started,"Upload status uncertain")
        if not reported and transfer_receipt(current):
            progress(RECEIPT)
            reported=True
        if current.get("status")=="done":
            return
        if current.get("status")!="running":
            raise Blocked(transfer_failure(current)+" Check the console.")
        progress("Press the console power button briefly" if current.get("needPower") else
                 "PS5 transfer · "+str(current.get("stage","Waiting")))
        time.sleep(2)
    raise Blocked("Transfer status uncertain. Check the console. No automatic retry.")
