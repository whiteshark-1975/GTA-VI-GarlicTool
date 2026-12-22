# Copyright (C) 2026 LotteWS. GNU GPL v3; see LICENSE.
from __future__ import annotations

import copy
import json
import re
import time
import uuid
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit, parse_qsl, urlunsplit

from .common import ToolError, canonical, require_gta6, sha


def _build_headers(*, url, xsts_token, pfn, contract_version, accept_language, signer):
    headers = {'Authorization':xsts_token.authorization_header(),
               'x-xbl-contract-version':contract_version,'Accept':'application/json, */*',
               'Accept-Language':accept_language}
    if pfn:headers['x-xbl-pfn']=pfn
    return headers

BASE = "https://titlestorage.xboxlive.com"


def atoms_of(manifest):
    raw = manifest.get("atoms", manifest.get("Atoms"))
    result = []
    if isinstance(raw, dict):
        result = [{"name": n, "atom": a} for n, a in raw.items()]
    elif isinstance(raw, list):
        for item in raw:
            x = copy.deepcopy(item)
            x["name"] = x.get("name", x.get("Name"))
            x["atom"] = x.get("atom", x.get("Atom"))
            if "Size" in x and "size" not in x:
                x["size"] = x["Size"]
            result.append(x)
    else:
        raise ToolError("Unknown manifest atoms shape")
    names = set()
    for a in result:
        if not isinstance(a.get("name"), str) or not a["name"] or a["name"] in names:
            raise ToolError("Missing or duplicate Atom names")
        names.add(a["name"])
        if not isinstance(a.get("atom"), str) or not re.fullmatch(r"[0-9A-Fa-f-]{36}(?:,binary)?", a["atom"]):
            raise ToolError("Invalid Atom identifier")
        try:
            uuid.UUID(a["atom"].split(",")[0])
        except ValueError as exc:
            raise ToolError("Invalid Atom UUID") from exc
        if "size" in a and (not isinstance(a["size"], int) or a["size"] < 0):
            raise ToolError("Invalid Atom size")
    return result


def reference_fingerprint(manifest):
    return sha(canonical(sorted([(x["name"], x["atom"]) for x in atoms_of(manifest)])))


def rebuild_manifest(manifest, replacements):
    """Keep the wire shape and all unknown/version fields, changing only targeted refs/sizes."""
    result = copy.deepcopy(manifest)
    key = "atoms" if "atoms" in result else "Atoms"
    raw = result[key]
    if isinstance(raw, dict):
        for name, change in replacements.items():
            if name not in raw:
                raise ToolError("Replacement would add an unbacked object")
            raw[name] = change["atom"]
    else:
        found = set()
        for item in raw:
            name = item.get("name", item.get("Name"))
            if name in replacements:
                change = replacements[name]
                item["atom" if "atom" in item else "Atom"] = change["atom"]
                item["size" if "Size" not in item else "Size"] = change["size"]
                found.add(name)
        if found != set(replacements):
            raise ToolError("Replacement would add an unbacked object")
    atoms_of(result)
    return result


class Storage:
    # 1.57.0 (roxxiee.5oh, Discord, 10 Dec 2026): a lock id kept on disk from a send that may still hold the cloud's lock
    # is forgotten after this long, whatever happened to it
    LOCK_MEMORY = 7 * 24 * 3600

    def __init__(self, transport, identity, target, *, base=BASE, contract="107", update_method="PUT", lock_file=None):
        self.http, self.identity, self.target = transport, identity, target
        self.lock_file = Path(lock_file) if lock_file else None
        self.base, self.contract, self.update_method = base.rstrip("/"), contract, update_method
        if self.base != BASE:
            raise ToolError("Live service base must be Microsoft's title storage endpoint")
        require_gta6(target)
        identity.validate()
        if target.get("xuid") and target["xuid"] != identity.xuid:
            raise ToolError("Metadata belongs to another Xbox account")
        self.root = f"{self.base}/connectedstorage/users/xuid({identity.xuid})/scids/{target['scid']}"
        self.lock_ext = None
        transport.audit.emit(stage="TargetContext", xuid=identity.xuid, scid=target["scid"], pfn=target["pfn"],
                             contract=contract, sandbox=identity.sandbox, relying_party=identity.relying_party,
                             device_present=identity.device_present, signed=identity.signer is not None or getattr(identity, 'native_signing', False),
                             update_method=update_method)

    def call(self, method, suffix="", *, stage, body=None, expected=(200,), retry=False, extra=None):
        self.identity.validate()
        url = self.root + suffix
        payload = json.dumps(body, separators=(",", ":")).encode() if body is not None else None
        auth = self.identity.token.authorization_header()
        headers = _build_headers(url=url, xsts_token=self.identity.token, pfn=self.target["pfn"],
                                 contract_version=self.contract, accept_language="en-US", signer=None)
        headers.update({"Accept-Encoding": "identity", "MS-CV": self.correlation()})
        if body is not None:
            headers["Content-Type"] = "application/json"
        if self.lock_ext:
            headers["x-xbl-lock-ext"] = self.lock_ext
        headers.update(extra or {})
        if self.identity.signer:
            headers["Signature"] = self.identity.signer.sign_request(method=method, url=url,
                                        body=payload or b"", authorization=auth)
        return self.http.request(method, url, stage=stage, headers=headers, data=payload,
                                 expected=expected, retry=retry)

    @staticmethod
    def correlation():
        import base64
        return base64.b64encode(uuid.uuid4().bytes).decode().rstrip("=") + ".0"

    def list_containers(self):
        """Every container of the cloud's list, page by page. The same record twice (a page repeated while paging) is one
        container, listed once (1.58.0); two different records of one fileName are refused (xbox_save_ambiguous): which
        of them the cloud's save is can't be told from the list, and nothing is guessed."""
        pages, containers, seen, by_name = [], [], set(), {}
        token = None
        for _ in range(1000):
            query = {"maxItems": "100"}
            if token:
                query["continuationToken"] = token
            r = self.call("GET", "?" + urlencode(query), stage="ListContainers", retry=True)
            p = r.json()
            pages.append({"payload": p, "raw_body_hex": r.content.hex()})
            batch = p.get("blobs")
            if not isinstance(batch, list):
                raise ToolError("Container index lacks blobs array")
            for c in batch:
                name = c.get("fileName") if isinstance(c, dict) else None
                if not name or not isinstance(name, str):
                    raise ToolError("Missing container filename")
                if name in by_name:
                    if canonical(c) == canonical(by_name[name]):
                        continue
                    from .errors import CodedError
                    raise CodedError("xbox_save_ambiguous", "%s: the Xbox cloud's container list has 2 different entries "
                                     "with this fileName (ListContainers)" % name)
                by_name[name] = c
                containers.append(c)
            token = (p.get("pagingInfo") or {}).get("continuationToken")
            if not token:
                return containers, pages
            if token in seen:
                raise ToolError("Repeated continuation token")
            seen.add(token)
        raise ToolError("Too many index pages")

    def manifest(self, filename):
        r = self.call("GET", "/" + quote(filename, safe=",._-"), stage="ReadManifest", retry=True)
        p = r.json()
        atoms_of(p)
        return p, r

    def download(self, atom):
        identifier = atom if "," in atom else atom + ",binary"
        return self.call("GET", "/" + quote(identifier, safe=",-"), stage="DownloadAtom", retry=True).content

    def get_uri(self, atom, size):
        r = self.call("POST", "/atoms/" + atom, stage="GetBlobUri", body={"size": size}, expected=(200, 201))
        p = r.json()
        uri = p.get("blobUri", p.get("BlobUri"))
        if not uri:
            raise ToolError("GetBlobUri succeeded without an upload URL")
        from .transport import check_url
        try:
            allowed = isinstance(uri, str) and check_url(uri) == "blob"
        except ToolError:
            allowed = False
        if not allowed:
            raise ToolError("Untrusted BlobUri host; no data sent")
        return uri

    # ---- the cloud's lock (1.57.0) ----
    # A send takes the account's lock on GTA VI's cloud storage (PUT /lock, with our own lock id in x-xbl-lock-ext) and
    # gives it back at the end (DELETE /lock). Before 1.57.0 the lock id was made new for every send and dropped on any
    # failure, so a lock Save Garage may still hold was never given back: an AcquireLock whose answer never came (no
    # answer in time, the broker closed), a ReleaseLock that failed, or Save Garage closed part way. The id is now kept in
    # lock_file (per account and game) from before the PUT until a DELETE is answered, and the next send gives that lock
    # back first and asks with the same id. What the service does with a lock nobody gives back is not known here.
    def _lock_key(self):
        return "%s/%s" % (self.identity.xuid, self.target["scid"])

    def _locks(self):
        if not self.lock_file:
            return {}
        try:
            data = json.loads(self.lock_file.read_text("utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def _write_locks(self, data):
        if not self.lock_file:
            return
        try:
            self.lock_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.lock_file.with_name(self.lock_file.name + ".tmp")
            tmp.write_text(json.dumps(data), "utf-8")
            tmp.replace(self.lock_file)
        except OSError:
            pass                                # only the next send's tidy-up needs it

    def remembered_lock(self):
        """The lock id a send of this account and game may still hold in the cloud ({'ext', 'since', 'uploaded'}), or None."""
        entry = self._locks().get(self._lock_key())
        if not isinstance(entry, dict) or not isinstance(entry.get("ext"), str) \
                or not re.fullmatch(r"[A-Za-z0-9+/]{22}==", entry["ext"]):
            return None
        try:
            if time.time() - float(entry.get("since", 0)) > self.LOCK_MEMORY:
                return None
        except (TypeError, ValueError):
            return None
        return entry

    def _remember_lock(self, ext, uploaded=False):
        data = self._locks()
        old = data.get(self._lock_key()) if isinstance(data.get(self._lock_key()), dict) else {}
        data[self._lock_key()] = {"ext": ext, "since": old.get("since") if old.get("ext") == ext else time.time(),
                                  "uploaded": bool(uploaded or (old.get("ext") == ext and old.get("uploaded")))}
        self._write_locks(data)

    def _forget_lock(self):
        data = self._locks()
        if data.pop(self._lock_key(), None) is not None:
            self._write_locks(data)

    def acquire_lock(self):
        """Take the lock, with the id a send that didn't give its lock back used (remembered_lock), else a new one. When
        the cloud answered no (ServiceError), lock_ext is None; when no answer came, the cloud may have given the lock,
        so lock_ext stays set and the caller gives it back (release_lock) as after any other failure."""
        import base64
        left = self.remembered_lock()
        self.lock_ext = left["ext"] if left else base64.b64encode(uuid.uuid4().bytes).decode()
        self._remember_lock(self.lock_ext)      # before the request: an answer that never comes still leaves it known
        try:
            return self.call("PUT", "/lock?" + urlencode({"friendlyName": "Xbox Save Transfer"}),
                             stage="AcquireLock", extra={"x-xbl-lock-ver": "1"}, expected=(200, 201)).json()
        except Exception as exc:
            if getattr(exc, "status", None) is not None:
                self.lock_ext = None            # the cloud answered: this request took no lock
                if not left:
                    self._forget_lock()
            raise

    def release_lock(self, uploaded=False):
        """Give the lock back, asking twice when the first answer never came. The id stays remembered until the cloud
        answers the DELETE (any answer but one it may give for a request that never reached it: 429, 5xx)."""
        if self.lock_ext:
            self._remember_lock(self.lock_ext, uploaded)
            uploaded = bool((self.remembered_lock() or {}).get("uploaded")) or uploaded
        try:
            for attempt in range(2):
                try:
                    self.call("DELETE", "/lock?newSavesUploaded=" + str(bool(uploaded)).lower(),
                              stage="ReleaseLock", expected=(200, 204))
                    self._forget_lock()
                    return
                except Exception as exc:
                    status = getattr(exc, "status", None)
                    if status is not None and status != 429 and not 500 <= int(status) <= 599:
                        self._forget_lock()     # answered: there is no lock of ours to give back (or it isn't ours)
                        raise
                    if attempt:
                        raise
                    time.sleep(1)
        finally:
            self.lock_ext = None

    def release_leftover(self):
        """Before a send: give back the lock a previous send may still hold (remembered_lock). 'released', 'failed', or
        None when there is none."""
        left = self.remembered_lock()
        if not left:
            return None
        self.lock_ext = left["ext"]
        try:
            self.release_lock(uploaded=left.get("uploaded"))
            return "released"
        except Exception:
            return "failed"

    def upload_atom(self, atom, data, progress, *, block_size=4 * 1024 * 1024):
        import base64
        import struct
        uri = self.get_uri(atom, len(data))
        progress("GetBlobUri", atom)
        ids = []
        for index, offset in enumerate(range(0, len(data), block_size)):
            block_id = base64.b64encode(struct.pack("<I", index)).decode()
            ids.append(block_id)
            u = urlsplit(uri)
            # Preserve SAS string byte-for-byte, appending only the block query parameters.
            query = u.query + ("&" if u.query else "") + urlencode({"comp": "block", "blockid": block_id})
            block_url = urlunsplit((u.scheme, u.netloc, u.path, query, ""))
            self.http.request("PUT", block_url, stage="UploadBlocks", data=data[offset:offset + block_size],
                              headers={"Content-Type": "application/octet-stream", "x-ms-blob-type": "BlockBlob"},
                              expected=(200, 201), retry=True)
            progress("UploadBlocks", atom, block=index)
        self.call("POST", f"/atoms/{atom}?commit=true", stage="CommitAtom",
                  body={"blockIds": ids, "size": len(data)}, expected=(200, 201, 204))
        progress("CommitAtom", atom)

    def update(self, container, manifest, etag):
        from .common import now
        name = container["fileName"]
        if not name.lower().endswith(",savedgame"):
            raise ToolError("Unknown savedGame filename suffix; refuse to guess update path")
        name = name[:-len(",savedGame")]
        query = urlencode({"clientFileTime": now(), "displayName": container.get("displayName", name)})
        # GET is often a name->GUID map, while both reviewed upload implementations use a list.
        # Archive keeps the original representation/metadata; wire update uses all named references.
        # The download address carries a ',binary' resource suffix; the update
        # schema takes the bare UUID, as does allocation/commit of an Atom.
        wire = {"atoms": [{"name": a["name"], "atom": a["atom"].split(",")[0]} for a in atoms_of(manifest)]}
        return self.call(self.update_method, "/savedgames/" + quote(name, safe="") + "?" + query,
                         stage="UpdateSavedGame", body=wire,
                         extra={"If-Match": etag}, expected=(200, 201, 204))
