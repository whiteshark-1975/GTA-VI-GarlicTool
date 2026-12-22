# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
#
# The protocol client here follows GarlicTransfer's electron/local_worker.cjs by earthonion
# (https://github.com/earthonion/GarlicTransfer, GPL-3.0; release 0.4.15, commit 803c0e4), rewritten in Python for Save
# Garage in November 2026: the same frames in the same order, the same checks of each one, and a result that counts
# only once the helper has said "done". See CREDITS.md.
"""The local worker: an optional stand-in for GarlicSaves (engine/garlic.py). It is a save helper on the user's own home
network, which the user starts with GarlicTransfer; Save Garage only connects to it. It derives the transfer keys and
decrypts, encrypts and re-signs saves as GarlicSaves does, with no account and no worker key. engine/app.py uses it
when config.json in the data folder holds
    "worker": {"mode": "local", "host": "<address>", "keyPort": 9022, "jobPort": 9023, "use": "first" | "busy"}
which the Sign in step's "Use my own jailbroken PS5 (GarlicTransfer helper)" writes (1.56.0; use_of, and the order of
the services in engine/app.py's build_backends). diagnose() is its Test connection button.

The helper speaks plain TCP, without encryption or a password, so it belongs on the home network only.
- Key port (9022): the client sends 32 bytes, the 16-byte client value and then the 16-byte server value, and gets 40
  back: the keys and nonces Garlic.derive returns.
- Job port (9023): one job per connection, protocol garlic-local-v1. Each frame is a 4-byte big-endian length and that
  many bytes of JSON, an object with a "type":
    helper  {"type": "hello", "protocol": "garlic-local-v1", "platform": "ps5"}
    client  {"type": "job", "id": "<a new UUID>", "operation": "decrypt" | "encrypt" | "resign", "params": {...}}
    helper  {"type": "file_request", "job_id": ...}
    client  {"type": "file_data", "job_id": ..., "size": n}, then n bytes: the input, a stored (uncompressed) ZIP
    helper  {"type": "result_start", "job_id": ..., "size": n}, then n bytes: the result, a ZIP
    client  {"type": "result_ok", "job_id": ...}
    helper  {"type": "status", "job_id": ..., "status": "done"}
  {"type": "log", "msg": ...} and {"type": "status", "status": "running"} may come in between, and
  {"type": "status", "status": "failed", "error": ...} ends a job that failed. Every frame after the greeting carries
  the job's ID.

Everything the helper sends is untrusted: a frame is at most MAX_FRAME bytes of JSON and is checked, an archive at most
MAX_ARCHIVE bytes, and a result is used only after "done": at most MAX_ENTRIES entries and MAX_UNPACKED bytes, and
names that pass the path guard Garlic.decrypt uses. A job that fails leaves no file behind, and an error never names
the helper's address (job details end up in bug reports).
"""
import ipaddress, json, os, re, shutil, socket, stat, struct, tempfile, time, uuid, zipfile, zlib

import garlic

KEY_PORT, JOB_PORT = 9022, 9023             # the helper's ports
PROTOCOL = 'garlic-local-v1'
OPERATIONS = ('decrypt', 'encrypt', 'resign')
# a decrypt job's parameters: the whole sce_sys back (param.sfo, keystone, icon0.png), not param.sfo alone
DECRYPT_PARAMS = {'include_sce_sys': True}
KEY_REQUEST, KEY_ANSWER = 32, 40            # the bytes of a key request and of its answer
MAX_FRAME = 64 * 1024                       # bytes of JSON in one frame, either way (GarlicTransfer refuses 128 KiB)
MAX_ARCHIVE = 256 * 1024 * 1024             # bytes of an input or a result archive (a save image is at most 20 MiB)
MAX_UNPACKED = 512 * 1024 * 1024            # bytes a result archive may unpack to, all its files together
MAX_ENTRIES = 4096                          # entries in a result archive
CHUNK = 64 * 1024                           # bytes read or written at a time
CONNECT_TIMEOUT = 5                         # seconds to connect and be greeted (GarlicTransfer's wait)
JOB_TIMEOUT = 600                           # seconds a whole job may take on the local worker
KEY_TIMEOUT = 28                            # seconds a key request may take (Garlic.derive's: the transfer code waits 30)
CHECK_TIMEOUT = 3                           # seconds check() gives each port
SAFE_INTEGER = 2 ** 53 - 1                  # the largest size a frame carries exactly (JavaScript's Number.isSafeInteger)
# a host name: dot-separated labels of letters, digits, hyphens and underscores (Windows computer names can have those)
HOST_LABEL = r'[A-Za-z0-9_](?:[A-Za-z0-9_-]{0,61}[A-Za-z0-9_])?'
HOST_RE = re.compile(r'(?=.{1,253}$)%s(?:\.%s)*' % (HOST_LABEL, HOST_LABEL))
VALUE_RE = re.compile(r'[0-9A-Fa-f]{32}')   # a client or server value of a key request, 16 bytes in hex
ACCOUNT_RE = re.compile(r'[0-9A-Fa-f]{16}')  # a PSN account ID in hex, as Garlic.encrypt and Garlic.resign take it
# one part of an entry's name in a result archive: what comes out under the same name on Windows, macOS and Linux
NAME_PART_RE = re.compile(r'[^<>:"|?*/\\\x00-\x1f\x7f]{1,255}')
BAD_ZIP = (zipfile.BadZipFile, zipfile.LargeZipFile, EOFError, ValueError, NotImplementedError, RuntimeError, zlib.error)
NOT_HELPER = "local worker: the job port isn't the Garlic local save helper (%s)" % PROTOCOL


class LocalWorkerError(garlic.GarlicError):
    """The local worker failed a job or broke the protocol. Its text never holds the helper's address."""


class LocalNetworkError(LocalWorkerError, garlic.NetworkError):
    """No connection to the local worker, or it broke or closed before the end: engine/app.py takes it as it takes
    garlic.NetworkError (no answer from GarlicSaves). Its text starts with 'network: '."""


class LocalJobFailed(LocalWorkerError, garlic.JobFailed):
    """The helper ran the job and reported it failed (status 'failed'): engine/app.py takes it as it takes
    garlic.JobFailed, a problem with this one file only."""


def valid_host(host):
    """Whether host can be the local worker's address: an IP address or a host name, nothing else (no port, no scheme)."""
    if not isinstance(host, str) or not host:
        return False
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return HOST_RE.fullmatch(host) is not None


def setting(value):
    """config.json's "worker" setting, checked: (host, key port, job port). Raises ValueError saying what is wrong."""
    if not isinstance(value, dict) or value.get('mode') != 'local':
        raise ValueError('config.json\'s "worker" setting needs "mode": "local"')
    host = value.get('host')
    host = host.strip() if isinstance(host, str) else None
    if not valid_host(host):
        raise ValueError('config.json\'s "worker" setting needs "host": the IP address or host name of the local worker')
    ports = []
    for name, default in (('keyPort', KEY_PORT), ('jobPort', JOB_PORT)):
        port = value.get(name)
        port = default if port is None else port
        if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
            raise ValueError('config.json\'s "worker" setting: "%s" must be a port number from 1 to 65535' % name)
        ports.append(port)
    return host, ports[0], ports[1]


def from_config(value):
    """The LocalWorker config.json's "worker" setting asks for, or None when there is none (missing or null): GarlicSaves
    does the work then. A setting that can't be used still gives one, which fails every job with the reason and sends
    nothing, so a mistyped setting never sends saves to GarlicSaves instead."""
    if value is None:
        return None
    try:
        return LocalWorker(*setting(value))
    except ValueError as e:
        return LocalWorker(None, None, None, problem=str(e))


def greeting(msg):
    """Whether a first frame is the helper's greeting."""
    return msg.get('type') == 'hello' and msg.get('protocol') == PROTOCOL and msg.get('platform') == 'ps5'


def _why(e):
    """A connection error in a few words, without an address."""
    if isinstance(e, socket.gaierror):
        return 'address not found'
    if isinstance(e, ConnectionRefusedError):
        return 'connection refused'
    return (getattr(e, 'strerror', None) or type(e).__name__)[:80]


def _coded(error, code):
    """error, with a short fixed code for diagnose() (what the Test connection button says)."""
    error.code = code
    return error


def _code_of(e):
    """diagnose()'s code for a connection error."""
    if isinstance(e, socket.gaierror):
        return 'not_found'
    if isinstance(e, ConnectionRefusedError):
        return 'refused'
    return 'unreachable'


def _connect(host, port, timeout, what):
    """A connection to the helper's `what` port within `timeout` seconds, or LocalNetworkError."""
    if not valid_host(host):                    # never None, which would reach this computer
        raise LocalWorkerError('local worker: no valid address')
    try:
        sock = socket.create_connection((host, port), timeout=timeout)
    except socket.timeout:
        raise _coded(LocalNetworkError("network: the local worker's %s didn't answer within %g s" % (what, timeout)),
                     'timeout') from None
    except OSError as e:
        raise _coded(LocalNetworkError("network: no connection to the local worker's %s (%s)" % (what, _why(e))),
                     _code_of(e)) from None
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    return sock


def _not_json(name):
    raise ValueError('%s is not JSON' % name)


def _size(v):
    """A size from a frame, as JavaScript's Number.isSafeInteger takes it (1.0 is 1; 1.5, true, null and text are not
    sizes), else None."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or isinstance(v, float) and not v.is_integer():
        return None
    return int(v) if abs(v) <= SAFE_INTEGER else None


def _text(v, limit=200):
    """Text the helper sent, for an error: printable characters only, at most `limit` of them."""
    return ''.join(c for c in v if c.isprintable())[:limit].strip() if isinstance(v, str) else ''


class _Conn:
    """A connection to the helper: frames and raw bytes, every read and write before `deadline` (a time.monotonic()
    value); past it, late() is raised."""

    def __init__(self, sock, deadline, late):
        self.sock, self.deadline, self.late, self.buf = sock, deadline, late, b''

    def _arm(self):
        left = self.deadline - time.monotonic()
        if left <= 0:
            raise self.late()
        self.sock.settimeout(left)

    def _broke(self, e):
        return _coded(LocalNetworkError('network: the connection to the local worker broke (%s)' % _why(e)), 'closed')

    def chunk(self, limit):
        """At least 1 and at most `limit` bytes."""
        while not self.buf:
            self._arm()
            try:
                data = self.sock.recv(CHUNK)
            except socket.timeout:
                raise self.late() from None
            except OSError as e:
                raise self._broke(e) from None
            if not data:
                raise _coded(LocalNetworkError('network: the local worker closed the connection before it finished'),
                             'closed')
            self.buf = data
        out, self.buf = self.buf[:limit], self.buf[limit:]
        return out

    def exactly(self, n):
        parts, left = [], n
        while left:
            part = self.chunk(left)
            parts.append(part)
            left -= len(part)
        return b''.join(parts)

    def frame(self):
        """The next frame: a JSON object with a "type", of 1 to MAX_FRAME bytes."""
        size = struct.unpack('>I', self.exactly(4))[0]
        if not 0 < size <= MAX_FRAME:
            raise LocalWorkerError('local worker: invalid frame size (%d bytes)' % size)
        body = self.exactly(size)
        try:                                    # UTF-8 strictly (a byte-order mark is dropped), JSON without NaN or Infinity
            msg = json.loads(body.decode('utf-8-sig'), parse_constant=_not_json)
        except (ValueError, RecursionError):
            raise LocalWorkerError('local worker: invalid frame (not JSON)') from None
        if not isinstance(msg, dict) or not isinstance(msg.get('type'), str):
            raise LocalWorkerError('local worker: invalid frame (not an object with a type)')
        return msg

    def send(self, data):
        self._arm()
        try:
            self.sock.sendall(data)
        except socket.timeout:
            raise self.late() from None
        except OSError as e:
            raise self._broke(e) from None

    def send_frame(self, msg):
        body = json.dumps(msg, separators=(',', ':')).encode('utf-8')
        if len(body) > MAX_FRAME:
            raise LocalWorkerError('local worker: the job parameters are too large')
        self.send(struct.pack('>I', len(body)) + body)


def _remove(*paths):
    """Remove files and folders, quietly: what a job leaves when it ends."""
    for p in paths:
        try:
            if os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p)
            else:
                os.remove(p)
        except OSError:
            pass


def run_job(host, port, operation, params, archive, result, on_status=None, on_log=None,
            connect_timeout=CONNECT_TIMEOUT, timeout=JOB_TIMEOUT):
    """One job on the helper's job port, run as GarlicTransfer's runLocalWorkerJob runs it (electron/local_worker.cjs):
    `archive`, a stored ZIP, goes to the helper when it asks for it, and the result ZIP it sends back replaces the file
    `result` only once the helper has ended the job with "done"; until then it goes to a temporary file next to it.
    connect_timeout covers connecting and the greeting, timeout the whole job. on_status gets 'running' once the job is
    sent and 'done' at the end; on_log each line the helper logs (untrusted text). Returns the job's ID. Raises
    LocalNetworkError when there is no connection or it breaks or closes first, LocalWorkerError for anything else;
    `result` is left as it was then."""
    if not valid_host(host):
        raise LocalWorkerError('local worker: no valid address')
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise LocalWorkerError('local worker: invalid port')
    if operation not in OPERATIONS:
        raise LocalWorkerError('local worker: unsupported operation')
    if not isinstance(params, dict):
        raise LocalWorkerError('local worker: invalid job parameters')
    for t in (connect_timeout, timeout):
        if isinstance(t, bool) or not isinstance(t, (int, float)) or not 0 < t <= 86400:
            raise LocalWorkerError('local worker: invalid timeout')
    job_id = str(uuid.uuid4())
    folder = os.path.dirname(os.path.abspath(result))
    tmp = os.path.join(folder, '.%s.local-%s.tmp' % (os.path.basename(result), job_id))
    sock = out = None
    try:
        with open(archive, 'rb') as src:
            info = os.fstat(src.fileno())
            if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_ARCHIVE:
                raise LocalWorkerError('local worker: the input must be a ZIP archive of 1 byte to %d MiB'
                                       % (MAX_ARCHIVE >> 20))
            size = info.st_size
            start, handshake = time.monotonic(), min(connect_timeout, timeout)
            sock = _connect(host, port, handshake, 'job port')
            conn = _Conn(sock, start + handshake,
                         lambda: LocalNetworkError("network: the local worker's job port didn't greet within %g s" % handshake))
            if not greeting(conn.frame()):
                raise LocalWorkerError(NOT_HELPER)
            conn.deadline = start + timeout
            conn.late = lambda: LocalWorkerError('local worker: the job timed out after %g s' % timeout)
            conn.send_frame({'type': 'job', 'id': job_id, 'operation': operation, 'params': params})
            if on_status:
                on_status('running')
            sent = received = False
            while True:
                msg = conn.frame()
                if msg.get('job_id') != job_id:
                    raise LocalWorkerError('local worker: a frame for another job')
                kind = msg['type']
                if kind == 'log':
                    if not isinstance(msg.get('msg'), str):
                        raise LocalWorkerError('local worker: invalid log frame')
                    if on_log:
                        on_log(msg['msg'])
                elif kind == 'file_request':
                    if sent or received:
                        raise LocalWorkerError('local worker: asked for the input twice')
                    sent = True
                    conn.send_frame({'type': 'file_data', 'job_id': job_id, 'size': size})
                    src.seek(0)
                    left = size
                    while left:
                        part = src.read(min(left, CHUNK))
                        if not part:
                            raise LocalWorkerError('local worker: the input archive changed while it was sent')
                        conn.send(part)
                        left -= len(part)
                elif kind == 'result_start':
                    if not sent or received:
                        raise LocalWorkerError('local worker: a result it should not send (%s)'
                                               % ('a second one' if received else 'before the input'))
                    n = _size(msg.get('size'))
                    if n is None or not 0 < n <= MAX_ARCHIVE:
                        raise LocalWorkerError('local worker: invalid result archive size')
                    received = True
                    os.makedirs(folder, exist_ok=True)
                    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0), 0o600)
                    out = os.fdopen(fd, 'wb')
                    left = n
                    while left:
                        part = conn.chunk(min(left, CHUNK))
                        out.write(part)
                        left -= len(part)
                    conn.send_frame({'type': 'result_ok', 'job_id': job_id})
                elif kind == 'status':
                    status = msg.get('status')
                    if status == 'failed':
                        raise LocalJobFailed('local worker: %s' % (_text(msg.get('error')) or 'the job failed'))
                    if status == 'running':
                        continue
                    if status != 'done':
                        raise LocalWorkerError('local worker: unexpected job status')
                    if not received:
                        raise LocalWorkerError('local worker: finished without a complete result archive')
                    if conn.buf:
                        raise LocalWorkerError('local worker: data after the job finished')
                    out.flush()
                    os.fsync(out.fileno())
                    out.close()
                    out = None
                    os.replace(tmp, result)
                    if on_status:
                        on_status('done')
                    return job_id
                else:
                    raise LocalWorkerError('local worker: unexpected frame type')
    finally:
        if sock is not None:
            sock.close()
        if out is not None:
            out.close()
        _remove(tmp)


def _greet(host, port, timeout):
    """Connect to the job port and take its greeting, all within `timeout` seconds; then close the connection."""
    end = time.monotonic() + timeout
    sock = _connect(host, port, timeout, 'job port')
    try:
        conn = _Conn(sock, end,
                     lambda: LocalNetworkError("network: the local worker's job port didn't greet within %g s" % timeout))
        if not greeting(conn.frame()):
            raise LocalWorkerError(NOT_HELPER)
    finally:
        sock.close()


def check(host, key_port=KEY_PORT, job_port=JOB_PORT, timeout=CHECK_TIMEOUT):
    """Whether something answers at host as the local worker does, each port within `timeout` seconds: the job port with
    the garlic-local-v1 greeting (no job is sent: the connection closes after the greeting, as GarlicTransfer's client
    closes it for a helper it can't use), and the key port by taking the connection (it says nothing before a request,
    and none is sent, so no keys are derived). Returns {'ok': both answer, 'jobs': bool, 'keys': bool, 'error': why the
    first that didn't, or None}."""
    jobs = keys = False
    errors = []
    try:
        _greet(host, job_port, timeout)
        jobs = True
    except LocalWorkerError as e:
        errors.append(str(e))
    try:
        _connect(host, key_port, timeout, 'key port').close()
        keys = True
    except LocalWorkerError as e:
        errors.append(str(e))
    return {'ok': jobs and keys, 'jobs': jobs, 'keys': keys, 'error': errors[0] if errors else None}


def lan_address(host):
    """Whether host, an address valid_host takes, can be on the home network: an IP address must be a private, link-local
    or loopback one (192.168.x.x, 10.x.x.x, 172.16-31.x.x, 169.254.x.x, fd00::/8, fe80::/10, ...); a host name can't be
    told without looking it up, so it passes here (lan_names checks what it stands for)."""
    if not valid_host(host):
        return False
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return True
    return (ip.is_private or ip.is_link_local or ip.is_loopback) and not (ip.is_unspecified or ip.is_multicast)


def lan_names(host, port):
    """For a host name: whether every address it stands for is a home-network one (lan_address), True for an IP
    address, None when it can't be looked up (diagnose then says the address wasn't found)."""
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        pass
    try:
        found = {a[4][0] for a in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)}
    except (OSError, UnicodeError):
        return None
    return bool(found) and all(lan_address(a.split('%')[0]) for a in found)


def diagnose(host, key_port=KEY_PORT, job_port=JOB_PORT, timeout=CHECK_TIMEOUT):
    """check(), with what went wrong at each port as a short fixed code, for the app's Test connection button (and the
    greeting's protocol and platform when the job port answered as something else). Nothing is asked of either port:
    the job port's connection closes after its greeting, the key port's at once. Returns {'ok', 'jobs', 'keys',
    'jobsWhy', 'keysWhy', 'hello', 'error'}: a why is None when that port answered, else 'not_found' (the name doesn't
    resolve), 'refused' (nothing listens there), 'timeout' (no answer, a firewall or a PS5 that is off or asleep),
    'unreachable' (another network error), 'closed' (it hung up before greeting), 'no_greeting' (connected, but no
    greeting in time), 'not_helper' (a greeting that isn't garlic-local-v1 from a ps5: 'hello' then says what it was) or
    'bad_frame' (something that isn't a frame of the protocol). 'error' is check()'s text for the first that failed."""
    out = {'ok': False, 'jobs': False, 'keys': False, 'jobsWhy': None, 'keysWhy': None, 'hello': None, 'error': None}
    errors = []
    end = time.monotonic() + timeout
    try:
        sock = _connect(host, job_port, timeout, 'job port')
        try:
            conn = _Conn(sock, end, lambda: _coded(LocalNetworkError(
                "network: the local worker's job port didn't greet within %g s" % timeout), 'no_greeting'))
            msg = conn.frame()
            if greeting(msg):
                out['jobs'] = True
            else:
                out['jobsWhy'] = 'not_helper'
                out['hello'] = {'type': _text(msg.get('type'), 40), 'protocol': _text(msg.get('protocol'), 40),
                                'platform': _text(msg.get('platform'), 40)}
                errors.append(NOT_HELPER)
        finally:
            sock.close()
    except LocalWorkerError as e:
        out['jobsWhy'] = getattr(e, 'code', None) or 'bad_frame'
        errors.append(str(e))
    try:
        _connect(host, key_port, timeout, 'key port').close()
        out['keys'] = True
    except LocalWorkerError as e:
        out['keysWhy'] = getattr(e, 'code', None) or 'unreachable'
        errors.append(str(e))
    out['ok'] = out['jobs'] and out['keys']
    out['error'] = errors[0] if errors else None
    return out


USES = ('first', 'busy')                    # config.json "worker" "use": asked before GarlicSaves, or only when it can't


def use_of(value):
    """How config.json's "worker" setting asks the worker to be used: 'first' (keys and save jobs go to it before
    GarlicSaves, which steps in when it fails) or 'busy' (GarlicSaves first, the worker when GarlicSaves can't: the
    only way before 1.56.0, and what a setting without "use" means)."""
    use = value.get('use') if isinstance(value, dict) else None
    return use if use in USES else 'busy'


def _safe_name(name):
    """Whether an entry of a result archive stays inside the folder it is extracted to, and comes out under the same name
    on Windows, macOS and Linux."""
    n = name.replace('\\', '/')
    if n.startswith('/') or '..' in n.split('/') or ':' in n:       # Garlic.decrypt's guard against path traversal
        return False
    parts = n[:-1].split('/') if n.endswith('/') else n.split('/')
    return '\\' not in name and all(NAME_PART_RE.fullmatch(p) and not p.endswith(('.', ' ')) for p in parts)


def _open_result(path):
    """The helper's result archive, opened, every entry checked before anything is read from it: at most MAX_ENTRIES,
    MAX_UNPACKED bytes unpacked in all, stored or deflated, not encrypted, and safe names (_safe_name)."""
    try:
        zf = zipfile.ZipFile(path)
    except BAD_ZIP:
        raise LocalWorkerError('local worker: the result is not a ZIP archive') from None
    try:
        infos = zf.infolist()
        if not infos:
            raise LocalWorkerError('local worker: the result archive is empty')
        if len(infos) > MAX_ENTRIES or sum(i.file_size for i in infos) > MAX_UNPACKED:
            raise LocalWorkerError('local worker: the result archive is too big')
        if any(i.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) or i.flag_bits & 1 for i in infos):
            raise LocalWorkerError('local worker: the result archive is packed in a way Save Garage does not read')
        if not all(_safe_name(i.filename) for i in infos):
            raise LocalWorkerError('local worker: unsafe archive')
    except BaseException:
        zf.close()
        raise
    return zf


def _extract(archive, out_dir, staged):
    """A decrypt result -> extracted into out_dir; returns the folder its first entry is in, as Garlic.decrypt does.
    Every entry is checked first (_open_result) and extracted into `staged`, and only then moved into out_dir, where it
    replaces what out_dir held under the same name."""
    with _open_result(archive) as zf:
        tops = list(dict.fromkeys(i.filename.split('/')[0] for i in zf.infolist()))
        try:
            zf.extractall(staged)
        except BAD_ZIP:
            raise LocalWorkerError('local worker: the result is not a usable ZIP archive') from None
    for top in tops:
        dest = os.path.join(out_dir, top)
        _remove(dest)
        os.replace(os.path.join(staged, top), dest)
    return os.path.join(out_dir, tops[0])


def _unwrap(archive, dest, operation):
    """An encrypt or resign result -> its one file, written to the new file dest, checked as Garlic.encrypt and
    Garlic.resign check theirs."""
    with _open_result(archive) as zf:
        files = [i for i in zf.infolist() if not i.is_dir()]
        if len(files) != 1:
            raise LocalWorkerError('local worker: unexpected %s result' % operation)
        try:
            with zf.open(files[0]) as src, open(dest, 'xb') as out:
                head = src.read(2)
                out.write(head)
                shutil.copyfileobj(src, out, CHUNK)
        except BAD_ZIP:
            raise LocalWorkerError('local worker: the result is not a usable ZIP archive') from None
    if os.path.getsize(dest) < 0x1000 or head == b'PK':
        raise LocalWorkerError('local worker: %s result is not a save image' % operation)


def _pack(path, dest):
    """A save image -> the new stored ZIP dest (no compression, which the helper requires), holding it under its own name."""
    with zipfile.ZipFile(dest, 'x', zipfile.ZIP_STORED, allowZip64=False, strict_timestamps=False) as zf:
        zf.write(path, os.path.basename(path))


def _repack(src, dest):
    """A ZIP (Save Garage packs the encrypt workspace compressed, for GarlicSaves) -> the new stored ZIP dest, with the
    same entries, names and times, which the helper requires."""
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dest, 'x', zipfile.ZIP_STORED, allowZip64=False) as zout:
        for info in zin.infolist():
            entry = zipfile.ZipInfo(info.filename, info.date_time)
            entry.external_attr, entry.compress_type = info.external_attr, zipfile.ZIP_STORED
            if info.is_dir():
                zout.writestr(entry, b'')
            else:
                with zin.open(info) as r, zout.open(entry, 'w') as w:
                    shutil.copyfileobj(r, w, CHUNK)


def _slayer_wrap(name, data):
    """A GarlicSaves chives.dat: the one inner file (the PS5 save as the game wrote it, in the native ASAV container) in
    the SLAYER1 wrapper, so the send-back re-encode has the original ASAV as its template, exactly where xboxsave.encode
    and GarlicSaves both keep it."""
    n = name.encode('ascii')
    return b'SLAYER1\0' + struct.pack('<II', 1, len(n)) + n + struct.pack('<Q', len(data)) + data


def _decode_dir(top, keys):
    """The helper unseals the PFS into `top` as the raw inner files, where the save file is the game's native ASAV
    container. Turn that folder into the shape Save Garage reads, the same as garlic.Garlic.decrypt returns: the save
    file becomes its JSAV (xboxsave.decode), and the original ASAV is kept as chives.dat (the re-encode's template).
    Only a file whose first bytes are the ASAV magic is touched; sce_sys and anything else is left as it is."""
    import xboxsave
    for name in sorted(os.listdir(top)):
        p = os.path.join(top, name)
        if not os.path.isfile(p):
            continue
        with open(p, 'rb') as f:
            if f.read(4) != b'ASAV':
                continue
        with open(p, 'rb') as f:
            raw = f.read()
        jsav, _ = xboxsave.decode(raw, keys)
        with open(p, 'wb') as f:
            f.write(jsav)
        with open(os.path.join(top, 'chives.dat'), 'wb') as f:
            f.write(_slayer_wrap(name, raw))
    return top


def _encode_dir(ws_dir, keys):
    """The reverse, before the helper reseals the PFS: the edited save file is a JSAV, so turn it back into the native
    ASAV (xboxsave.encode) using the original ASAV in chives.dat as the template, then drop chives.dat, which is Save
    Garage's own carrier and not a PFS file. The helper is given the raw inner files, as its own decrypt produced them."""
    import xboxsave
    chives = os.path.join(ws_dir, 'chives.dat')
    template = None
    if os.path.isfile(chives):
        with open(chives, 'rb') as f:
            template = xboxsave.unwrap_slayer(f.read())    # the original ASAV (or None), the re-encode's template
    for name in sorted(os.listdir(ws_dir)):
        p = os.path.join(ws_dir, name)
        if not os.path.isfile(p):
            continue
        with open(p, 'rb') as f:
            if f.read(4) != b'JSAV':
                continue
        if template is None:
            raise LocalWorkerError('local worker: no original save to re-encode against (chives.dat is missing)')
        with open(p, 'rb') as f:
            jsav = f.read()
        asav = xboxsave.encode(jsav, template, keys, version=1)
        if name == 'memory.dat':
            # the Autosave's memory.dat is a fixed 2 MiB file, as the game writes it and the helper's own decrypt gives
            # it: the container, then what the old file held past it (xboxsave.to_ps5_autosave_file). One that can't
            # fit is refused here rather than sealed.
            try:
                asav = xboxsave.to_ps5_autosave_file(asav, template)
            except xboxsave.XboxSaveError:
                raise LocalWorkerError('local worker: the edited Autosave is too big for its 2 MiB memory.dat') from None
        with open(p, 'wb') as f:
            f.write(asav)
    if os.path.isfile(chives):
        os.remove(chives)
    return ws_dir


class LocalWorker:
    """The local worker at host, used as engine/app.py uses a garlic.Garlic: derive (through garlic.OracleRelay),
    decrypt, encrypt, resign and reachable take the same arguments and give the same answers and errors
    (garlic.GarlicError, and garlic.NetworkError for no connection). No sign-in, no worker key, no proxy: the helper is
    on the home network. `problem` says why config.json's setting can't be used; every job then fails with it and
    nothing is sent anywhere.

    The helper does only the PS5-only part, the PFS seal and unseal, and returns the save in its native ASAV container.
    `keys` (the GTA VI save keys, as xboxsave uses them) lets this class do the rest of what GarlicSaves does on its
    side, the ASAV<->JSAV codec, on this computer: decrypt gives back the JSAV the editor reads and encrypt takes it.
    With keys None decrypt and encrypt do only the transfer, leaving the save in its native ASAV container; the app
    routes the save crypto to a worker only when it has keys (an official build), so a worker without them is keys-only."""
    SERVICE = 'the local worker'                # how the key relay's log names it (garlic.Derivation)

    def __init__(self, host, key_port=KEY_PORT, job_port=JOB_PORT, problem=None, keys=None):
        self.host, self.key_port, self.job_port, self.problem = host, key_port, job_port, problem
        self.keys = keys                            # GTA VI save keys for the ASAV<->JSAV codec, or None (crypto off)
        self.connect_timeout, self.job_timeout = CONNECT_TIMEOUT, JOB_TIMEOUT      # seconds, as run_job takes them

    def public(self):
        """state.worker for the page (docs/API.md)."""
        return {'mode': 'local', 'host': self.host, 'keyPort': self.key_port, 'jobPort': self.job_port, 'error': self.problem}

    def _usable(self):
        if self.problem:
            raise LocalWorkerError('local worker: ' + self.problem)

    def check(self):
        """check() at this worker's address and ports."""
        if self.problem:
            return {'ok': False, 'jobs': False, 'keys': False, 'error': 'local worker: ' + self.problem}
        return check(self.host, self.key_port, self.job_port)

    def reachable(self):
        """Whether both of the helper's ports answer (check), as Garlic.reachable says whether GarlicSaves does."""
        return self.check()['ok']

    def derive(self, client_hex, server_hex, timeout=KEY_TIMEOUT, on_request=None, on_status=None, wanted=None):
        """The 40 bytes of a transfer key derivation from the helper's key port, as Garlic.derive gives them: the 16-byte
        client value and the 16-byte server value (in hex) go out as 32 bytes and 40 come back. It is one request,
        numbered 0, for garlic.OracleRelay's on_request and on_status: 'running' once it is connected, 'done' when the
        keys came, 'failed' when the connection closed or broke first and 'network' when there was none. wanted(), when
        given, says whether anyone still waits for the keys: when it says no, no request goes out. Raises
        LocalNetworkError without a connection, else LocalWorkerError."""
        self._usable()
        if not all(isinstance(v, str) and VALUE_RE.fullmatch(v) for v in (client_hex, server_hex)):
            raise LocalWorkerError('derive failed: the client and server values must be 16 bytes each')
        if wanted is not None and not wanted():
            raise LocalWorkerError('derive failed: nobody waits for the keys any more')

        def tell(status):
            if on_status:
                on_status(0, status, None)
        if on_request:
            on_request()
        end = time.monotonic() + timeout
        try:
            sock = _connect(self.host, self.key_port, min(self.connect_timeout, timeout), 'key port')
        except LocalNetworkError:
            tell('network')
            raise
        try:
            tell('running')
            conn = _Conn(sock, end,
                         lambda: LocalWorkerError('derive failed: no keys from the local worker within %g s' % timeout))
            try:
                conn.send(bytes.fromhex(client_hex) + bytes.fromhex(server_hex))
                keys = conn.exactly(KEY_ANSWER)
            except LocalNetworkError:
                tell('failed')
                raise
            tell('done')
            return keys
        finally:
            sock.close()

    def decrypt(self, image_path, out_dir, on_status=None):
        """Encrypted image -> extracted into out_dir; returns the top-level folder (as Garlic.decrypt). The image goes to
        the helper in a stored ZIP, under its own name, and its folder comes back in a ZIP.

        The job asks for the whole sce_sys (DECRYPT_PARAMS), as Garlic.decrypt asks GarlicSaves: without it the helper
        sends only param.sfo, and a folder without its keystone, encrypted again, is an image the PS5 calls corrupted
        and deletes (seen on a jailbroken PS5 on 2 Dec 2026)."""
        self._usable()
        os.makedirs(out_dir, exist_ok=True)
        base = os.path.join(out_dir, '.%s.local-%s' % (os.path.basename(image_path), uuid.uuid4().hex))
        packed, result, staged = base + '.in.zip', base + '.zip', base + '.d'
        try:
            _pack(image_path, packed)
            self._run('decrypt', dict(DECRYPT_PARAMS), packed, result, on_status)
            top = _extract(result, out_dir, staged)
            return _decode_dir(top, self.keys) if self.keys is not None else top
        finally:
            _remove(packed, result, staged)

    def encrypt(self, workspace_zip, account_id_hex, out_path, on_status=None):
        """The workspace ZIP of a decrypted save's folder -> the encrypted save image for account_id_hex, written to
        out_path (as Garlic.encrypt). Every JSAV in it is turned back into the native ASAV first, then the raw inner
        files go to the helper, which reseals the PFS."""
        pack = (lambda dest: self._encode_pack(workspace_zip, dest)) if self.keys is not None \
            else (lambda dest: _repack(workspace_zip, dest))
        return self._image('encrypt', account_id_hex, out_path, on_status, pack)

    def _encode_pack(self, workspace_zip, dest):
        """The edit's workspace ZIP (its save file a JSAV) -> the stored ZIP the helper takes: each JSAV turned back into
        the native ASAV (xboxsave.encode, chives.dat as template) and chives.dat dropped, so the helper gets the raw
        inner files its own decrypt gave, resealed into the PFS."""
        with tempfile.TemporaryDirectory() as tmp:
            with zipfile.ZipFile(workspace_zip) as z:
                for i in z.infolist():                      # guard against path traversal
                    n = i.filename.replace('\\', '/')
                    if n.startswith('/') or '..' in n.split('/') or ':' in n:
                        raise LocalWorkerError('local worker: unsafe workspace archive')
                z.extractall(tmp)
            for d in sorted(os.listdir(tmp)):
                dp = os.path.join(tmp, d)
                if os.path.isdir(dp):
                    _encode_dir(dp, self.keys)
            with zipfile.ZipFile(dest, 'x', zipfile.ZIP_STORED, allowZip64=False) as zout:
                for root, ds, fs in os.walk(tmp):
                    ds.sort()
                    for f in sorted(fs):
                        fp = os.path.join(root, f)
                        zout.write(fp, os.path.relpath(fp, tmp).replace(os.sep, '/'))

    def resign(self, image_path, account_id_hex, out_path, on_status=None):
        """An encrypted save image -> the same save signed for another PSN account, written to out_path (as Garlic.resign).
        account_id_hex is in the order param.sfo stores it, as encrypt takes it."""
        return self._image('resign', account_id_hex, out_path, on_status, lambda dest: _pack(image_path, dest))

    def _run(self, operation, params, packed, result, on_status):
        run_job(self.host, self.job_port, operation, params, packed, result, on_status=on_status,
                connect_timeout=self.connect_timeout, timeout=self.job_timeout)

    def _image(self, operation, account_id_hex, out_path, on_status, pack):
        """encrypt or resign: the input `pack` writes goes to the helper, and its one file comes back to out_path."""
        self._usable()
        if not isinstance(account_id_hex, str) or not ACCOUNT_RE.fullmatch(account_id_hex):
            raise LocalWorkerError('local worker: the account ID must be 16 hex digits')
        folder = os.path.dirname(os.path.abspath(out_path))
        os.makedirs(folder, exist_ok=True)
        base = os.path.join(folder, '.%s.local-%s' % (os.path.basename(out_path), uuid.uuid4().hex))
        packed, result, written = base + '.in.zip', base + '.zip', base + '.out'
        try:
            pack(packed)
            self._run(operation, {'account_id': account_id_hex}, packed, result, on_status)
            _unwrap(result, written, operation)
            os.replace(written, out_path)
            return out_path
        finally:
            _remove(packed, result, written)
