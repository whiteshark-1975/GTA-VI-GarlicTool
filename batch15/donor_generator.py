"""Build destination donor folders from the selected target's one profile backup."""
from pathlib import Path
import argparse
import hashlib
import io
import json
import re
import shutil
import sqlite3
import struct
import sys
import zipfile

import batch as b
import profile_backups


SLOT = re.compile(r"SARC[0-9]{4}")
OWNER = re.compile(r"[0-9a-f]{8}")
REQUIRED = ("chives.dat", "chives.json", "sce_sys/param.sfo", "sce_sys/keystone")


def slot_key(number):
    b.require(type(number) is int and 1 <= number <= 15, "Choose a manual slot from 1 to 15.")
    return f"SARC{number - 1:04d}"


def selected_target(session, owner):
    """Return the selected destination profile from this download. The donor is always that target."""
    owner = str(owner or "").strip().lower()
    b.require(OWNER.fullmatch(owner), "Choose the selected target user.")
    folder = Path(session)
    database = folder / "lib" / "Transfer-Metadata" / "metadata.db"
    b.require(b._local(folder, True) and b._local(database), "Download user list unavailable.")
    db = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)
    try:
        rows = db.execute(
            "select user_id,account_id,user_name,login_id,online_id from user_info_tbl"
        ).fetchall()
    except sqlite3.Error:
        rows = db.execute("select user_id,account_id,online_id from user_info_tbl").fetchall()
        rows = [(user_id, account_id, None, None, online_id) for user_id, account_id, online_id in rows]
    finally:
        db.close()
    matches = []
    for row in rows:
        user_id, account_id = row[0], row[1]
        if not isinstance(user_id, int) or not isinstance(account_id, int) or not account_id:
            continue
        if f"{user_id:08x}" != owner:
            continue
        account = (account_id % 2**64).to_bytes(8, "little").hex()
        name = next((str(value).strip() for value in row[2:] if str(value or "").strip()), "PS5 user")
        matches.append({"id": owner, "account": account, "name": name})
    b.require(len(matches) == 1, "The selected target user is not in this download.")
    return matches[0]


def target_backup(target, *, root=None):
    """Load the one profile backup that belongs to the selected target."""
    root = profile_backups.ROOT if root is None else Path(root)
    path = root / f"{target['account']}.zip"
    b.require(path.is_file(), "The selected target has no profile backup.")
    backup = profile_backups._read_metadata(path)
    b.require(backup.owner.casefold() == target["id"], "The profile backup belongs to another user.")
    with zipfile.ZipFile(path) as archive:
        image = archive.read(backup.slot)
    b.require(len(image) == backup.size and hashlib.sha256(image).hexdigest() == backup.digest,
              "The selected target backup changed.")
    return backup, image


def _template_slot(folder):
    folder = Path(folder)
    names = [path.name for path in folder.iterdir() if path.is_file() and SLOT.fullmatch(path.name)]
    b.require(len(names) == 1, "The donor template needs one inner save.")
    return names[0]


def _owned_template(folder):
    folder = Path(folder)
    b.require(folder.is_dir() and not folder.is_symlink() and not folder.is_junction(),
              "The donor output folder is not a regular folder.")
    for path in folder.iterdir():
        b.require(not path.is_symlink() and not path.is_junction(), "Linked entries cannot be removed.")
        if path.name == "sce_sys":
            b.require(path.is_dir(), "Expected a regular directory.")
            for item in path.iterdir():
                b.require(item.name in {"param.sfo", "keystone", "icon0.png"}
                          and not item.is_symlink() and not item.is_junction() and item.is_file(),
                          "The donor output folder contains unrelated files.")
        else:
            b.require(path.is_file() and (path.name in REQUIRED or SLOT.fullmatch(path.name)),
                      "The donor output folder contains unrelated files.")
    read_template(folder)
    return folder


def _clear_owned(folder, kind):
    folder = Path(folder)
    b.require(not any(p.is_symlink() or p.is_junction() for p in (folder, *folder.parents)),
              "Linked output folders cannot be removed.")
    if not folder.exists():
        return
    b.require(folder.is_dir() and not folder.is_symlink() and not folder.is_junction(),
              "The donor output folder is not a regular folder.")
    if kind == "template":
        _owned_template(folder)
    elif kind == "donors":
        names = {path.name for path in folder.iterdir()}
        b.require(names <= {"dec", "template", "orig"}, "The donor output folder contains unrelated files.")
        if "template" in names:
            _owned_template(folder / "template")
        if "dec" in names:
            dec = folder / "dec"
            b.require(dec.is_dir() and not dec.is_symlink() and not dec.is_junction(), "The donor output folder is not a regular folder.")
            for child in dec.iterdir():
                b.require(profile_backups.MANUAL.fullmatch(child.name), "The donor output folder contains unrelated files.")
                _owned_template(child)
        if "orig" in names:
            orig = folder / "orig"
            b.require(orig.is_dir() and not orig.is_symlink() and not orig.is_junction(), "The donor output folder is not a regular folder.")
            for child in orig.iterdir():
                b.require(child.is_file() and not child.is_symlink()
                          and profile_backups.MANUAL.fullmatch(child.name),
                          "The donor output folder contains unrelated files.")
    else:
        b.require(False, "Unknown donor output folder.")
    shutil.rmtree(folder)


def read_template(folder):
    folder = Path(folder)
    slot = _template_slot(folder)
    b.require(all((folder / name).is_file() for name in REQUIRED), "The donor template is incomplete.")
    b.require((folder / "sce_sys" / "keystone").stat().st_size == 96, "The donor keystone is invalid.")
    inner = folder / slot
    b.require(inner.read_bytes()[:4] == b"JSAV", "The donor template is not a decrypted save.")
    layout = json.loads((folder / "chives.json").read_text(encoding="utf-8"))
    directory = b.sfo_value((folder / "sce_sys" / "param.sfo").read_bytes(), "SAVEDATA_DIRECTORY").rstrip(b"\0")
    header = b._header((folder / "chives.dat").read_bytes())[2]
    b.require(directory == f"SAVEDATA{slot}".encode() and layout.get("save_directory") == f"SAVEDATA{slot}"
              and layout.get("encrypted_name") == b.PREFIX + slot and header.slot == slot
              and header.index == int(slot[4:]),
              "The donor template slot names do not match.")
    return slot


def _with_sfo_text(data, field, value):
    encoded = value.encode("utf-8") + b"\0"
    magic, _, keys, start, count = struct.unpack_from("<4sIIII", data)
    b.require(magic == b"\0PSF" and count <= 128, "Bad SFO header")
    matches = []
    for index in range(count):
        key, kind, length, capacity, relative = struct.unpack_from("<HHIII", data, 20 + index * 16)
        name = data[keys + key:].split(b"\0", 1)[0]
        if name == field.encode():
            matches.append((20 + index * 16, kind, length, capacity, start + relative))
    b.require(len(matches) == 1, "Missing or duplicate SFO field " + field)
    offset, kind, length, capacity, pos = matches[0]
    b.require(kind == 0x0204 and len(encoded) <= capacity, "Cannot write SFO field " + field)
    end = pos + max(length, len(encoded))
    return (data[:offset + 4] + struct.pack("<I", len(encoded)) + data[offset + 8:pos]
            + encoded.ljust(end - pos, b"\0") + data[end:])


def _with_chives_slot(data, key):
    engine = b._engine()
    import platforms
    found = engine._slayer_asav(data)
    b.require(found and found[1] >= engine.xboxsave.HDR, "Invalid save container")
    start, size = found
    header = platforms.retarget(data[start:start + engine.xboxsave.HDR], key)
    out = bytearray(data)
    out[start:start + engine.xboxsave.HDR] = header
    checked = b._header(bytes(out))[2]
    b.require(checked.slot == key and checked.index == int(key[4:]) and checked.checksum_ok,
              "Donor header retarget failed for " + key)
    return bytes(out)


def retarget_folder(template, key, destination):
    """Copy one donor template and write the destination slot into every slot name."""
    b.require(SLOT.fullmatch(key), "Expected an uppercase SARC slot with four digits")
    template = Path(template)
    destination = Path(destination)
    source_slot = read_template(template)
    _clear_owned(destination, "template")
    shutil.copytree(template, destination, copy_function=shutil.copyfile)
    inner = destination / key
    if source_slot != key:
        (destination / source_slot).replace(inner)
    layout_path = destination / "chives.json"
    layout = json.loads(layout_path.read_text(encoding="utf-8"))
    layout["save_directory"] = "SAVEDATA" + key
    layout["encrypted_name"] = b.PREFIX + key
    for item in layout.get("ownership", []):
        if item.get("path") == source_slot:
            item["path"] = key
    layout_path.write_text(json.dumps(layout, indent=2) + "\n", encoding="utf-8")
    sfo = destination / "sce_sys" / "param.sfo"
    sfo.write_bytes(_with_sfo_text(sfo.read_bytes(), "SAVEDATA_DIRECTORY", "SAVEDATA" + key))
    chives = destination / "chives.dat"
    chives.write_bytes(_with_chives_slot(chives.read_bytes(), key))
    b.require(read_template(destination) == key, "Generated donor does not match " + key)
    return destination


def generate_donors(template, slots, destination):
    """Generate one donor folder per requested slot from a single decrypted template."""
    keys = []
    for item in slots:
        key = slot_key(item) if type(item) is int else str(item)
        b.require(SLOT.fullmatch(key), "Choose a manual slot from 1 to 15.")
        b.require(key not in keys, "Each save-set slot must be unique.")
        keys.append(key)
    b.require(keys, "Save set is empty.")
    destination = Path(destination)
    dec = destination / "dec"
    _clear_owned(destination, "donors")
    dec.mkdir(parents=True)
    template = Path(template)
    kept = destination / "template"
    shutil.copytree(template, kept, copy_function=shutil.copyfile)
    read_template(kept)
    generated = []
    for key in keys:
        generated.append(retarget_folder(kept, key, dec / (b.PREFIX + key)))
    return generated


def _decrypt_image(name, image):
    client = b.Garlic()
    result = client.job("decrypt", name, image, {"include_sce_sys": "true"})
    with zipfile.ZipFile(io.BytesIO(result)) as archive:
        members = [info for info in archive.infolist() if not info.is_dir()]
        layout = next((info for info in members if info.filename.replace("\\", "/").endswith("/chives.json")
                       or info.filename == "chives.json"), None)
        b.require(layout is not None, "Garlic decrypt did not return a donor template.")
        prefix = layout.filename.replace("\\", "/").rsplit("/", 1)[0]
        files = {}
        for info in members:
            path = info.filename.replace("\\", "/")
            if prefix and not path.startswith(prefix + "/"):
                continue
            relative = path[len(prefix) + 1:] if prefix else path
            if relative:
                files[relative] = archive.read(info)
    b.require("chives.json" in files and "chives.dat" in files and "sce_sys/param.sfo" in files,
              "Garlic decrypt did not return a complete donor template.")
    return files


def _write_template(files, folder):
    folder = Path(folder)
    _clear_owned(folder, "template")
    folder.mkdir(parents=True)
    for name, data in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    read_template(folder)
    return folder


def generate_for_target(session, target_owner, slots, destination, *, backup_root=None, progress=print):
    """Decrypt the selected target backup once, then generate the donors that set needs."""
    target = selected_target(session, target_owner)
    backup, image = target_backup(target, root=backup_root)
    destination = Path(destination)
    progress("Decrypting the selected target donor")
    files = _decrypt_image(backup.slot, image)
    template = destination.parent / (destination.name + "-template")
    _write_template(files, template)
    generated = generate_donors(template, slots, destination)
    orig = destination / "orig"
    orig.mkdir(parents=True, exist_ok=True)
    (orig / backup.slot).write_bytes(image)
    for folder in generated:
        dest = orig / folder.name
        if not dest.is_file():
            dest.write_bytes(image)
    progress("Generated " + str(len(generated)) + " donors for " + target["name"])
    return generated


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate save-set donors from the selected target backup.")
    parser.add_argument("--session", required=True, help="Downloaded session folder")
    parser.add_argument("--to", required=True, help="Selected target user id")
    parser.add_argument("--slots", required=True, nargs="+", type=int, help="Manual slots 1 to 15")
    parser.add_argument("--out", required=True, help="Output folder for the generated donors")
    parser.add_argument("--backups", help="Profile backup folder")
    args = parser.parse_args(argv)
    generate_for_target(args.session, args.to, args.slots, args.out, backup_root=args.backups)
    return 0


if __name__ == "__main__":
    sys.exit(main())
