"""Build a third independent set of five animal groups from the verified control."""
from collections import Counter
import json
import shutil
import sys
import batch as b
from local_paths import private_root, store_animal_workspace_pointer

sys.path.insert(0,str(b.PROJECT/"save-library/engine"))
import featurelib as fl

SEC=3690404945


def build():
    plan=b.animal_plan()
    doc=json.loads((b.ANIMALS.parent/"matrix.json").read_bytes())
    entries=doc["files"][:10]
    rows=[r["ids"] for r in entries[1:5]]
    b.require(len(entries)==10 and all(len(r)==5 for r in rows),"Expected 4 x 5 matrix")
    for col in range(5):
        ids=[row[(col+i)%5] for i,row in enumerate(rows)]
        entries.append(dict(name=f"{10+col}-Diagonal-{col+1}",ids=ids))
    b.require(Counter(h for r in entries for h in r["ids"])==Counter({h:3 for h in doc["flags"]}),"Coverage mismatch")
    work=private_root()/"animal-workspace"/b.datetime.now().strftime("%Y%m%d-%H%M%S-%f-animals15")
    work.mkdir(parents=True)
    control=work/"control.sarc"
    shutil.copyfile(plan[b.SLOTS[0]][0],control)
    original=fl.Save(control.read_bytes())
    text=original.text(SEC)
    marker=b'{"$0x53786a88":1,"$0x872289a1":'
    b.require(text.count(marker)==1,"Ambiguous discovery group")
    names=text.index(marker)+len(marker)
    flags=text.index(b'"$0x4b621302":',names)+len(b'"$0x4b621302":')
    b.require(all(fl.typed_values(text,p)==(None,[]) for p in (names,flags)),"Expected empty control")
    assigned={}
    for i,(key,e) in enumerate(zip(b.SLOTS,entries)):
        data=fl.typed_append(text,flags,[str(doc["flags"][h]).encode() for h in e["ids"]])
        data=fl.typed_append(data,names,[str(int(h,16)).encode() for h in e["ids"]])
        out=work/e["name"]/key
        out.parent.mkdir()
        if i<10:
            shutil.copyfile(plan[key][0],out)
        else:
            s=fl.Save(control.read_bytes())
            s.set_text(SEC,data)
            out.write_bytes(s.build())
        checked=fl.Save(out.read_bytes())
        allowed=list(original.secs)
        allowed[original.index(SEC)]=data
        b.require(checked.secs==allowed and [x[0] for x in checked.ents]==[x[0] for x in original.ents],"Unexpected data "+key)
        e.update(sha256=b.sha(out),key=key,subtitle="Animals "+e["name"].replace("-"," "))
        assigned[key]=(out,e["subtitle"])
    b.require(len({e["sha256"] for e in entries})==15,"Duplicate inputs")
    (work/"matrix.json").write_text(json.dumps(doc|{"files":entries},indent=2))
    job=b.prepare(b.DEFAULT,assigned,print)
    b.review(job)
    for k,(src,title) in assigned.items():
        top=job/"session/dec"/(b.PREFIX+k)
        b.require(b.sha(top/k)==b.sha(src) and b.slots.read_subtitle(top/"sce_sys/param.sfo")==title,k)
    shutil.copyfile(work/"matrix.json",job/"matrix.json")
    store_animal_workspace_pointer(work)
    print(job)


if __name__=="__main__":
    build()
