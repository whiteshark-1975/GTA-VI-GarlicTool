# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Per-install token groundwork for the savegarage.dev relay and the volunteer pool (ps5-crypto/05 recommendation).

Today every official build signs relay requests with one shared secret, relay.token (ship.sh/package_release.sh copy it
from ~/.config/savegarage-relay/token.hex into the release; relayworker.load_token reads it). A single shared secret
cannot be rate limited, budgeted or revoked per install: anyone who unzips a release has it. 05 makes a per-install
token the prerequisite before a save endpoint or the pool is ever exposed.

This module is the CLIENT half only. It never invents a server secret:

  * The shared release token stays the bootstrap credential. A fresh install signs an enrolment request with it, over
    its own install id; the coordinator (NOT implemented here, see enroll()) verifies the shared token and returns a
    per-install token bound to that id. From then on relay and pool requests are signed with the per-install token and
    carry X-SG-Install, so the coordinator can tell installs apart, apply per-install budgets and revoke one alone.
  * Migration: a build that has not enrolled, or that talks to today's relay which knows nothing of per-install tokens,
    keeps signing with the shared token exactly as before (Signer with install_id=None produces byte-for-byte today's
    HMAC). So old builds, forks (no token at all) and the current relay all keep working while the coordinator rolls out.
  * The per-install token is tied to the shared token it was issued against (token_for). A release rotation changes the
    shared token; the stored per-install token no longer matches and the build re-enrols, so a stale credential is
    never used.

The coordinator/admin interface this leaves as a clear seam (03-admin.md owns it): POST <base>/relay/enroll, request
body the JSON {install_id, version} signed with the shared token (X-SG-Time, X-SG-Auth, and X-SG-Enroll: <install_id>);
on success a JSON object {install_id, token} where token is 64 hex. The coordinator decides whether to issue (enrolment
gating, Sybil defence) and owns verification of both the enrolment and later per-install signatures.

Nothing in any file read here is executed; ids and tokens are read as text. Files are written mode 600."""
import hashlib
import hmac
import json
import os
import re
import secrets
import subprocess
import time
from pathlib import Path

TOKEN_RE = re.compile(r'[0-9a-f]{64}\Z')              # a token (shared or per-install) is 32 bytes as 64 hex chars
INSTALL_RE = re.compile(r'[0-9a-f]{32}\Z')            # an install id is 16 random bytes as 32 hex chars
INSTALL_FILE = 'install.json'                         # in the data folder: this install's stable id (installtoken)
TOKEN_FILE = 'install-token.json'                     # the per-install token and the shared token it was issued against
# The enrolment endpoint. Pointed at the pool coordinator by default; overridable for tests. With no URL, enrol is off
# and the build simply keeps using the shared token (migration).
ENROLL_URL = os.environ.get('SAVEGARAGE_POOL_ENROLL_URL')
NOWIN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def _write_private(path, text):
    """Write text to path, readable and writable by the owner only (mode 600), atomically."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name('%s.%s.tmp' % (path.name, secrets.token_hex(4)))
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0), 0o600)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        if os.name != 'nt':
            os.chmod(str(tmp), 0o600)
        os.replace(str(tmp), str(path))
    except BaseException:
        try:
            os.unlink(str(tmp))
        except OSError:
            pass
        raise


def install_id(data_dir):
    """This install's stable id (32 hex), from <data>/install.json, made once and kept. The same id is reused for every
    enrolment and sent as X-SG-Install, so the coordinator sees one identity per install, not per release. It says
    nothing about the user or the computer: 16 random bytes. A file that can't be read or written yields a fresh
    in-memory id, so a read-only data folder still signs (as the shared token, never per-install)."""
    path = Path(data_dir) / INSTALL_FILE
    try:
        got = json.loads(path.read_text('utf-8'))
        if isinstance(got, dict) and isinstance(got.get('id'), str) and INSTALL_RE.match(got['id']):
            return got['id']
    except (OSError, ValueError):
        pass
    new = secrets.token_hex(16)
    try:
        _write_private(path, json.dumps({'id': new}))
    except OSError:
        pass
    return new


class Signer:
    """Signs one relay/pool request. With install_id None it is today's signing exactly (HMAC-SHA256 of the request's
    canonical bytes under the token); with an install id it folds a fixed prefix and the id into the HMAC and the caller
    adds the X-SG-Install header, so the coordinator binds the signature to the install. The canonical bytes are built
    by the caller (relayworker): for keys the body plus the timestamp, for crypt the crypt_message. Never holds or logs
    anything but the token it was given."""
    PREFIX = b'sg-install-v1\n'

    def __init__(self, token, install_id=None):
        self.token = token
        self.install_id = install_id if install_id else None

    def available(self):
        return bool(self.token)

    def sign(self, message):
        """The hex HMAC-SHA256 over the request's canonical bytes (and, per install, the install prefix and id)."""
        if self.install_id is not None:
            message = self.PREFIX + self.install_id.encode('ascii') + b'\n' + message
        return hmac.new(bytes.fromhex(self.token), message, hashlib.sha256).hexdigest()

    def headers(self):
        """The extra header a per-install request carries, so the coordinator knows which install signed it."""
        return {'X-SG-Install': self.install_id} if self.install_id is not None else {}


def _read_token(data_dir):
    """The stored per-install credential {token, token_for, install_id} from <data>/install-token.json, each field
    checked, or None."""
    try:
        got = json.loads((Path(data_dir) / TOKEN_FILE).read_text('utf-8'))
    except (OSError, ValueError):
        return None
    if not isinstance(got, dict):
        return None
    token, token_for, iid = got.get('token'), got.get('token_for'), got.get('install_id')
    if (isinstance(token, str) and TOKEN_RE.match(token) and isinstance(token_for, str) and TOKEN_RE.match(token_for)
            and isinstance(iid, str) and INSTALL_RE.match(iid)):
        return {'token': token, 'token_for': token_for, 'install_id': iid}
    return None


class TokenProvider:
    """Hands a Signer to the pool/relay clients, per-install when one has been enrolled against the current shared
    token, else the shared token itself (migration). Stateless beyond the data folder; cheap to make per request.

    shared: the release token (relayworker.load_token()), the bootstrap credential and today's signing key.
    data_dir: Save Garage's data folder, where the install id and per-install token live (mode 600).

    A build with no shared token (a source build or fork) has no Signer at all: available() is False and the pool and
    relay stay off for it, exactly as the shared-token gate does today."""

    def __init__(self, shared, data_dir, enroll_url=None):
        self.shared = shared if shared and TOKEN_RE.match(shared) else None
        self.data_dir = Path(data_dir)
        self.enroll_url = enroll_url if enroll_url is not None else ENROLL_URL

    def available(self):
        return bool(self.shared)

    def install_id(self):
        return install_id(self.data_dir)

    def signer(self):
        """The Signer to use now: the per-install token when it was issued against the current shared token, else the
        shared token (install_id None, i.e. today's signing). Reads the stored token each call, so a just-enrolled
        token is picked up without a restart and a revoked/rotated one falls back cleanly."""
        if not self.shared:
            return Signer(None)
        got = _read_token(self.data_dir)
        if got is not None and got['token_for'] == self.shared:
            return Signer(got['token'], got['install_id'])
        return Signer(self.shared)                    # not yet enrolled, or the shared token rotated: migration path

    def enrolled(self):
        """Whether a per-install token issued against the current shared token is stored."""
        got = _read_token(self.data_dir)
        return got is not None and got['token_for'] == self.shared

    def store(self, token):
        """Keep a per-install token (64 hex), bound to this install id and the shared token it was issued against. True
        on success. The coordinator issued it; this only records it. A bad token is refused."""
        if not self.shared or not (isinstance(token, str) and TOKEN_RE.match(token)):
            return False
        try:
            _write_private(self.data_dir / TOKEN_FILE, json.dumps(
                {'token': token, 'token_for': self.shared, 'install_id': self.install_id()}))
            return True
        except OSError:
            return False

    def forget(self):
        """Remove any stored per-install token (so the next request falls back to the shared token). Used when the
        coordinator revokes the install (HTTP 403 on a per-install request: relayworker re-tries nothing itself, it just
        drops the per-install credential and the next job signs with the shared token)."""
        try:
            os.remove(str(self.data_dir / TOKEN_FILE))
        except OSError:
            pass

    def ensure(self, version='', curl=None, timeout=15):
        """Enrol once if not enrolled, best effort: obtain and store a per-install token from the coordinator. Returns
        True when a per-install token is in place afterwards. Never raises and never blocks a job on failure; on any
        trouble the build keeps signing with the shared token. Does nothing (returns False) when there is no shared
        token or no enrol URL (migration: no coordinator yet)."""
        if not self.shared or not self.enroll_url:
            return self.enrolled()
        if self.enrolled():
            return True
        try:
            token = enroll(self.shared, self.install_id(), self.enroll_url, version=version, curl=curl, timeout=timeout)
        except Exception:
            return False
        return bool(token) and self.store(token)


def enroll(shared, iid, url, version='', curl=None, timeout=15):
    """Client half of enrolment (the coordinator half is 03-admin.md's). POST the JSON {install_id, version} to the
    enrol endpoint, signed with the shared release token over the body and the timestamp (today's scheme, so the
    coordinator can verify it the same way the relay verifies a key request), plus X-SG-Enroll naming the install.
    Returns the per-install token (64 hex) the coordinator issued, or raises. Uses curl, as the rest of the client does,
    so Cloudflare does not turn Python's own fingerprint away. Sends nothing but the install id and version: no save, no
    account, no sign-in.

    The coordinator is trusted to verify the shared token, apply enrolment gating and issue a token bound to the install
    id. This function does not assume success: a non-200, a malformed answer or a missing token all raise."""
    if not (shared and TOKEN_RE.match(shared)):
        raise ValueError('enroll: no shared token')
    if not INSTALL_RE.match(iid):
        raise ValueError('enroll: bad install id')
    curl = curl or _curl_path()
    body = json.dumps({'install_id': iid, 'version': str(version or '')[:32]}, sort_keys=True).encode('ascii')
    when = int(time.time())
    auth = hmac.new(bytes.fromhex(shared), body + str(when).encode(), hashlib.sha256).hexdigest()
    import garlic                               # here, not at the top, as updater.Fetcher does: revoke_args
    cmd = [curl, '-q', '-sS'] + garlic.revoke_args(curl) + [
           '-m', str(timeout), '--connect-timeout', str(min(8, timeout)),
           '-X', 'POST', '-H', 'Content-Type: application/json', '-H', 'Accept: application/json',
           '-H', 'X-SG-Time: %d' % when, '-H', 'X-SG-Auth: ' + auth, '-H', 'X-SG-Enroll: ' + iid,
           '--data-binary', '@-', '-o', '-'] + list(garlic.ANSWER_ARGS) + [url.rstrip('/')]
    r = subprocess.run(cmd, input=body, capture_output=True, timeout=timeout + 10, creationflags=NOWIN)
    if garlic.curl_exit(r.returncode, r.stdout, cmd) != 0:       # an exit 43 after a whole answer is that answer
        raise OSError('enroll: curl %d' % r.returncode)
    status, _headers, out = garlic.parse_response(r.stdout)     # the status from -D -, never -w (GitHub #309)
    if status != 200:
        raise OSError('enroll: HTTP %d' % status)
    ans = json.loads(out[:4096])
    token = ans.get('token') if isinstance(ans, dict) else None
    if not (isinstance(token, str) and TOKEN_RE.match(token)):
        raise ValueError('enroll: no token in the answer')
    # the coordinator may echo the id; if it does it must match the one we sent, so a mix-up is caught
    echoed = ans.get('install_id')
    if isinstance(echoed, str) and echoed != iid:
        raise ValueError('enroll: install id mismatch')
    return token


def _curl_path():
    return (os.path.join(os.environ.get('SystemRoot') or r'C:\Windows', 'System32', 'curl.exe')
            if os.name == 'nt' else __import__('shutil').which('curl') or 'curl')
