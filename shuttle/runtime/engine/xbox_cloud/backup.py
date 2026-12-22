# Copyright (C) 2026 LotteWS. GNU GPL v3; see LICENSE.
from __future__ import annotations

import copy
from pathlib import Path

from .common import ToolError, canonical, now, read_json, safe_file, sha, write_json
from .errors import CodedError
from .storage import atoms_of, reference_fingerprint


def backup(storage, out):
    out = Path(out).resolve()
    # mkdir without exist_ok deliberately refuses any existing destination.
    out.mkdir(parents=True, exist_ok=False)
    target = copy.deepcopy(storage.target)
    target["xuid"] = storage.identity.xuid
    write_json(out / "title_metadata.json", target)
    containers, pages = storage.list_containers()
    names = [c.get("fileName") for c in containers]
    twice = sorted({str(n) for n in names if names.count(n) > 1})
    if twice:                                   # which of them is the save can't be told: never guessed (1.58.0)
        raise CodedError("xbox_save_ambiguous", "%s: the Xbox cloud's container list has %d entries with this fileName"
                         % (twice[0], names.count(twice[0])))
    write_json(out / "container-index.json", pages)
    inventory = {}
    def save(relative, data):
        path = safe_file(out, relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(data)
        inventory[relative] = {"size": len(data), "sha256": sha(data)}
    records = []
    for index, container in enumerate(containers):
        filename = container["fileName"]
        manifest, response = storage.manifest(filename)
        prefix = f"containers/{index:04d}"
        manifest_path = prefix + "/manifest.raw.json"
        save(manifest_path, response.content)
        record = {"container": container, "manifest_path": manifest_path,
                  "etag": response.headers.get("etag") or container.get("etag"),
                  "manifest_fingerprint": reference_fingerprint(manifest), "atoms": []}
        for ai, atom in enumerate(atoms_of(manifest)):
            data = storage.download(atom["atom"])
            if "size" in atom and atom["size"] != len(data):
                raise ToolError("Atom download size differs from manifest; backup incomplete")
            relative = f"{prefix}/atoms/{ai:04d}.bin"
            save(relative, data)
            record["atoms"].append({**atom, "path": relative, "size": len(data), "sha256": sha(data)})
        # Don't certify a mixture of old/new objects if the game synced during backup.
        again, rr = storage.manifest(filename)
        if canonical(again) != canonical(manifest) or (record["etag"] and rr.headers.get("etag") and record["etag"] != rr.headers["etag"]):
            raise ToolError("Container changed while downloading; backup incomplete, retry to a new directory")
        records.append(record)
    latest, _ = storage.list_containers()
    if canonical(latest) != canonical(containers):
        raise ToolError("Container index changed during backup; backup incomplete")
    for name in ("title_metadata.json", "container-index.json"):
        raw = (out / name).read_bytes()
        inventory[name] = {"size": len(raw), "sha256": sha(raw)}
    result = {"schema": 1, "complete": True, "created_utc": now(), "target": target,
              "environment": storage.http.audit.environment, "containers": records, "files": inventory}
    write_json(out / "backup.json", result, exclusive=True)
    verify(out)
    return result


def verify(root):
    root = Path(root).resolve()
    result = read_json(root / "backup.json")
    if result.get("schema") != 1 or result.get("complete") is not True or not isinstance(result.get("files"), dict):
        raise ToolError("Backup is incomplete or has an unsupported schema")
    for relative, item in result["files"].items():
        path = safe_file(root, relative)
        raw = path.read_bytes()
        if len(raw) != item["size"] or sha(raw) != item["sha256"]:
            raise ToolError("Backup integrity mismatch: " + relative)
    if read_json(root / "title_metadata.json") != result["target"]:
        raise ToolError("Backup target metadata mismatch")
    names = set()
    for c in result["containers"]:
        name = c["container"]["fileName"]
        if name in names or c["manifest_path"] not in result["files"]:
            raise ToolError("Invalid backup container inventory")
        names.add(name)
        manifest = read_json(safe_file(root, c["manifest_path"]))
        atoms = atoms_of(manifest)
        if c["manifest_fingerprint"] != reference_fingerprint(manifest) or len(atoms) != len(c["atoms"]):
            raise ToolError("Backup manifest/reference mismatch")
        for a, saved in zip(atoms, c["atoms"]):
            if a["name"] != saved["name"] or a["atom"] != saved["atom"]:
                raise ToolError("Backup Atom reference mismatch")
            info = result["files"].get(saved["path"])
            if info != {"size": saved["size"], "sha256": saved["sha256"]}:
                raise ToolError("Backup Atom inventory mismatch")
            if "size" in a and a["size"] != saved["size"]:
                raise ToolError("Backup Atom size mismatch")
    return result


# 1.58.0 (drewsilverhand, Discord thread 1580809227742609440, 1.57.0 on Windows): a send stopped at xbox_uploading with
# xbox_cloud_failed "Select one exact container fileName from the backup index". A send reads the cloud's container list
# again first (uploads.execute's fresh backup) and looks the save's container up there by its fileName; that message
# meant the list held no container of that name (or, in principle, more than one). The ways it can happen:
# - none: the save was deleted on the Xbox since the download, or the game made it again under another name, or the
#   download is an older one (Save Garage shows the newest download it kept, restore_last) of a slot that is gone now;
# - the same name in other upper/lower case only: a container the service now lists in other case;
# - more than one: the cloud lists two containers of that name (Storage.list_containers refuses a list like that unless
#   both entries are the same record listed twice, and backup.verify refuses a backup like that, so it can't reach here
#   from a download Save Garage made, but a send never guesses).
# A save's container is only ever picked when exactly one container has its name. One that differs in case only is
# used when the caller says the data proves it is the same container (fold_case: a send of edits, which then also
# requires the cloud's version and file list to be exactly the download's), and never next to an exact match. Anything
# else is refused with its own code, and the detail (Show details) names the fileName and the counts: never an account.
def container_names(backup_data, limit=20):
    names = [str(c["container"].get("fileName")) for c in backup_data["containers"]]
    return ", ".join(names[:limit]) + (", and %d more" % (len(names) - limit) if len(names) > limit else "")


def select_container(backup_data, filename, where="download", fold_case=False):
    """The one container of backup_data whose fileName is filename. where says whose list it is: 'cloud' (the list a
    send read from the Xbox cloud just before writing) or 'download' (the download's own backup)."""
    containers = backup_data["containers"]
    exact = [c for c in containers if c["container"]["fileName"] == filename]
    other = [c for c in containers if c["container"]["fileName"] != filename
             and str(c["container"]["fileName"]).casefold() == str(filename).casefold()]
    if len(exact) == 1 and not other:
        return exact[0]
    if fold_case and not exact and len(other) == 1:
        return other[0]
    place = "the Xbox cloud's container list, read again just before sending" if where == "cloud" else "the download's backup"
    detail = ("%s: %d container(s) in %s have this fileName, %d more only in other upper/lower case (%s); it lists %d: %s"
              % (filename, len(exact), place, len(other), ", ".join(str(c["container"]["fileName"]) for c in other) or "none",
                 len(containers), container_names(backup_data) or "none"))
    if len(exact) > 1 or (exact and other) or (fold_case and len(other) > 1):
        raise CodedError("xbox_save_ambiguous", detail)
    raise CodedError("xbox_save_not_in_cloud" if where == "cloud" else "xbox_no_such_slot", detail)
