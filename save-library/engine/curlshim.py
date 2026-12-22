# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""curl without curl: the part of curl's command line Save Garage uses (engine/garlic.py and engine/updater.py), done
in this process with Python's urllib. For Save Garage for Android and for iPhone, which have no curl to run: used only
with SAVEGARAGE_HTTP=python (and for the tools of the process-free mode, engine/inproc.py).

garlic.py and updater.py keep building exactly the curl command lines they build today and keep reading curl's
output (the -D - headers, whose status line gives the HTTP status, then the body) and exit codes. Since 1.58.0 (GitHub
#309) no caller passes -w, which a Windows curl refused with exit 43; -w is still answered here, after the body, as
curl would. They only get their `subprocess` from subprocess_for_curl(): the real module unless SAVEGARAGE_HTTP=python,
else Subprocess, whose run() and Popen() answer a curl command line here and hand anything else to the real subprocess
module.

What it does as curl does: TLS certificates and host names are always checked (no -k, ever); a proxy given with -x is
used, else the environment's (http_proxy, https_proxy, no_proxy), as curl does; the worker key and a request body come
on standard input with -K -, never on the command line; redirects are followed only with -L, within --max-redirs and
--proto-redir; -f fails an HTTP error with exit 22; -m, --connect-timeout, --speed-time and --max-filesize hold.
Exit codes and the first words on standard error are curl's for the same failure (6 no such host, 7 no connection,
28 timeout, 35 TLS, 60 certificate, 63 too large, 22 HTTP error), so Show details reads the same.

Not supported, and refused with curl's exit 2 or 5 rather than half done: options Save Garage doesn't use, and SOCKS
proxies (Python's urllib has no SOCKS)."""
import io
import os
import shutil
import socket
import ssl
import subprocess as _subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

VERSION_LINE = 'curl 8.0.0 (Save Garage built-in, Python %d.%d urllib) %s' % (sys.version_info[0], sys.version_info[1],
                                                                              ssl.OPENSSL_VERSION)
SYSTEM_CA_DIRS = ('/apex/com.android.conscrypt/cacerts', '/system/etc/security/cacerts')   # Android's trust store


class CurlFailed(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


def wanted():
    """Whether curl command lines are answered here: only when SAVEGARAGE_HTTP=python asks for it (the Android and iPhone
    apps, which have no curl to run). A computer runs its curl, as always, and says so when it has none."""
    return os.environ.get('SAVEGARAGE_HTTP') == 'python'


def is_curl(cmd):
    return isinstance(cmd, (list, tuple)) and cmd and os.path.basename(str(cmd[0])).lower() in ('curl', 'curl.exe')


# ------------------------------------------------------------------ the command line
def _unquote_config(value):
    """A -K config value: "quoted" with \\ escapes (\\\\ \\" \\n \\t \\r), or bare."""
    value = value.strip()
    if not (len(value) >= 2 and value[0] == '"' and value[-1] == '"'):
        return value
    out, i, body = [], 0, value[1:-1]
    while i < len(body):
        ch = body[i]
        if ch == '\\' and i + 1 < len(body):
            nxt = body[i + 1]
            out.append({'n': '\n', 't': '\t', 'r': '\r'}.get(nxt, nxt))
            i += 2
            continue
        out.append(ch)
        i += 1
    return ''.join(out)


def _config_lines(text):
    """-K - lines ('name = value', 'name value', '--name value') as (option, value) pairs."""
    pairs = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        n = 0
        while n < len(line) and (line[n].isalnum() or line[n] == '-'):
            n += 1
        name, value = line[:n].lstrip('-'), line[n:].strip()
        if value[:1] in ('=', ':'):
            value = value[1:].strip()
        pairs.append(('--' + name, _unquote_config(value)))
    return pairs


TAKES_VALUE = {'-m', '--max-time', '-D', '--dump-header', '-w', '--write-out', '-K', '--config', '-A', '--user-agent',
               '--connect-timeout', '--speed-limit', '-Y', '--speed-time', '-y', '-x', '--proxy', '-X', '--request', '-H',
               '--header', '-F', '--form', '--form-string', '-o', '--output', '--max-redirs', '--proto', '--proto-redir',
               '--max-filesize', '--data-raw', '-d', '--data', '--data-binary'}
FLAGS = {'-q', '--disable', '-s', '--silent', '-S', '--show-error', '-sS', '-Ss', '-f', '--fail', '-L', '--location',
         '--ssl-revoke-best-effort', '--version', '-V'}
ALIASES = {'-m': '--max-time', '-D': '--dump-header', '-w': '--write-out', '-K': '--config', '-A': '--user-agent',
           '-Y': '--speed-limit', '-y': '--speed-time', '-x': '--proxy', '-X': '--request', '-H': '--header', '-F': '--form',
           '-o': '--output', '-d': '--data', '-f': '--fail', '-L': '--location', '-V': '--version'}


def parse(argv, stdin_bytes=b''):
    """curl's argv (without the program) -> options dict. Raises CurlFailed(2) for an option it doesn't know."""
    o = {'headers': [], 'form': [], 'url': None, 'method': None, 'data': None, 'fail': False, 'location': False,
         'max_time': None, 'connect_timeout': None, 'speed_time': None, 'speed_limit': None, 'dump_header': None,
         'write_out': None, 'user_agent': None, 'proxy': None, 'output': None, 'max_redirs': 50, 'proto_redir': None,
         'max_filesize': None, 'version': False}
    pending = list(argv)
    while pending:
        a = pending.pop(0)
        if a in FLAGS:
            name = ALIASES.get(a, a)
            if name in ('-sS', '-Ss', '-s', '-S', '--silent', '--show-error', '-q', '--disable', '--ssl-revoke-best-effort'):
                continue
            if name == '--fail':
                o['fail'] = True
            elif name == '--location':
                o['location'] = True
            elif name == '--version':
                o['version'] = True
            continue
        if a in TAKES_VALUE:
            if not pending:
                raise CurlFailed(2, 'option %s: requires parameter' % a)
            value = pending.pop(0)
            name = ALIASES.get(a, a)
            if name == '--config':
                if value != '-':
                    raise CurlFailed(2, 'only -K - is supported')
                lines = [x for pair in _config_lines(stdin_bytes.decode('utf-8', 'replace')) for x in pair]
                pending[:0] = lines             # in the order they came, as curl reads them
                continue
            _set(o, name, value)
            continue
        if a.startswith('-'):
            raise CurlFailed(2, 'option %s: is unknown' % a)
        o['url'] = a
    return o


def _set(o, name, value):
    if name == '--max-time':
        o['max_time'] = float(value)
    elif name == '--connect-timeout':
        o['connect_timeout'] = float(value)
    elif name == '--speed-time':
        o['speed_time'] = float(value)
    elif name == '--speed-limit':
        o['speed_limit'] = float(value)
    elif name == '--dump-header':
        o['dump_header'] = value
    elif name == '--write-out':
        o['write_out'] = value
    elif name == '--user-agent':
        o['user_agent'] = value
    elif name == '--proxy':
        o['proxy'] = value
    elif name == '--request':
        o['method'] = value.upper()
    elif name == '--header':
        o['headers'].append(value)
    elif name in ('--form', '--form-string'):
        o['form'].append((name, value))
    elif name == '--output':
        o['output'] = value
    elif name == '--max-redirs':
        o['max_redirs'] = int(value)
    elif name == '--proto-redir':
        o['proto_redir'] = value
    elif name == '--proto':
        o['proto'] = value
    elif name == '--max-filesize':
        o['max_filesize'] = int(value)
    elif name in ('--data-raw', '--data', '--data-binary'):
        if name != '--data-raw' and value.startswith('@'):
            raise CurlFailed(2, 'data from a file is not supported')
        o['data'] = value if o['data'] is None else o['data'] + '&' + value


def _allowed_schemes(spec):
    """--proto / --proto-redir: '=https' -> {'https'}; None: http and https."""
    if not spec:
        return {'http', 'https'}
    return {p.strip().lstrip('=+') for p in spec.split(',') if p.strip() and not p.strip().startswith('-')}


# ------------------------------------------------------------------ the request
def _multipart(form, tmpdir):
    """-F / --form-string parts -> (a file holding the multipart body, its size, its Content-Type)."""
    boundary = '------------------------' + uuid.uuid4().hex[:24]
    path = os.path.join(tmpdir, 'body')
    with open(path, 'wb') as body:
        for kind, spec in form:
            name, eq, value = spec.partition('=')
            if not eq:
                raise CurlFailed(26, 'Failed to read form data: %s' % spec)
            body.write(('--%s\r\n' % boundary).encode())
            if kind == '--form' and value.startswith('@'):
                fields = value[1:].split(';')
                fpath, filename, ctype = fields[0], os.path.basename(fields[0]), 'application/octet-stream'
                for f in fields[1:]:
                    k, _, v = f.partition('=')
                    if k == 'filename':
                        filename = v
                    elif k == 'type':
                        ctype = v
                try:
                    src = open(fpath, 'rb')
                except OSError as e:
                    raise CurlFailed(26, 'Failed to open/read local data from file/application: %s' % e.strerror)
                body.write(('Content-Disposition: form-data; name="%s"; filename="%s"\r\nContent-Type: %s\r\n\r\n'
                            % (name, filename.replace('"', '%22'), ctype)).encode('utf-8'))
                with src:
                    shutil.copyfileobj(src, body, 1 << 20)
                body.write(b'\r\n')
            else:
                if kind == '--form' and value.startswith('<'):
                    raise CurlFailed(26, 'form content from a file is not supported')
                body.write(('Content-Disposition: form-data; name="%s"\r\n\r\n' % name).encode('utf-8'))
                body.write(value.encode('utf-8') + b'\r\n')
        body.write(('--%s--\r\n' % boundary).encode())
    return path, os.path.getsize(path), 'multipart/form-data; boundary=%s' % boundary


_CONTEXT = []


def tls_context():
    """The default context (certificates and host names checked), with Android's own trust store added when Python has
    no CA certificates of its own."""
    if not _CONTEXT:
        ctx = ssl.create_default_context()
        if not ctx.cert_store_stats().get('x509_ca'):
            pems = []
            for folder in SYSTEM_CA_DIRS:
                try:
                    names = sorted(os.listdir(folder))
                except OSError:
                    continue
                for n in names:
                    try:
                        with open(os.path.join(folder, n), 'r', encoding='ascii', errors='ignore') as f:
                            text = f.read()
                    except OSError:
                        continue
                    start = text.find('-----BEGIN CERTIFICATE-----')
                    end = text.find('-----END CERTIFICATE-----')
                    if start >= 0 and end > start:
                        pems.append(text[start:end + 25])
                if pems:
                    break
            if pems:
                ctx.load_verify_locations(cadata='\n'.join(pems))
        _CONTEXT.append(ctx)
    return _CONTEXT[0]


class _Redirects(urllib.request.HTTPRedirectHandler):
    def __init__(self, follow, max_redirs, schemes):
        self.follow, self.max_redirs, self.schemes, self.count = follow, max_redirs, schemes, 0

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not self.follow:
            return None                         # curl without -L: the 3xx is the answer
        self.count += 1
        if self.count > self.max_redirs:
            raise CurlFailed(47, 'Maximum (%d) redirects followed' % self.max_redirs)
        if urllib.parse.urlsplit(newurl).scheme not in self.schemes:
            raise CurlFailed(1, 'Protocol "%s" not supported or disabled in libcurl' % urllib.parse.urlsplit(newurl).scheme)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _AnyStatus(urllib.request.HTTPErrorProcessor):
    """An HTTP error is an answer like any other, as curl gives it; a redirect goes on to _Redirects only with -L."""
    def __init__(self, follow):
        self.follow = follow

    def http_response(self, request, response):
        if self.follow and 300 <= response.status < 400 and response.headers.get('Location'):
            return super().http_response(request, response)
        return response
    https_response = http_response


def _proxy_handler(proxy):
    if not proxy:
        return urllib.request.ProxyHandler()    # the environment's, as curl without -x
    scheme = proxy.split('://', 1)[0].lower() if '://' in proxy else 'http'
    if scheme not in ('http', 'https'):
        raise CurlFailed(5, 'Unsupported proxy syntax in \'%s\': only HTTP proxies are supported here' % scheme)
    url = proxy if '://' in proxy else 'http://' + proxy
    return urllib.request.ProxyHandler({'http': url, 'https': url})


def _failure(exc, o, host):
    """An exception from urllib -> CurlFailed with curl's code and words."""
    if isinstance(exc, CurlFailed):
        return exc
    reason = getattr(exc, 'reason', exc)
    if isinstance(reason, CurlFailed):
        return reason
    if isinstance(reason, ssl.SSLCertVerificationError):
        return CurlFailed(60, 'SSL certificate problem: %s' % (reason.verify_message or reason))
    if isinstance(reason, ssl.CertificateError):
        return CurlFailed(60, 'SSL: no alternative certificate subject name matches target host name \'%s\'' % host)
    if isinstance(reason, ssl.SSLError):
        return CurlFailed(35, 'TLS connect error: %s' % reason)
    if isinstance(reason, socket.gaierror):
        return CurlFailed(5 if o.get('proxy') else 6, 'Could not resolve %s: %s' % ('proxy' if o.get('proxy') else 'host', host))
    if isinstance(reason, (socket.timeout, TimeoutError)):
        return CurlFailed(28, 'Operation timed out')
    if isinstance(reason, ConnectionRefusedError):
        return CurlFailed(7, 'Failed to connect to %s: Connection refused' % host)
    if isinstance(reason, OSError):
        return CurlFailed(7, 'Failed to connect to %s: %s' % (host, reason.strerror or reason))
    return CurlFailed(56, 'Failure when receiving data from the peer: %s' % reason)


def perform(o, out, err, stop=None):
    """Do one curl run: write what curl would to out (binary stdout) and err (binary stderr); return the exit code."""
    if o['version']:
        out.write((VERSION_LINE + '\nProtocols: http https\n').encode())
        return 0
    status, started = 0, time.monotonic()
    host = ''
    tmpdir = tempfile.mkdtemp(prefix='sg-http-')
    body_file = None
    try:
        url = o['url']
        if not url:
            raise CurlFailed(2, 'no URL specified')
        parts = urllib.parse.urlsplit(url)
        host = parts.hostname or ''
        if parts.scheme not in _allowed_schemes(o.get('proto')):
            raise CurlFailed(1, 'Protocol "%s" not supported or disabled in libcurl' % parts.scheme)
        headers = {}
        for h in o['headers']:
            k, _, v = h.partition(':')
            if k.strip():
                headers[k.strip()] = v.strip()
        if o['user_agent']:
            headers['User-Agent'] = o['user_agent']
        else:
            headers.setdefault('User-Agent', 'curl/8.0.0')
        headers.setdefault('Accept', '*/*')
        data, method = None, o['method']
        if o['form']:
            path, size, ctype = _multipart(o['form'], tmpdir)
            body_file = open(path, 'rb')
            data = body_file
            headers['Content-Type'] = ctype
            headers['Content-Length'] = str(size)
            method = method or 'POST'
        elif o['data'] is not None:
            data = o['data'].encode('utf-8')
            if not any(k.lower() == 'content-type' for k in headers):
                headers['Content-Type'] = 'application/x-www-form-urlencoded'
            method = method or 'POST'
        req = urllib.request.Request(url, data=data, headers=headers, method=method or 'GET')
        opener = urllib.request.build_opener(
            _proxy_handler(o['proxy']), urllib.request.HTTPSHandler(context=tls_context()), _AnyStatus(o['location']),
            _Redirects(o['location'], o['max_redirs'], _allowed_schemes(o['proto_redir'])))
        deadline = started + o['max_time'] if o['max_time'] else None

        def left(default):
            if deadline is None:
                return default
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise CurlFailed(28, 'Operation timed out after %d milliseconds' % ((time.monotonic() - started) * 1000))
            return min(default, remaining) if default else remaining

        timeout = left(o['connect_timeout'] or 300)
        try:
            resp = opener.open(req, timeout=timeout)
        except Exception as e:
            raise _failure(e, o, host) from None
        with resp:
            status = resp.status
            # how long a read may wait for its next bytes: the stall limit (--speed-time), within -m
            read_wait = o['speed_time'] or (o['max_time'] or 300)
            try:
                resp.fp.raw._sock.settimeout(left(read_wait))
            except AttributeError:
                pass
            if o['dump_header'] == '-':
                head = 'HTTP/1.1 %d %s\r\n' % (status, resp.reason or '')
                head += ''.join('%s: %s\r\n' % (k, v) for k, v in resp.headers.items())
                out.write((head + '\r\n').encode('latin-1', 'replace'))
            if o['fail'] and status >= 400:
                raise CurlFailed(22, 'The requested URL returned error: %d' % status)
            length = resp.headers.get('Content-Length')
            if o['max_filesize'] and length and length.isdigit() and int(length) > o['max_filesize']:
                raise CurlFailed(63, 'Maximum file size exceeded')
            sink = open(o['output'], 'wb') if o['output'] and o['output'] != '-' else None
            got = 0
            try:
                while True:
                    if stop is not None and stop.is_set():
                        raise CurlFailed(42, 'Callback aborted')
                    try:
                        chunk = resp.read(1 << 16)
                    except (socket.timeout, TimeoutError):
                        raise CurlFailed(28, 'Operation too slow. Less than %d bytes/sec transferred the last %d seconds'
                                         % (o['speed_limit'] or 1, read_wait)) from None
                    except (OSError, ValueError) as e:
                        raise _failure(e, o, host) from None
                    if not chunk:
                        break
                    got += len(chunk)
                    if o['max_filesize'] and got > o['max_filesize']:
                        raise CurlFailed(63, 'Maximum file size exceeded')
                    (sink or out).write(chunk)
                    try:
                        resp.fp.raw._sock.settimeout(left(read_wait))
                    except AttributeError:
                        pass
            finally:
                if sink is not None:
                    sink.close()
        code = 0
    except CurlFailed as e:
        code = e.code
        try:
            err.write(('curl: (%d) %s\n' % (e.code, e.message)).encode('utf-8', 'replace'))
        except (OSError, ValueError):
            pass
    finally:
        if body_file is not None:
            body_file.close()
        shutil.rmtree(tmpdir, ignore_errors=True)
    if o['write_out'] is not None:
        text = o['write_out'].replace('\\n', '\n').replace('\\r', '\r').replace('\\t', '\t')
        text = text.replace('%{http_code}', '%03d' % status).replace('%{response_code}', '%03d' % status)
        try:
            out.write(text.encode('utf-8'))
        except (OSError, ValueError):
            pass
    return code


# ------------------------------------------------------------------ subprocess look-alike
def _input_of(kw):
    data = kw.get('input')
    if data is None:
        return b''
    return data.encode('utf-8') if isinstance(data, str) else bytes(data)


def run(cmd, **kw):
    """subprocess.run for a curl command line: a CompletedProcess with curl's stdout and stderr (bytes, or text when
    text/encoding is asked), raising TimeoutExpired as subprocess.run does."""
    stdin = _input_of(kw)
    out, err = io.BytesIO(), io.BytesIO()
    result, stop = {}, threading.Event()

    def go():
        try:
            result['code'] = perform(parse(list(cmd[1:]), stdin), out, err, stop)
        except CurlFailed as e:
            err.write(('curl: (%d) %s\n' % (e.code, e.message)).encode())
            result['code'] = e.code
        except Exception as e:          # never let a bug look like an answer
            err.write(('curl: (2) internal error: %r\n' % (e,)).encode())
            result['code'] = 2

    t = threading.Thread(target=go, daemon=True)
    t.start()
    t.join(kw.get('timeout'))
    if t.is_alive():
        stop.set()
        raise _subprocess.TimeoutExpired(cmd, kw.get('timeout'))
    o, e = out.getvalue(), err.getvalue()
    if kw.get('text') or kw.get('encoding') or kw.get('universal_newlines'):
        enc, errors = kw.get('encoding') or 'utf-8', kw.get('errors') or 'strict'
        o, e = o.decode(enc, errors), e.decode(enc, errors)
    if not (kw.get('capture_output') or kw.get('stdout') == _subprocess.PIPE):
        o = None
    if not (kw.get('capture_output') or kw.get('stderr') == _subprocess.PIPE):
        e = None
    r = _subprocess.CompletedProcess(cmd, result['code'], o, e)
    if kw.get('check') and r.returncode:
        raise _subprocess.CalledProcessError(r.returncode, cmd, o, e)
    return r


class _PipeOut:
    """The writing end of a pipe, for perform(); stops quietly when the reader has gone."""
    def __init__(self, fd):
        self.f = os.fdopen(fd, 'wb', buffering=0)

    def write(self, b):
        view = memoryview(b)
        while view:
            n = self.f.write(view)
            view = view[n:]


class Popen:
    """subprocess.Popen for a curl command line, binary pipes only (what updater.Fetcher uses): stdout and stderr are
    real pipes fed by a thread, kill() stops the transfer."""
    def __init__(self, cmd, stdin=None, stdout=None, stderr=None, **kw):
        self.args, self.returncode, self.pid = cmd, None, -1
        self._stop = threading.Event()
        opts = parse(list(cmd[1:]), b'')
        r_out, w_out = os.pipe()
        r_err, w_err = os.pipe()
        self.stdout = os.fdopen(r_out, 'rb') if stdout == _subprocess.PIPE else None
        self.stderr = os.fdopen(r_err, 'rb') if stderr == _subprocess.PIPE else None
        self.stdin = None
        if self.stdout is None:
            os.close(r_out)
        if self.stderr is None:
            os.close(r_err)
        self._done = threading.Event()

        def go():
            out, err = _PipeOut(w_out), _PipeOut(w_err)
            try:
                code = perform(opts, out, err, self._stop)
            except (BrokenPipeError, OSError):
                code = 23
            except Exception as e:
                try:
                    err.write(('curl: (2) internal error: %r\n' % (e,)).encode())
                except OSError:
                    pass
                code = 2
            for f in (out.f, err.f):
                try:
                    f.close()
                except OSError:
                    pass
            self.returncode = -9 if self._stop.is_set() and code == 42 else code
            self._done.set()

        threading.Thread(target=go, daemon=True).start()

    def poll(self):
        return self.returncode if self._done.is_set() else None

    def wait(self, timeout=None):
        if not self._done.wait(timeout):
            raise _subprocess.TimeoutExpired(self.args, timeout)
        return self.returncode

    def kill(self):
        self._stop.set()

    terminate = kill

    def communicate(self, input=None, timeout=None):
        o = self.stdout.read() if self.stdout else None
        e = self.stderr.read() if self.stderr else None
        self.wait(timeout)
        return o, e

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        for f in (self.stdout, self.stderr):
            if f:
                f.close()
        self.wait()


class Subprocess:
    """A stand-in for the subprocess module: curl command lines are answered here, anything else goes to subprocess."""
    def __getattr__(self, name):
        return getattr(_subprocess, name)

    @staticmethod
    def run(cmd, *args, **kw):
        if is_curl(cmd):
            return run(cmd, **kw)
        return _subprocess.run(cmd, *args, **kw)

    @staticmethod
    def Popen(cmd, *args, **kw):
        if is_curl(cmd):
            return Popen(cmd, **kw)
        return _subprocess.Popen(cmd, *args, **kw)


def subprocess_for_curl():
    """The `subprocess` garlic.py and updater.py run curl through: Subprocess() when curl is answered here (wanted()),
    else the real module."""
    return Subprocess() if wanted() else _subprocess


if __name__ == '__main__':          # python curlshim.py <curl arguments>: try a command line by hand
    r = run(['curl'] + sys.argv[1:], input=sys.stdin.buffer.read() if '-K' in sys.argv else None, capture_output=True)
    sys.stdout.buffer.write(r.stdout)
    sys.stderr.buffer.write(r.stderr)
    raise SystemExit(r.returncode)
