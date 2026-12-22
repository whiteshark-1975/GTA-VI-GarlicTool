# Save Garage - Copyright (C) 2026 CoreyLyu76 (gta6-save-editor) and NotHGM - GNU GPL v3; NotHGM's parts also carry
# the additional terms in NOTICE. See LICENSE.
"""GarlicSaves client: decrypt, encrypt and transfer-key derivation, and the sign-in that gets this installation its
worker key. Uses curl because Cloudflare blocks Python's own HTTP fingerprint."""
import errno, json, math, select, subprocess, sys, time, urllib.request, urllib.parse, shutil, os, re, socket, threading, unicodedata, uuid, zipfile
from pathlib import Path
import curlshim
import winpath
# With SAVEGARAGE_HTTP=python (Save Garage for Android and for iPhone, which have no curl to run) curl's command lines
# below are answered in this process by engine/curlshim.py, with the same output and exit codes; anywhere else this is
# the subprocess module itself.
subprocess = curlshim.subprocess_for_curl()

DEFAULT_SERVER = 'https://garlicsaves.com'
# No worker key is built in. GarlicSaves authorises each installation with the user's own account (Garlic.sign_in);
# engine/app.py keeps the key it gives in config.json in the data folder. For development and tests only, a key can
# come from this environment variable instead.
DEV_KEY_ENV = 'SAVEGARAGE_DEV_WORKER_KEY'
# The User-Agent of every request to GarlicSaves (GitHub #190: some networks get curl's own turned away). engine/app.py
# puts the version in (user_agent()). Nothing about the user or the computer.
PROJECT_URL = 'https://github.com/NotHGM/save-garage'
USER_AGENT = 'SaveGarage (+%s)' % PROJECT_URL
NOWIN = 0x08000000 if os.name == 'nt' else 0
# GarlicSaves takes at most so many jobs a minute from each worker key. A rate limit that comes without a Retry-After is
# taken to last this many seconds.
RATE_WINDOW = 60
# The installation ID GarlicSaves gives this installation at sign-in (_credentials) is sent back on every request that
# carries the worker key, in this header, beside X-Worker-Key, so GarlicSaves can tell its owner's installations apart
# and apply per-install budgets (garlicsaves.com/api/docs: "Install ID header: X-Installation-Id ... beside the key").
# It is sent only when we have one and is NOT required today: GarlicSaves logs a missing installation header "for
# compatibility" rather than rejecting it (docs). TODO: when GarlicSaves starts enforcing it (403 installation_required
# for worker keys), a sign-in must be made to carry one and a request without one must be treated as needing a new
# sign-in; today a key with no stored installation id still works exactly as before.
INSTALL_HEADER = 'X-Installation-Id'

# The sign-in: GarlicSaves' device authorisation, adapted from GarlicTransfer 0.4.0 (electron/device_auth.cjs, GPL-3.0).
DEVICE_NAME = 'Save Garage'     # what GarlicSaves calls this installation: the app's name, nothing about the computer
SIGNIN_LIMIT = 600              # seconds a sign-in waits for the user at most (less when its code expires sooner)
SIGNIN_EVERY = 3                # the fewest seconds between two checks, whatever interval GarlicSaves asks for
SIGNIN_SLOWER = 5               # seconds added to the interval each time GarlicSaves asks to slow down (HTTP 429)
SIGNIN_MISSES = 3               # checks in a row that may get no answer, or a 5xx, before the sign-in gives up
# What the sign-in accepts from GarlicSaves. A worker key or device code is printable ASCII without spaces, quotes or
# backslashes (it goes in a header, and to curl on its standard input); the code the user types is letters, digits,
# hyphens and spaces; an installation ID letters, digits and ._:-
TOKEN_RE = re.compile(r'[!#-\[\]-~]{16,512}')
DEVICE_CODE_RE = re.compile(r'[!#-\[\]-~]{1,512}')
USER_CODE_RE = re.compile(r'[A-Za-z0-9](?:[A-Za-z0-9 -]{0,30}[A-Za-z0-9])?')
INSTALL_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,127}')
# the words a device answer's "error" (or "status") may hold, lower-case: RFC 8628's and the obvious variants
PENDING = {'authorization_pending', 'pending'}
SLOW_DOWN = {'slow_down'}
EXPIRED = {'expired_token', 'expired', 'token_expired', 'code_expired', 'expired_code'}
DENIED = {'access_denied', 'denied', 'authorization_denied', 'rejected', 'declined'}


def valid_key(v):
    """Whether v can be a worker key."""
    return isinstance(v, str) and TOKEN_RE.fullmatch(v) is not None


def user_agent(version):
    """Save Garage's User-Agent for GarlicSaves: its name and version and where it comes from."""
    v = str(version or '')
    return 'SaveGarage/%s (+%s)' % (v, PROJECT_URL) if re.fullmatch(r'[0-9A-Za-z.+-]{1,32}', v) else USER_AGENT


_PROXY_BAD = re.compile(r'[\s\x00-\x1f\x7f]')   # what curl's -x can't hold: any whitespace (inner) or a control character


def clean_proxy(v):
    """A proxy string safe to hand curl's -x, or '' for one curl would reject with a bad argument. curl exit 43 (a
    libcurl function was given a bad argument) or 5 (unsupported proxy syntax) during the sign-in came down to a proxy
    value curl can't use reaching -x: an empty host (Windows' own proxy set on but blank, which getproxies() turns into
    'https://'), or whitespace or a control character in the value (a proxy pasted into config.json with a stray space
    or a trailing newline, or set in an environment variable the same way). The proxy is the one free-form argument on
    the sign-in curl line built from outside config or the environment; the User-Agent (user_agent()) and the URL are
    not. Surrounding whitespace is stripped and a real proxy (with or without a scheme or user:pass@) is kept unchanged;
    anything curl couldn't use becomes '' so Save Garage goes straight to GarlicSaves instead of handing curl a bad -x."""
    s = str(v or '').strip()
    if not s or _PROXY_BAD.search(s):
        return ''
    scheme, sep, rest = s.partition('://')
    if not sep:
        scheme, rest = '', s
    elif scheme.lower() not in PROXY_SCHEMES:   # 1.58.0: a PAC file's address (pac+http://), ftp://, socks6://: curl
        return ''                               # knows none of them as a proxy (exit 7 "Unsupported proxy scheme")
    user, at, where = rest.rpartition('@')      # a user:pass@ is fine (the last @ ends it); the host after it must not be empty
    host, slash, path = where.partition('/')
    if not host or host[0] == ':':              # 'https://', 'http://:3128', 'http:///path': no host for curl to use
        return ''
    if host.startswith('['):                    # an IPv6 address: [address] or [address]:port
        end = host.find(']')
        if end < 2 or host[end + 1:] and not host[end + 1:].startswith(':'):
            return ''
        port = host[end + 2:] if host[end + 1:] else None
    else:
        port = host.split(':', 1)[1] if ':' in host else None
        if '[' in host or ']' in host:
            return ''
    if port is not None and not (port.isdigit() and 0 < int(port) < 65536):
        return ''                               # 1.58.0: 'host:99999', 'host:', 'host:abc': curl exit 5
    if at:                                      # 1.58.0: a password with @, #, / or ? in it, as typed: curl would read the
        user = _USERINFO_ESC.sub(lambda m: urllib.parse.quote(m.group(0), safe=''), user)   # rest as its host (exit 5)
    return (scheme + '://' if sep else '') + user + at + host + slash + path


# The proxy schemes curl takes for -x (and in http_proxy and the like); anything else is refused (curl exit 7)
PROXY_SCHEMES = ('http', 'https', 'socks', 'socks4', 'socks4a', 'socks5', 'socks5h')
# In a proxy's user:pass, what has to be %-encoded for curl to find the host after it: '@', '#', '/', '?', and a '%'
# that doesn't start a %XX escape already there
_USERINFO_ESC = re.compile(r'[@#/?\[\]]|%(?![0-9A-Fa-f]{2})')
# The proxy variables curl reads itself when it isn't given -x (lower-case http_proxy only: curl ignores HTTP_PROXY)
PROXY_VARS = ('http_proxy', 'https_proxy', 'HTTPS_PROXY', 'all_proxy', 'ALL_PROXY')


def proxy_env_problems(env=None):
    """{variable: cleaned value ('' when curl can't use it at all)} of the proxy variables curl would read itself whose
    value isn't one it takes as it is (clean_proxy). Names only ever leave this module, never the values."""
    env = os.environ if env is None else env
    out = {}
    for n in PROXY_VARS:
        if n in env and env[n]:
            v = clean_proxy(env[n])
            if v != env[n]:
                out[n] = v
    return out


def curl_env():
    """The environment curl runs with, or None for this process's own. The packaged Linux app (PyInstaller) runs with
    LD_LIBRARY_PATH pointing at its bundled libraries; a system curl that inherited it would load the bundled libssl
    instead of the one it was built for and fail before sending anything (as the browser opener did in 1.51.0, see
    engine/app.py open_browser). curl gets the library path the app was started with (LD_LIBRARY_PATH_ORIG), or none.
    1.58.0 (Discord #support, a 1.57.0 sign-in still failing with curl exit 43): curl reads http_proxy, https_proxy and
    ALL_PROXY itself when Save Garage gives it no -x. 1.57.0 cleaned the proxy it hands to -x, but a variable it had
    dropped as unusable (a blank or broken HTTPS_PROXY) still reached curl through its environment, and ALL_PROXY was
    never looked at: the same failure. Such a variable is now cleaned the same way (clean_proxy) in curl's environment,
    or left out when nothing in it is usable."""
    bad = proxy_env_problems()
    if not bad and not (sys.platform.startswith('linux') and getattr(sys, 'frozen', False)):
        return None
    e = dict(os.environ)
    if sys.platform.startswith('linux') and getattr(sys, 'frozen', False):
        orig = e.get('LD_LIBRARY_PATH_ORIG')
        if orig:
            e['LD_LIBRARY_PATH'] = orig
        else:
            e.pop('LD_LIBRARY_PATH', None)
    for n, v in bad.items():
        if v:
            e[n] = v
        else:
            e.pop(n, None)
    return e


# Windows' curl (System32, Schannel) checks a certificate's revocation and, by default, fails the whole connection when
# it can't reach the revocation server (CRL or OCSP): curl exit 35, "CRYPT_E_NO_REVOCATION_CHECK (0x80092012)" or
# "CRYPT_E_REVOCATION_OFFLINE (0x80092013)". A firewall, antivirus, proxy or a school, work or ISP network that blocks
# that server is enough (1.57.0: signin_unreachable for a user whose browser worked). --ssl-revoke-best-effort (curl
# 7.70+) keeps the certificate check and still refuses a certificate that IS revoked; it only lets the connection go on
# when the revocation server can't be asked. Never --ssl-no-revoke, never -k. macOS and Linux curl are left as they are.
REVOKE_FLAG = '--ssl-revoke-best-effort'
REVOKE_SINCE = (7, 70)
_REVOKE = {}                                    # curl path -> whether it takes REVOKE_FLAG, asked once (revoke_args)
_REVOKE_LOCK = threading.Lock()
_REVOKE_FAIL = re.compile(r'CRYPT_E_NO_REVOCATION_CHECK|CRYPT_E_REVOCATION_OFFLINE|0x8009201[23]', re.I)


def schannel():
    """Whether curl here is Windows' own (Schannel), the one that fails when a revocation server can't be reached."""
    return os.name == 'nt'


def _takes_revoke_flag(curl):
    """Whether this curl knows REVOKE_FLAG: its version (curl --version's first line) is REVOKE_SINCE or newer."""
    try:
        r = subprocess.run([curl, '--version'], capture_output=True, timeout=10, env=curl_env(), creationflags=NOWIN)
    except (subprocess.SubprocessError, OSError):
        return False
    m = re.match(rb'\s*curl ([0-9]+)\.([0-9]+)', r.stdout or b'')
    return bool(m) and (int(m.group(1)), int(m.group(2))) >= REVOKE_SINCE


def revoke_args(curl):
    """The arguments every curl Save Garage runs gets for the revocation check: [REVOKE_FLAG] on Windows when its curl
    knows it (asked once per curl, then kept), else none. An older curl gets nothing it would refuse; when it then
    fails that way, revocation_failure() tells so and the page says what to do (tls_revocation_check)."""
    if not schannel():
        return []
    with _REVOKE_LOCK:
        ok = _REVOKE.get(curl)
        if ok is None:
            ok = _REVOKE[curl] = _takes_revoke_flag(curl)
    return [REVOKE_FLAG] if ok else []


def revocation_failure(exit, text):
    """Whether a curl failure is Windows not being able to check the certificate's revocation (exit 35 with
    CRYPT_E_NO_REVOCATION_CHECK or CRYPT_E_REVOCATION_OFFLINE in its words): the error code tls_revocation_check."""
    return exit == 35 and _REVOKE_FAIL.search(str(text or '')) is not None


def revocation_error(e):
    """Whether e is a NetworkError for that (revocation_failure)."""
    return isinstance(e, NetworkError) and revocation_failure(e.exit, e.stderr)


# How every curl Save Garage runs for an answer tells its HTTP status (1.58.0, GitHub #309): from the response headers
# curl prints with ANSWER_ARGS (-D -, before the body when the body comes to standard output too), read by
# parse_response(). Never -w: a Windows curl 8.8.0 (Schannel) in mainland China refused any -w at all with exit 43
# ("-w hello" as much as "-w %{http_code}"), so every sign-in failed with signin_unreachable while the same request
# without -w was answered 201.
ANSWER_ARGS = ('-D', '-')
HEAD = re.compile(rb'HTTP/[^\r\n]*\r?\n(?:[^\r\n]+\r?\n)*\r?\n')    # a response's status line and headers
_STATUS = re.compile(rb'HTTP/[0-9.]+[ \t]+([1-5][0-9][0-9])(?![0-9])')


def parse_response(out):
    """curl's standard output from a run with ANSWER_ARGS -> (HTTP status, headers, body). curl prints each response's
    header block in turn: a proxy's answer to CONNECT ("HTTP/1.1 200 Connection established") or a 100 Continue comes
    before the real one, so the LAST block's status line and headers count; HTTP/2's status line ("HTTP/2 201") reads
    as HTTP/1.1's. headers: a dict with lower-case names. body: what follows the blocks (b'' when -o sent the body to a
    file). Status 0 when there is no status line to read."""
    status, headers, m = 0, {}, HEAD.match(out)
    while m:
        lines = m.group(0).splitlines()
        s = _STATUS.match(lines[0])
        status, headers = (int(s.group(1)) if s else 0), {}
        for line in lines[1:]:
            name, colon, value = line.partition(b':')
            if colon:
                headers[name.strip().lower().decode('latin-1')] = value.strip().decode('latin-1')
        out = out[m.end():]
        m = HEAD.match(out)
    return status, headers, out


# 1.58.0 (GitHub #309, more from the reporter): their exit 43 came only through a VPN in TUN mode, and only after the
# transfer was done: curl had printed the whole answer (and the -w text) and then failed, on closing the connection. So
# an exit 43 whose output holds a whole answer is that answer (curl_exit), and Show details says so (http_notes).
EXIT43_USED = 'curl exit 43 after a complete response, used'
_NOTES, _NOTES_LOCK = [], threading.Lock()


def note_http(what):
    """Remember something about how this run's HTTP went, for Show details (http_notes). Each said once."""
    with _NOTES_LOCK:
        if what not in _NOTES:
            _NOTES.append(what)


def http_notes():
    with _NOTES_LOCK:
        return list(_NOTES)


def complete_response(out, body_file=None):
    """Whether curl's output from a run with ANSWER_ARGS holds a whole answer: a final status line and its headers to
    their blank line, and all of the body. The body is what follows the headers on standard output, or body_file's
    contents when -o sent it to a file (os.devnull: the body was not wanted, the headers are enough). All of it: as
    long as its Content-Length says; without one, a body that parses as JSON (a chunked answer, decoded by curl), or
    none at all for a 204 or 304."""
    status, headers, body = parse_response(out)
    if not 200 <= status <= 599 or not HEAD.search(out):
        return False
    if body_file is not None:
        if os.path.normcase(str(body_file)) == os.path.normcase(os.devnull):
            return True
        try:
            with open(body_file, 'rb') as f:
                body = f.read()
        except OSError:
            return False
    length = headers.get('content-length', '').strip()
    if length:
        return length.isdigit() and int(length) == len(body)
    if not body:
        return status in (204, 304)
    try:
        json.loads(body)
    except ValueError:
        return False
    return True


def curl_exit(returncode, out, cmd=(), cwd=None):
    """curl's exit code as the callers go by: 0 for an exit 43 after a complete response (complete_response), which is
    used as it is and noted for Show details (EXIT43_USED); any other code as it is. cmd: curl's command line, whose
    -o names the body's file (none, or -o -: standard output); cwd: the folder curl ran in, for a relative -o."""
    if returncode != 43:
        return returncode
    cmd = [str(a) for a in cmd]
    where = [i for i, a in enumerate(cmd[:-1]) if a in ('-o', '--output')]
    body_file = cmd[where[-1] + 1] if where else '-'
    body_file = None if body_file == '-' else os.path.join(cwd, body_file) if cwd else body_file
    if complete_response(out, body_file):
        note_http(EXIT43_USED)
        return 0
    return returncode


# What Show details may say about curl's own words: no address, host name (but GarlicSaves'), user name or token.
_IPV4 = re.compile(r'(?<![\w.])(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?![\w.])')
_IPV6 = re.compile(r'(?<![\w:])(?=[0-9A-Fa-f:]*[0-9A-Fa-f])(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}(?:%[\w.-]+)?(?![\w:])')
# A host name is never part of a path: not after '/' nor after a single backslash (C:\Windows\System32\curl.exe
# stays, GitHub #280), but still after two or after \UNC\, where a Windows path names its server (\\server.lan\share).
_HOST = re.compile(r'(?<![\w./-])(?:(?<!\\)|(?<=\\\\)|(?<=\\UNC\\)|(?<=\\unc\\))((?:[A-Za-z0-9-]+\.)+[A-Za-z][A-Za-z0-9-]*[A-Za-z])(?![\w-])')
_USERINFO = re.compile(r'(://)[^/\s@]*@')


def scrub_net(text, secrets=()):
    """curl's words for Show details: no worker key or device code (secrets), no user name or password in an address,
    no IP address, no host name other than GarlicSaves' (a proxy's or this computer's name), the home folder as ~."""
    s = str(text)
    for t in secrets:
        if t:
            s = s.replace(t, '<token>')
    s = _USERINFO.sub(r'\1<user>@', s)
    home = os.path.expanduser('~')
    if len(home) > 3:
        s = s.replace(home, '~')
    s = _IPV4.sub('<address>', s)
    s = _IPV6.sub('<address>', s)
    s = _HOST.sub(lambda m: m.group(1) if re.fullmatch(r'(?:[\w-]+\.)*garlicsaves\.com', m.group(1), re.I) else '<host>', s)
    return s


def clean_username(v):
    """A GarlicSaves username to show on the page: text without control or formatting characters, at most 64
    characters; '' for anything that isn't text."""
    if not isinstance(v, str):
        return ''
    return ''.join(c for c in v if c == ' ' or unicodedata.category(c)[0] not in 'CZ').strip()[:64]


def web_link(v):
    """Whether v is an http or https address with a host: plain ASCII, no spaces, no user name in front of the host."""
    if not isinstance(v, str) or not 0 < len(v) <= 2048 or any(not 0x21 <= ord(c) <= 0x7e for c in v) or '\\' in v:
        return False
    try:
        u = urllib.parse.urlsplit(v)
        host = u.hostname
    except ValueError:
        return False
    return u.scheme.lower() in ('http', 'https') and bool(host) and '@' not in u.netloc


class GarlicError(Exception):
    pass


class ClockRefused(GarlicError):
    """One of Save Garage's own services (relayworker: the backup key service or the backup service for the save crypto)
    refused a request because its time was too far from the service's own clock: this computer's date and time are wrong
    (HTTP 401 from the relay). Its text is fixed words and how far off the clock is. It is noted as it is raised
    (note_clock), so a job that then fails some other way, GarlicSaves' error or a timeout, can still name the clock,
    the cause the player can fix (clock_refused_since; engine/app.py)."""


_CLOCK = {'at': None, 'error': None}
_CLOCK_LOCK = threading.Lock()


def note_clock(error):
    """Remember a ClockRefused just raised, with when (time.monotonic(): the clock that is wrong doesn't move it)."""
    with _CLOCK_LOCK:
        _CLOCK['at'], _CLOCK['error'] = time.monotonic(), error
    return error


def clock_refused_since(t0):
    """The latest ClockRefused noted at or after t0 (a time.monotonic() value), or None."""
    with _CLOCK_LOCK:
        return _CLOCK['error'] if _CLOCK['at'] is not None and _CLOCK['at'] >= t0 else None


class NotSignedIn(GarlicError):
    """No worker key: Save Garage isn't signed in to GarlicSaves (and no development key is set)."""

    def __init__(self):
        super().__init__('not signed in to GarlicSaves')


class SignInError(GarlicError):
    """Why a sign-in stopped. code: unreachable (no answer from GarlicSaves), rate_limited (HTTP 429 to the first
    request), unavailable (a 5xx), expired (the code ran out first, or GarlicSaves said so), refused (GarlicSaves turned
    the sign-in down), tls_revocation_check (Windows couldn't check GarlicSaves' certificate's revocation: curl exit 35,
    revocation_failure), bad_link (a sign-in link that isn't an http or https address), bad_answer (an answer Save Garage
    doesn't understand) or cancelled. status: the HTTP status of the answer it stopped at, if any. Its text is these two
    only, never GarlicSaves' words, which could quote a key. detail: for unreachable and tls_revocation_check, what
    curl did (Garlic.diagnose: its exit code and scrubbed words, which curl, whether a proxy was used), for Show
    details; never in the text."""

    def __init__(self, code, status=None, detail=None):
        self.code, self.status, self.detail = code, status, detail
        super().__init__('GarlicSaves sign-in: %s%s' % (code, ' (HTTP %d)' % status if status is not None else ''))


class GarlicRefused(GarlicError):
    """GarlicSaves answered and turned the request down; `reason` says why. Its text holds the HTTP status and the wait
    only, never the server's own words, which can quote what was sent."""
    reason = what = None

    def __init__(self, status, retry_after=None):
        self.status, self.retry_after = status, retry_after
        wait = ', retry after %d s' % retry_after if retry_after is not None else ''
        super().__init__('GarlicSaves %s (HTTP %d%s)' % (self.what, status, wait))


class RateLimited(GarlicRefused):
    """HTTP 429: the worker key sent more jobs in the last minute than GarlicSaves takes from one key. retry_after is the
    wait it asked for, in seconds, or None when it gave none."""
    reason, what = 'rate_limited', 'is limiting requests'


class KeyDisabled(GarlicRefused):
    """HTTP 401, or a 403 from GarlicSaves' API: the worker key isn't accepted (the sign-in was turned off or has
    expired) or this kind of job is turned off for it."""
    reason, what = 'key_disabled', 'turned the request down for this worker key'


class BadRequest(GarlicRefused):
    """HTTP 400: GarlicSaves found a value in the request invalid."""
    reason, what = 'bad_request', 'called the request invalid'


class Unavailable(GarlicError):
    """HTTP 5xx: GarlicSaves, or Cloudflare in front of it, couldn't take the request (down or overloaded). Not a
    refusal: nothing is wrong with the request or the key. Its text is the HTTP status only, never the server's words."""

    def __init__(self, status):
        self.status = status
        super().__init__('GarlicSaves is unavailable (HTTP %d)' % status)


class JobFailed(GarlicError):
    """The job ran and its worker ended it as failed (GarlicSaves' status 'failed', e.g. 'No saves could be decrypted' for
    one Autosave of a download whose five manual saves decrypted fine). Nothing is wrong with the request, the key or
    the connection, so it is about this one file: a download leaves that slot out and goes on (app.load_slot). Its text
    is the worker's own error message."""


class JobTimedOut(GarlicError):
    """GarlicSaves accepted a save job but did not finish within the polling budget."""


class BadResult(GarlicError):
    """A save job finished, but what came back isn't what the job makes (not a ZIP, not one save image, an empty
    archive), or the caller's own check of it (FailoverGarlic's check) turned it down. About the service that made it,
    not the save: FailoverGarlic has the other service do the job."""


class ResultRefused(BadResult):
    """FailoverGarlic's check (the caller's) turned down what a service sent back: service is 'garlic' or 'backup',
    error is what the check raised (for a decrypt, Save Garage's damaged-copy check: app.DamagedCopy). The reason the
    other service is asked, in FailoverGarlic's notify."""

    def __init__(self, service, error):
        super().__init__('%s: its result was refused (%s)' % (service, type(error).__name__))
        self.service, self.error = service, error


class QueueWaitOver(JobTimedOut):
    """GitHub #253: a request waited in GarlicSaves' queue for as long as the user lets Save Garage wait (Garlic.queue_wait,
    the queue-wait setting) and GarlicSaves still hadn't done it. A JobTimedOut, so the backup can still take the job
    (FailoverGarlic.RETRYABLE); engine/app.py ends a job with garlic_queue_cap for it. Its text is the wait only."""

    def __init__(self, seconds):
        self.seconds = seconds
        super().__init__("waited %d min in GarlicSaves' queue, the most Save Garage is set to wait" % max(1, round(seconds / 60)))


class QueueBusy(GarlicError):
    """A save job waited long enough in GarlicSaves' queue (or its queue is long, or GarlicSaves stopped answering for a
    moment) to have the backup try it too. Never raised: FailoverGarlic's notify gets it as the reason the fallback
    stepped in early."""


class Cancelled(Exception):
    """The user cancelled the job (Garlic.stop was set) while a save job was being waited for. Not a GarlicError, so
    nothing that handles GarlicSaves' own errors turns it into one; engine/app.py ends the job as cancelled."""


class NetworkError(GarlicError):
    """No answer from GarlicSaves at all: curl failed (no connection, a timeout with nothing received, a DNS or proxy
    failure). Its text starts with 'network: ' and never holds the worker key. exit: curl's exit code, None when curl
    didn't run or didn't end (timeout); stderr: curl's own words, the key taken out."""

    def __init__(self, text, exit=None, stderr=''):
        super().__init__(text)
        self.exit, self.stderr = exit, stderr


class LocalFileError(FileNotFoundError):
    """curl couldn't read the save it was to send (exit 26) or write the answer it got (exit 23): a file or folder on this
    computer, not GarlicSaves or the connection (1.57.0: these were NetworkErrors, so a missing folder or a path Windows
    couldn't open ended as "can't reach GarlicSaves", and was taken for an outage). Not a GarlicError: nothing retries it
    or sends it to the backup, which would only meet the same file. An OSError with the file's name (filename), so
    engine/app.py's path_fail names the folder; exit: curl's exit code; writing: whether curl was writing it (exit 23, which
    a full drive gives too)."""

    def __init__(self, exit, path, stderr=''):
        what = 'write' if exit == 23 else 'read'
        super().__init__(errno.ENOENT, "curl couldn't %s a file on this computer (curl exit %d)" % (what, exit), path)
        self.exit, self.stderr, self.writing = exit, stderr, exit == 23


LOCAL_FILE_EXITS = (23, 26)    # curl: write error (-o), read error (-F, --data-binary @): the local file it was given
# Windows' curl may be built without Unicode file names, and a folder past MAX_PATH can't be opened by it either: on
# Windows the file curl reads or writes is given by its name only, with its folder as curl's current folder (curl_file).
CURL_RELATIVE = os.name == 'nt' and not curlshim.wanted()
CWD_MAX = 258                  # the longest current folder Windows sets for a program (MAX_PATH less the closing \ and NUL)


def curl_file(path, cwd=None):
    """(the name to give curl for path, the current folder to run it in, or None): on Windows (CURL_RELATIVE) the file's
    path from its folder (or from cwd, curl's current folder already), when that is plain ASCII with nothing curl's -F
    reads as a separator, and the folder short enough; else path as it is, and None."""
    path = os.fspath(path)
    if not CURL_RELATIVE:
        return path, None
    full = os.path.abspath(winpath.strip(path))
    folder = cwd or os.path.dirname(full)
    try:
        name = os.path.relpath(full, folder)
    except ValueError:                          # another drive
        return path, None
    if not folder or name in ('', '.') or len(folder) > CWD_MAX or not all(32 < ord(c) < 127 for c in name) \
            or any(c in name for c in ';,"'):
        return path, None
    return name, folder


DOWN_TRIES = 4      # tries in a row of a job's request (_submit), status check (_wait) or result download (_result) that may
                    # get a 5xx, or no answer at all, before Unavailable or NetworkError ends it


def retry_after(value):
    """The seconds a Retry-After header asks for (its number-of-seconds form), or None."""
    v = (value or '').strip()
    return int(v) if re.fullmatch(r'[0-9]{1,7}', v) else None


def _json_object(body):
    try:
        return isinstance(json.loads(body), dict)
    except ValueError:
        return False


def _word(ans):
    """A device answer's "error", else its "status", lower-case ('' when it has neither), to compare with the words
    above. Only compared, never shown."""
    for k in ('error', 'status'):
        v = ans.get(k) if isinstance(ans, dict) else None
        if isinstance(v, str) and v.strip():
            return v.strip().lower()[:64]
    return ''


def _seconds(ans, key, low, high, default):
    """A number of seconds from a device answer: `default` when it is missing or null, None when it isn't a number from
    low to high."""
    v = ans.get(key)
    if v is None:
        return float(default)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or not low <= v <= high:
        return None
    return float(v)


def _credentials(ans, status):
    """What an authorised sign-in gives: the worker key, the installation ID and the username, checked."""
    key, inst = ans.get('worker_key'), ans.get('installation_id')
    if isinstance(inst, int) and not isinstance(inst, bool) and inst >= 0:
        inst = str(inst)
    if not valid_key(key) or not isinstance(inst, str) or not INSTALL_RE.fullmatch(inst):
        raise SignInError('bad_answer', status)
    return {'worker_key': key, 'installation_id': inst, 'username': clean_username(ans.get('username'))}


class Derivation:
    """One transfer-key derivation as the transfer code sees it: when it started, how many requests went to GarlicSaves
    and what became of each, and whether it answered and after how long, or gave up and why. Timings, counts and reasons
    only, never a key, a client or server value, the worker key or an account ID, so its summary can go in a job's details."""

    def __init__(self):
        self._lock = threading.Lock()
        self.started = time.monotonic()
        self.requests = 0
        self.statuses = {}                      # request number -> the last thing seen of it (Garlic.derive's on_status)
        self.retry_after = None                 # the wait GarlicSaves asked for when it rate limited a request, in seconds
        self.held_for = None                    # seconds the relay was to hold it without asking (OracleRelay's pause)
        self.by_local = False                   # the local worker served this derivation (key failover)
        self.by_first = False                   # ... as the user's own worker, asked before GarlicSaves (1.56.0)
        self.local_name = None                  # who that was: 'the Save Garage relay' or 'the local worker' (its SERVICE)
        self.limited_at = None                  # when it did, a time.monotonic() value
        self.answered = None                    # True: answered, False: gave up, None: still waiting
        self.seconds = None                     # from the start until it answered or gave up
        self.reported = False                   # a job has already said it got no answer, so its end isn't logged again
        self.position = self.eta = None         # where its queued job stands, when GarlicSaves says (Garlic.derive's on_queue)

    def queue(self, n, position, eta):
        """Garlic.derive's on_queue: where request n's queued job stands, when GarlicSaves says."""
        with self._lock:
            self.position, self.eta = position, eta

    LIVE = ('running', 'queued', 'rate_limited', 'held')    # what a waiting derivation reads as, the first one seen

    def live(self):
        """While it is still waiting for GarlicSaves (GitHub #253, for the page's waiting state): {'status' (running,
        queued, rate_limited or held), 'started' (a time.monotonic() value), 'position', 'eta'}, or None once it has
        ended, when a fallback served it, or while none of its requests has an answer yet."""
        with self._lock:
            if self.answered is not None or self.by_local:
                return None
            seen = set(self.statuses.values())
            status = next((x for x in self.LIVE if x in seen), None)
            if status is None:
                return None
            return {'status': status, 'started': self.started, 'position': self.position, 'eta': self.eta}

    def sent(self):
        with self._lock:
            self.requests += 1

    def saw(self, n, status, retry_after=None):
        """What became of request n: Garlic.derive's on_status."""
        with self._lock:
            self.statuses[n] = status
            if status == 'rate_limited':
                self.retry_after, self.limited_at = retry_after, time.monotonic()
            elif status == 'held':
                self.held_for = retry_after
            elif status in ('local', 'first'):
                self.by_local = True
                self.by_first = self.by_first or status == 'first'
                if isinstance(retry_after, str):
                    self.local_name = retry_after

    # why a derivation gave no keys, from what its requests got, the first that applies: a refusal, a worker that took
    # the request and didn't finish it, a worker that failed it, requests nobody took, requests that got no answer, and
    # none sent at all, the relay holding it while GarlicSaves was too busy (OracleRelay's pause)
    WHY = (('key_disabled', 'key_disabled'), ('rate_limited', 'rate_limited'), ('bad_request', 'bad_request'),
           ('running', 'worker_slow'), ('failed', 'worker_failed'), ('queued', 'no_worker'), ('network', 'network'),
           ('held', 'held'))

    def reason(self, wait=None):
        """Why it gave the transfer code no keys: None when it answered (within `wait` seconds when that is given) or
        while nothing is known yet, 'late' when it answered after `wait`, else rate_limited, key_disabled, bad_request,
        worker_slow, worker_failed, no_worker, network or held (see WHY)."""
        with self._lock:
            return self._reason(wait)

    def _reason(self, wait=None):
        if self.answered:
            return 'late' if wait is not None and self.seconds >= wait else None
        seen = set(self.statuses.values())
        return next((why for status, why in self.WHY if status in seen), None)

    def limit_left(self, default):
        """Seconds until the rate limit GarlicSaves announced for it is over (`default` seconds from the refusal when it
        gave no Retry-After), or None when it wasn't rate limited."""
        with self._lock:
            if self.limited_at is None:
                return None
            wait = self.retry_after if self.retry_after is not None else default
            return max(0.0, self.limited_at + wait - time.monotonic())

    def end(self, answered):
        """Record how it ended. Returns False when a job has already reported it as unanswered."""
        with self._lock:
            if self.answered is None:
                self.answered, self.seconds = bool(answered), time.monotonic() - self.started
            return not self.reported

    def late(self, wait):
        """Whether it gave no keys within `wait` seconds: it gave up, is still waiting, or answered after that."""
        with self._lock:
            return self.answered is not True or self.seconds >= wait

    def report_unanswered(self):
        """For a job that stopped waiting: the summary if it is still waiting (marked as reported), else None."""
        with self._lock:
            if self.answered is not None or self.reported:
                return None
            self.reported = True
            return self._summary()

    def summary(self, wait=None):
        """One line for the details: its timing, its requests and, when it gave no keys, why. `wait` is how long the
        transfer code waits for keys, so an answer after it reads as too late."""
        with self._lock:
            return self._summary(wait)

    def _summary(self, wait=None):
        def count(k):
            return '%d request%s' % (k, '' if k == 1 else 's')
        n = count(self.requests)
        secs = self.seconds if self.seconds is not None else time.monotonic() - self.started
        if self.by_local and self.answered:
            if self.by_first:
                return 'Key service: your PS5 answered in %.1f s (asked first)' % secs
            if self.local_name == 'the Save Garage relay':
                return 'Key service: Save Garage\'s backup key service answered in %.1f s (GarlicSaves was busy or unreachable)' % secs
            if self.local_name and 'pool' in self.local_name:     # a volunteer console in the Save Garage pool
                return 'Key service: a community console in the Save Garage pool answered in %.1f s (GarlicSaves was busy or unreachable)' % secs
            return 'Key service: your PS5 answered in %.1f s (GarlicSaves was busy)' % secs
        why = self._reason(wait)
        if self.answered:
            return 'Key service: %s %.1f s (%s)' % ('answered too late, after' if why == 'late' else 'answered in', secs, n)
        if why == 'rate_limited':
            return 'Key service: rate limited by GarlicSaves (%s)' % (
                'retry after %d s' % self.retry_after if self.retry_after is not None else 'no retry time given')
        if why == 'key_disabled':
            return 'Key service: refused (key requests turned off for this key)'
        if why == 'bad_request':
            return 'Key service: refused (GarlicSaves called the request invalid)'
        if why == 'no_worker':
            q = sum(1 for s in self.statuses.values() if s == 'queued')
            return 'Key service: no worker free after %d s (%s queued)' % (round(secs), count(q) if q == self.requests else '%d of %s' % (q, n))
        if why == 'worker_slow':
            return 'Key service: worker took too long (running after %d s, %s)' % (round(secs), n)
        if why == 'worker_failed':
            return 'Key service: worker failed (no keys after %d s, %s)' % (round(secs), n)
        if why == 'network':
            return 'Key service: could not reach GarlicSaves (no keys after %d s, %s)' % (round(secs), n)
        if why == 'held':
            return ('Key service: not asked, GarlicSaves was too busy for the last tries (Save Garage pauses its key '
                    'requests for %d s)' % (self.held_for or 0))
        return 'Key service: no answer after %d s (%s)' % (round(secs), n)


class Derivations:
    """The latest derivations, oldest first, for a job that needs to know whether the key service let it down."""

    def __init__(self, keep=50):
        self._lock = threading.Lock(); self._items = []; self.keep = keep

    def start(self):
        d = Derivation()
        with self._lock:
            self._items.append(d)
            del self._items[:-self.keep]
        return d

    def since(self, t):
        """The derivations started at or after t, a time.monotonic() value."""
        with self._lock:
            return [d for d in self._items if d.started >= t]


class Health:
    """How GarlicSaves has been answering this installation lately, measured on Save Garage's own requests only (nothing
    is sent to find out): the newest set of transfer keys and the newest decrypt, encrypt or re-sign job. For the status
    pill, so a player can see when GarlicSaves is slow or busy, which isn't Save Garage's doing. Timings only."""
    WINDOW = 900                # seconds an observation counts for
    KEYS_SLOW = 10              # keys that took this many seconds or more: slow (the transfer code waits 30 s for them)
    JOB_SLOW, JOB_BUSY = 60, 180    # a job that waited in GarlicSaves' queue this many seconds: slow, busy
    ORDER = ('ok', 'slow', 'busy')

    def __init__(self, clock=time.monotonic):
        self._lock = threading.Lock(); self._clock = clock; self._newest = {}

    def _note(self, kind, state, seconds):
        with self._lock:
            self._newest[kind] = (self._clock(), state, float(seconds))

    def keys(self, seconds, in_time):
        """A derivation that ended after `seconds`: with keys in time for the transfer code, or not (too late, no worker
        free, no answer)."""
        self._note('keys', 'busy' if not in_time else 'slow' if seconds >= self.KEYS_SLOW else 'ok', seconds)

    def job(self, queued, left_queue=True):
        """A decrypt, encrypt or re-sign job that left GarlicSaves' queue after `queued` seconds, or (left_queue False)
        one given up after that long while still queued or while GarlicSaves didn't answer."""
        state = 'busy' if not left_queue or queued >= self.JOB_BUSY else 'slow' if queued >= self.JOB_SLOW else 'ok'
        self._note('job', state, queued)

    def recent(self, kind):
        """The newest observation of one kind ('keys' or 'job'): {'state', 'seconds', 'ago'}, or None (none within WINDOW)."""
        now = self._clock()
        with self._lock:
            got = self._newest.get(kind)
        if not got or now - got[0] > self.WINDOW:
            return None
        return {'state': got[1], 'seconds': int(round(got[2])), 'ago': int(now - got[0])}

    def state(self):
        """The worst of the newest observations within WINDOW: {'state': 'ok', 'slow' or 'busy', 'kind': 'keys' or
        'job', 'seconds': how long it took, 'ago': seconds since}, or None when there is none."""
        now = self._clock()
        with self._lock:
            seen = [(self.ORDER.index(st), k, s, now - t) for k, (t, st, s) in self._newest.items() if now - t <= self.WINDOW]
        if not seen:
            return None
        rank, kind, secs, ago = max(seen)
        return {'state': self.ORDER[rank], 'kind': kind, 'seconds': int(round(secs)), 'ago': int(ago)}


class LimitStore:
    """GarlicSaves' rate limit and Save Garage's pauses for it, kept in a file in the data folder (1.56.0), so a restart
    doesn't forget them and ask GarlicSaves again at once: on 30 Nov GarlicSaves asked for an hour (Retry-After 3600,
    issue #49), and a restart of Save Garage asked again straight away. Each is kept as the wall-clock time it ends:
      limited     a rate limit GarlicSaves announced (Garlic.limited_until)
      queueBusy   the backup goes first after a long queue or an outage (Garlic.queue_busy_until)
      relayPause  the key relay asks GarlicSaves nothing after it was too busy twice in a row (OracleRelay.PAUSE)
    Read back, each is cut to at most MAX seconds from now (each one's own longest span), so a wrong clock, or one set
    back, can never keep Save Garage from GarlicSaves for longer than GarlicSaves itself could ask. Only times are kept:
    nothing about the user, the sign-in or a save. A file that can't be read or written is the same as none."""
    MAX = {'limited': 3600, 'queueBusy': 600, 'relayPause': 30}     # relayPause: OracleRelay.PAUSE

    def __init__(self, path, wall=time.time, mono=time.monotonic):
        self.path = Path(path)
        self.wall, self.mono = wall, mono
        self._lock = threading.Lock()

    def _read(self):
        """{name: wall-clock end} from the file, the known names with a number only."""
        try:
            got = json.loads(self.path.read_text('utf-8'))
        except (OSError, ValueError):
            return {}
        if not isinstance(got, dict):
            return {}
        return {k: float(v) for k, v in got.items() if k in self.MAX and not isinstance(v, bool)
                and isinstance(v, (int, float)) and math.isfinite(v)}

    def load(self):
        """{name: time.monotonic() it ends} for each one still on, at most MAX[name] seconds from now."""
        with self._lock:
            kept = self._read()
        now_w, now_m, out = self.wall(), self.mono(), {}
        for k, end in kept.items():
            left = min(end - now_w, self.MAX[k])
            if left > 0:
                out[k] = now_m + left
        return out

    def put(self, name, until):
        """Keep that `name` is on until `until` (a time.monotonic() value), or forget it when that has passed. False
        when the file couldn't be written."""
        if name not in self.MAX:
            raise KeyError(name)
        with self._lock:
            kept = self._read()
            now_w = self.wall()
            kept = {k: v for k, v in kept.items() if v > now_w}            # the ones over are left out
            left = until - self.mono()
            if left > 0:
                kept[name] = round(now_w + min(left, self.MAX[name]), 1)
            else:
                kept.pop(name, None)
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                tmp = self.path.with_name(self.path.name + '.tmp')
                fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(fd, 'w', encoding='utf-8') as fh:
                    fh.write(json.dumps(kept, sort_keys=True))
                os.replace(tmp, self.path)
                return True
            except OSError:
                return False


class Garlic:
    SAVE_JOB_TIMEOUT = 20 * 60      # seconds to wait for an accepted decrypt, encrypt or resign job
    QUEUE_BACKOFF = 120             # seconds to prefer the backup after observing a backed-up save queue
    # seconds to prefer the backup after GarlicSaves gave no answer or a 5xx and the backup did the job
    # (1.53.0: GarlicSaves was down for about an hour; each save waited for it to fail again before the backup started).
    # GarlicSaves still gets each job too after FailoverGarlic.PRIMARY_DELAY, and one it takes ends this at once.
    OUTAGE_BACKOFF = 600
    # GitHub #253, waiting in GarlicSaves' queue: how long a request may wait there for its turn, in seconds. 0: off, the
    # waits before 1.57.0 (a save job SAVE_JOB_TIMEOUT, a set of transfer keys DERIVE_LIMIT, a 429 ends it); None: no
    # limit. engine/app.py sets it from config.json "queueWait" (on, 30 minutes, unless the user changes it). While it is
    # on, a request holds its place: the same job is checked until it is done, never sent again, so it never goes to the
    # back of the queue. A 429 (GarlicSaves asking to slow down) is waited out for as long as its Retry-After asks before
    # the next request, and a 503 while a job is queued is GarlicSaves being busy, not down. A refusal (400, 401/403) and
    # no answer at all still end it as before.
    queue_wait = 0
    HOLD_DOWN = (5, 10, 20, 30)     # seconds between status checks of a held job after a 503 (busy), the last one on and on

    def holds(self):
        """Whether requests wait in GarlicSaves' queue (queue_wait on)."""
        return self.queue_wait != 0

    def hold_limit(self):
        """Seconds a request may wait in GarlicSaves' queue: math.inf for no limit, 0 when waiting is off."""
        return math.inf if self.queue_wait is None else max(0.0, float(self.queue_wait))

    def __init__(self, server=None, key=None, proxy=None, install_id=None):
        self.server = (server or DEFAULT_SERVER).rstrip('/')
        self.key = key or None                  # the worker key: from the sign-in (engine/app.py), None while signed out
        # the installation ID GarlicSaves gave at sign-in, sent as INSTALL_HEADER beside the key when there is one (safe
        # today, not required). None, or when it isn't a value GarlicSaves could have given (INSTALL_RE), so none goes out.
        self.install_id = install_id if (install_id and INSTALL_RE.fullmatch(install_id)) else None
        # the proxy: config.json's "proxy" (engine/app.py), else the one the environment sets for the server's scheme.
        # Either way it is cleaned (clean_proxy) before it can reach curl's -x: a proxy curl can't use (an empty host,
        # whitespace or a control character) is dropped rather than handed over as a bad argument (curl exit 43/5).
        if proxy is None:
            proxy, self.proxy_from = self.detect_proxy(self.server, with_source=True)
        else:
            proxy = clean_proxy(proxy)
            self.proxy_from = 'config.json' if proxy else None
        self.proxy = proxy
        self.user_agent = USER_AGENT            # engine/app.py puts the version in (user_agent())
        self._curl_version = None               # curl --version's first line, read once when a sign-in got no answer
        self.tls_revocation = False             # the latest reachable() failed on Windows' revocation check (revocation_failure)
        # on Windows the curl Windows ships: a curl.exe in the current folder, which Windows would look in first, must never run
        self.curl = (os.path.join(os.environ.get('SystemRoot') or r'C:\Windows', 'System32', 'curl.exe') if os.name == 'nt'
                     else shutil.which('curl') or 'curl')
        self.limited_until = 0.0                # time.monotonic() until which GarlicSaves said it is limiting requests
        self.queue_busy_until = 0.0             # time.monotonic() until which the backup goes first (a job stayed queued)
        self._queue_lock = threading.Lock()     # queue_busy_until is shared by every job that uses this sign-in
        self.stop = None                        # a threading.Event that cancels a wait for a save job (engine/app.py CANCEL)
        self.refused_key = None                 # the key GarlicSaves turned down in its latest answer (KeyDisabled)
        self.health = Health()                  # how it has been answering lately, from these requests' timings
        self.limits = None                      # a LimitStore once keep_limits() is called (engine/app.py: the data folder)
        # The Save Garage line (engine/saveline.py, off by default): when set and on, a save job waits for its turn there
        # before it is sent here, and says how it went. line_lane: 'normal', 'quick' for a short check (never behind big
        # jobs), or 'low' for a bulk task. None: as before.
        self.line = None
        self.line_lane = 'normal'

    def keep_limits(self, store):
        """Keep the rate limit and the backup-first span in store (a LimitStore) from now on, and take up the ones it
        holds from before a restart (1.56.0)."""
        self.limits = store
        got = store.load()
        self.limited_until = max(self.limited_until, got.get('limited', 0.0))
        with self._queue_lock:
            self.queue_busy_until = max(self.queue_busy_until, got.get('queueBusy', 0.0))
        return got

    def _keep(self, name, until):
        """Write a limit or span that just changed to the LimitStore, when there is one. Never raises."""
        store = self.limits
        if store is not None:
            try:
                store.put(name, until)
            except Exception:
                pass

    def set_signin(self, key, install_id=None):
        """Use this worker key, and the installation ID GarlicSaves gave with it, from now on. The two are set together
        so the installation header (INSTALL_HEADER) a request carries always belongs to the key it carries: a key with no
        installation id (a development key, or a sign-in from before installation ids) sends none, exactly as before."""
        self.key = key or None
        self.install_id = install_id if (self.key and install_id and INSTALL_RE.fullmatch(install_id)) else None

    def _note_limit(self, wait):
        """Record that GarlicSaves answered 429: it is limiting this sign-in's requests until limited_until (its
        Retry-After `wait` in seconds, or RATE_WINDOW when it gave none), kept across a restart (LimitStore)."""
        self.limited_until = time.monotonic() + (RATE_WINDOW if wait is None else wait)
        self._keep('limited', self.limited_until)

    @staticmethod
    def detect_proxy(server=DEFAULT_SERVER, with_source=False):
        """The proxy the environment sets for the server's scheme, as curl picks it: https_proxy (or HTTPS_PROXY) for an
        https:// server, http_proxy for an http:// one. Before 1.56.0 an https:// server fell back to http_proxy, which
        curl itself never uses for HTTPS: with only http_proxy set (to a proxy that is off, or one that can't do HTTPS),
        Save Garage went to the proxy while curl in a terminal went straight to GarlicSaves (GitHub #190). curl still
        honours NO_PROXY for a proxy given with -x. with_source: (proxy, the variable's name or None)."""
        scheme = 'http' if str(server).lower().startswith('http://') else 'https'
        v = clean_proxy(urllib.request.getproxies().get(scheme) or '')
        if v and '://' not in v:
            v = 'http://' + v
        src = next((n for n in (scheme + '_proxy', scheme.upper() + '_PROXY') if os.environ.get(n)), scheme + '_proxy') if v else None
        return (v, src) if with_source else v

    def _curl(self, args, timeout=320, key=True, data=None, stall=None, cwd=None):
        """Run curl. Returns (HTTP status, headers, body), the headers a dict with lower-case names. curl prints each
        response's headers (-D -; a proxy's CONNECT answer or a 100 Continue comes before the real one), then the body
        unless -o sends it to a file; the status is the last header block's (parse_response; never -w, GitHub #309).
        Without -f an HTTP error comes back like any other answer.
        The worker key (sent unless key is False: the sign-in's own requests) and a request body (data) go to curl on its
        standard input (-K -), never on its command line, which other users of the computer can read; -q keeps a
        ~/.curlrc out. Without a key NotSignedIn is raised before anything is sent. A curl failure raises
        NetworkError('network: ...'). stall: seconds with no byte moving before curl gives up (save jobs), with a
        CONNECT_TIMEOUT to connect. cwd: the folder curl runs in (curl_file), given only when there is one."""
        conf, k = [], None
        if key:
            k = self.key
            if not valid_key(k):
                raise NotSignedIn()
            conf.append('header = "X-Worker-Key: %s"' % k)
            if self.install_id:                 # beside the key, so GarlicSaves can tell this install apart (INSTALL_HEADER)
                conf.append('header = "%s: %s"' % (INSTALL_HEADER, self.install_id))
        if data is not None:
            conf.append('data-raw = "%s"' % data.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n'))
        cmd = [self.curl, '-q', '-sS'] + revoke_args(self.curl) + ['-m', str(timeout if stall else timeout - 10)] + list(
               ANSWER_ARGS) + ['-K', '-', '-A', self.user_agent]
        if stall:
            cmd += ['--connect-timeout', str(min(self.CONNECT_TIMEOUT, timeout)), '--speed-limit', '1', '--speed-time', str(int(stall))]
        if self.proxy:
            cmd += ['-x', self.proxy]
        cmd += args
        try:
            r = subprocess.run(cmd, input=''.join(c + '\n' for c in conf).encode('utf-8'), capture_output=True,
                               timeout=timeout + 5, env=curl_env(), creationflags=NOWIN, **({'cwd': cwd} if cwd else {}))
        except subprocess.TimeoutExpired:
            raise NetworkError('network: no answer in %g s' % timeout, stderr='no answer in %g s' % timeout) from None
        rc = curl_exit(r.returncode, r.stdout, cmd, cwd)
        if rc != 0:
            err = r.stderr.decode('utf-8', 'replace').strip()
            err = (err.replace(k, '<worker key>') if k else err)[:400]
            raise NetworkError('network: ' + err[:200], rc, err)
        return parse_response(r.stdout)

    def _refusal(self, status, headers, body):
        """Raise the GarlicRefused an answer stands for: RateLimited (429, which also starts limited()), KeyDisabled (401,
        or a 403 from GarlicSaves' API, which answers in JSON; a Cloudflare 403 page isn't about the key; it also marks
        the key refused()) or BadRequest (400). Any other answer returns; a 2xx clears refused()."""
        if status == 429:
            wait = retry_after(headers.get('retry-after'))
            self._note_limit(wait)
            raise RateLimited(status, wait)
        if status == 401 or status == 403 and _json_object(body):
            self.refused_key = self.key
            raise KeyDisabled(status)
        if status == 400:
            raise BadRequest(status)
        if 200 <= status < 300:
            self.refused_key = None

    def limited(self):
        """Whether a rate limit GarlicSaves announced is still on."""
        return time.monotonic() < self.limited_until

    def limit_left(self):
        """Whole seconds until that rate limit is over (at least 1), or 0 when none is on."""
        left = self.limited_until - time.monotonic()
        return max(1, int(left + 0.999)) if left > 0 else 0

    def refused(self):
        """Whether GarlicSaves turned down the worker key in use (HTTP 401, or a 403 from its API) in its latest answer
        to a request that carried it: the sign-in was turned off or has expired, or that job is turned off for it."""
        return self.key is not None and self.refused_key == self.key

    def _json(self, args, **kw):
        status, headers, body = self._curl(args, **kw)
        self._refusal(status, headers, body)
        if 500 <= status <= 599:
            raise Unavailable(status)
        try:
            return json.loads(body)
        except ValueError:                      # only the status and type: a page from a proxy can quote this computer's address
            raise GarlicError('bad response: HTTP %d, %s' % (status, headers.get('content-type', 'no content type')[:40]))

    def reachable(self):
        """Whether GarlicSaves answers at all, for key_service_check and backend_reachable: a direct GET of its home
        page, with no worker key, no job and no key request. True when it answers 200, and also when it answers 429: a
        429 means GarlicSaves is up but busy (it is applying backpressure to drain its queue), not down, so it must never
        read as unreachable. A 429 here is recorded as the rate limit GarlicSaves announced (_note_limit, honouring its
        Retry-After), so the key service then reads busy with the wait left, not unreachable. Any other answer, or none
        at all (no connection, a timeout, a 5xx), is not reachable. tls_revocation: whether this probe failed because
        Windows couldn't check the certificate's revocation (revocation_failure), so the page can say tls_revocation_check."""
        self.tls_revocation = False
        try:
            cmd = [self.curl, '-q', '-sS'] + revoke_args(self.curl) + ['-m', '10', '-o', os.devnull] + list(
                   ANSWER_ARGS) + ['-A', self.user_agent]
            if self.proxy:
                cmd += ['-x', self.proxy]
            cmd += [self.server + '/']
            r = subprocess.run(cmd, capture_output=True, timeout=15, env=curl_env(), creationflags=NOWIN)
        except Exception:
            return False
        if curl_exit(r.returncode, r.stdout, cmd) != 0:
            self.tls_revocation = revocation_failure(r.returncode, (r.stderr or b'').decode('utf-8', 'replace'))
            return False
        status, headers, _body = parse_response(r.stdout)
        if status == 429:
            self._note_limit(retry_after(headers.get('retry-after')))
            return True
        return status == 200

    # How often a job's status is checked: every 1.5 s at first, then less often the longer it has waited in the queue,
    # since a long wait means a long queue at GarlicSaves, where every check is one more request to answer. At most every
    # 5 s. Once a worker has the job (running) it is checked every RUNNING_EVERY seconds whatever it waited: an encrypt
    # takes seconds on a worker, so a slow check there only adds to the wait (1.51.0: up to 5 s more).
    CHECK_EVERY = ((30, 1.5), (120, 3.0), (None, 5.0))     # (while it has waited less than so many seconds, check every)
    RUNNING_EVERY = 1.5
    # How long one request of a save job may take (1.51.0; before, a status check could hang for 60 s and sending a save
    # for 310 s, four times each, before the backup was asked). A request that moves no byte for STALL_TIME seconds is
    # given up (curl --speed-limit/--speed-time), so a slow upload of a big save still goes through, a hung one doesn't.
    # 1.53.0 (speed): a status check gets 10 s (it answers in well under one; 20 before) and a request moving nothing is
    # given up after 15 s (30 before), so a GarlicSaves that hangs hands the job to the backup sooner.
    CONNECT_TIMEOUT = 10        # seconds to connect
    POLL_TIMEOUT = 10           # seconds for a status check in all
    SEND_TIMEOUT = 320          # seconds for sending a save (the job's request) or downloading a result in all
    STALL_TIME = 15             # seconds with nothing moving before a request is given up
    DOWN_WAITS = (3, 6, 9)      # seconds between the tries after a 5xx or no answer (DOWN_TRIES tries in all)

    def check_every(self, waited, running=False):
        """Seconds until the next status check of a job that has waited `waited` seconds (CHECK_EVERY), or RUNNING_EVERY
        once a worker has it."""
        if running:
            return self.RUNNING_EVERY
        return next(every for until, every in self.CHECK_EVERY if until is None or waited < until)

    def queue_busy(self):
        """Whether recent save jobs suggest asking the backup first, while this sign-in is usable."""
        with self._queue_lock:
            until = self.queue_busy_until
        return valid_key(self.key) and not self.refused() and time.monotonic() < until

    def set_queue_busy(self, busy, seconds=None):
        """Prefer the backup for QUEUE_BACKOFF seconds from now (a job stayed queued and the backup did it; `seconds`
        for another span, OUTAGE_BACKOFF after GarlicSaves didn't answer), or not."""
        with self._queue_lock:
            self.queue_busy_until = time.monotonic() + (self.QUEUE_BACKOFF if seconds is None else seconds) if busy else 0.0
            until = self.queue_busy_until
        self._keep('queueBusy', until)

    def _stopped(self, stop=None):
        """Raise Cancelled when the user cancelled (self.stop) or this one job was called off (stop: FailoverGarlic's
        race, once the other service's result is used)."""
        for ev in (self.stop, stop):
            if ev is not None and ev.is_set():
                raise Cancelled()

    def _pause(self, seconds, stop=None):
        """Sleep between status checks or tries; raises Cancelled at once when stop or self.stop is set."""
        if stop is None:
            if self.stop is None:
                time.sleep(seconds)
            elif self.stop.wait(seconds):
                raise Cancelled()
            return
        end = time.monotonic() + seconds
        while True:
            self._stopped(stop)
            left = end - time.monotonic()
            if left <= 0:
                return
            stop.wait(min(left, 0.25))  # both events are looked at, at least four times a second

    @staticmethod
    def _queue_info(j):
        """Where a queued job stands, when GarlicSaves says: (position, ETA in seconds), each None when it doesn't. Its
        worker API (/api/v1/jobs/<id>) gave neither as of 1.51.0 (GarlicTransfer reads only status, error and logs); a
        later one may, under any of these names. Only whole numbers from 0 and up are taken."""
        def num(*keys, high):
            for k in keys:
                v = j.get(k)
                if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or not 0 <= v <= high:
                    continue
                return int(v)
            return None
        return (num('queue_position', 'position', 'queuePosition', high=100000),
                num('eta_seconds', 'eta', 'etaSeconds', 'estimated_wait', high=86400))

    def _wait(self, job_id, timeout=None, on_status=None, stop=None, on_progress=None, on_trouble=None):
        """Return the completed job. stop: this job is called off (Cancelled). on_progress(info), when given, hears each
        answer: {'job', 'status', 'waited' (seconds since it was sent), 'running' (seconds on a worker, or None),
        'position', 'eta'}. on_trouble(error) hears each 5xx or missing answer before it is asked again.
        While requests wait in the queue (holds(), GitHub #253) the wait is hold_limit() (QueueWaitOver when it runs out),
        a 429 to a status check is waited out (its Retry-After) and a 503 is GarlicSaves being busy: the same job is
        checked again, less often, for as long as the wait allows."""
        hold = self.holds()
        if timeout is None:
            timeout = self.hold_limit() if hold else self.SAVE_JOB_TIMEOUT
        t0 = time.monotonic()
        deadline = t0 + timeout
        last, down, queued, ran, busy = None, 0, True, None, 0

        def given_up():                         # for the status pill: a job that never left the queue, or got no answer
            if queued:
                self.health.job(time.monotonic() - t0, left_queue=False)

        def tell_waiting(status, **more):
            if on_progress:
                on_progress(dict({'job': job_id, 'status': status, 'waited': time.monotonic() - t0, 'running': None,
                                  'position': None, 'eta': None}, **more))

        while (remaining := deadline - time.monotonic()) > 0:
            self._stopped(stop)
            try:
                j = self._json([self.server + '/api/v1/jobs/' + job_id], timeout=min(self.POLL_TIMEOUT, max(1, remaining)),
                               stall=self.STALL_TIME)
                # an answer about another job (a cache or proxy mixing answers up) is no answer about this one
                other = j.get('job_id') if isinstance(j, dict) else None
                if not isinstance(j, dict) or isinstance(other, str) and other and other != job_id:
                    raise NetworkError('network: an answer about another job')
            except RateLimited as e:            # GarlicSaves asks to slow down: the job keeps its place, checked later
                if not hold:
                    raise
                wait = RATE_WINDOW if e.retry_after is None else e.retry_after
                if on_trouble:                  # the backup, when there is one, may step in meanwhile (FailoverGarlic)
                    on_trouble(e)
                if on_status:
                    on_status('GarlicSaves is limiting requests, checking again in %d s' % wait)
                tell_waiting(last or 'queued', limited=wait)
                self._pause(min(max(1, wait), max(0, deadline - time.monotonic())), stop)
                continue
            except Unavailable as e:
                if not (hold and e.status == 503):
                    down += 1
                    if down == DOWN_TRIES:
                        given_up()
                        raise
                    if on_trouble:
                        on_trouble(e)
                    self._pause(min(self.DOWN_WAITS[min(down, len(self.DOWN_WAITS)) - 1], max(0, deadline - time.monotonic())), stop)
                    continue
                busy += 1                       # 503 while holding: busy, not down; the job is still in its queue
                if on_trouble:
                    on_trouble(e)
                if on_status and busy == 1:
                    on_status('GarlicSaves is busy (HTTP 503), still waiting in its queue')
                tell_waiting(last or 'queued')
                self._pause(min(self.HOLD_DOWN[min(busy, len(self.HOLD_DOWN)) - 1], max(0, deadline - time.monotonic())), stop)
                continue
            except NetworkError as e:           # the job may still be running: asked again, as _submit asks
                down += 1
                if down == DOWN_TRIES:
                    given_up()
                    raise
                if on_trouble:
                    on_trouble(e)
                if on_status and isinstance(e, NetworkError):
                    on_status('no answer from GarlicSaves, asking again')
                self._pause(min(self.DOWN_WAITS[min(down, len(self.DOWN_WAITS)) - 1], max(0, deadline - time.monotonic())), stop)
                continue
            down = busy = 0
            if j.get('status') != last and on_status:
                on_status(j.get('status'))
            last = j.get('status')
            now = time.monotonic()
            waited = now - t0
            if queued and last not in (None, 'queued', 'pending'):
                queued = False                  # a worker has it: how long it waited in the queue
                ran = now
                self.set_queue_busy(False)
                self.health.job(waited)
            if on_progress:
                pos, eta = self._queue_info(j) if queued else (None, None)
                on_progress({'job': job_id, 'status': last, 'waited': waited, 'running': None if ran is None else now - ran,
                             'position': pos, 'eta': eta})
            if last == 'done':
                return j
            if last == 'failed':
                raise JobFailed(j.get('error') or 'job failed')
            self._pause(min(self.check_every(waited, not queued), max(0, deadline - time.monotonic())), stop)
        given_up()
        if hold:
            raise QueueWaitOver(timeout)
        raise JobTimedOut('the save job timed out after %g s' % timeout)

    def _wait_limit(self, t0, stop=None, on_trouble=None, on_progress=None):
        """A rate limit GarlicSaves announced is on (limited()). Holding (holds(), GitHub #253): wait until it is over,
        then go on, so the request goes out once, when GarlicSaves takes it. RateLimited at once when not holding, or
        when the limit lasts past the wait the user allows (counted from t0): GarlicSaves can ask for an hour."""
        left = self.limit_left()
        if not self.holds() or time.monotonic() - t0 + left > self.hold_limit():
            raise RateLimited(429, left)
        if on_trouble:                          # the backup, when there is one, may step in meanwhile (FailoverGarlic)
            on_trouble(RateLimited(429, left))
        if on_progress:
            on_progress({'job': None, 'status': 'limited', 'waited': time.monotonic() - t0, 'running': None,
                         'position': None, 'eta': None, 'limited': left})
        self._pause(left, stop)

    def _submit(self, fields, file_path, filename, stop=None, on_trouble=None, on_progress=None):
        t0 = time.monotonic()
        while self.limited():                   # a rate limit GarlicSaves announced is still on: nothing goes out (issue #49)
            self._wait_limit(t0, stop, on_trouble, on_progress)
        args = ['-X', 'POST', self.server + '/api/v1/jobs']
        for k, v in fields.items():
            args += ['--form-string', '%s=%s' % (k, v)]
        given, cwd = curl_file(file_path)
        given = given if cwd else Path(file_path).as_posix()
        args += ['-F', 'files=@%s;filename=%s;type=application/octet-stream' % (given, filename)]
        last = None
        # Cloudflare sometimes answers 5xx: retry. Not a refusal, which would only be refused again and count against the
        # key's limit. A 5xx to the last try too ends it with Unavailable. A 429 makes no job: while holding (GitHub #253)
        # its Retry-After is waited out and the save sent once more, which doesn't count as one of the tries.
        attempt = 0
        while True:
            self._stopped(stop)
            try:
                j = self._json(args, timeout=self.SEND_TIMEOUT, stall=self.STALL_TIME, **({'cwd': cwd} if cwd else {}))
                if j.get('job_id'):
                    return j['job_id']
                last = GarlicError(j.get('error') or 'no job id')
            except NetworkError as e:
                if e.exit == 26:                # curl couldn't read the save: this computer's file, never sent again
                    raise LocalFileError(26, os.fspath(file_path), e.stderr) from None
                last = e
            except RateLimited:
                if not self.holds():
                    raise
                if on_progress:
                    on_progress({'job': None, 'status': 'sending', 'waited': time.monotonic() - t0, 'running': None,
                                 'position': None, 'eta': None})
                self._wait_limit(t0, stop, on_trouble, on_progress)
                continue
            except GarlicRefused:
                raise
            except GarlicError as e:
                last = e
            attempt += 1
            if attempt == DOWN_TRIES:
                break
            if on_trouble and isinstance(last, (Unavailable, NetworkError)):
                on_trouble(last)
            self._pause(self.DOWN_WAITS[min(attempt - 1, len(self.DOWN_WAITS) - 1)], stop)
        raise last

    def _result(self, job_id, path, stop=None):
        """Download a finished job's result to path. A 5xx or no answer at all is tried again, up to DOWN_TRIES tries in
        all, as a status check is; then, or at any other HTTP error, it raises (a refusal as its GarlicRefused, a 5xx as
        Unavailable, no answer as NetworkError) and leaves no file."""
        for attempt in range(1, DOWN_TRIES + 1):
            self._stopped(stop)
            try:
                return self._fetch_result(job_id, path)
            except (Unavailable, NetworkError):
                if attempt == DOWN_TRIES:
                    raise
                self._pause(self.DOWN_WAITS[min(attempt, len(self.DOWN_WAITS)) - 1], stop)

    def _fetch_result(self, job_id, path):
        """One try of _result. The folder it goes in is made first: curl -o doesn't make one (1.57.0)."""
        folder = os.path.dirname(os.path.abspath(path))
        if folder:
            os.makedirs(winpath.long_path(folder), exist_ok=True)
        given, cwd = curl_file(path)
        try:
            status, headers, _ = self._curl([self.server + '/api/v1/jobs/%s/result' % job_id, '-o', given],
                                            timeout=self.SEND_TIMEOUT, stall=self.STALL_TIME, **({'cwd': cwd} if cwd else {}))
        except NetworkError as e:
            try:
                os.remove(path)                 # a part of the file curl had written
            except OSError:
                pass
            if e.exit == 23:                    # curl couldn't write it: this computer's folder, not GarlicSaves
                raise LocalFileError(23, os.fspath(path), e.stderr) from None
            raise
        if 200 <= status < 300:
            self.refused_key = None
            return
        body = b''
        try:
            with open(path, 'rb') as f:
                body = f.read(4096)
            os.remove(path)
        except OSError:
            pass
        self._refusal(status, headers, body)
        if 500 <= status <= 599:
            raise Unavailable(status)
        raise GarlicError('result: HTTP %d' % status)

    def _job(self, fields, src, filename, on_status, stop, on_progress, on_trouble):
        """Send one save job and wait for it to finish; its job ID. With the Save Garage line on (self.line, and only
        while requests wait in GarlicSaves' queue, holds()), the job first waits for its turn in the line; once
        admitted it goes to GarlicSaves exactly as below. A job that an outage or a busy GarlicSaves ends (5xx, no
        answer) goes back into the line at its place and waits again, within hold_limit(), instead of failing: the
        player sees "waiting", not an error, and GarlicSaves isn't asked again until the line says so. on_progress
        hears {'status': 'sending', 'line': {...}} while it waits in the line, so FailoverGarlic's hedge to an idle
        backup (SEND_HEDGE) works as before."""
        gate = self.line
        if gate is None or not self.holds() or not gate.usable():
            return self._job_direct(fields, src, filename, on_status, stop, on_progress, on_trouble)
        t0 = time.monotonic()
        stop = stop if stop is not None else self.stop

        def waiting(view):
            if on_progress:
                on_progress({'job': None, 'status': 'sending', 'waited': time.monotonic() - t0, 'running': None,
                             'position': None, 'eta': None, 'line': view})
        limit = self.hold_limit()
        while True:
            left = limit - (time.monotonic() - t0)
            if left <= 0:                       # the wait the player allows is used up: say so, never a fresh hold
                raise QueueWaitOver(limit)
            turn = gate.wait_turn(self.line_lane if self.line_lane in ('quick', 'normal', 'low') else 'normal',
                                  fields.get('operation') or 'decrypt', stop=stop, on_wait=waiting,
                                  limit=None if math.isinf(left) else max(0.0, left))
            left = limit - (time.monotonic() - t0)
            if left <= 0:                       # the line used up the wait (02-research 2.7.1): end with "still busy",
                turn.done('unused')             # don't go to GarlicSaves for another full hold
                raise QueueWaitOver(limit)

            def progress(info, turn=turn):
                turn.progress(info)
                if on_progress:
                    on_progress(info)
            try:
                try:
                    # only what is LEFT of the player's wait goes to GarlicSaves' queue, also after an `again`
                    jid = self._job_direct(fields, src, filename, on_status, stop, progress, on_trouble,
                                           hold_left=None if math.isinf(left) else left)
                except QueueWaitOver:
                    raise QueueWaitOver(limit) from None
            except BaseException as e:
                outcome = gate.outcome_of(e)
                again = (turn.real and outcome in ('down', 'busy') and not isinstance(e, JobTimedOut)
                         and time.monotonic() - t0 < self.hold_limit() and not self._stopped_now(stop))
                turn.done(outcome, retry_after=getattr(e, 'retry_after', None), again=again)
                if not again:
                    raise
                if on_trouble:
                    on_trouble(e)               # FailoverGarlic hears it as before (a hedge to an idle backup)
                if on_status:
                    on_status('GarlicSaves did not take the job (%s): back in the Save Garage line, keeping its place'
                              % outcome)
                continue
            turn.done('ok')
            return jid

    def _stopped_now(self, stop):
        return (stop is not None and stop.is_set()) or (self.stop is not None and self.stop.is_set())

    def _job_direct(self, fields, src, filename, on_status, stop, on_progress, on_trouble, hold_left=None):
        """One save job straight to GarlicSaves (_job without the line). hold_left: the seconds left of the player's
        wait (the line's own wait counts towards it), instead of a fresh hold_limit(). A job given up on (Cancel, the
        backup finished first, the wait ran out) is cancelled at GarlicSaves where its API allows (cancel_job), so it
        doesn't take a worker for nobody."""
        if on_progress:
            on_progress({'job': None, 'status': 'sending', 'waited': 0.0, 'running': None, 'position': None, 'eta': None})
        jid = self._submit(fields, src, filename, stop=stop, on_trouble=on_trouble, on_progress=on_progress)
        try:
            self._wait(jid, timeout=hold_left if (hold_left is not None and self.holds()) else None, on_status=on_status,
                       stop=stop, on_progress=on_progress, on_trouble=on_trouble)
            self._stopped(stop)                 # called off meanwhile: its result is never downloaded
        except (Cancelled, JobTimedOut):
            self.cancel_job(jid)
            raise
        return jid

    # ---- orphaned jobs (02-research 2.7.2): a job nobody waits for any more still takes a GarlicSaves worker when it
    # reaches the front of the queue. GarlicSaves' API documents no cancel call (as of 1.57.x), so this tries the REST
    # form (DELETE /api/v1/jobs/<id>) in the background, once per job, and stops trying for good after an answer that
    # says there is no such call (404, 405, 501). SAVEGARAGE_GARLIC_CANCEL=0 turns it off. Never raises, never waits.
    cancel_supported = os.environ.get('SAVEGARAGE_GARLIC_CANCEL', '1') != '0'
    CANCEL_UNSUPPORTED = (404, 405, 501)

    def cancel_job(self, job_id):
        if not job_id or not self.key or not Garlic.cancel_supported:
            return

        def run():
            try:
                status, _, _ = self._curl(['-X', 'DELETE', self.server + '/api/v1/jobs/%s' % job_id], timeout=15)
            except Exception:
                return
            if status in self.CANCEL_UNSUPPORTED:
                Garlic.cancel_supported = False  # no such call: never asked again this run
            elif 200 <= status < 300:
                self.cancelled_jobs = getattr(self, 'cancelled_jobs', 0) + 1
        threading.Thread(target=run, daemon=True).start()

    def decrypt(self, image_path, out_dir, on_status=None, *, stop=None, on_progress=None, on_trouble=None):
        """Encrypted image -> extracted into out_dir; returns the top-level folder. stop, on_progress and on_trouble: see
        _wait (FailoverGarlic's race passes them)."""
        jid = self._job({'operation': 'decrypt', 'include_sce_sys': 'true', 'platform': 'ps5'}, image_path,
                        os.path.basename(image_path), on_status, stop, on_progress, on_trouble)
        z = os.path.join(out_dir, os.path.basename(image_path) + '.zip')
        os.makedirs(winpath.long_path(out_dir), exist_ok=True)
        self._result(jid, z, stop)
        try:
            with zipfile.ZipFile(winpath.long_path(z)) as zf:
                infos = zf.infolist()
                if not infos:
                    raise BadResult('decrypt result is empty')
                for i in infos:                             # guard against path traversal
                    n = i.filename.replace('\\', '/')
                    if n.startswith('/') or '..' in n.split('/') or ':' in n:
                        raise GarlicError('unsafe archive')
                zf.extractall(winpath.long_path(out_dir))   # however long the folder's path (winpath, 1.57.0)
                top = infos[0].filename.split('/')[0]
        except zipfile.BadZipFile:
            raise BadResult('decrypt result is not a ZIP') from None
        finally:
            try:
                os.remove(winpath.long_path(z))
            except OSError:
                pass
        return os.path.join(out_dir, top)

    def _image_result(self, op, z, out_path):
        """An encrypt or resign result (a ZIP of one file, the image) -> the image at out_path. BadResult when it is
        anything else."""
        try:
            with zipfile.ZipFile(z) as zf:
                files = [i for i in zf.infolist() if not i.is_dir()]
                if len(files) != 1:
                    raise BadResult('unexpected %s result' % op)
                data = zf.read(files[0])
        except zipfile.BadZipFile:
            raise BadResult('%s result is not a ZIP' % op) from None
        finally:
            try:
                os.remove(z)
            except OSError:
                pass
        if len(data) < 0x1000 or data[:2] == b'PK':
            raise BadResult('%s result is not a save image' % op)
        with open(out_path, 'wb') as f:
            f.write(data)
        return out_path

    def encrypt(self, workspace_zip, account_id_hex, out_path, on_status=None, *, stop=None, on_progress=None,
                on_trouble=None):
        jid = self._job({'operation': 'encrypt', 'account_id': account_id_hex, 'platform': 'ps5'}, workspace_zip,
                        'workspace.zip', on_status, stop, on_progress, on_trouble)
        z = out_path + '.zip'
        self._result(jid, z, stop)
        return self._image_result('encrypt', z, out_path)

    def resign(self, image_path, account_id_hex, out_path, on_status=None, *, stop=None, on_progress=None, on_trouble=None):
        """An encrypted save image -> the same save signed for another PSN account (GarlicSaves' resign job), written to
        out_path. account_id_hex is in the order param.sfo stores it, the same as encrypt takes."""
        jid = self._job({'operation': 'resign', 'account_id': account_id_hex, 'platform': 'ps5'}, image_path,
                        os.path.basename(image_path), on_status, stop, on_progress, on_trouble)
        z = out_path + '.zip'
        self._result(jid, z, stop)
        return self._image_result('resign', z, out_path)

    # ---- the sign-in: GarlicSaves' device authorisation ----
    def curl_version(self):
        """curl --version's first line (version, libcurl, TLS library), '' when curl can't tell. Read once."""
        if self._curl_version is None:
            try:
                r = subprocess.run([self.curl, '--version'], capture_output=True, timeout=10, env=curl_env(), creationflags=NOWIN)
                line = r.stdout.decode('utf-8', 'replace').strip().splitlines()[0] if r.stdout.strip() else ''
                self._curl_version = line if len(line) <= 240 else line[:240].rsplit(' ', 1)[0] + ' ...'
            except (subprocess.SubprocessError, OSError, IndexError):
                self._curl_version = ''
        return self._curl_version

    def diagnose(self, e, secrets=()):
        """Show details for a sign-in request that got no answer (GitHub #190: "Error code: signin_unreachable" and
        nothing else told nobody why): curl's exit code and its words, which curl and its version, and whether a proxy
        was used and where it was set. Plain English lines, scrubbed (scrub_net): no address, host name but GarlicSaves',
        token, nor the proxy's address itself."""
        if isinstance(e, NetworkError) and e.exit is not None:
            said = 'curl exit code: %d' % e.exit
        elif isinstance(e, NetworkError):
            said = 'curl exit code: none (curl did not finish)'
        elif isinstance(e, OSError):
            said = 'curl exit code: none (curl could not be started: %s)' % (e.strerror or type(e).__name__)
        elif isinstance(e, subprocess.TimeoutExpired):
            said = 'curl exit code: none (curl did not finish in time)'
        elif e is None:
            said = 'curl exit code: 0, but no HTTP status in what it printed'
        else:
            said = 'curl exit code: none (%s)' % type(e).__name__
        lines = [said]
        err = (getattr(e, 'stderr', '') or '').strip()
        if err:
            lines.append('curl said: ' + ' / '.join(x.strip() for x in err.splitlines() if x.strip()))
        if isinstance(e, NetworkError) and e.exit == 43:    # 1.58.0: which of its arguments curl turned down
            lines.append('curl refused: ' + self.rejected_argument())
        ver = self.curl_version()
        lines.append('curl: %s (%s)' % (self.curl, ver or 'curl --version gave nothing'))
        lines += ['http: ' + n for n in http_notes()]     # 1.58.0: how earlier requests went (EXIT43_USED)
        said = scrub_net('\n'.join(x[:300] for x in lines), (self.key,) + tuple(secrets))
        if self.proxy:                          # never the proxy's address, which can hold a user name and password
            scheme = self.proxy.split('://', 1)[0].lower() if '://' in self.proxy else 'http'
            how = 'yes, %s, from %s' % (re.sub(r'[^a-z0-9]', '', scheme)[:10] or '?', self.proxy_from or 'the environment')
        else:
            how = 'none' + (', ALL_PROXY is set (curl uses it)' if os.environ.get('ALL_PROXY') or os.environ.get('all_proxy') else '')
        bad = proxy_env_problems()                  # 1.58.0: the variables curl would read itself, by name only
        if bad:
            how += '; ' + ', '.join('%s %s' % (n, 'cleaned for curl' if v else 'unusable, left out for curl') for n, v in sorted(bad.items()))
        return said + '\nproxy: ' + how

    def rejected_argument(self):
        """Which of the sign-in's arguments curl turns down with exit 43 (a libcurl function was given a bad argument),
        found by running curl again with them added one at a time to a GET of GarlicSaves' home page (the request
        reachable() makes; the request body goes to '/', never to a device endpoint): curl itself with its
        environment (and the revocation option every curl here has, revoke_args), the User-Agent, the proxy (-x), the
        output options, the request's headers and body (-K). The first that brings exit 43 back is named, never its value; asked once per curl, User-Agent and
        proxy. 1.58.0, Discord #support: a 1.57.0 sign-in still failed with exit 43 and nothing said which argument."""
        key = (self.curl, self.user_agent, self.proxy)
        if getattr(self, '_rejected', (None,))[0] == key:
            return self._rejected[1]
        url = self.server + '/'
        rv = ' '.join(revoke_args(self.curl))
        stages = [('curl itself, before any option of Save Garage\'s%s' % (' but %s, which every request has' % rv if rv else ''), [], None),
                  ('the User-Agent (-A)', ['-A', self.user_agent], None)]
        if self.proxy:
            stages.append(('the proxy (-x; where it is set: the proxy line below)', ['-x', self.proxy], None))
        stages += [('the output options (-D)', list(ANSWER_ARGS), None),
                   ('the request headers (-X, -H)', ['-X', 'POST', '-H', 'Content-Type: application/json', '-H', 'Accept: application/json'], None),
                   ('the request body (-K)', ['-K', '-'], 'data-raw = "%s"\n' % json.dumps({'name': DEVICE_NAME}).replace('"', '\\"'))]
        args, conf, said = [], None, None
        for i, (what, more, c) in enumerate(stages):
            if i and not more:
                continue
            args, conf = args + more, c or conf
            if self._exit(args, url, conf) == 43:
                said = what
                if i == 0:                              # curl alone: is it a proxy variable it reads itself?
                    names = [n for n in PROXY_VARS if os.environ.get(n)]
                    env = dict(curl_env() or os.environ)
                    for n in names:
                        env.pop(n, None)
                    if names and self._exit(args, url, conf, env) != 43:
                        said = 'a proxy variable curl reads itself (%s)' % ', '.join(names)
                break
        said = said or 'none of the sign-in\'s arguments alone (exit 43 did not come back when they were tried again)'
        self._rejected = (key, said)
        return said

    def _exit(self, args, url, conf=None, env=None):
        """curl's exit code for one rejected_argument() try (None when it couldn't run or didn't end)."""
        cmd = [self.curl, '-q', '-sS'] + revoke_args(self.curl) + ['-o', os.devnull, '-m', '8', '--connect-timeout', '5'] + args + [url]
        try:
            return subprocess.run(cmd, input=(conf or '').encode('utf-8'), capture_output=True, timeout=12,
                                  env=env if env is not None else curl_env(), creationflags=NOWIN).returncode
        except (subprocess.SubprocessError, OSError):
            return None

    def _device(self, path, obj):
        """POST obj as JSON to one of GarlicSaves' device endpoints, without the worker key. Returns (HTTP status,
        headers, the answer when it is a JSON object, else None). No answer at all raises SignInError('unreachable'),
        its detail what curl did (diagnose), or SignInError('tls_revocation_check') when Windows couldn't check the
        certificate's revocation (revocation_error)."""
        secrets = [v for v in obj.values() if isinstance(v, str) and v != DEVICE_NAME]
        try:
            status, headers, body = self._curl(['-X', 'POST', '-H', 'Content-Type: application/json', '-H', 'Accept: application/json',
                                                self.server + path], timeout=40, key=False, data=json.dumps(obj))
        except (GarlicError, subprocess.SubprocessError, OSError) as e:   # curl's own words are scrubbed (diagnose)
            why = 'tls_revocation_check' if revocation_error(e) else 'unreachable'
            raise SignInError(why, detail=self.diagnose(e, secrets)) from None
        if not 100 <= status <= 599:
            raise SignInError('unreachable', detail=self.diagnose(None, secrets))
        try:
            ans = json.loads(body)
        except ValueError:
            ans = None
        return status, headers, ans if isinstance(ans, dict) else None

    def sign_in(self, on_code, stop, name=DEVICE_NAME, limit=None, clock=time.monotonic):
        """Sign this installation in to GarlicSaves, as GarlicTransfer 0.4.0 does (electron/device_auth.cjs): ask for a
        code (POST /api/v1/device/code with the installation's name), hand it to on_code(user_code, verification_uri,
        seconds left) for the user to enter on GarlicSaves, then check (POST /api/v1/device/token) every
        max(SIGNIN_EVERY, interval) seconds until they approve it: authorization_pending (HTTP 202) waits on, HTTP 429
        slows down. Gives up after `limit` seconds (SIGNIN_LIMIT) or when the code expires, whichever is sooner.
        stop: a threading.Event that cancels it. Returns {'worker_key', 'installation_id', 'username'}, every field
        checked; anything else raises SignInError. Of GarlicSaves' answers nothing but those fields is kept or shown."""
        limit = SIGNIN_LIMIT if limit is None else limit
        start = clock()
        status, headers, ans = self._device('/api/v1/device/code', {'name': str(name)[:64]})
        if not 200 <= status < 300:
            raise SignInError('rate_limited' if status == 429 else 'unavailable' if status >= 500 else 'bad_answer', status)
        a = ans or {}
        dc, uc, link = a.get('device_code'), a.get('user_code'), a.get('verification_uri')
        expires, interval = _seconds(a, 'expires_in', 1, 86400, SIGNIN_LIMIT), _seconds(a, 'interval', 0, 3600, SIGNIN_EVERY)
        if (ans is None or not isinstance(dc, str) or not DEVICE_CODE_RE.fullmatch(dc) or not isinstance(uc, str)
                or not USER_CODE_RE.fullmatch(uc) or not isinstance(link, str) or not link or expires is None or interval is None):
            raise SignInError('bad_answer', status)
        if not web_link(link):                  # never opened, never shown: javascript:, file:, a user name before the host...
            raise SignInError('bad_link', status)
        deadline = min(start + limit, clock() + expires)
        on_code(uc, link, max(0.0, deadline - clock()))
        interval, misses = max(SIGNIN_EVERY, interval), 0
        while True:
            if stop.wait(max(0.0, min(interval, deadline - clock()))):
                raise SignInError('cancelled')
            if clock() >= deadline:
                raise SignInError('expired')
            try:
                status, headers, ans = self._device('/api/v1/device/token', {'device_code': dc})
            except SignInError:                 # no answer this time
                misses += 1
                if misses >= SIGNIN_MISSES:
                    raise
                continue
            if stop.is_set():
                raise SignInError('cancelled')
            word = _word(ans)
            if status == 429 or word in SLOW_DOWN:  # wait longer from now on: 5 s more (RFC 8628), or what Retry-After asks
                interval, misses = max(interval + SIGNIN_SLOWER, retry_after(headers.get('retry-after')) or 0), 0
                continue
            if status >= 500:
                misses += 1
                if misses >= SIGNIN_MISSES:
                    raise SignInError('unavailable', status)
                continue
            misses = 0
            if word in PENDING:
                continue
            if 200 <= status < 300 and word == 'authorized':
                return _credentials(ans, status)
            if word in EXPIRED or status == 410:
                raise SignInError('expired', status)
            if word in DENIED or status == 403 and ans is not None:
                raise SignInError('refused', status)
            raise SignInError('bad_answer', status)

    # ---- transfer key derivation ----
    # GarlicSaves hands its queued jobs to worker consoles oldest first, and has no way to call a job off. So a second
    # request for the same keys can't be answered before a first one that is still queued: it only waits behind it, and
    # later a worker derives keys nobody waits for, while the queue is at its longest. A second request therefore goes out
    # only when the first has been on a worker (running) for HEDGE_AFTER seconds, a slow console, or ended without keys
    # (failed, or its request got no answer: then RETRY_AFTER seconds later), and never once HEDGE_LAST seconds have gone,
    # when its keys couldn't come in time. Before 1.37.2 a second request went out at 7 s and a third at 14 s, queued or not.
    HEDGES, HEDGE_AFTER, HEDGE_LAST, RETRY_AFTER = 2, 7, 20, 3
    # A request or a status check that GarlicSaves doesn't answer at all (the connection opens and nothing comes back)
    # is another matter. It used to be waited on for 30 s, which is as long as the PS5 waits for its keys, so one silent
    # request lost the whole try: "could not reach GarlicSaves (no keys after 30 s, 1 request)" and NW-102254-4 on the
    # PS5, while the next request would have had keys in a second (PR #173). Now a request with no answer after ANSWER
    # seconds is sent again RESEND_AFTER seconds later, and up to SILENT such silent requests don't count towards HEDGES.
    # A silent request stays open, though: it may have made a job all the same (a slow link, a slow GarlicSaves), and if
    # its answer comes late that job is checked like any other, not left in the queue for nobody. Once GarlicSaves has
    # answered any request of the derivation, every request counts again (an open one may be in its queue), so silent
    # requests are only replaced while nothing at all comes back. No request is sent again with less than ANSWER seconds
    # left, when its keys couldn't come in time. At most HEDGES + SILENT requests in all. An HTTP error (5xx) is an
    # answer: it counts and waits RETRY_AFTER, as before. A status check is given up after ANSWER seconds and asked again
    # at the next POLL: its job goes on at GarlicSaves.
    ANSWER, RESEND_AFTER, SILENT = 5, 0.5, 2
    POLL = 1.0                  # seconds between two status checks of one request (GarlicTransfer checks every second)
    TICK = 0.25                 # seconds between two looks at how the requests are doing
    DERIVE_LIMIT = 42           # seconds a derivation goes on at most, while its asker still waits (the pairing can)
    STATUSES = ('queued', 'running', 'done', 'failed')     # a job's statuses on GarlicSaves, in order
    # GitHub #253: while requests wait in the queue (holds()), a derivation goes on for as long as its asker waits (at
    # most hold_limit()), on the job it has: a queued job is checked every POLL seconds for its first HOLD_FAST seconds,
    # then as a queued save job is (check_every), a 429 to a check is waited out (its Retry-After) and a 429 to the request
    # itself is waited out and the request made once more (a 429 makes no job). A request whose checks get no answer at
    # all for HOLD_SILENT seconds in a row ends (the connection is down, not GarlicSaves busy).
    HOLD_FAST, HOLD_SILENT = 30, 45

    def key_poll(self, waited):
        """Seconds until the next status check of a held ppr_derive job queued for `waited` seconds."""
        return self.POLL if waited < self.HOLD_FAST else max(self.POLL, self.check_every(waited))

    def derive(self, client_hex, server_hex, timeout=None, on_request=None, on_status=None, wanted=None, hedges=None,
               on_queue=None):
        """The transfer keys for one connection: a ppr_derive job on GarlicSaves, and at most one more when the first is
        slow on its worker or ends without keys (see HEDGES above). hedges: how many requests that GarlicSaves answered may
        go out (HEDGES unless given). OracleRelay._race gives 1 when a fallback is asked as well (1.56.0): GarlicSaves
        can't call a job off, so a second job there while it is slow would only add to its queue, and the fallback is the
        hedge. Silent requests (see ANSWER above) are still sent again, SILENT times at most, either way. While GarlicSaves answers none of them, a request with
        no answer after ANSWER seconds is sent again, up to SILENT times, without counting as one of those two, and stays
        open: a late answer's job is checked too (see ANSWER above). Gives up after `timeout` seconds in all (DERIVE_LIMIT),
        or as soon as wanted() says nobody waits for the keys any more (the transfer code stopped waiting): then no
        request goes on asking. A status check that gets no answer doesn't end its request: the job goes on at GarlicSaves,
        so it is asked about again. Once a request is refused no other goes out, and while a rate limit is known
        (limited()) none does; the refusal is raised once no other request is waited on.
        on_request() is called as each request goes out. on_status(n, status, retry_after) is told what became of
        request n (0, 1, ...): each job status seen ('queued', 'running', 'done', 'failed'), 'network' when a request or a
        check got no usable answer, or the refusal's reason ('rate_limited' with the seconds GarlicSaves asked to wait or
        None, 'key_disabled', 'bad_request'). Without a worker key it raises NotSignedIn and sends nothing.
        While requests wait in the queue (holds(), GitHub #253; see HOLD_FAST above) `timeout` is hold_limit() unless
        given, and on_queue(n, position, eta), when given, hears where a queued job stands when GarlicSaves says."""
        if not self.key:
            raise NotSignedIn()
        turn = self.line.current('transfer') if self.line is not None else None
        if turn is not None:                    # a transfer turn reserved in the Save Garage line: Data Transfer began
            turn.mark_started()
        hold = self.holds()
        hedges = self.HEDGES if hedges is None else max(1, int(hedges))
        if self.limited():                      # a rate limit GarlicSaves announced is still on: nothing goes out (issue #49)
            left = self.limit_left()
            if on_status:
                on_status(0, 'rate_limited', left)
            raise RateLimited(429, left)
        start = time.monotonic()
        deadline = start + ((self.hold_limit() if hold else self.DERIVE_LIMIT) if timeout is None else timeout)
        result = {}; done = threading.Event(); stop = threading.Event(); lock = threading.Lock()
        reqs = []                               # per request: when it went out, its last status and since when, whether it ended

        def tell(n, status, retry_after=None):
            with lock:
                r, now = reqs[n], time.monotonic()
                if status != r['status']:
                    r['status'], r['since'] = status, now
                if status == 'running' and r['running'] is None:
                    r['running'] = now
                elif status == 'queued':        # back in the queue (a worker failed it and GarlicSaves gave it to another)
                    r['running'] = None
            if on_status:
                on_status(n, status, retry_after)

        def check(args):
            # a check doesn't outlast the derivation: curl's limit is the time left, at most ANSWER seconds (at least 1):
            # a check that gets no answer is asked again at the next POLL
            return self._json(args, timeout=min(self.ANSWER + 10, max(11, deadline - time.monotonic() + 10)))

        def post(n):
            """The request itself. Holding, a 429 makes no job: its Retry-After is waited out and it is made once more,
            while the derivation goes on; None when the derivation ended meanwhile."""
            while True:
                try:
                    # waited on until the derivation ends (curl's limit is the time left plus a little, at most 30 s):
                    # after ANSWER seconds another may go out in its place, but a late answer's job is still used
                    return self._json(['-X', 'POST', self.server + '/api/v1/jobs', '-F', 'operation=ppr_derive',
                                       '-F', 'client_value=' + client_hex, '-F', 'server_value=' + server_hex],
                                      timeout=min(40, max(11, deadline - time.monotonic() + 10)))
                except RateLimited as e:
                    wait = RATE_WINDOW if e.retry_after is None else e.retry_after
                    if not hold or time.monotonic() + wait >= deadline:
                        raise
                    with lock:
                        reqs[n]['answered'] = True      # answered: never counted as a silent request meanwhile
                    tell(n, 'rate_limited', e.retry_after)
                    if stop.wait(max(1, wait)):
                        return None

        def one(n):
            try:
                answered = False
                try:
                    j = post(n)
                    answered = True
                except NetworkError:            # no answer at all
                    raise
                except Exception:               # an HTTP error or a refusal is an answer
                    answered = True
                    raise
                finally:
                    with lock:
                        reqs[n]['answered'] = answered
                if j is None or stop.is_set():  # answered after the derivation ended: nobody waits for this job
                    return
                jid = j['job_id']
                tell(n, j.get('status') if j.get('status') in self.STATUSES else 'queued')
                made = heard = time.monotonic()
                every = self.POLL
                while not stop.wait(every):
                    every = self.POLL
                    try:
                        j = check([self.server + '/api/v1/jobs/' + jid])
                        s = j.get('status')
                        heard = time.monotonic()
                        if s == 'done':
                            tell(n, s)
                            if stop.is_set():   # the derivation has ended meanwhile: nobody takes these keys
                                return
                            r = check([self.server + '/api/v1/jobs/%s/result' % jid])
                            out = bytes.fromhex(r['key1'] + r['key2'] + r['nonce1'] + r['nonce2'])
                            if len(out) != 40:
                                raise GarlicError('derive: keys of the wrong length')
                            with lock:
                                result.setdefault('v', out)
                            done.set()
                            return
                    except RateLimited as e:    # holding: GarlicSaves asks to slow down; the job keeps its place
                        if not hold:
                            raise
                        every = max(self.POLL, RATE_WINDOW if e.retry_after is None else e.retry_after)
                        continue
                    except (Unavailable, NetworkError) as e:     # no answer this time: the job goes on, ask again
                        if hold and isinstance(e, Unavailable):
                            heard = time.monotonic()            # GarlicSaves answered: busy, not down
                            every = max(self.POLL, self.HOLD_DOWN[0])
                            continue
                        tell(n, 'network')
                        if hold and time.monotonic() - heard >= self.HOLD_SILENT:
                            return              # no answer at all for a long while: the connection, not the queue
                        continue
                    if s in self.STATUSES:
                        tell(n, s)
                    if s == 'failed':
                        return
                    if hold and s == 'queued':
                        if on_queue:
                            pos, eta = self._queue_info(j)
                            if pos is not None or eta is not None:
                                on_queue(n, pos, eta)
                        every = self.key_poll(time.monotonic() - made)
            except GarlicRefused as e:
                with lock:
                    result.setdefault('refused', e)
                tell(n, e.reason, e.retry_after)
            except Exception as e:
                with lock:
                    result.setdefault('err', repr(e))
                tell(n, 'network')
            finally:
                with lock:
                    reqs[n]['over'] = time.monotonic()
                    if 'refused' in result and all(r['over'] for r in reqs):
                        done.set()              # refused, and no other request left to wait for

        def send():
            with lock:
                n = len(reqs)
                now = time.monotonic()
                reqs.append({'sent': now, 'status': None, 'since': now, 'running': None, 'over': None, 'answered': None})
            if on_request:
                on_request()
            threading.Thread(target=one, args=(n,), daemon=True).start()

        def silent_since(r):
            """Since when request r has been silent (see ANSWER above): no answer after ANSWER seconds, or it ended without
            one. None when it was answered or may still be in time."""
            if r['answered']:
                return None
            since = r['sent'] + self.ANSWER
            return min(since, r['over']) if r['over'] else since

        def another(now):
            """'now' when a second request should go out now (see HEDGES above), 'later' while one still may, else None."""
            with lock:
                heard = any(r['answered'] for r in reqs)
                quiet = [] if heard else [s for s in map(silent_since, reqs) if s is not None and s <= now]
                if (len(reqs) - min(len(quiet), self.SILENT) >= hedges or now - start > self.HEDGE_LAST
                        or 'refused' in result or 'v' in result or self.limited()):
                    return None
                last = reqs[-1]
                since = silent_since(last) if not heard else None
                if since is not None and since <= now:  # nothing back from GarlicSaves at all: send it again
                    if deadline - now < self.ANSWER:
                        return None             # its keys couldn't come in time
                    return 'now' if now - since >= self.RESEND_AFTER else 'later'
                if last['over']:                # ended without keys (failed, or no usable answer to the request itself)
                    return 'now' if now - last['over'] >= self.RETRY_AFTER else 'later'
                return 'now' if last['running'] is not None and now - last['running'] >= self.HEDGE_AFTER else 'later'
        send()
        try:
            while not done.is_set():
                now = time.monotonic()
                if now >= deadline or (wanted is not None and not wanted()):
                    break
                more = another(now)
                if more == 'now':
                    send()
                else:
                    with lock:
                        over = all(r['over'] for r in reqs)
                    if over and more is None:   # every request ended without keys and none more may go out
                        break
                done.wait(min(self.TICK, max(0.01, deadline - now)))
        finally:
            stop.set()                          # the requests stop asking
        with lock:
            keys, refused, err = result.get('v'), result.get('refused'), result.get('err')
        if keys:
            return keys
        if refused:
            raise refused
        raise GarlicError('derive failed: ' + (err or 'timeout'))


def _first_why(e):
    """Why the user's own worker gave no keys, in a few words for the details: its own text when it is the local
    worker's (which never names its address), else only the error's type."""
    text = str(e)
    if type(e).__module__ == 'localworker' and text:
        return text[len('network: '):] if text.startswith('network: ') else text
    return type(e).__name__


def still_waiting(c):
    """Whether the other end of the relay connection c still waits for its keys: False once it has closed it (the
    transfer code stopped waiting, after 30 s) or the connection failed."""
    try:
        ready, _, _ = select.select([c], [], [], 0)
        return not ready or c.recv(1, socket.MSG_PEEK) != b''
    except (OSError, ValueError):
        return False


# Derivations that ended without keys for one of these reasons are about the sign-in, not about how busy GarlicSaves is
NOT_CAPACITY = ('rate_limited', 'key_disabled', 'bad_request')


class OracleRelay:
    """Local port: receives 32 bytes, returns 40. The transfer code in vendor/poc uses it as its local key oracle.
    Each derivation is kept in self.derivations and summed up in the log (timings, counts and reasons only). `wait` is
    how long the transfer code waits for its keys, so an answer after that is logged as too late. A derivation stops
    once the transfer code has stopped waiting for it (still_waiting), and its timing goes to the client's health.

    When GarlicSaves gave no keys in time BUSY_IN_A_ROW times in a row (no worker free, a slow worker, no answer), the
    relay asks it nothing for PAUSE seconds: the PS5 tries again by itself every half minute or so, and while
    GarlicSaves is that busy each try would only add a job to its queue that comes too late. A request that arrives
    meanwhile is held, unsent, until the pause is over (then asked for, if its asker still waits) or its asker gives up.
    A refusal (rate limit, key turned off) is handled by the client itself, and keys in time end the streak."""
    # 1.56.0: PAUSE was 120 s. The PS5 waits about 30 s for its keys and tries again by itself about every half minute,
    # so a 120 s pause left about four of its tries unasked, and the send-back failed (NW-102254-4, "can't transfer
    # data") for players who had already deleted the save on the PS5. 30 s is one of those tries: the next one is asked.
    # The requests of one derivation follow PR #173 as before (Garlic.derive: at most HEDGES + SILENT, 4).
    BUSY_IN_A_ROW, PAUSE = 2, 30
    FAILOVER_PRIMARY_WAIT = 12       # with a local worker set, how long to wait on GarlicSaves before the local one takes over
    # 1.52.0: with a fallback set, how long GarlicSaves has alone before the fallback is asked too, in parallel. Pairing's
    # PS5 gives up within seconds (a pairing failed with "could not reach GarlicSaves (no keys after 4 s, 2 requests)",
    # then EOFError), so the fallback starts at once when GarlicSaves' first request fails or is refused, and after
    # KEY_HEDGE_AFTER seconds when it is merely slow. The first keys to come are used.
    KEY_HEDGE_AFTER = 4
    # 1.56.0: with a fallback asked as well (_race), the requests GarlicSaves answers for one derivation, at most: one job.
    # Without a fallback (or while the user keeps it off) Garlic.HEDGES, as before.
    HEDGES_WITH_FALLBACK = 1
    TICK = 0.05

    def __init__(self, garlic, log=lambda m: None, wait=None, local=None, local_allowed=None, first=None,
                 first_allowed=None):
        self.g = garlic; self.log = log; self.wait = wait
        self.local = local                      # a localworker.LocalWorker or relayworker.RelayWorker for key failover, or None
        self.local_allowed = local_allowed      # asked before each use of it (the user's backup setting), None: always
        # 1.56.0: the user's own worker (localworker.LocalWorker) asked before GarlicSaves, or None; first_allowed, when
        # given, is asked before each request ("Use it first", or no GarlicSaves sign-in). When it gives no keys the
        # request goes on as without it: GarlicSaves, and `local` as GarlicSaves' fallback.
        self.first, self.first_allowed = first, first_allowed
        self.first_keys = 0                     # key requests the user's own worker served when asked first
        self.derivations = Derivations()
        self._lock = threading.Lock(); self._busy = 0; self._paused_until = 0.0
        self.local_keys = 0                     # key requests the local worker served (for the usage view)
        self.limits = getattr(garlic, 'limits', None)     # where the pause is kept across a restart (LimitStore, 1.56.0)
        if self.limits is not None:
            try:
                self._paused_until = self.limits.load().get('relayPause', 0.0)
            except Exception:
                pass
        self.sock = socket.socket(); self.sock.bind(('127.0.0.1', 0)); self.sock.listen(8)
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while True:
            c, _ = self.sock.accept()
            threading.Thread(target=self._handle, args=(c,), daemon=True).start()

    def paused(self):
        """Seconds left of the pause after GarlicSaves was too busy (see above), 0 when there is none."""
        with self._lock:
            return max(0.0, self._paused_until - time.monotonic())

    def _holds(self):
        """Whether GarlicSaves' requests wait in its queue (Garlic.holds, GitHub #253)."""
        try:
            return bool(self.g.holds())
        except Exception:                       # a stand-in for GarlicSaves without the setting
            return False

    def _asker_wait(self):
        """How long the transfer code waits for its keys (`wait`, a number or a callable), None when not known."""
        w = self.wait
        return w() if callable(w) else w

    def _held(self, limit_only=False):
        """Why a request must wait, unsent, now: ('held', seconds) while the relay pauses (unless limit_only),
        ('rate_limited', seconds) while GarlicSaves' rate limit is on and requests wait in its queue (GitHub #253: the
        request goes out once it is over, if its asker still waits, instead of being refused at once), else (None, 0)."""
        left = 0 if limit_only else self.paused()
        if left:
            return 'held', left
        if self._holds() and self.g.limited():
            return 'rate_limited', self.g.limit_left()
        return None, 0

    def _hold(self, c, rec, limit_only=False):
        """While the relay pauses (or GarlicSaves' rate limit is on, when requests wait in its queue): hold this request,
        unsent. True when its asker still waits once that is over."""
        why, left = self._held(limit_only)
        if not why:
            return True
        rec.saw(0, why, math.ceil(left))
        while self._held(limit_only)[0]:
            if not still_waiting(c):
                return False
            time.sleep(Garlic.TICK)
        return still_waiting(c)

    def _queue_kw(self, rec):
        """Garlic.derive's on_queue for rec, only while requests wait in the queue (a stand-in derive needn't take it)."""
        return {'on_queue': rec.queue} if self._holds() else {}

    def live(self, since):
        """The oldest derivation started at or after `since` (a time.monotonic() value) still waiting for GarlicSaves
        (Derivation.live), or None: for the page's "Waiting in the GarlicSaves queue" (GitHub #253)."""
        waiting = [x for x in (d.live() for d in self.derivations.since(since)) if x]
        return min(waiting, key=lambda x: x['started']) if waiting else None

    def _handle(self, c):
        try:
            d = b''
            while len(d) < 32:
                x = c.recv(32 - len(d))
                if not x:
                    return
                d += x
            rec = self.derivations.start()
            try:
                key = self._keys(c, d, rec)
            except Exception:
                if rec.end(False):
                    self.log(rec.summary())
                self._after(rec, False)
                return
            if rec.end(True):
                self.log(rec.summary(self._asker_wait()))
            self._after(rec, True)
            c.sendall(key)
        except Exception as e:                  # only the type: the text of a failure can quote a server answer
            self.log('key relay: %s' % type(e).__name__)
        finally:
            c.close()

    def _degraded(self):
        """Whether the primary (GarlicSaves) is in no state to serve keys in time: it has a rate limit on, or its latest
        requests have been busy/slow. Used only to decide to go to the local worker first, when one is set."""
        g = self.g
        if g.limited():
            return True
        health = getattr(g, 'health', None)
        state = health.state() if health is not None else None
        return bool(state and state['state'] == 'busy')

    def _local_ok(self):
        """Whether the fallback may be asked now: one is set and the user lets it step in."""
        if self.local is None:
            return False
        try:
            return self.local_allowed is None or bool(self.local_allowed())
        except Exception:
            return False

    def _keep_pause(self, until):
        """The pause written to the LimitStore, when there is one. Never raises."""
        if self.limits is not None:
            try:
                self.limits.put('relayPause', until)
            except Exception:
                pass

    def _served_by_local(self, rec):
        rec.saw(0, 'local', getattr(self.local, 'SERVICE', None))
        with self._lock:
            self.local_keys += 1
            was = self._paused_until
            self._busy = 0; self._paused_until = 0.0     # the local worker served it: GarlicSaves' streak is moot
        if was:
            self._keep_pause(0.0)

    def _derive_local(self, c, d, rec, wanted=None):
        """Keys from the local worker (used when GarlicSaves can't). Its timings don't feed GarlicSaves' health; counted
        for the usage view."""
        key = self.local.derive(d[:16].hex(), d[16:].hex(), wanted=wanted or (lambda: still_waiting(c)))
        self._served_by_local(rec)
        return key

    def _mark_busy(self, start):
        """Tell GarlicSaves' health a key attempt took this long without keys, so _degraded() sends the next request to
        the local worker first, instead of waiting FAILOVER_PRIMARY_WAIT on GarlicSaves again."""
        health = getattr(self.g, 'health', None)
        if health is not None:
            health.keys(max(Health.KEYS_SLOW, time.monotonic() - start), in_time=False)

    def _first_ok(self):
        """Whether the user's own worker is to be asked before GarlicSaves now."""
        if self.first is None:
            return False
        try:
            return self.first_allowed is None or bool(self.first_allowed())
        except Exception:
            return False

    def _derive_first(self, c, d, rec):
        """Keys from the user's own worker, asked before GarlicSaves (1.56.0). Its timings don't feed GarlicSaves' health
        (rec.by_local), and it leaves GarlicSaves' busy streak and pause as they are: GarlicSaves wasn't asked."""
        key = self.first.derive(d[:16].hex(), d[16:].hex(), wanted=lambda: still_waiting(c))
        rec.saw(0, 'first', getattr(self.first, 'SERVICE', None))
        with self._lock:
            self.first_keys += 1
        return key

    def _keys(self, c, d, rec):
        """Transfer keys for one request. With the user's own worker to be asked first (1.56.0): that worker, and when it
        gives no keys while the asker still waits, what follows. Without a local worker: GarlicSaves, holding while it
        is paused (1.37.2). With one: the local worker when GarlicSaves is degraded (rate limited, busy, or the pause is
        on) or when a GarlicSaves try gives no keys and the asker still waits; otherwise GarlicSaves, as normal. A
        fallback that is the worker asked first already isn't asked again for the same request."""
        if self._first_ok():
            try:
                return self._derive_first(c, d, rec)
            except Exception as e:
                self.log('Your PS5 gave no keys (%s), so %s' % (
                    _first_why(e), 'GarlicSaves is asked' if still_waiting(c) else 'the request ends'))
                if not still_waiting(c):
                    raise
                if self.local is self.first:
                    if not self._hold(c, rec):
                        raise GarlicError('held while GarlicSaves was busy')
                    return self.g.derive(d[:16].hex(), d[16:].hex(), on_request=rec.sent, on_status=rec.saw,
                                         wanted=lambda: still_waiting(c), **self._queue_kw(rec))
        if not self._local_ok():
            if not self._hold(c, rec):
                raise GarlicError('held while GarlicSaves was busy')
            return self.g.derive(d[:16].hex(), d[16:].hex(), on_request=rec.sent, on_status=rec.saw,
                                 wanted=lambda: still_waiting(c), **self._queue_kw(rec))
        if self.paused() or self._degraded():
            try:
                return self._derive_local(c, d, rec)
            except Exception as e:
                self._local_failed(e)
                if not still_waiting(c):
                    raise
        if self._holds() and self.g.limited():  # GitHub #253: the fallback gave none; GarlicSaves' limit is waited out
            if not self._hold(c, rec, limit_only=True):
                raise GarlicError('held while GarlicSaves was busy')
        return self._race(c, d, rec)

    def _local_failed(self, error):
        """The fallback gave no keys. Its failures are left out of the details (their text could quote a server), except
        a refusal for this computer's clock, which is fixed words and the one the player can fix (ClockRefused)."""
        if isinstance(error, ClockRefused):
            self.log('Key service: %s' % error)

    def _race(self, c, d, rec):
        """GarlicSaves first; the fallback too, in parallel, as soon as GarlicSaves' first request fails or is refused,
        GarlicSaves gives up, or KEY_HEDGE_AFTER seconds pass without keys (1.52.0). The first keys are used; the other
        try is called off (GarlicSaves through wanted(); the fallback's answer, if any, is dropped). When neither gives
        keys, GarlicSaves' error is raised (the fallback's when GarlicSaves gave none)."""
        start = time.monotonic()
        lock = threading.Lock()
        box = {}                                # 'key', 'by' ('garlic'|'local'), 'gerr', 'lerr', 'gdone', 'ldone'
        hedge = threading.Event()

        def wanted():
            with lock:
                return 'key' not in box and still_waiting(c)

        def saw(n, status, retry_after=None):
            rec.saw(n, status, retry_after)
            if status in ('network', 'failed') + NOT_CAPACITY:
                hedge.set()

        def run(which, fn):
            try:
                k = fn()
                with lock:
                    if 'key' not in box:
                        box['key'], box['by'] = k, which
            except BaseException as e:          # noqa: B036 - kept to raise later
                with lock:
                    box[which[0] + 'err'] = e
            finally:
                with lock:
                    box[which[0] + 'done'] = True

        # one ppr_derive job at GarlicSaves for this derivation (1.56.0): the fallback is the hedge, not a second job
        # there (Garlic.derive's hedges). A request GarlicSaves doesn't answer at all is still sent again (PR #173).
        # GitHub #253: while requests wait in GarlicSaves' queue, its job goes on for as long as the asker waits (its own
        # limit), not FAILOVER_PRIMARY_WAIT: the fallback still starts beside it as before, and the first keys are used
        hold = self._holds()
        threading.Thread(target=run, daemon=True, args=('garlic', lambda: self.g.derive(
            d[:16].hex(), d[16:].hex(), timeout=None if hold else self.FAILOVER_PRIMARY_WAIT, on_request=rec.sent,
            on_status=saw, wanted=wanted, hedges=self.HEDGES_WITH_FALLBACK,
            **self._queue_kw(rec)))).start()
        local_started = False
        while True:
            with lock:
                got, gdone, ldone = 'key' in box, box.get('gdone'), box.get('ldone')
            if got or (gdone and (ldone or not local_started and not self._local_ok())) or (local_started and gdone and ldone):
                break
            if not still_waiting(c):
                break
            if (not local_started and (gdone or hedge.is_set() or time.monotonic() - start >= self.KEY_HEDGE_AFTER)
                    and self._local_ok()):
                local_started = True
                why = ('GarlicSaves gave no keys' if gdone else "GarlicSaves' request failed" if hedge.is_set()
                       else 'no keys from GarlicSaves after %d s' % self.KEY_HEDGE_AFTER)
                self.log('Key service: %s, so %s is asked too' % (why, getattr(self.local, 'SERVICE', 'the fallback')))
                threading.Thread(target=run, daemon=True, args=('local', lambda: self.local.derive(
                    d[:16].hex(), d[16:].hex(), wanted=wanted))).start()
            time.sleep(self.TICK)
        with lock:
            key, by, gerr, lerr = box.get('key'), box.get('by'), box.get('gerr'), box.get('lerr')
        if lerr is not None:
            self._local_failed(lerr)
        if key is not None and by == 'garlic':
            return key
        self._mark_busy(start)                  # GarlicSaves was too slow, failed or refused: the next goes local first
        if key is not None:
            self._served_by_local(rec)
            return key
        raise gerr or lerr or GarlicError('derive: no keys before the asker gave up')

    def _after(self, rec, answered):
        """Note how this derivation went, in the client's health and in the busy streak (see above): keys in time or not.
        A refusal is about the sign-in, not how busy GarlicSaves is; neither is a derivation that sent nothing (held) or
        that was given up within seconds (a cancelled job)."""
        if rec.by_local:
            return                              # the local worker served it: not a GarlicSaves health or busy signal
        wait = self._asker_wait()
        in_time = answered and (wait is None or rec.seconds < wait)
        busy = not in_time and (answered or rec.reason() not in NOT_CAPACITY + ('held',)) and rec.seconds >= Health.KEYS_SLOW
        health = getattr(self.g, 'health', None)
        if health is not None and (in_time or busy):
            health.keys(rec.seconds, in_time)
        paused = None
        with self._lock:
            if in_time:
                self._busy = 0
            elif busy:
                self._busy += 1
                if self._busy >= self.BUSY_IN_A_ROW:
                    self._busy, self._paused_until = 0, time.monotonic() + self.PAUSE
                    paused = self._paused_until
        if paused is not None:
            self._keep_pause(paused)
            self.log('Key service: GarlicSaves was too busy for %d tries in a row, so Save Garage asks it nothing '
                     'for %d s' % (self.BUSY_IN_A_ROW, self.PAUSE))


class _Runner:
    """One service's try at a save job in FailoverGarlic's race: its own output path, its own stop, and how it ended."""

    def __init__(self, name, private, reason=None, early=False):
        self.name, self.private, self.reason, self.early = name, private, reason, early
        self.stop = threading.Event()
        self.started = time.monotonic()
        self.outcome = None                     # ('ok', value) or ('err', exception), once it has ended
        self.checked = None                     # the caller's check refused its result: that error
        self.handled = False


def _discard(path):
    """Remove a file or a folder that a try left, if it is there."""
    if not path:
        return
    for p in (path, path + '.zip'):
        try:
            if os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p, ignore_errors=True)
            else:
                os.remove(p)
        except OSError:
            pass


class FailoverGarlic:
    """GarlicSaves with a fallback for the save crypto: a worker on the user's own console, or Save Garage's backup
    service (relayworker.RelayCrypto). Every other attribute is GarlicSaves' own. .failovers counts the backup's tries.

    With a fallback the user lets step in (allowed), decrypt, encrypt and resign are a race of at most two tries, one per
    service, each writing to a path of its own (1.51.0):
      * GarlicSaves goes first. The backup starts too (a "hedge") as soon as one of these holds, and then whichever
        finishes first with a good result is used: GarlicSaves answered a 5xx or nothing (once is enough; GarlicSaves
        is asked again meanwhile), its queue is long by its own numbers (LONG_QUEUE, LONG_ETA, when it gives them), the
        job is still queued after HEDGE_AFTER seconds, still being sent after SEND_HEDGE, or on a worker for RUN_HEDGE,
        and the backup says it is idle (its status, asked at most every STATUS_EVERY seconds). When the backup can't say
        (an older relay, a worker on the user's own console) it is tried once after EARLY_AFTER seconds queued. A
        backup that is busy, has a queue, is down or off gets no hedge.
      * When GarlicSaves fails in a way that isn't about the save or the sign-in (RETRYABLE, or its worker's CoW step,
        WORKER_FAILED), the backup does the job, waiting out its busy answers; once a hedge has failed for being busy,
        it gets this one more try. A refusal (400, 401/403) or a job that failed on the save itself never goes to it.
      * Right after a job the backup did because GarlicSaves' queue was long (Garlic.queue_busy), the backup goes first,
        and GarlicSaves gets the job too after PRIMARY_DELAY seconds, or at once if the backup fails.
    Exactly one result is used: the first try to end with a result that passes the caller's check (check=, a callable
    given the result's path; a result it refuses is a ResultRefused, so the other service is asked: 1.52.0, a damaged
    decrypted copy from GarlicSaves goes to the backup at once) wins, under a lock; only its output is moved to the path asked for, the other try is called
    off (GarlicSaves' job is never downloaded; the backup's request is cut) and whatever it wrote is removed. A hedge
    takes the backup's one place at a time (the relay takes one request per address), so two saves at once never send
    it two. Cancel (primary.stop) stops both at once.

    allowed, when given, is asked before the backup starts (the user's "use the backup service" setting); while it says
    no, nothing goes to the backup and GarlicSaves does the job alone, as before 1.51.0, in the paths asked for.
    notify(op, phase, error) hears about the backup: 'start' (error: QueueBusy for a hedge, or what GarlicSaves raised),
    then 'done', 'failed' (error: what it raised), 'superseded' (GarlicSaves finished first; it was called off), and
    'resume' after a hedge failed (GarlicSaves carries on). progress(op, info), passed per call as on_progress, hears
    which service is working: {'service': 'garlic', 'backup' or 'both', 'status', 'position', 'eta', 'waited'}.

    first (1.56.0, "Use it first"): the primary is the user's own worker (localworker.LocalWorker) and the fallback is
    GarlicSaves' side (a FailoverGarlic of GarlicSaves and its backup, or GarlicSaves alone), which keeps its own race.
    True, or a callable asked before each job; while it says no, the job goes to the fallback as if this layer weren't
    there. Each job goes to the worker alone, into a path of its own; a result that passes the check is moved into place
    and used ('own' to notify), and any failure (no connection, a timeout, a failed job, a refused result) sends the job
    to the fallback ('start', then 'done' or 'failed'). progress hears {'service': 'worker'} while the worker has it.
    Cancel (the fallback's stop) ends the wait at once; whatever the worker still sends is thrown away. Every other
    attribute is the fallback's."""
    RETRYABLE = (RateLimited, Unavailable, NetworkError, JobTimedOut, BadResult)
    # a job GarlicSaves' worker ran and failed in a way that is about its own console, not the save: tried once on the
    # fallback (another console) too. 'Cannot finalize the populated CoW image' is the encrypt worker's last step (the
    # kernel's CoW conversion of the filled image); what Save Garage sends is checked for it first (encsave.check_cow,
    # and from 1.57.0 a data region the worker can't finish, which failed the same on every console: cow_unaligned).
    # When the fallback fails as well, GarlicSaves' own error is the one raised, so the page names it (enc_cow_failed).
    WORKER_FAILED = ('populated CoW image',)
    EARLY_HOLD = 300        # seconds with no hedge after the fallback was busy, limiting or unreachable on one
    HEDGE_AFTER = 15        # seconds queued at GarlicSaves before an idle backup starts too
    SEND_HEDGE = 30         # seconds of sending the save to GarlicSaves, with no job ID yet, before an idle backup starts
    EARLY_AFTER = 60        # seconds queued before a backup that can't tell its state is tried once
    LONG_QUEUE = 3          # GarlicSaves puts the job this far back in its queue (when it says): the backup starts now
    LONG_ETA = 45           # or says it starts in this many seconds or more
    RUN_HEDGE = 120         # seconds on a GarlicSaves worker before an idle backup starts too
    PRIMARY_DELAY = 30      # backup first: seconds before GarlicSaves gets the job too
    STATUS_EVERY = 10       # seconds the backup's status is used for before it is asked again
    TICK = 0.1              # seconds between two looks at the race
    BACKUP_TRIES = 2        # tries of the backup per job at most: a hedge, then one after GarlicSaves failed
    NOT_FREE = ('busy', 'queued', 'down', 'off')

    def __init__(self, primary, fallback, allowed=None, notify=None, first=None):
        self.primary, self.fallback = primary, fallback
        self.allowed, self.notify = allowed, notify
        self.first = first                      # the user's own worker first (see above), None: GarlicSaves first
        self.failovers = {'decrypt': 0, 'encrypt': 0, 'resign': 0}
        self.early_hold_until = 0.0
        self._lock = threading.Lock()
        self._gate = threading.Semaphore(1)     # one backup request at a time from this installation
        self._status = {'value': None, 'at': None, 'busy': False}

    def _tell(self, op, phase, error):
        if self.notify is not None:
            try:
                self.notify(op, phase, error)
            except Exception:                                   # a log line must never change the job's outcome
                pass

    def _can_failover(self):
        return self.fallback is not None and (self.allowed is None or self.allowed())

    def _early_ok(self):
        """Whether a hedge may go to the fallback now: allowed, and not just after it was busy on one."""
        with self._lock:
            held = time.monotonic() < self.early_hold_until
        return not held and self._can_failover()

    def _hold_early(self):
        with self._lock:
            self.early_hold_until = time.monotonic() + self.EARLY_HOLD

    def backup_state(self):
        """The backup's state as last heard: 'idle', 'queued', 'busy', 'down', 'off' or 'unknown' (it can't say), or
        None while the first answer is awaited. Asks again in the background once STATUS_EVERY seconds have passed."""
        fn = getattr(self.fallback, 'status', None)
        if fn is None:
            return 'unknown'
        now = time.monotonic()
        with self._lock:
            st = self._status
            fresh = st['at'] is not None and now - st['at'] < self.STATUS_EVERY
            if fresh or st['busy']:
                return st['value']
            st['busy'] = True

        def ask():
            try:
                v = fn()
            except Exception:
                v = 'unknown'
            with self._lock:
                self._status.update(value=v if v in self.NOT_FREE + ('idle', 'unknown') else 'unknown',
                                    at=time.monotonic(), busy=False)
        threading.Thread(target=ask, daemon=True).start()
        return st['value']

    def _prefer_backup(self, outage):
        """The next jobs go to the backup first for a while (Garlic.set_queue_busy): QUEUE_BACKOFF after a long queue,
        OUTAGE_BACKOFF when GarlicSaves didn't answer."""
        seconds = getattr(self.primary, 'OUTAGE_BACKOFF', None) if outage else None
        if seconds is not None:
            try:
                return self.primary.set_queue_busy(True, seconds)
            except TypeError:                   # a stand-in for GarlicSaves without the span
                pass
        self.primary.set_queue_busy(True)

    def _failover_error(self, e):
        """Whether GarlicSaves' error e may send the job to the backup."""
        return isinstance(e, self.RETRYABLE) or (isinstance(e, JobFailed) and any(t in str(e) for t in self.WORKER_FAILED))

    # ---- without GarlicSaves' job details (a primary that isn't a Garlic): one try, then the fallback once
    def _run_simple(self, op, args, kw):
        try:
            return getattr(self.primary, op)(*args, **kw)
        except self.RETRYABLE as e:
            if not self._can_failover():
                raise
            return self._run_fallback(op, args, kw, e)
        except JobFailed as e:
            if not self._can_failover() or not any(t in str(e) for t in self.WORKER_FAILED):
                raise
            try:
                return self._run_fallback(op, args, kw, e)
            except Cancelled:
                raise
            except Exception:
                raise e from None

    def _run_fallback(self, op, args, kw, reason):
        with self._lock:
            self.failovers[op] += 1
        self._tell(op, 'start', reason)
        try:
            out = getattr(self.fallback, op)(*args, **kw)
        except Exception as e:
            self._tell(op, 'failed', e)
            raise
        self._tell(op, 'done', None)
        return out

    def _run(self, op, args, kw):
        kw = dict(kw)
        check = kw.pop('check', None)
        progress = kw.pop('on_progress', None)
        if self.first:
            return self._run_first(op, list(args), kw, check, progress)
        if not isinstance(self.primary, Garlic):
            return self._run_simple(op, args, kw)
        if not self._can_failover():            # GarlicSaves alone, in the paths asked for, as before 1.51.0
            if progress is not None:
                kw['on_progress'] = lambda info: self._report(progress, 'garlic', info)
            out = getattr(self.primary, op)(*args, **kw)
            if check is not None:
                check(out)
            return out
        return self._race(op, list(args), kw, check, progress)

    # ---- the user's own worker first (first, 1.56.0)
    def _first_now(self):
        if self.first is True:
            return True
        try:
            return callable(self.first) and bool(self.first())
        except Exception:
            return False

    def _to_fallback(self, op, args, kw, check, progress):
        """The job on the fallback, GarlicSaves' side: a FailoverGarlic takes the check and the progress itself (its race);
        GarlicSaves alone takes the progress, and the check is made here."""
        kw = dict(kw)
        fb = self.fallback
        if isinstance(fb, FailoverGarlic):
            if check is not None:
                kw['check'] = check
            if progress is not None:
                kw['on_progress'] = progress
            return getattr(fb, op)(*args, **kw)
        if isinstance(fb, Garlic) and progress is not None:
            kw['on_progress'] = lambda info: self._report(progress, 'garlic', info)
        out = getattr(fb, op)(*args, **kw)
        if check is not None:
            check(out)
        return out

    def _run_first(self, op, args, kw, check, progress):
        at = 1 if op == 'decrypt' else 2
        name = 'out_dir' if op == 'decrypt' else 'out_path'
        if len(args) <= at:
            args += [None] * (at + 1 - len(args))
            args[at] = kw.pop(name)
        if not self._first_now():
            return self._to_fallback(op, args, kw, check, progress)
        final = str(args[at])
        tag = uuid.uuid4().hex[:12]
        if op == 'decrypt':
            private = os.path.join(final, '.sg-own-%s' % tag)
        else:
            folder, base = os.path.split(final)
            private = os.path.join(folder, '.%s.sg-own-%s' % (base, tag))
        a = list(args); a[at] = private
        own_kw = {k: v for k, v in kw.items() if k == 'on_status'}
        if progress is not None:
            self._report(progress, 'worker', {'status': 'running'})
        box, lock, done = {'gone': False}, threading.Lock(), threading.Event()

        def run():
            try:
                box['val'] = getattr(self.primary, op)(*a, **own_kw)
            except BaseException as e:          # noqa: B036 - raised or handed to the fallback below
                box['err'] = e
            finally:
                with lock:
                    done.set()
                    gone = box['gone']
                if gone:
                    _discard(private)           # cancelled meanwhile: its output is never used
        threading.Thread(target=run, daemon=True).start()
        stop = getattr(self.fallback, 'stop', None)
        while not done.wait(self.TICK):
            if isinstance(stop, threading.Event) and stop.is_set():
                with lock:
                    box['gone'] = True
                    finished = done.is_set()
                if finished:
                    _discard(private)
                raise Cancelled()
        error, checked = box.get('err'), None
        if error is None:
            val = box['val']
            try:
                if check is not None:
                    check(val)
            except Cancelled:
                _discard(private)
                raise
            except BaseException as e:          # noqa: B036 - the worker's result was turned down: GarlicSaves may do better
                checked, error = e, ResultRefused('worker', e)
            else:
                try:
                    val = self._place(op, val, final)
                finally:
                    _discard(private)
                self._tell(op, 'own', None)
                return val
        _discard(private)
        if not isinstance(error, Exception) or isinstance(error, Cancelled):
            raise error
        if not self._can_failover():
            raise checked if checked is not None else error
        with self._lock:
            self.failovers[op] += 1
        self._tell(op, 'start', error)
        try:
            out = self._to_fallback(op, args, kw, check, progress)
        except Exception as e:
            self._tell(op, 'failed', e)
            raise
        self._tell(op, 'done', None)
        return out

    @staticmethod
    def _place(op, val, final):
        """A try's result, written to a path of its own, moved to the path asked for: a decrypted folder into the folder
        asked for (over what is there, as an unzip would), an image to its path. Returns where it is now."""
        if op == 'decrypt':
            top = os.path.basename(os.path.normpath(val))
            dest = os.path.join(final, top)
            if os.path.isdir(dest):             # a folder already there: the result goes over it, as an unzip would
                shutil.copytree(val, dest, dirs_exist_ok=True)
            else:
                os.replace(val, dest)
            return dest
        os.replace(val, final)
        return final

    @staticmethod
    def _report(progress, service, info, backup=False):
        try:
            progress({'service': service, 'status': (info or {}).get('status'), 'position': (info or {}).get('position'),
                      'eta': (info or {}).get('eta'), 'waited': (info or {}).get('waited'), 'backup': backup})
        except Exception:
            pass

    def _race(self, op, args, kw, check, progress):
        at = 1 if op == 'decrypt' else 2
        name = 'out_dir' if op == 'decrypt' else 'out_path'
        if len(args) <= at:
            args += [None] * (at + 1 - len(args))
            args[at] = kw.pop(name)
        final = str(args[at])
        tag = uuid.uuid4().hex[:12]

        def private(who):
            if op == 'decrypt':
                return os.path.join(final, '.sg-%s-%s' % (who, tag))
            folder, base = os.path.split(final)
            return os.path.join(folder, '.%s.sg-%s-%s' % (base, who, tag))

        lock, changed = threading.Lock(), threading.Event()
        race = {'closed': False, 'winner': None, 'progress': {}, 'trouble': None, 'order': [], 'tries': 0, 'all': []}
        runners = {}
        user_stop = getattr(self.primary, 'stop', None)
        backup_kw = {k: v for k, v in kw.items() if k == 'on_status'}
        stoppable = getattr(self.fallback, 'STOPPABLE', False)

        def finish(r, outcome):
            with lock:
                r.outcome = outcome
                race['order'].append(r)
                closed = race['closed']
            if closed:
                _discard(r.private)             # the race is over: this try's output is never used
            changed.set()

        def run(r, call):
            try:
                val = call()
            except BaseException as e:
                return finish(r, ('err', e))
            if check is not None:
                try:
                    check(val)
                except Cancelled:
                    return finish(r, ('err', Cancelled()))
                except BaseException as e:      # the caller turned this result down: the other service may do better
                    r.checked = e
                    return finish(r, ('err', ResultRefused(r.name, e)))
            finish(r, ('ok', val))

        def start_primary():
            r = runners['primary'] = _Runner('garlic', private('garlic'))
            race['all'].append(r)
            a = list(args); a[at] = r.private

            def prog(info):
                with lock:
                    race['progress'] = dict(info)
                changed.set()

            def trouble(e):
                with lock:
                    race['trouble'] = e
                changed.set()
            pkw = dict(kw, stop=r.stop, on_progress=prog, on_trouble=trouble)
            threading.Thread(target=run, args=(r, lambda: getattr(self.primary, op)(*a, **pkw)), daemon=True).start()

        def start_backup(reason, early):
            """Start the backup (the gate is held already). early: a hedge, which asks the backup once only."""
            race['tries'] += 1
            r = runners['backup'] = _Runner('backup', private('backup') + '-%d' % race['tries'], reason, early)
            race['all'].append(r)
            with self._lock:
                self.failovers[op] += 1
            self._tell(op, 'start', reason)
            a = list(args); a[at] = r.private
            bkw = dict(backup_kw)
            if early and getattr(self.fallback, 'BUSY_TRIES', None):
                bkw['busy_tries'] = 1
            if stoppable:
                bkw['stop'] = r.stop

            def call():
                try:
                    return getattr(self.fallback, op)(*a, **bkw)
                finally:
                    self._gate.release()
            threading.Thread(target=run, args=(r, call), daemon=True).start()

        def gate(blocking):
            """The backup's one place: at once (a hedge), or waiting for it while watching for Cancel."""
            if not blocking:
                return self._gate.acquire(blocking=False)
            while not self._gate.acquire(timeout=self.TICK):
                if user_stop is not None and user_stop.is_set():
                    raise Cancelled()
            return True

        def win(r):
            with lock:
                race['closed'], race['winner'] = True, r
                done = [x for x in runners.values() if x is not r and x.outcome is not None]
                still = [x for x in runners.values() if x is not r and x.outcome is None]
            for x in runners.values():
                if x is not r:
                    x.stop.set()
            for x in done:
                _discard(x.private)
            val = r.outcome[1]
            try:
                val = self._place(op, val, final)
            finally:
                _discard(r.private)
            if r.name == 'backup':
                self._tell(op, 'done', None)
                primary = runners.get('primary')
                down = race['trouble'] is not None or (primary is not None and primary.outcome is not None and
                                                        isinstance(primary.outcome[1], (Unavailable, NetworkError)))
                if r.early and primary is not None and race['progress'].get('status') in ('queued', 'pending', 'sending', None):
                    # from when the backup finished; longer when GarlicSaves wasn't answering or never took the save
                    self._prefer_backup(down or race['progress'].get('status') in ('sending', None))
                elif not r.early and down:
                    self._prefer_backup(True)   # GarlicSaves failed this one for want of an answer: the next goes to the backup first
            elif any(x.name == 'backup' for x in still):
                self._tell(op, 'superseded', None)
            return val

        def hedge_reason(now, t0):
            """Why the backup should start too, now, or None. Each reason needs an idle backup, or ('free') one that is
            idle or can't tell its state; its state is asked only once a reason holds."""
            with lock:
                prog, trouble = dict(race['progress']), race['trouble']
            st, waited = prog.get('status'), prog.get('waited') or 0
            found = []
            if trouble is not None:
                why = ('GarlicSaves answered HTTP %d' % trouble.status if isinstance(trouble, Unavailable)
                       else 'GarlicSaves is limiting requests' if isinstance(trouble, RateLimited)
                       else 'no answer from GarlicSaves')
                found.append((QueueBusy(why + ', asking it again meanwhile'), 'free'))
            if st in (None, 'sending'):
                sending = now - t0
                if sending >= self.SEND_HEDGE:
                    found.append((QueueBusy('no job ID from GarlicSaves after %d s' % round(sending)),
                                  'free' if sending >= self.EARLY_AFTER else 'idle'))
            elif st in ('queued', 'pending'):
                pos, eta = prog.get('position'), prog.get('eta')
                if pos is not None and pos >= self.LONG_QUEUE:
                    found.append((QueueBusy('number %d in its queue' % pos), 'free'))
                elif eta is not None and eta >= self.LONG_ETA:
                    found.append((QueueBusy('about %d s before it starts' % eta), 'free'))
                if waited >= self.HEDGE_AFTER:
                    found.append((QueueBusy('still queued after %d s' % round(waited)),
                                  'free' if waited >= self.EARLY_AFTER else 'idle'))
            elif st == 'running' and (prog.get('running') or 0) >= self.RUN_HEDGE:
                found.append((QueueBusy('still on its worker after %d s' % round(prog['running'])), 'idle'))
            if not found:
                return None
            state = self.backup_state()
            return next((why for why, need in found if state == 'idle' or (need == 'free' and state == 'unknown')), None)

        def failure(r):
            e = r.outcome[1]
            return r.checked if r.checked is not None else e

        t0 = time.monotonic()
        last_emit = (None, 0.0)
        if self.primary.queue_busy() and self._early_ok() and self.backup_state() not in self.NOT_FREE and gate(False):
            # backup first, right after it did a job because GarlicSaves' queue was long (its state, when not yet known,
            # doesn't hold it up)
            start_backup(QueueBusy('its queue was backed up a moment ago'), early=True)
        else:
            start_primary()
        try:
            while True:
                if user_stop is not None and user_stop.is_set():
                    raise Cancelled()
                with lock:                      # a backup's end first, so two ends at once are taken in a fixed order
                    ended = sorted((r for r in race['order'] if not r.handled), key=lambda r: r.name != 'backup')
                for r in ended:
                    r.handled = True
                    kind, e = r.outcome
                    if kind == 'ok':
                        return win(r)
                    backup, primary = runners.get('backup'), runners.get('primary')
                    if isinstance(e, Cancelled) and (user_stop is not None and user_stop.is_set()):
                        raise Cancelled()
                    if r is primary:
                        if not self._failover_error(e):
                            raise failure(r)        # about the save or the sign-in: never the backup's to do
                        if backup is not None:
                            outcome = backup.outcome
                            if outcome is None:
                                continue            # the backup is at it already
                            if outcome[0] == 'ok':
                                return win(backup)  # completed since this pass took its snapshot
                        if (backup is None or (isinstance(outcome[1], self.RETRYABLE) and backup.checked is None
                                                and race['tries'] < self.BACKUP_TRIES)) \
                                and self._can_failover():
                            gate(True)
                            start_backup(e, early=False)
                            continue
                        raise failure(r)
                    # the backup ended without a result
                    self._tell(op, 'failed', e)
                    if r is not backup:
                        continue                    # an earlier try; a later one is under way already
                    if r.early and isinstance(e, self.RETRYABLE) and r.checked is None:
                        self._hold_early()          # busy, limiting or unreachable: no hedge for a while
                    if primary is None:
                        self._tell(op, 'resume', None)
                        start_primary()
                        continue
                    outcome = primary.outcome
                    if outcome is None:
                        self._tell(op, 'resume', None)
                    elif outcome[0] == 'ok':
                        return win(primary)
                    else:                           # both failed
                        pe = failure(primary)
                        if r.early and isinstance(e, self.RETRYABLE) and r.checked is None \
                                and self._failover_error(primary.outcome[1]) and race['tries'] < self.BACKUP_TRIES and self._can_failover():
                            gate(True)
                            start_backup(primary.outcome[1], early=False)
                            continue
                        if isinstance(primary.outcome[1], JobFailed) or r.early or \
                                (primary.checked is not None and r.checked is None):
                            raise pe                # GarlicSaves' own error (or its refused result) names the trouble
                        raise failure(r)
                now = time.monotonic()
                backup, primary = runners.get('backup'), runners.get('primary')
                if primary is None and now - t0 >= self.PRIMARY_DELAY:
                    start_primary()             # the backup is slow too: GarlicSaves gets the job as well
                elif backup is None and primary is not None and primary.outcome is None and self._early_ok():
                    reason = hedge_reason(now, t0)
                    if reason is not None and gate(False):
                        start_backup(reason, early=True)
                if progress is not None:
                    b_on = backup is not None and backup.outcome is None
                    p_on = primary is not None and primary.outcome is None
                    service = 'both' if b_on and p_on else 'backup' if b_on else 'garlic'
                    with lock:
                        info = dict(race['progress'])
                    key = (service, info.get('status'), info.get('position'), info.get('eta'))
                    if key != last_emit[0] or now - last_emit[1] >= 1:
                        last_emit = (key, now)
                        self._report(progress, service, info, b_on)
                changed.wait(self.TICK)
                changed.clear()
        finally:
            with lock:
                race['closed'] = True
                left = [r for r in race['all'] if r.outcome is not None and r is not race['winner']]
            for r in race['all']:
                r.stop.set()
            for r in left:
                _discard(r.private)

    def decrypt(self, *a, **k):
        return self._run('decrypt', a, k)

    def encrypt(self, *a, **k):
        return self._run('encrypt', a, k)

    def resign(self, *a, **k):
        return self._run('resign', a, k)

    def __getattr__(self, name):                               # everything else (sign_in, health, reachable, key, ...)
        if name in ('primary', 'fallback', 'first'):           # not set yet (a copy being made): never a loop
            raise AttributeError(name)
        return getattr(self.fallback if self.first else self.primary, name)
