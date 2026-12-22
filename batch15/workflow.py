"""Local state for the two independent Batch 15 actions."""
import json
from pathlib import Path
import re
import batch as b

LAST=b.HERE/"private/last-batch.txt"


def remember(job):
    tmp=job/"last-batch.tmp"
    tmp.write_text(job.name,encoding="utf-8")
    tmp.replace(LAST)


def restore():
    if not LAST.is_file():
        return None
    name=LAST.read_text(encoding="utf-8").strip()
    b.require(re.fullmatch(r"[0-9]{8}-[0-9]{6}-[0-9]{6}",name),"Invalid last batch")
    job=LAST.parent/name
    b.require(not job.is_junction() and not job.is_symlink(),"Invalid batch path")
    plan=b.review(job)
    source=json.loads((job/"plan.json").read_bytes())["source"]
    b.require(re.fullmatch(r"[0-9]{8}-[0-9]{6}",source),"Invalid session")
    base=b.BASE if source==b.BASE.name and b.BASE.is_dir() else b.session_root()/source
    inputs={}
    for key,(digest,title) in plan.items():
        b.require(key in b.SLOTS,"Unexpected slot")
        path=job/"session/dec"/(b.PREFIX+key)/key
        b.require(b.sha(path)==digest,"Batch input changed")
        inputs[key]=(path,title)
    return job,base,inputs


def changed(job,plan):
    rows=json.loads((job/"plan.json").read_bytes())["selected"]
    bad=set(plan)^set(rows)
    for k in plan.keys() & rows.keys():
        p,t=plan[k]
        try:
            if [b.sha(p),t]!=rows[k]:
                bad.add(k)
        except OSError:
            bad.add(k)
    return sorted(bad)


def encrypt(source,plan,progress,slot,prepared):
    job=b.prepare(source,plan,progress)
    remember(job)
    prepared(job)
    progress("Checking previously verified slots…")
    n=b.reuse(job,progress,slot)
    if n<len(plan):
        b.seal(job,b.Garlic(),progress,slot)
    b.require(b.verified_cache(job),"Check the encrypted batch before sending.")
    progress(f"{len(plan)} verified · {n} reused · {len(plan)-n} newly encrypted. Send when ready.")
    return job


def send(job,plan,connection,progress):
    b.require(not (job/"send.lock").exists(),"Transfer already attempted. Check the console.")
    b.require(not changed(job,plan),"Input changed. Encrypt the changed rows first.")
    b.require(b.verified_cache(job),"Encrypted files changed. Check the batch before sending.")
    connection.require_ready(job/"session",progress)
    b.upload(job,connection.sh,progress)
    progress("Transfer completed. Verified files kept for reuse.")
    return job
