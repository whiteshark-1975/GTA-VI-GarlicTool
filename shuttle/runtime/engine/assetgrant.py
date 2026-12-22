# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""The 3D models' grant (1.57.0; GET /api/models3d, engine/models3d.py).

Save Garage's 3D models at savegarage.dev/assets3d/ are for official Save Garage releases. An official release asks
savegarage.dev's relay for a grant (POST /relay/grant), signed with the release's relay token as a key request is
(relayworker.sign over b'sg-assets-grant-v1' and the time), and the page then reads the models under
https://savegarage.dev/assets3d/g/<grant>/. The grant is the same for every official copy in a time window (a day), so
Cloudflare keeps one copy of each file for all of them; it says nothing about the player, the computer or a save, and
the request carries nothing but the signature, its time and Save Garage's version.

A build with no relay token (from source, a fork) asks nothing and gets no grant; neither does one whose ask failed.
Then the page uses the address without a grant, which works while savegarage.dev lets such reads through (its "grace"
mode) and is refused once it doesn't ("enforce"), and the page says why from the state given here
(models3d.index 'gate'). Never raises: a failure is a state.

SAVEGARAGE_ASSET_GRANT_URL overrides the address, for tests; "off" turns the grant off altogether (the address without a
grant, no 'gate' in /api/models3d, nothing asked), which the test suite uses."""
import json
import os
import re
import subprocess
import threading
import time

URL = os.environ.get('SAVEGARAGE_ASSET_GRANT_URL') or 'https://savegarage.dev/relay/grant'
MESSAGE = b'sg-assets-grant-v1'                 # what is signed, with the time (relay/server.py GRANT_MESSAGE)
GRANT_RE = re.compile(r'[0-9]{10}\.[A-Za-z0-9_-]{22}\Z')
TIMEOUT = 10                                    # seconds for the whole ask
CONNECT_TIMEOUT = 5
RETRY_AFTER = 300                               # seconds before asking again after a failure
FORCE_EVERY = 30                                # a forced ask (the page's Try again after a refusal) at most this often
NOWIN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# the states a failure is told as (the page words each one: ui/app.js M3D_WHY_GATE)
STATES = ('no_token', 'refused', 'clock', 'busy', 'unavailable', 'network')


class GrantError(Exception):
    def __init__(self, state):
        super().__init__(state)
        self.state = state if state in STATES else 'unavailable'


def off():
    return (os.environ.get('SAVEGARAGE_ASSET_GRANT_URL') or '').strip().lower() == 'off'


def ask(token, version='', url=None, curl=None):
    """One ask of the relay: (grant, expires, window). GrantError(state) when there is none. Uses curl, as relayworker
    does (Cloudflare blocks Python's own HTTP fingerprint)."""
    import garlic
    import relayworker
    curl = curl or (os.path.join(os.environ.get('SystemRoot') or r'C:\Windows', 'System32', 'curl.exe')
                    if os.name == 'nt' else __import__('shutil').which('curl') or 'curl')
    when = int(time.time())
    auth = relayworker.sign(token, MESSAGE, when)
    ver = ''.join(c for c in (version or '')[:16] if c.isalnum() or c in '.-')
    cmd = [curl, '-q', '-sS'] + garlic.revoke_args(curl) + [
           '-m', str(TIMEOUT), '--connect-timeout', str(CONNECT_TIMEOUT), '-X', 'POST',
           '-H', 'Content-Type: application/octet-stream', '-H', 'X-SG-Time: %d' % when, '-H', 'X-SG-Auth: ' + auth,
           '-H', 'X-SG-Ver: ' + ver, '--data-binary', '@-', '-o', '-'] + list(garlic.ANSWER_ARGS) + [url or URL]
    try:
        r = subprocess.run(cmd, input=b'', capture_output=True, timeout=TIMEOUT + 10, creationflags=NOWIN)
    except (subprocess.SubprocessError, OSError):
        raise GrantError('network')
    if garlic.curl_exit(r.returncode, r.stdout, cmd) != 0:       # an exit 43 after a whole answer is that answer
        raise GrantError('network')
    status, _headers, out = garlic.parse_response(r.stdout)     # the status from -D -, never -w (GitHub #309)
    return answer(status, out)


def answer(status, body):
    """The relay's answer -> (grant, expires, window), or GrantError(state)."""
    if status == 403:
        raise GrantError('refused')             # the relay didn't take this release's token: an old or unofficial copy
    if status == 401:
        raise GrantError('clock')               # the request's time was off: this computer's clock
    if status == 429:
        raise GrantError('busy')
    if status != 200:
        raise GrantError('unavailable')         # 5xx, 503 "off", or a site without the endpoint yet (404)
    try:
        j = json.loads(body[:4096])
        grant, expires, window = j['grant'], int(j['expires']), int(j.get('window') or 86400)
    except (ValueError, KeyError, TypeError, AttributeError):
        raise GrantError('unavailable')
    if not isinstance(grant, str) or not GRANT_RE.match(grant) or grant.split('.')[0] != str(expires):
        raise GrantError('unavailable')
    return grant, expires, max(600, min(window, 7 * 86400))


class Grants:
    """The grant this engine holds, asked for when the page first wants the 3D models and again once it is half way
    through its last window (renewAt), or (force) when the page found it refused. One ask at a time; after a failure,
    not again for RETRY_AFTER seconds."""

    def __init__(self, version='', token=None, asker=None, clock=time.time):
        self.version = version
        self._token = token
        self.asker = asker or ask
        self.clock = clock
        self.lock = threading.Lock()
        self.cur = None                         # {'grant', 'expires', 'renewAt'}
        self.failed = None                      # (when, state) of the last failed ask
        self.forced = 0.0

    def token(self):
        if self._token is None:
            import relayworker
            self._token = relayworker.load_token() or ''
        return self._token

    def get(self, force=False):
        """None when the grant is off (SAVEGARAGE_ASSET_GRANT_URL=off); else {'grant', 'expires', 'renewAt'}, or
        {'state': one of STATES} when there is none. Never raises."""
        if off():
            return None
        with self.lock:
            now = self.clock()
            cur = self.cur if self.cur and now < self.cur['expires'] - 60 else None
            if force and now - self.forced >= FORCE_EVERY:
                self.forced, self.failed = now, None
            elif cur and now < cur['renewAt']:
                return dict(cur)
            if not self.token():
                return {'state': 'no_token'}
            if self.failed and now - self.failed[0] < RETRY_AFTER:
                return dict(cur) if cur else {'state': self.failed[1]}
            try:
                grant, expires, window = self.asker(self.token(), self.version)
            except GrantError as e:
                self.failed = (now, e.state)
                return dict(cur) if cur else {'state': e.state}
            except Exception:                   # never let the 3D list fail on an ask
                self.failed = (now, 'unavailable')
                return dict(cur) if cur else {'state': 'unavailable'}
            if expires <= now + 60:             # already over by this computer's clock: a clock far off
                self.failed = (now, 'clock')
                return {'state': 'clock'}
            self.failed = None
            self.cur = {'grant': grant, 'expires': expires, 'renewAt': max(now + 60, expires - window // 2)}
            return dict(self.cur)
