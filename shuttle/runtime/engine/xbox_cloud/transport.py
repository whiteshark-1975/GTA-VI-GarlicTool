# Copyright (C) 2026 LotteWS. GNU GPL v3; see LICENSE.
"""HTTPS for the Xbox cloud branch, with the standard library only (no extra dependency).

Exactly two kinds of request leave this computer:
- titlestorage.xboxlive.com/connectedstorage/... (GTA VI's Connected Storage): handed to the native broker, which signs
  it inside the Xbox app's package and sends it. No credential ever reaches this process.
- <account>.blob.core.windows.net: the upload address Microsoft's title storage returned for one new file (a SAS URL,
  HTTPS only). It is sent directly, without credentials, proxies or redirects.
Anything else is refused before it is sent."""
from __future__ import annotations

import base64
import http.client
import json
import re
import ssl
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from . import errors
from .common import LinkLost, ToolError, now

STORAGE_HOST = 'titlestorage.xboxlive.com'
BLOB_SUFFIX = '.blob.core.windows.net'
MAX_RESPONSE = 64 * 1024 * 1024                  # a GTA VI save is a few MB; nothing the service answers is near this


class Headers(dict):
    """Response headers, by lower-case name."""
    def __init__(self, items=()):
        super().__init__((str(k).lower(), str(v)) for k, v in dict(items).items())

    def get(self, key, default=None):
        return super().get(str(key).lower(), default)

    def __getitem__(self, key):
        return super().__getitem__(str(key).lower())

    def __contains__(self, key):
        return super().__contains__(str(key).lower())


class Response:
    def __init__(self, status, headers, content):
        self.status_code, self.headers, self.content = int(status), Headers(headers), bytes(content)

    def json(self):
        return json.loads(self.content)


class ServiceError(ToolError):
    def __init__(self, stage, status, code=None, description=None, retry_after=None):
        self.stage, self.status, self.code = stage, status, code
        self.description = description
        self.retry_after = retry_after          # the answer's Retry-After in seconds, when it gave one (1.57.0: the lock's wait)
        super().__init__(f"{stage}: HTTP {status}, service code={code or 'unknown'}" + (f"; {description}" if description else ''))


def error_description(response):
    try:
        p = response.json()
        if isinstance(p, str):
            p = json.loads(p)
        if not isinstance(p, dict):
            return None
        value = p.get('description') or p.get('Description') or p.get('message') or p.get('Message')
        if not isinstance(value, str):
            return None
        # Suppress authentication-related text and redact URLs/opaque long strings.
        if re.search(r'(?i)token|cookie|secret|password|ticket|signature|private.?key|bearer', value):
            return '[authentication details omitted]'
        value = re.sub(r'https?://\S+|[A-Za-z0-9_+/=-]{48,}', '[redacted]', value)
        return value[:300]
    except (ValueError, TypeError):
        return None


def retry_after(response):
    """The seconds an answer's Retry-After asks for, or None (missing, a date, or nonsense)."""
    try:
        value = float(response.headers.get('retry-after'))
    except (TypeError, ValueError):
        return None
    return value if 0 <= value <= 86400 else None


def error_code(response):
    try:
        p = response.json()
        if isinstance(p, dict):
            for key in ("code", "Code", "XErr", "error"):
                value = p.get(key)
                if isinstance(value, dict):
                    value = value.get("code")
                if value is not None:
                    value = str(value)
                    return value if re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", value) else "unrecognized"
    except ValueError:
        pass
    if response.content.lstrip().startswith(b"<"):
        try:
            from xml.etree.ElementTree import fromstring
            value = fromstring(response.content).findtext("Code")
            if value and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", value):
                return value
        except Exception:
            pass
    value = response.headers.get("x-ms-error-code") or response.headers.get("x-err")
    return value if value and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", value) else None


class Audit:
    """In memory only, allowlisted fields: never bodies, URLs, headers or credentials. Nothing is written to disk."""
    def __init__(self, *, environment="microsoft-live"):
        self.environment = environment
        self.events = []

    def emit(self, **fields):
        self.events.append({"time_utc": now(), "environment": self.environment, **fields})
        del self.events[:-200]


def check_url(url):
    """Which way a URL may go: 'broker' (Connected Storage), 'blob' (an upload address), or a ToolError."""
    if not isinstance(url, str) or any(c in url for c in '\\# \t\r\n'):
        raise ToolError('Refused an unexpected Xbox cloud address')
    p = urlsplit(url)
    # The query may hold percent-encoded opaque values (a SAS signature, a block ID); the path may not climb or hide one.
    if (p.scheme != 'https' or '@' in p.netloc or p.port not in (None, 443) or not p.hostname
            or re.search(r'(?i)\.\.|//|%2e|%2f|%5c|%00', p.path)):
        raise ToolError('Refused an unexpected Xbox cloud address')
    host = p.hostname.lower()
    if host == STORAGE_HOST and p.path.startswith('/connectedstorage/'):
        return 'broker'
    if host.endswith(BLOB_SUFFIX) and re.fullmatch(r'[a-z0-9]{3,24}', host[:-len(BLOB_SUFFIX)]):
        return 'blob'
    raise ToolError('Refused an unexpected Xbox cloud address')


def failure_kind(exc):
    """What a request that never got an answer ran into, for the log and errors.classify: the exception's type, the one
    urllib wrapped (URLError's reason), and ", timed out" when it waited too long rather than failed to connect (1.56.0:
    the card says which). Never the message itself, which may hold an address."""
    reason = getattr(exc, 'reason', None)
    kind = type(exc).__name__ + ('/' + type(reason).__name__ if isinstance(reason, BaseException) else '')
    slow = isinstance(exc, TimeoutError) or isinstance(reason, TimeoutError) or str(reason or '').strip().lower() == 'timed out'
    return kind + (', timed out' if slow else '')


def numbers(exc):
    """The errno and Windows error number of a failure (or of what urllib wrapped), for the log: ", errno 11001"."""
    out = []
    for e in (exc, getattr(exc, 'reason', None)):
        if not isinstance(e, BaseException):
            continue
        for name in ('errno', 'winerror'):
            value = getattr(e, name, None)
            if isinstance(value, int) and '%s %d' % (name, value) not in out:
                out.append('%s %d' % (name, value))
    return ''.join(', ' + x for x in out)


def failure_of(exc, route):
    """(kind, sent, detail) for a request that got no answer (kind: an errors.NET_CODES key; sent: it may have reached
    the cloud; detail: what failed, never a message that may hold an address), or None for any other failure."""
    if isinstance(exc, LinkLost):
        return 'link', exc.sent, exc.kind
    if isinstance(exc, ToolError):
        text = str(exc)
        if text.startswith('Native broker disconnected'):
            return 'link', True, 'the broker closed the pipe'
        if text.startswith('Native broker connection is closed'):
            return 'link', False, 'the pipe was closed'
        kind = errors.native_kind(text)
        if kind:
            p = errors.native_parts(text)
            detail = ' '.join(x for x in (p['hresult'], p['type'], p['stage']) if x)
            detail += ''.join(', %s %s' % (k, p[k]) for k in ('web', 'socket') if p[k] not in ('', None))
            return kind, kind in ('dropped', 'timeout'), detail
        return None
    if isinstance(exc, (OSError, http.client.HTTPException)):
        if route == 'broker':           # the pipe to the broker, not the internet: the broker makes the cloud requests
            return 'link', True, type(exc).__name__ + numbers(exc)
        kind = errors.socket_kind(exc)
        return kind, kind != 'unreachable', failure_kind(exc) + numbers(exc)
    return None


# 1.57.0 (#264, bacon.24): how long to wait before the second and third try of a request that got no answer
BACKOFF = (1, 3)
AGAIN = {'link': 'starting the link to the Xbox app again', 'dropped': 'trying again on a new connection',
         'timeout': 'trying again on a new connection', 'unreachable': 'trying again', 'signin': 'trying again with a renewed sign-in'}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _direct(method, url, headers, body, timeout):
    """One request to an upload address: TLS verified, no proxy, no cookies, no redirects."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect(),
                                         urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with opener.open(req, timeout=timeout) as r:
            return Response(r.status, r.headers.items(), r.read(MAX_RESPONSE + 1)[:MAX_RESPONSE])
    except urllib.error.HTTPError as e:
        with e:
            return Response(e.code, e.headers.items() if e.headers else (), e.read(65536))


class Transport:
    """Sends the cloud branch's requests (see the module's docstring)."""
    mock = False

    def __init__(self, broker, *, timeout=60, retries=2, direct=_direct, log=None):
        self.broker, self.timeout, self.retries, self.direct = broker, timeout, retries, direct
        self.audit = Audit()
        self.log = log                  # the job log (app.log), for what each failed try ran into
        self.sleep = time.sleep

    def close(self):
        if self.broker:
            self.broker.close()

    def _note(self, text):
        if self.log:
            try:
                self.log('Xbox cloud: ' + text)
            except Exception:
                pass

    def _send(self, method, url, headers, body, refresh=False, fresh=False):
        if check_url(url) == 'broker':
            if getattr(self.broker, 'dropped', False):
                # the link failed before: a new broker (the start's own error, such as signed out, ends the request)
                try:
                    self.broker.restart()
                except ToolError as exc:
                    self._note('starting the link to the Xbox app again failed (%s)' % getattr(exc, 'code', type(exc).__name__))
                    raise
            # The broker adds the credentials; nothing that looks like one is passed to it.
            clean = {k.lower(): v for k, v in (headers or {}).items()
                     if k.lower() not in {'authorization', 'signature', 'host', 'content-length', 'cookie'}}
            command = {'command': 'http', 'method': method, 'url': url, 'headers': clean,
                       'body_base64': base64.b64encode(body or b'').decode()}
            if refresh:
                command['force_refresh'] = True         # ask the Xbox app for a new token, not its cached one
            if fresh:
                command['fresh_connection'] = True      # a new HTTP client: the last connection failed
            reply = self.broker.exchange(command)
            return Response(reply['status'], reply.get('headers') or {}, base64.b64decode(reply.get('body_base64') or ''))
        return self.direct(method, url, headers, body, self.timeout)

    def request(self, method, url, *, stage, headers=None, data=None, json_body=None, expected=(200,), retry=False):
        """Sends one request and returns its Response when the status is expected. A request that got no answer
        (1.57.0, #264): the broker's link failed, no connection could be made, it broke off or timed out, or the Xbox
        app gave no sign-in. It is tried again, up to retries+1 tries in all with a pause between, on a new broker
        (link), a new connection (dropped, timeout) or a renewed sign-in, when that can't repeat what the cloud already
        did: a request that never left, or one marked retry (reads, upload blocks). Then errors.NetFailure says which."""
        body = json.dumps(json_body, separators=(",", ":")).encode() if json_body is not None else data
        route = check_url(url)
        tries, failures = self.retries + 1, []
        refresh = fresh = False
        for attempt in range(tries):
            more = attempt + 1 < tries
            try:
                r = self._send(method, url, headers, body, refresh=refresh, fresh=fresh)
            except Exception as exc:
                failure = failure_of(exc, route)
                if failure is None:
                    # the broker's own failure (errors.classify reads it): which request it was, for the log (1.56.0)
                    if isinstance(exc, ToolError) and str(exc).startswith('Native request failed'):
                        self.audit.emit(stage=stage, method=method, status=None, error_type='NativeRequestFailed', attempt=attempt)
                        raise ToolError(f"{exc} (at {stage})") from None
                    raise
                kind, sent, detail = failure
                failures.append(detail)
                self.audit.emit(stage=stage, method=method, status=None, error_type=type(exc).__name__, failure=kind,
                                attempt=attempt)
                if kind == 'link' and hasattr(self.broker, 'drop'):
                    self.broker.drop()          # never used again; the next request starts a new one
                restartable = kind != 'link' or hasattr(self.broker, 'restart')
                again = more and restartable and (retry or not sent)
                self._note('%s, try %d of %d: %s (%s)%s' % (stage, attempt + 1, tries, errors.NET_WHAT[kind], detail,
                                                           '; ' + AGAIN[kind] if again else ''))
                if not again:
                    notes = []
                    if attempt and kind == 'link':
                        notes.append('a new link to the Xbox app for each try')
                    if attempt and kind in ('dropped', 'timeout'):
                        notes.append('a new connection for each try')
                    if kind == 'signin' and refresh:
                        notes.append('asked for a renewed sign-in')
                    if sent and not retry and more and restartable:
                        notes.append('not sent again: it may have reached Xbox cloud storage')
                    raise errors.NetFailure(kind, stage, detail, attempt + 1, ', '.join(notes)) from None
                if kind == 'signin':
                    if refresh and hasattr(self.broker, 'drop'):
                        self.broker.drop()      # a renewed token didn't come either: a new sign-in, in a new broker
                    refresh = True
                if kind in ('dropped', 'timeout'):
                    fresh = True
                self.sleep(BACKOFF[min(attempt, len(BACKOFF) - 1)])
                continue
            self.audit.emit(stage=stage, method=method, host=urlsplit(url).hostname, status=r.status_code)
            if failures:
                self._note('%s got an answer on try %d of %d' % (stage, attempt + 1, tries))
            if r.status_code in expected:
                return r
            if r.status_code == 401 and route == 'broker' and not refresh and more:
                # 1.57.0: the sign-in ran out (Xbox Live says 401): once more with a token the Xbox app renews
                self._note('%s, try %d of %d: HTTP 401, trying again with a renewed sign-in' % (stage, attempt + 1, tries))
                refresh = True
                continue
            if retry and r.status_code in {429, 500, 502, 503, 504} and attempt < self.retries:
                try:
                    seconds = float(r.headers.get("retry-after", "0.1"))
                except ValueError:
                    seconds = 1
                if seconds > 30:
                    raise ServiceError(stage, r.status_code, error_code(r), error_description(r), retry_after(r))
                self.sleep(max(0, seconds))
                continue
            raise ServiceError(stage, r.status_code, error_code(r), error_description(r), retry_after(r))
