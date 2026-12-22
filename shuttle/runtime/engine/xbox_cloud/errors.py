# Copyright (C) 2026 LotteWS. GNU GPL v3; see LICENSE.
"""Turns what went wrong in the Xbox cloud branch into a code the page can explain.

Before 1.51.0 everything that wasn't already an xbox_* code became xbox_cloud_failed ("Check the Xbox app account"),
and the real reason only reached the job log. classify() maps the broker's and the service's common failures to their
own codes; anything it doesn't recognise still ends as xbox_cloud_failed. The detail (for the job log) never holds a
token: the broker and transport already strip those before a message is made."""
import errno
import re
import socket
import ssl

from .common import ToolError


class CodedError(ToolError):
    """A failure that already knows its xbox_* code, with a short detail for the log."""
    def __init__(self, code, detail=''):
        super().__init__(detail or code)
        self.code, self.detail = code, detail


# Reasons the broker script itself throws (native_storage_broker.ps1 copies only these into its state file). A script's
# own throw is a RuntimeException, whose HRESULT is always 0x80131501 (COR_E_SYSTEM): the reason says what happened.
# "Native server profile verification failed" means an account IS signed in and the Xbox app signed the request, but
# Xbox Live answered the profile check with something other than 200 (#160, 1.52.0); it was xbox_signed_out before
# 1.53.0, which told people who were signed in to sign in.
BROKER_REASONS = {
    'No Xbox app account is signed in': 'xbox_signed_out',
    'Native server profile verification failed': 'xbox_profile_check_failed',
    'Selected Xbox app account mismatch': 'xbox_account_changed',
    'Native profile identity mismatch': 'xbox_account_changed',
    'Native authentication timed out': 'xbox_broker_timeout',
}

# .NET exception types that mean the Xbox app's sign-in libraries (Gaming Services) are missing or too old.
MISSING_PARTS = ('TypeLoadException', 'FileNotFoundException', 'FileLoadException', 'TypeInitializationException',
                 'MissingMethodException', 'BadImageFormatException')
# HRESULTs from those libraries: class not registered, no such interface, Gaming Services not installed.
MISSING_HRESULTS = {'0x80040154', '0x80004002', '0x80070002', '0x80073CF3', '0x80073D19'}
# Not signed in / no user / user cancelled the silent sign-in.
SIGNED_OUT_HRESULTS = {'0x8015DC09', '0x8015DC0A', '0x8015DC12', '0x8015DC13', '0x89235172', '0x89235175', '0x800704C7'}

# 1.56.0 (jayeng12, Discord, 8 Dec 2026): "AcquireLock: HTTP 409, service code=2019; The requested context is locked by
# another client and the requestor didn't specify breakLock=true". That is the cloud's lock on the save, held while GTA VI
# runs on an Xbox or a PC, not a newer save: it was xbox_cloud_changed ("Your Xbox save changed since you downloaded it")
# before, which sent people to download and redo their edits for nothing, again and again (denis_2_).
# Save Garage never asks for breakLock=true: breaking the lock takes the save from a game that is still running, and its
# unsaved progress with it, and nothing public says that is how the Xbox app does it.
LOCK_CODES = {'2019'}
LOCK_TEXT = re.compile(r'(?i)locked by another client|\bAcquireLock: HTTP 409\b')
# A request that got no answer in time, rather than one that couldn't connect (1.56.0, qo30, Discord, 8 Dec 2026: "no
# answer from Xbox cloud storage" said neither). The broker's HttpClient gives up after 30 s (TaskCanceledException on
# .NET Framework, TimeoutException under it on newer .NET); the upload addresses' own requests raise TimeoutError.
TIMEOUT_TYPES = ('TaskCanceledException', 'TimeoutException', 'OperationCanceledException', 'TimeoutError', 'timeout')
# ERROR_INTERNET_TIMEOUT / WINHTTP timeout, COR_E_OPERATIONCANCELED, COR_E_TIMEOUT, ERROR_TIMEOUT, WSAETIMEDOUT
TIMEOUT_HRESULTS = {'0x80072EE2', '0x8013153B', '0x80131505', '0x800705B4', '0x8007274C'}
TIMEOUT_TEXT = re.compile(r'(?i)timed out|time-?out|task was canceled|operation was canceled')

# 1.57.0 (#264 astheypass, GitHub; bacon.24, Discord, 10 Dec 2026): "ListContainers: network failure (OSError)" on
# Download and "AcquireLock: network failure (OSError)" on Send were the pipe to the Xbox app's sign-in on this PC (the
# broker) failing, not the internet, and every retry used the same dead pipe. Transport now starts a new broker, or a
# new connection, before it tries again, and a request that still fails says which of these it was:
NET_CODES = {
    'link': 'xbox_broker_closed',           # the link to the Xbox app on this PC (the broker's pipe) kept failing
    'unreachable': 'xbox_network',          # no connection could be opened: the name didn't resolve, it was refused
    'dropped': 'xbox_connection_dropped',   # connected, then the connection broke off part way
    'timeout': 'xbox_cloud_timeout',        # connected, and no answer came in time
    'signin': 'xbox_signin_expired',        # the Xbox app gave no sign-in for the request, even when asked to renew it
}
NET_WHAT = {
    'link': 'lost the link to the Xbox app on this PC',
    'unreachable': 'could not connect to Xbox cloud storage',
    'dropped': 'the connection to Xbox cloud storage dropped',
    'timeout': 'no answer from Xbox cloud storage in time',
    'signin': 'the Xbox app gave no sign-in for the request',
}
# Socket error numbers (Windows' WSA ones and the POSIX ones) and the broker's WebException.Status names
UNREACHABLE_ERRNOS = {10050, 10051, 10061, 10064, 10065, 11001, 11002, 11003, 11004} | {
    getattr(errno, n) for n in ('ENETDOWN', 'ENETUNREACH', 'ECONNREFUSED', 'EHOSTDOWN', 'EHOSTUNREACH') if hasattr(errno, n)}
DROPPED_ERRNOS = {10053, 10054, 10058} | {
    getattr(errno, n) for n in ('ECONNRESET', 'ECONNABORTED', 'EPIPE', 'ESHUTDOWN') if hasattr(errno, n)}
TIMEOUT_ERRNOS = {10060, errno.ETIMEDOUT}
UNREACHABLE_WEB = {'NameResolutionFailure', 'ConnectFailure', 'ProxyNameResolutionFailure', 'SecureChannelFailure', 'TrustFailure'}
DROPPED_WEB = {'ConnectionClosed', 'ReceiveFailure', 'SendFailure', 'KeepAliveFailure', 'PipelineFailure'}
# WinINet / WinHTTP and Win32 socket HRESULTs: name not resolved, cannot connect, secure channel, host not found, refused
UNREACHABLE_HRESULTS = {'0x80072EE7', '0x80072EFD', '0x80072F7D', '0x80072F8F', '0x80072AF9', '0x8007274D', '0x80072751'}
# connection aborted, connection reset (WinINet), WSAECONNABORTED, WSAECONNRESET
DROPPED_HRESULTS = {'0x80072EFE', '0x80072EFF', '0x80072745', '0x80072746'}
# English Windows' words, for a broker that reported neither number (its messages are in the PC's own language)
UNREACHABLE_TEXT = re.compile(r'(?i)could not be resolved|no such host|unable to connect|actively refused|'
                              r'no connection could be made|network is unreachable|host is unreachable|secure channel|trust relationship')


class NetFailure(CodedError):
    """A request that got no answer after Transport tried again (1.57.0): `kind` is a NET_CODES key, `tries` how many
    tries it made, `sent` whether the last one may have reached the cloud. The detail names the request, what failed
    (exception class, errno, HRESULT) and the tries; never a token, an address or a body."""
    def __init__(self, kind, stage, detail, tries, note=''):
        self.kind, self.stage, self.tries = kind, stage, tries
        text = '%s: %s (%s); %d %s' % (stage, NET_WHAT[kind], detail, tries, 'try' if tries == 1 else 'tries')
        super().__init__(NET_CODES[kind], text + (', ' + note if note else ''))


def native_parts(text):
    """The broker's "Native request failed: <hresult> / <stage> / <type> / <message>[ [web <status>]][ [socket <n>]]"
    as a dict (hresult, stage, type, message, web, socket), or None for any other text."""
    if not text.startswith('Native request failed'):
        return None
    parts = [p.strip() for p in text[len('Native request failed:'):].split(' / ', 3)] + ['', '', '', '']
    web = re.search(r'\[web ([A-Za-z0-9-]+)\]', text)
    sock = re.search(r'\[socket (-?\d+)\]', text)
    return {'hresult': parts[0].upper().replace('0X', '0x'), 'stage': parts[1], 'type': parts[2].rsplit('.', 1)[-1],
            'message': parts[3], 'web': web.group(1) if web else '', 'socket': int(sock.group(1)) if sock else None}


def native_kind(text):
    """A NET_CODES key for a broker request that failed at signing (GetNativeCredentials) or sending (HttpSend), else
    None (the broker refused it itself). A send failure it can't place is 'dropped': connected, then lost, never the
    person's network without a sign of it."""
    p = native_parts(text)
    if not p:
        return None
    if p['stage'] == 'GetNativeCredentials':
        return 'signin'
    if p['stage'] != 'HttpSend':
        return None
    if timed_out(text) or p['socket'] in TIMEOUT_ERRNOS or p['web'] == 'Timeout':
        return 'timeout'
    if p['socket'] in UNREACHABLE_ERRNOS or p['web'] in UNREACHABLE_WEB or p['hresult'] in UNREACHABLE_HRESULTS \
            or UNREACHABLE_TEXT.search(p['message']):
        return 'unreachable'
    return 'dropped'


def socket_kind(exc):
    """A NET_CODES key ('unreachable', 'dropped', 'timeout') for an exception from a direct request (an upload
    address): what urllib wrapped (URLError's reason) when it wrapped something."""
    inner = getattr(exc, 'reason', None)
    inner = inner if isinstance(inner, BaseException) else exc
    number = getattr(inner, 'winerror', None) or getattr(inner, 'errno', None)
    if isinstance(inner, TimeoutError) or isinstance(exc, TimeoutError) or number in TIMEOUT_ERRNOS \
            or str(getattr(exc, 'reason', '') or '').strip().lower() == 'timed out':
        return 'timeout'
    if isinstance(inner, ssl.SSLEOFError):
        return 'dropped'
    if isinstance(inner, (socket.gaierror, ConnectionRefusedError, ssl.SSLError)) or number in UNREACHABLE_ERRNOS:
        return 'unreachable'
    return 'dropped'


CHANGED = ('Cloud save changed since download', 'Concurrent cloud modification', 'Cloud changed while preparing',
           'Container changed while downloading', 'Container index changed during backup')


def broker_init(state):
    """The code for a broker that wrote an error into its state file instead of becoming ready."""
    reason = str(state.get('reason') or '')
    if reason == 'Native server profile verification failed':
        # the broker already asked again after a pause; a busy or broken service says so (profileStatus, 1.53.0)
        try:
            status = int(state.get('profileStatus'))
        except (TypeError, ValueError):
            status = 0
        if status == 429 or 500 <= status <= 599:
            return 'xbox_service_busy'
    if reason in BROKER_REASONS:
        return BROKER_REASONS[reason]
    kind = str(state.get('errorType') or '').rsplit('.', 1)[-1]
    hresult = str(state.get('hresult') or '').upper().replace('0X', '0x')
    if kind in MISSING_PARTS or hresult in MISSING_HRESULTS:
        return 'xbox_gaming_services'
    if hresult in SIGNED_OUT_HRESULTS:
        return 'xbox_signed_out'
    if state.get('stage') == 'ProfileCheck':
        # the profile check's own request failed: signing it (the Xbox app's sign-in) or sending it (the network: no
        # answer in time, or no connection)
        if state.get('requestStage') == 'GetNativeCredentials':
            return 'xbox_signin_expired'
        if state.get('requestStage') == 'HttpSend':
            return 'xbox_cloud_timeout' if kind in TIMEOUT_TYPES or hresult in TIMEOUT_HRESULTS else 'xbox_network'
    return 'xbox_broker_failed'


def arch_summary(arch):
    """One log line from the broker's architecture report (1.55.0): the processor the broker ran as and what the Xbox
    app's sign-in library was built for. Everything is shortened and stripped to plain characters first."""
    if not isinstance(arch, dict):
        return ''
    def clean(v, n=80):
        return re.sub(r'[^A-Za-z0-9 .:_()+/-]', '', str(v))[:n]
    parts = []
    if arch.get('process'):
        parts.append('broker ' + clean(arch['process']))
    if arch.get('os'):
        parts.append('OS ' + clean(arch['os']))
    if arch.get('hostMachine'):
        parts.append('powershell.exe ' + clean(arch['hostMachine']))
    if arch.get('powershell'):
        parts.append('PS ' + clean(arch['powershell'], 20))
    libs = arch.get('libraries')
    if isinstance(libs, str):
        libs = [libs]
    if isinstance(libs, list) and libs:
        parts.append('libraries ' + ', '.join(clean(x, 60) for x in libs[:6]))
    elif libs is not None:
        parts.append('no sign-in library found')
    return 'arch: ' + '; '.join(parts) if parts else ''


def broker_detail(state):
    """The job log's line for a broker that failed to start: what it threw, and how far it got (1.53.0, #160)."""
    parts = [str(state.get('hresult')), str(state.get('errorType'))]
    if state.get('reason'):
        parts.append(str(state['reason']))
    if state.get('profileStatus') is not None:
        parts.append('HTTP ' + str(state['profileStatus']))
    if state.get('profileXErr'):
        parts.append('x-err ' + str(state['profileXErr']))
    if state.get('profileAttempts'):
        parts.append('tries ' + str(state['profileAttempts']) + (' (new token)' if state.get('forceRefresh') else ''))
    where = [str(state['stage'])] if state.get('stage') else []
    if state.get('requestStage') and not state.get('reason'):
        where.append(str(state['requestStage']))
    if state.get('errorLine'):
        where.append('line ' + str(state['errorLine']))
    if where:
        parts.append(' '.join(where))
    if state.get('languageMode') and state['languageMode'] != 'FullLanguage':
        parts.append('PowerShell ' + str(state['languageMode']))    # a PC policy (AppLocker, WDAC) limits scripts
    summary = arch_summary(state.get('arch'))
    if summary:
        parts.append(summary)
    return 'Native broker initialization failed: ' + ' / '.join(parts)


def timed_out(text):
    """True when a failed request's text says it got no answer in time: the transport's "network failure (<type>, timed
    out)" or the broker's "Native request failed: <hresult> / HttpSend / <type> / <message>"."""
    if text.startswith('Native request failed'):
        parts = [p.strip() for p in text[len('Native request failed:'):].split(' / ', 3)]
        hresult = parts[0].upper().replace('0X', '0x') if parts else ''
        kind = parts[2].rsplit('.', 1)[-1] if len(parts) > 2 else ''
        return hresult in TIMEOUT_HRESULTS or kind in TIMEOUT_TYPES or bool(TIMEOUT_TEXT.search(parts[3] if len(parts) > 3 else ''))
    m = re.search(r'network failure \(([^)]*)\)', text)
    return bool(m) and (bool(TIMEOUT_TEXT.search(m.group(1))) or any(t in re.split(r'[^A-Za-z]+', m.group(1)) for t in TIMEOUT_TYPES))


def locked(exc, text, status):
    """True for the cloud's lock held by another device (409 with service code 2019, or at AcquireLock): not a change."""
    if str(status) != '409':
        return False
    m = re.search(r'\bservice code=(\d+)', text)
    return (getattr(exc, 'stage', None) == 'AcquireLock' or str(getattr(exc, 'code', None)) in LOCK_CODES
            or bool(LOCK_TEXT.search(text)) or bool(m and m.group(1) in LOCK_CODES))


def lock_refusal(exc):
    """True when the cloud answered a request with its lock held by another device (a send may wait and ask again)."""
    status = getattr(exc, 'status', None)
    return status is not None and locked(exc, str(exc), status)


def from_status(status):
    status = int(status)
    if status in (401, 403):
        return 'xbox_cloud_denied'
    if status == 404:
        return 'xbox_cloud_not_found'
    if status in (409, 412):
        return 'xbox_cloud_changed'
    if status == 429 or 500 <= status <= 599:
        return 'xbox_service_busy'
    return None


def classify(exc):
    """(code, detail) for an exception from the Xbox cloud branch."""
    if isinstance(exc, CodedError):
        return exc.code, exc.detail
    text = str(exc)
    if re.fullmatch(r'xbox_[a-z_]+|busy', text):
        return text, ''
    status = getattr(exc, 'status', None)
    if status is None:
        m = re.search(r'\bHTTP (\d{3})\b', text)
        status = m and m.group(1)
    if status and locked(exc, text, status):
        waited = getattr(exc, 'lock_waited', 0) or 0
        if waited >= 60:                        # the send waited for the lock first (uploads.take_lock): the card says how long
            text += ' (still locked after waiting %d min)' % (waited // 60)
        return 'xbox_cloud_locked', text
    code = from_status(status) if status else None
    if code:
        return code, text
    if 'network failure' in text:
        return ('xbox_cloud_timeout' if timed_out(text) else 'xbox_network'), text
    if any(s in text for s in CHANGED):
        return 'xbox_cloud_changed', text
    if text.startswith('Native request failed'):
        # "<hresult> / <stage> / <type> / <message>": signing happens in GetNativeCredentials, sending in HttpSend.
        if '/ GetNativeCredentials /' in text:
            return 'xbox_signin_expired', text
        if '/ HttpSend /' in text:
            return NET_CODES[native_kind(text) or 'dropped'], text
    if text.startswith(('Native broker disconnected', 'Native broker connection is closed',
                        'Native broker session is not authenticated')):
        return 'xbox_broker_closed', text
    return 'xbox_cloud_failed', text
