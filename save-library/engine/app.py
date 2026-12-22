# Save Garage - Copyright (C) 2026 CoreyLyu76 (gta6-save-editor) and NotHGM - GNU GPL v3; NotHGM's parts also carry
# the additional terms in NOTICE. See LICENSE.
"""Save Garage local service. The web UI only talks to the /api endpoints here; see docs/API.md."""
import atexit, errno, json, os, sys, subprocess, threading, time, shutil, struct, zipfile, sqlite3, mimetypes, re, traceback, ipaddress, math, secrets, hashlib, queue, filecmp, tempfile
from contextlib import closing
from functools import lru_cache
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, quote, unquote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import money, garlic, savedit, updater, slotreuse, savetimes, gtatitles, drafts, slotnotes
import poolrouting
import winpath
import saveline
import winfirewall
import models3d
import assetgrant

MAX_RECOVERY = 32 * 1024 * 1024

FROZEN = getattr(sys, 'frozen', False)
# Desktop mode (packaged builds, or the portable launchers set SAVEGARAGE_DESKTOP=1): per-user data folder,
# a Quit button in the UI and an automatic exit when the page has been closed for a while.
DESKTOP = FROZEN or os.environ.get('SAVEGARAGE_DESKTOP') == '1'
ROOT = Path(getattr(sys, '_MEIPASS', None) or Path(__file__).resolve().parent.parent)
VENDOR, UI = ROOT / 'vendor', ROOT / 'ui'
MAC = sys.platform == 'darwin'
# A packaged build runs from a read-only folder, so runtime data goes to the user's folder.
if MAC:
    APP_SUPPORT = Path.home() / 'Library' / 'Application Support'
elif os.name == 'nt':
    APP_SUPPORT = Path(os.environ.get('LOCALAPPDATA', str(Path.home())))
else:
    APP_SUPPORT = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share')
DATA = APP_SUPPORT / 'SaveGarage' if DESKTOP else ROOT / 'data'
# A host that keeps its data elsewhere names the folder itself (Save Garage for Android and for iPhone: the app's own
# storage). The mobile settings below all do nothing unless they are set; a computer sets none of them.
if os.environ.get('SAVEGARAGE_DATA'):
    DATA = Path(os.environ['SAVEGARAGE_DATA'])
# GarlicTransfer (Electron) user-data folder, used to reuse a pairing it already made.
if MAC:
    GT_DIR = Path.home() / 'Library' / 'Application Support' / 'garlic-transfer'
elif os.name == 'nt':
    GT_DIR = Path(os.environ.get('APPDATA', '')) / 'garlic-transfer'
else:
    GT_DIR = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'garlic-transfer'
VERSION = '1.58.0'
# the 3D models' grant (engine/assetgrant.py, 1.57.0): asked of savegarage.dev's relay when the page first wants them
ASSET_GRANTS = assetgrant.Grants(version=VERSION)
# The ports the PS5's Data Transfer is offered when it pairs and when a save is sent back: TCP 1004 (control), TCP 1005
# (data) and UDP 1006 (its search), unless SAVEGARAGE_DT_PORT, SAVEGARAGE_DT_DATA_PORT and SAVEGARAGE_DT_DISCOVERY_PORT
# say otherwise. Save Garage for Android can't listen below 1024 and names ports above it (the iPhone app can, and keeps
# the defaults). The PS5 is told the control port in the discovery answer (host-request-port); the data port and the
# PS5's own search port aren't in any answer, so whether a PS5 follows other ports is what the Android prototype has to
# find out (dev_scratch/research/nopc).
DT_PORTS = {k: int(os.environ.get(v, d)) for k, v, d in (('command', 'SAVEGARAGE_DT_PORT', '1004'),
                                                          ('data', 'SAVEGARAGE_DT_DATA_PORT', '1005'),
                                                          ('discovery', 'SAVEGARAGE_DT_DISCOVERY_PORT', '1006'))}
# The PS5 searches on UDP 1006 only, so a listener on another port never hears it: then the pairing and the send-back
# announce themselves to the console instead (as on a Mac, where the search often doesn't arrive over Wi-Fi).
DT_ANNOUNCE = MAC or DT_PORTS['discovery'] != 1006 or os.environ.get('SAVEGARAGE_DT_ANNOUNCE') == '1'
# The data address a send-back gives the PS5, pinned (SAVEGARAGE_DT_ADVERTISE, an IPv4 or IPv6 literal: a LAN helper or a
# relay in front of a phone, dev_scratch/research/nopc/04). Unset: dt_source finds this device's own address, as always.
DT_ADVERTISE = os.environ.get('SAVEGARAGE_DT_ADVERTISE', '').strip()
try:
    DT_ADVERTISE = str(ipaddress.ip_address(DT_ADVERTISE)) if DT_ADVERTISE else ''
except ValueError:
    print('SAVEGARAGE_DT_ADVERTISE is not an IP address, ignored: %r' % DT_ADVERTISE, flush=True)
    DT_ADVERTISE = ''
# A phone: this device's addresses come from getifaddrs() (engine/netifs.py), because the host name resolves only to
# loopback there, there is no ifconfig to run and no psutil. SAVEGARAGE_NETIFS=1 asks for it (the Android app, whose
# Python says 'linux'); Python 3.13+ on Android or iOS says so itself. The send-back tool reads the same setting.
NETIFS = os.environ.get('SAVEGARAGE_NETIFS') == '1' or sys.platform in ('android', 'ios')
PORT =int(os.environ.get('SAVEGARAGE_PORT', '7283'))          # 7283 spells SAVE on a phone keypad
# The UI listens on this computer only unless SAVEGARAGE_HOST says otherwise. SAVEGARAGE_ALLOW lists the client
# networks that may use the UI and API (default: this computer). The Host and Origin checks below also accept
# the SAVEGARAGE_HOST address.
BIND = os.environ.get('SAVEGARAGE_HOST', '127.0.0.1')
ALLOW_NETS = [ipaddress.ip_network(n.strip(), strict=False) for n in os.environ.get('SAVEGARAGE_ALLOW', '127.0.0.0/8').split(',') if n.strip()]
OK_HOSTS = ['127.0.0.1', 'localhost'] + ([BIND] if BIND not in ('', '0.0.0.0', '127.0.0.1', 'localhost') else [])
# The desktop apps start the engine on a random port with a session token in SAVEGARAGE_TOKEN. Every request must then
# carry it: the app's own calls as the X-SaveGarage-Token header, the page as the cookie that GET /?sg_token=<token>
# sets (in the app's window or in the default browser). Other users of this computer, and programs that weren't given
# the token, get 403. Without SAVEGARAGE_TOKEN nothing changes.
TOKEN = os.environ.get('SAVEGARAGE_TOKEN', '')
if TOKEN and not re.fullmatch(r'[A-Za-z0-9_-]{32,128}', TOKEN):
    raise SystemExit('SAVEGARAGE_TOKEN must be 32 to 128 letters, digits, - or _')
COOKIE = 'sg_session_%d' % PORT                 # one per port: a browser sends 127.0.0.1's cookies to every port
# the desktop app that started this engine, "<platform>/<version>" (state.shell), else ''
SHELL = os.environ.get('SAVEGARAGE_SHELL', '')
SHELL = SHELL if re.fullmatch(r'[a-z][a-z-]{0,15}/[0-9][0-9.]{0,15}', SHELL) else ''
# what a browser without the session cookie gets for a page: an old tab of a desktop app's session, or a copied address
CLOSED_PAGE = ('<!doctype html><meta charset="utf-8"><meta name="color-scheme" content="dark"><title>Save Garage</title>'
               '<body style="font:16px system-ui,sans-serif;background:#100f27;color:#f8f0e8;margin:3em">'
               '<h1>This Save Garage page has closed</h1><p>Open Save Garage again from its app.</p></body>').encode('utf-8')
# the page's own file types, named here rather than by the system's MIME table (Windows can map .js to text/plain, which
# a module script with nosniff refuses)
STATIC_TYPES = {'.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json',
                '.svg': 'image/svg+xml', '.webp': 'image/webp', '.png': 'image/png', '.woff2': 'font/woff2',
                '.gz': 'application/octet-stream'}


# DEVELOPMENT ONLY, off unless set: SAVEGARAGE_MAP_ART_DIR=<folder> serves a staged copy of the Leonida map art (the
# folder holding tiles/manifest.json and sat/meta.json, as the Save Garage assets site has them under map/) at /mapart/
# from this server, and /api/models3d names it (mapArt), so the Teleport tab's map uses it in place of the assets
# address; the page's policy stays 'self'. Without the variable, /mapart/ is a 404 like any unknown path.
MAP_ART_DIR = Path(os.environ['SAVEGARAGE_MAP_ART_DIR']).resolve() if os.environ.get('SAVEGARAGE_MAP_ART_DIR') else None
MAP_ART_TYPES = {'.json': 'application/json', '.glb': 'model/gltf-binary', '.webp': 'image/webp', '.jpg': 'image/jpeg',
                 '.jpeg': 'image/jpeg', '.png': 'image/png', '.bin': 'application/octet-stream', '.gz': 'application/octet-stream'}

GTA_TITLES = list(gtatitles.KNOWN)      # GTA VI title IDs (regions); PPSA29660: GarlicSaves treats it as GTA VI too
# the World tab's edits: world.py (time, health, armour), player.py (each character and the relationship), levels.py
# (strength, cardio and focus), growth.py (the four capacity bars), fog.py (the map), and teleport.py (where the player
# loads in, the Teleport tab) while savedit.TELEPORT is on (held back from 1.49.0, on in 1.50.0); 1.55.0: radio.py (story-gated
# radio tracks turned on) and phonecontacts.py (phone contacts put back or added), both experimental; 1.57.0: newsapp.py
# (news articles marked read), experimental
WORLD_KEYS = ('time', 'health', 'armour', 'lucia', 'jason', 'relationship', 'relationshipForce', 'levels', 'growth',
              'fog', 'radio', 'contacts', 'news') + (('teleport',) if savedit.TELEPORT else ())
NOWIN = 0x08000000 if os.name == 'nt' else 0
PY = sys.executable
# Process-free mode (SAVEGARAGE_INPROC=1): the PS5 tools run as threads in this process (engine/inproc.py), for a host
# that can't start a process (Save Garage for iPhone; the Android app may use it too, instead of its launcher). Off
# unless set, and then nothing below changes: py_cmd's command lines go to inproc instead of a new process.
INPROC = os.environ.get('SAVEGARAGE_INPROC') == '1'
if INPROC:
    import inproc
    inproc.install()
    PY = inproc.PYTHON
# the program Windows Firewall rules have to name: this process's own image, which is the one that listens (under a
# venv or the Microsoft Store Python, PY is a launcher for another python.exe; winfirewall.this_program, 1.57.0)
FW_PROGRAM = PY if INPROC else winfirewall.this_program()
LAST_SEEN ={'t': time.time()}


def py_cmd(mod, *args):
    """Run a module in a subprocess: through main.py from source, through the executable itself when packaged."""
    head = [PY, '--mod'] if FROZEN else [PY, '-u', str(ROOT / 'engine' / 'main.py'), '--mod']
    return head + [mod, *map(str, args)]
LOCK = threading.RLock()

CFG = {}
try:
    CFG = json.loads((DATA / 'config.json').read_text('utf-8'))
except Exception:
    pass
if not isinstance(CFG, dict):
    CFG = {}

# The GarlicSaves sign-in. GarlicSaves authorises each installation with the user's own account (garlic.Garlic.sign_in,
# docs/API.md). The worker key it gives is kept with the installation ID and the username in config.json in the data
# folder, as "garlicSaves", in a file only its owner can read (mode 600), and is sent nowhere but GarlicSaves: never to
# the page, the job log or an error. The update install and rollback (bootstrap.py) never touch the data folder's
# config.json. A key in SAVEGARAGE_DEV_WORKER_KEY, for development and tests only, takes the stored key's place.
SIGNED_IN = 'garlicSaves'                                   # its entry in config.json
DEV_KEY = os.environ.get(garlic.DEV_KEY_ENV) if garlic.valid_key(os.environ.get(garlic.DEV_KEY_ENV)) else None


def stored_signin(cfg):
    """The sign-in config.json holds, checked: {'key', 'installation', 'username'}, or None."""
    a = cfg.get(SIGNED_IN) if isinstance(cfg, dict) else None
    if not isinstance(a, dict) or not garlic.valid_key(a.get('workerKey')):
        return None
    inst = a.get('installationId')
    return {'key': a['workerKey'], 'installation': inst if isinstance(inst, str) and garlic.INSTALL_RE.fullmatch(inst) else '',
            'username': garlic.clean_username(a.get('username'))}


ACCOUNT = {'signin': stored_signin(CFG)}                     # the stored sign-in, or None
G = garlic.Garlic(CFG.get('serverUrl'), DEV_KEY or (ACCOUNT['signin'] or {}).get('key'), CFG.get('proxy'),
                  install_id=None if DEV_KEY else (ACCOUNT['signin'] or {}).get('installation'))
G.user_agent = garlic.user_agent(VERSION)                   # GitHub #190: Save Garage's own, not curl's

# GitHub #253, waiting in GarlicSaves' queue: when GarlicSaves is overloaded, a key request, a decrypt or an encrypt keeps
# its place in GarlicSaves' queue (the same job, checked until it is done) instead of failing after a few seconds, and a
# download whose PS5 gave up on slow keys tries again by itself. config.json "queueWait": the most minutes to wait,
# 0 for off (the waits before 1.57.0), null for no limit; QUEUE_WAIT_DEFAULT when it isn't set. garlic.Garlic.queue_wait.
QUEUE_SETTING = 'queueWait'
QUEUE_WAIT_DEFAULT = 30
QUEUE_WAIT_MAX = 24 * 60


def queue_wait_minutes():
    """The most minutes Save Garage waits in GarlicSaves' queue: 0 (off), None (no limit) or 1 to QUEUE_WAIT_MAX."""
    if QUEUE_SETTING not in CFG:
        return QUEUE_WAIT_DEFAULT
    v = CFG.get(QUEUE_SETTING)
    if v is None:
        return None
    if isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= QUEUE_WAIT_MAX:
        return v
    return QUEUE_WAIT_DEFAULT


def apply_queue_wait():
    """Give GarlicSaves' client the queue-wait setting (garlic.Garlic.queue_wait: seconds, 0 off, None no limit)."""
    m = queue_wait_minutes()
    G.queue_wait = None if m is None else m * 60


def queue_state():
    """state.queueWait for the page (docs/API.md): {'on', 'minutes' (None: no limit), 'default'}."""
    m = queue_wait_minutes()
    return {'on': m != 0, 'minutes': m, 'default': QUEUE_WAIT_DEFAULT}


def set_queue_wait(body):
    """POST /api/queue/settings: {"minutes": 0 (off) | 1 to QUEUE_WAIT_MAX | null (no limit)}."""
    if 'minutes' not in body:
        raise ValueError('minutes must be given')
    m = body.get('minutes')
    if m is not None and (not isinstance(m, int) or isinstance(m, bool) or not 0 <= m <= QUEUE_WAIT_MAX):
        raise ValueError('minutes must be a whole number from 0 to %d, or null' % QUEUE_WAIT_MAX)
    if m == QUEUE_WAIT_DEFAULT:
        save_config(remove=(QUEUE_SETTING,))    # the default: nothing to keep
    else:
        save_config(**{QUEUE_SETTING: m})
    apply_queue_wait()
    return queue_state()


apply_queue_wait()


def _codec_keys():
    """The GTA VI save keys (data/xbox/keys.json, as the Xbox import feature stores them) the local worker needs for the
    ASAV<->JSAV codec, so it can do the whole save crypto on this computer, or None when they aren't there."""
    try:
        import xboxsave
        return xboxsave.parse_keys((DATA / 'xbox' / 'keys.json').read_bytes())
    except Exception:
        return None


# The user's own worker (1.56.0, GitHub #200): GarlicTransfer's save helper on the user's own jailbroken PS5
# (engine/localworker.py), set on the Sign in step and kept in config.json as
#     "worker": {"mode": "local", "host": "<address>", "keyPort": 9022, "jobPort": 9023, "use": "first" | "busy"}
# The order the services are asked in:
#   "use": "first"  the user's worker, then GarlicSaves, then Save Garage's relay at savegarage.dev (keys, and the backup
#                   service for the save crypto) while the backup switch is on. GarlicSaves (and the relay behind it)
#                   only steps in when the worker fails or times out.
#   "use": "busy"   GarlicSaves, then the user's worker in the relay's place, as before 1.56.0 (and what a setting
#   (or none)       without "use" means): the relay isn't used.
#   no worker       GarlicSaves, then the relay, exactly as before.
# Without a GarlicSaves sign-in the user's worker is asked first either way (nothing else could do the job). It does the
# save crypto only in an official build with the codec keys (_codec_keys); otherwise it gives the transfer keys only,
# and decrypt and encrypt stay with GarlicSaves. The backends are built by build_backends() as Save Garage starts, and
# again when the setting changes (apply_worker_setting): no restart is needed.
OWN_STATS = {'keys': 0, 'decrypt': 0, 'encrypt': 0, 'resign': 0}      # what the user's worker has done since start
OWN_CHECK = {'result': None, 'at': None, 'setting': None}          # its last Test connection or key check


def _own_worker():
    """The user's own worker config.json asks for and how to use it: (localworker.LocalWorker, 'first' or 'busy'), or
    (None, None) without one."""
    w = CFG.get('worker') if isinstance(CFG, dict) else None
    if isinstance(w, dict) and w.get('host'):
        try:
            import localworker, relayworker
            keys = _codec_keys() if relayworker.load_token() else None      # the codec only in official builds
            return (localworker.LocalWorker(w['host'], w.get('keyPort', localworker.KEY_PORT),
                                            w.get('jobPort', localworker.JOB_PORT), keys=keys), localworker.use_of(w))
        except Exception:
            return None, None
    return None, None


def _relay_keys():
    """Save Garage's own key relay at savegarage.dev when this is an official build (it carries a signing token; a
    source build or fork has none and gets None). Keys only: nothing of a save ever goes to it."""
    try:
        import relayworker
        r = relayworker.RelayWorker(version=VERSION)
        return r if r.available() else None
    except Exception:
        return None


def _failover_backend(own=None, use=None):
    """The backend that steps in for the transfer keys when GarlicSaves is rate limited, busy or too slow (the key
    relay's `local`): the user's own worker when it is used only then ("busy"), else Save Garage's own relay
    (_relay_keys). GarlicSaves stays primary; this only steps in. With the user's worker asked first ("first") the
    relay is what steps in for GarlicSaves behind it. own, use: _own_worker()'s, read from config.json when not given."""
    if own is None and use is None:
        w = CFG.get('worker') if isinstance(CFG, dict) else None
        if isinstance(w, dict) and w.get('host'):
            own, use = _own_worker()
            if own is None:
                return None
    if own is not None and use != 'first':
        return own
    return _relay_keys()


def _backup_service(use=None):
    """Save Garage's backup service for the save crypto (relayworker.RelayCrypto, savegarage.dev's relay running the job
    on the maintainer's worker console): only in an official build (it carries the relay token), and only when the user
    has no worker of their own in config.json, or asks theirs first ("use": "first"; the backup is then GarlicSaves'
    fallback behind it). It needs a GarlicSaves sign-in and only runs while backup_on(). None otherwise."""
    w = CFG.get('worker') if isinstance(CFG, dict) else None
    if isinstance(w, dict) and w.get('host'):
        import localworker
        if (use or localworker.use_of(w)) != 'first':
            return None
    try:
        import relayworker
        b = relayworker.RelayCrypto(version=VERSION)
        return b if b.available() else None
    except Exception:
        return None


def backup_on():
    """Whether the user lets the backup service step in (config.json "backupService", on unless set to false)."""
    return CFG.get(BACKUP_SETTING, True) is not False


BACKUP_SETTING = 'backupService'                            # its entry in config.json: false switches the backup off


def _garlic_side():
    """W's GarlicSaves side: W, or with the user's own worker in front of it (FailoverGarlic.first), what it falls
    back to. Its .fallback is the save-crypto fallback actually behind GarlicSaves (the own console, the maintainer
    backup, or the ordered poolrouting.CryptChain when the pool is folded in)."""
    return W.fallback if isinstance(W, garlic.FailoverGarlic) and W.first else W


# ---------------- the volunteer PS5 pool, consent and per-install token (ps5-pool/01, 03; ps5-crypto/05 step C) ----
# The pool routes a key or save job to a VOLUNTEER's jailbroken console, not the maintainer's one box. For a save that is
# a materially different privacy fact (a community member's console sees the save and its PSN account ID, in memory
# only, not stored or logged), so the client sends to the pool only with the player's explicit consent. Keys
# (ppr_derive) send no save, so they take a lighter, separate consent. Both are OFF by default and separate from the
# backup switch. The two gates below are the exact, testable rule the routing (poolrouting) enforces.
POOL_SETTING = 'pool'                                      # config.json {"keys": bool, "crypt": bool}, both default false


def _pool_cfg():
    p = CFG.get(POOL_SETTING) if isinstance(CFG, dict) else None
    return p if isinstance(p, dict) else {}


def pool_keys_allowed():
    """Whether the player opted the pool in for transfer keys (ppr_derive): the lighter consent, because a key request
    is the 32-byte handshake only and carries no save, account ID or sign-in. Off by default."""
    return _pool_cfg().get('keys') is True


def pool_crypt_allowed():
    """Whether the player opted the pool in for the save crypto (decrypt, encrypt, resign): the explicit consent,
    because the save and its PSN account ID are decrypted/encrypted on a volunteer's console, held in memory only. Off
    by default, and never implied by the keys consent or the backup switch."""
    return _pool_cfg().get('crypt') is True


def _token_provider():
    """The per-install token provider (installtoken): the shared release token (relay.token) is its bootstrap
    credential, and a per-install token, once enrolled, signs pool and relay requests instead (migration keeps old
    builds and today's relay working). None when installtoken can't be loaded."""
    try:
        import relayworker, installtoken
        return installtoken.TokenProvider(relayworker.load_token(), DATA)
    except Exception:
        return None


TOKEN_PROVIDER = _token_provider()


def _pool_keys_service():
    """PoolWorker for transfer keys through the pool, in an official build (it signs with the per-install token, or the
    shared token until enrolled). None for a source build or fork (no token)."""
    if TOKEN_PROVIDER is None or not TOKEN_PROVIDER.available():
        return None
    try:
        import relayworker
        p = relayworker.PoolWorker(version=VERSION, signer=TOKEN_PROVIDER.signer())
        return p if p.available() else None
    except Exception:
        return None


def _pool_crypt_service():
    """PoolCrypto for the save crypto through the pool, in an official build. None otherwise."""
    if TOKEN_PROVIDER is None or not TOKEN_PROVIDER.available():
        return None
    try:
        import relayworker
        p = relayworker.PoolCrypto(version=VERSION, signer=TOKEN_PROVIDER.signer())
        return p if p.available() else None
    except Exception:
        return None


POOL_KEYS = _pool_keys_service()
POOL_CRYPT = _pool_crypt_service()


def crypto_failover(op, phase, error):
    """FailoverGarlic's notify: a line in the job log each time the fallback steps in for GarlicSaves, and, when it is
    Save Garage's backup service, the step marked in state.job.backup so the page can say so (state.job.worker when it
    is the user's own worker). No save content: the operation, the reason GarlicSaves gave (its type and HTTP status)
    and the fallback's error text, scrubbed by log. When more than one off-device fallback is in play (the pool as well
    as the maintainer backup), the fallback is a poolrouting.CryptChain and its SERVICE names whichever member is
    working now, so a community console in the pool reads as such in the job log and in state.job.backup (backupBy)."""
    fallback = getattr(_garlic_side(), 'fallback', None)
    service = getattr(fallback, 'SERVICE', 'the worker')
    refused = error.error if isinstance(error, garlic.ResultRefused) else None
    if phase == 'start' and isinstance(refused, DamagedCopy):
        log('GarlicSaves sent back a damaged copy (%s), so %s is decrypting it' % (refused, service))
    elif phase == 'start' and refused is not None:
        log("GarlicSaves sent back a result that failed Save Garage's check, so %s is doing the %s" % (service, op))
    elif phase == 'start' and isinstance(error, garlic.QueueBusy):
        log("GarlicSaves hasn't finished this %s yet (%s), so %s is trying it too; the first good result is used, and "
            "only that one" % (op, error, service))
    elif phase == 'start':
        if isinstance(error, garlic.JobTimedOut):
            why = str(error)
        elif isinstance(error, garlic.JobFailed):
            why = "its worker couldn't finish the image: %s" % str(error)[:120]
        elif isinstance(error, garlic.BadResult):
            why = "what it sent back isn't a save image"
        elif isinstance(error, garlic.RateLimited):
            why = 'it is limiting requests'
        elif isinstance(error, garlic.Unavailable):
            why = 'it is down or overloaded (HTTP %s)' % error.status
        else:
            why = 'no answer from it'
        log("GarlicSaves couldn't %s this save (%s), so %s is doing it" % (op, why, service))
    elif phase == 'done':
        log('%s: %s finished' % (service, op))
        if offdevice_service(service):          # the maintainer backup or a community console in the pool really did it
            with LOCK:
                if JOB.get('status') == 'running':
                    if op not in JOB.setdefault('backup', []):
                        JOB['backup'].append(op)
                    JOB['backupBy'] = service    # which off-device service did it, so the page can name it
        elif fallback is not None and (fallback is OWN or service == getattr(OWN, 'SERVICE', None)):
            own_did(op)                          # the user's own console (bare, or the chain member that worked)
    elif phase == 'resume':
        log('Waiting for GarlicSaves to %s it instead' % op)
    elif phase == 'superseded':
        log("GarlicSaves finished the %s first, so %s's try was stopped and not used" % (op, service))
    elif isinstance(refused, DamagedCopy):
        log('%s sent back a damaged copy too (%s)' % (service, refused))
    elif refused is not None:
        log("%s's result failed Save Garage's check too" % service)
    else:
        log("%s couldn't %s it either: %s" % (service, op, str(error)[:200]))


def relayworker_pool_service():
    try:
        import relayworker
        return relayworker.POOL_SERVICE
    except Exception:
        return 'a community console in the Save Garage pool'


# An off-device service is one that is not the player's own hardware: the maintainer's backup service, or a volunteer
# console in the pool. The page names such a step as the backup (state.job.backup/backupBy); the user's own worker is
# not. Checked by the service's own SERVICE string, so a new own-worker name is never mistaken for off-device.
OFFDEVICE_SERVICES = ("Save Garage's backup service", relayworker_pool_service())


def offdevice_service(name):
    return bool(name) and name in OFFDEVICE_SERVICES


def own_did(what):
    """The user's own worker did `what` ('keys', 'decrypt', 'encrypt' or 'resign'): counted for the usage view
    (state.failover) and, during a job, marked in state.job.worker so the page can say the user's PS5 did it."""
    with LOCK:
        OWN_STATS[what] = OWN_STATS.get(what, 0) + 1
        if JOB.get('status') == 'running' and what not in JOB.setdefault('worker', []):
            JOB['worker'].append(what)


def _own_why(error):
    """Why the user's own worker didn't do a job, in a few words for the details. Its own errors never name its address;
    anything else is named by its type only."""
    refused = error.error if isinstance(error, garlic.ResultRefused) else None
    if isinstance(refused, DamagedCopy):
        return 'it sent back a damaged copy (%s)' % refused
    if refused is not None:
        return "what it sent back failed Save Garage's check"
    text = str(error)
    if type(error).__module__ == 'localworker' and text:
        return (text[len('network: '):] if text.startswith('network: ') else text)[:200]
    return type(error).__name__


def own_first_notify(op, phase, error):
    """The notify of the user's own worker asked first (FailoverGarlic.first): its result used ('own'), or GarlicSaves
    doing the job because it failed ('start', then 'done' or 'failed'). Lines in the job log, never the worker's address."""
    if phase == 'own':
        log('Your PS5: %s finished' % op)
        own_did(op)
    elif phase == 'start':
        log("Your PS5 couldn't %s this save (%s), so GarlicSaves is doing it" % (op, _own_why(error)))
    elif phase == 'done':
        log('GarlicSaves: %s finished' % op)
    elif phase == 'failed':
        log("GarlicSaves couldn't %s it either: %s" % (op, str(error)[:200]))


def own_first_now():
    """Whether the user's own worker is asked before GarlicSaves now: it is set to "first", or there is no GarlicSaves
    sign-in (nothing else could do the job)."""
    return OWN is not None and (OWN_USE == 'first' or not G.key)


# ---- one unified ordered fallback chain for keys and for the save crypto (ps5-pool/05 step C; reconciled with #200) --
# The fallback behind GarlicSaves is one ordered chain for keys and one for the save crypto. The order, both: the user's
# own console first (as #200 built it, best privacy), then the pool (only with its own consent), then the maintainer
# relay/backup (only while the backup switch is on). poolrouting.KeyChain/CryptChain presents one fallback to
# garlic.OracleRelay (its `local`) and garlic.FailoverGarlic (its `fallback`) and enforces each member's gate inside, so
# the layers above never learn there is a chain. The user's worker asked FIRST ("Use it first" / no GarlicSaves sign-in)
# stays in front of GarlicSaves (#200's OracleRelay.first / FailoverGarlic.first), not in this behind-GarlicSaves chain.
#
# Byte-for-byte #200 when the pool is off: in a build with no pool service (POOL_KEYS / POOL_CRYPT None, e.g. a source
# build or any build without the pool wired) there is exactly one member, so these helpers return that single bare
# service object (not a chain). So r.local stays the user's own worker or the relay, W.fallback stays the own console or
# the backup, and every gate is the one #200 used. The chain only appears once the pool actually adds a second member.
def _key_fallback(local):
    """GarlicSaves' transfer-key fallback (OracleRelay.local): `local` (the user's own worker, or the maintainer relay,
    exactly as #200 built it) with the pool folded in as an ordered member (poolrouting.KeyChain) when a pool keys
    service exists. The own worker is always allowed; the maintainer relay keeps its backup-switch gate (key_backup_
    allowed); the pool keeps its separate keys consent. With no pool service this is `local` itself, byte-for-byte."""
    if POOL_KEYS is None:
        return local                                    # byte-for-byte #200: the single bare key fallback (or None)
    is_relay = getattr(local, 'SERVICE', '') == 'the Save Garage relay'
    ms = []
    if local is not None and not is_relay:
        ms.append(poolrouting.Member(local))            # the user's own worker as the key fallback: always allowed
    ms.append(poolrouting.Member(POOL_KEYS, pool_keys_allowed))     # the pool: the separate keys consent
    if local is not None and is_relay:
        ms.append(poolrouting.Member(local, backup_on))  # the maintainer key relay: the backup switch
    return poolrouting.KeyChain(ms, default_service=ms[0].service.SERVICE)


def _crypt_fallback(fallback, backup):
    """GarlicSaves' save-crypto fallback (FailoverGarlic.fallback): `fallback` (the user's own console when it is the
    fallback and not asked first, else the maintainer backup, exactly as #200 built it) with the pool folded in
    (poolrouting.CryptChain) when a pool crypt service exists. Own console always allowed; the maintainer backup keeps
    its backup-switch gate; the pool keeps its separate crypt consent. With no pool service this is `fallback`
    itself, byte-for-byte #200."""
    if POOL_CRYPT is None:
        return fallback                                 # byte-for-byte #200: the single bare crypt fallback (or None)
    own_fb = fallback if (fallback is not None and fallback is not backup) else None
    ms = []
    if own_fb is not None:
        ms.append(poolrouting.Member(own_fb))           # the user's own console: always allowed
    ms.append(poolrouting.Member(POOL_CRYPT, pool_crypt_allowed))   # the pool: the separate crypt consent
    if backup is not None:
        ms.append(poolrouting.Member(backup, backup_on))  # the maintainer backup: the backup switch
    return poolrouting.CryptChain(ms, default_service=ms[0].service.SERVICE)


def build_backends():
    """The services, from config.json (see above): {'own', 'use', 'local' (the key relay's fallback), 'crypto' (the
    user's worker when it does the save crypto), 'backup', 'fallback' (GarlicSaves' fallback for the save crypto),
    'W'}. Without a worker of the user's own and with the pool off: exactly what Save Garage built before 1.56.0. 'local'
    and 'fallback' stay the single #200 services; the pool is folded into the relay's `local` and into W's fallback by
    _key_fallback / _crypt_fallback, so one ordered chain carries the user's own worker, the pool and the backup."""
    own, use = _own_worker()
    first = own is not None and use == 'first'
    local = _failover_backend(own, use) if own is not None else _failover_backend()
    crypto = own if getattr(own, 'keys', None) is not None else None
    backup = _backup_service(use) if crypto is None or first else None
    fallback = crypto if crypto is not None and not first else backup
    crypt_fb = _crypt_fallback(fallback, backup)        # the own console / backup, with the pool folded in when on
    if isinstance(crypt_fb, poolrouting.CryptChain):
        wg = garlic.FailoverGarlic(G, crypt_fb, allowed=crypt_fb.any_allowed, notify=crypto_failover)
    elif crypt_fb is not None:
        wg = garlic.FailoverGarlic(G, crypt_fb, allowed=(backup_on if crypt_fb is backup else None),
                                   notify=crypto_failover)
    else:
        wg = G
    # the user's worker in front of GarlicSaves' side: asked first with "first", or without a sign-in
    w = garlic.FailoverGarlic(crypto, wg, notify=own_first_notify, first=own_first_now) if crypto is not None else wg
    return {'own': own, 'use': use, 'local': local, 'crypto': crypto, 'backup': backup, 'fallback': fallback, 'W': w}


def _use_backends(b):
    """Make b (build_backends) the services in use, the key relay's too when it is running already. The relay's `local`
    is the key fallback with the pool folded in (_key_fallback); its gate matches (a bare fallback keeps key_backup_
    allowed, a chain uses its own any_allowed)."""
    global OWN, OWN_USE, LOCAL_WORKER, _CRYPTO_FALLBACK, BACKUP, _FALLBACK, W
    OWN, OWN_USE, LOCAL_WORKER, _CRYPTO_FALLBACK = b['own'], b['use'], b['local'], b['crypto']
    BACKUP, _FALLBACK, W = b['backup'], b['fallback'], b['W']
    r = RELAY.get('r') if 'RELAY' in globals() else None
    if r is not None:
        key_fb = _key_fallback(LOCAL_WORKER)
        r.local = key_fb
        r.local_allowed = key_fb.any_allowed if isinstance(key_fb, poolrouting.KeyChain) else key_backup_allowed
        r.first, r.first_allowed = OWN, own_first_now


def key_fallback_ready():
    """Whether a key fallback that is NOT the user's own console can serve now, so the "do not delete your save" gate can
    promise keys without GarlicSaves: the maintainer key relay while the backup switch is on (one owner-run, highly
    available service). The own worker is judged by whether it actually answered (key_service_state), never assumed
    ready here, so GarlicSaves' limited / paused / busy is never hidden behind a worker that went quiet. The volunteer
    pool is deliberately NOT counted here (IH1): it is best-effort and designed to fail safe to GarlicSaves (it serves
    no keys unless the owner's trusted reference console or enough volunteers are online), and PoolWorker.available()
    only checks that a signer/token exists, never that any keys worker is reachable, so keys-consent alone is no promise
    that keys can be obtained. Counting it would let the Send-back step tell a player it is safe to delete the only
    console copy when keys may be unobtainable, risking a stranded save; instead the gate falls through to the
    GarlicSaves reachability probe and the normal busy / limited / unreachable reporting. The pool is still used to
    fetch keys when opted in (poolrouting.KeyChain); only this delete-step readiness claim excludes it. Pool off and no
    maintainer relay: False, exactly as #200's "the relay can step in" test."""
    if LOCAL_WORKER is not None and LOCAL_WORKER is not OWN and key_backup_allowed():
        return True
    return False


OWN = OWN_USE = LOCAL_WORKER = _CRYPTO_FALLBACK = BACKUP = _FALLBACK = W = None
_use_backends(build_backends())


def backup_state():
    """state.backupService for the page (docs/API.md): whether this build has Save Garage's backup service (an official
    build without a worker of the user's own, or with one asked first) and whether the user lets it step in."""
    return {'available': BACKUP is not None, 'on': backup_on()}


def pool_state():
    """state.pool for the page: whether this build can use the volunteer pool at all (an official build, so there is a
    token to sign with) and the two separate consents, both off by default. keys routes transfer keys through a
    community console (no save); crypt routes the save crypto through one (the save and its PSN account ID)."""
    return {'available': (POOL_KEYS is not None or POOL_CRYPT is not None),
            'keys': pool_keys_allowed(), 'crypt': pool_crypt_allowed()}


def backend_reachable():
    """Whether a download or a decrypt can go ahead: GarlicSaves is reachable, or a worker on the user's own console
    can do the whole flow (its transfer keys and its crypto) in its place. Without a crypto-capable worker this is just
    G.reachable(), so a GarlicSaves outage blocks exactly as before. A worker asked first is asked first here too."""
    if _CRYPTO_FALLBACK is not None and own_first_now():
        return _CRYPTO_FALLBACK.reachable() or G.reachable()
    return G.reachable() or (_CRYPTO_FALLBACK is not None and _CRYPTO_FALLBACK.reachable())


def unreachable_code():
    """Why GarlicSaves couldn't be reached, for a Fail: tls_revocation_check when the latest probe (G.reachable) failed
    on Windows' revocation check (garlic.revocation_failure: a firewall, antivirus or network blocks the revocation
    server), else garlic_unreachable."""
    return 'tls_revocation_check' if getattr(G, 'tls_revocation', False) else 'garlic_unreachable'


def write_private(path, text):
    """Write a file so a reader never sees half of it and it survives a power cut once this returns, readable and
    writable by its owner only (mode 600; on Windows the per-user data folder keeps it to the user)."""
    path = Path(path)
    tmp = path.with_name('%s.%s.tmp' % (path.name, secrets.token_hex(4)))
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0), 0o600)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(text if isinstance(text, bytes) else text.encode('utf-8'))
            f.flush()
            os.fsync(f.fileno())
        if os.name != 'nt':
            os.chmod(str(tmp), 0o600)           # whatever the umask
        os.replace(str(tmp), str(path))
    except BaseException:
        try:
            os.unlink(str(tmp))
        except OSError:
            pass
        raise
    if os.name != 'nt':                         # the rename itself, too
        try:
            d = os.open(str(path.parent), os.O_RDONLY)
            try:
                os.fsync(d)
            finally:
                os.close(d)
        except OSError:
            pass


def save_config(remove=(), **changes):
    """Save settings to config.json in the data folder (written by write_private, mode 600: it can hold the sign-in),
    keeping what else it holds (serverUrl, proxy, autoUpdate, garlicSaves, ...). remove: entries to take out."""
    path = DATA / 'config.json'
    with LOCK:
        try:
            cur = json.loads(path.read_text('utf-8'))
        except FileNotFoundError:
            cur = {}
        except ValueError:
            raise Fail('internal', 'data/config.json is not valid JSON, so it was left as it is')
        if not isinstance(cur, dict):
            raise Fail('internal', 'data/config.json is not a JSON object, so it was left as it is')
        if not changes and not any(k in cur for k in remove):
            return                              # nothing to change: the file is left as it is
        cur.update(changes)
        for k in remove:
            cur.pop(k, None)
        DATA.mkdir(parents=True, exist_ok=True)
        write_private(path, json.dumps(cur, indent=2))
        CFG.update(changes)
        for k in remove:
            CFG.pop(k, None)


def load_signin():
    """Read the sign-in from config.json in the data folder again and use its key (the development key, when one is
    set, still comes first). A config.json holding a sign-in that others may read is made private (mode 600)."""
    path = DATA / 'config.json'
    try:
        cfg = json.loads(path.read_text('utf-8'))
    except (OSError, ValueError):
        cfg = {}
    a = stored_signin(cfg)
    if a and os.name != 'nt':
        try:
            if path.stat().st_mode & 0o077:
                os.chmod(str(path), 0o600)
        except OSError:
            pass
    with LOCK:
        ACCOUNT['signin'] = a
        G.set_signin(DEV_KEY or (a or {}).get('key'), None if DEV_KEY else (a or {}).get('installation'))
    return a


# Updates (engine/updater.py): a check at start-up and every 6 hours while autoUpdate is on (the default). A release
# build downloads and stages a newer signed version, installed on the next start; a source checkout or any other
# layout only shows that one is out. The page's update prompt can install one version the user chooses
# (/api/update/install) and skip one (skipVersion).
UPDATER = updater.Updater(VERSION, updater.detect(ROOT, VERSION, DESKTOP), proxy=G.proxy,
                          busy=lambda: JOB['status'] == 'running', auto=CFG.get('autoUpdate', True) is not False,
                          skip=CFG.get('skipVersion'))
RESTART = threading.Event()                                 # set by /api/update/restart: main() starts Save Garage again
SRV = {'s': None}

STATE = {'console': None, 'paired': False, 'pairingStatus': 'unpaired', 'session': None, 'user': None, 'entryId': None, 'title': None, 'fileCount': 0,
         'slots': [], 'skipped': [], 'users': [], 'readyToUpload': False, 'network': None, 'reuseSummary': None,
         'platform': None, 'encrypted': None, 'titleCopy': None}
JOB = {'id': 0, 'kind': None, 'status': 'idle', 'stage': None, 'needPower': False, 'progress': None, 'error': None, 'hint': None, 'accounts': None,
       'wait': None, 'log': [], 'backup': [], 'crypto': {}}
CHOICE = {'event': threading.Event(), 'owner': None, 'title': None}   # the PS5 account and GTA VI copy picked on the download page
CANCEL = threading.Event()                                  # set by /api/cancel, so a job waiting between tries stops
G.stop = CANCEL                                             # ... and one waiting for a GarlicSaves save job (garlic.Cancelled)
PROC = {'p': None}
RELAY = {'r': None}

# ---------------- the Save Garage line (engine/saveline.py; dev_scratch/research/queue/01-design.md) ----------------
# Save Garage's own waiting line for GarlicSaves at savegarage.dev/queue/v1, apart from the community pool. OFF by
# default: config.json "saveLine": true, or SAVEGARAGE_QUEUE=1 (=0 forces it off). It works with waiting in GarlicSaves'
# queue (#253): with that off, nothing waits, in the line or anywhere. Only an official build (a release token) takes
# part; the line never sees a save, a key request, an account or the sign-in. Whatever goes wrong with it, the app goes
# to GarlicSaves directly, as before the line (saveline fail-open).
LINE_SETTING = 'saveLine'


def line_on():
    forced = saveline.env_setting()
    return forced if forced is not None else CFG.get(LINE_SETTING) is True


def _line_signer():
    """The shared release-token signer (every official build has it), or None for a source build or fork."""
    if TOKEN_PROVIDER is None or not TOKEN_PROVIDER.available():
        return None
    import installtoken
    return installtoken.Signer(TOKEN_PROVIDER.shared)


def _line_install_signer():
    """The per-install signer, once this install has one; used only when the line says it verifies them."""
    if TOKEN_PROVIDER is None or not TOKEN_PROVIDER.enrolled():
        return None
    return TOKEN_PROVIDER.signer()


def _garlic_fine():
    """Whether GarlicSaves answered this app fine lately (its own timings): a waiting app whose line fails then goes
    direct at once instead of after a random spread (02-research 4.2)."""
    st = G.health.state()
    return bool(st and st.get('state') == 'ok')


def _key_seconds():
    """The newest transfer-key timing this app saw (seconds), for the line's key gate, or None."""
    k = G.health.recent('keys')
    return k['seconds'] if k else None


def keys_slow():
    """Whether transfer keys are too slow for a PS5 Data Transfer right now: this app's newest key timing was 10 s or
    more (Health.KEYS_SLOW), or the line says so from everyone's."""
    k = G.health.recent('keys')
    return bool(k and (k['seconds'] >= garlic.Health.KEYS_SLOW or k['state'] != 'ok')) or LINE.keys_slow()


LINE = saveline.Line(_line_signer, lambda: TOKEN_PROVIDER.install_id() if TOKEN_PROVIDER is not None else None,
                     data_dir=DATA, enabled=line_on, version=VERSION, per_install=_line_install_signer,
                     healthy=_garlic_fine, key_seconds=_key_seconds)
G.line = LINE
TURN = {'p': None, 'since': None}   # the transfer turn this job holds (line_reserve) and when its wait began


def line_state():
    """state.saveLine for the page: {'on', 'available' (an official build), 'forced' (SAVEGARAGE_QUEUE set),
    'needsQueueWait' (on, but waiting in GarlicSaves' queue is off, so nothing waits)}."""
    return {'on': line_on(), 'available': _line_signer() is not None, 'forced': saveline.env_setting() is not None,
            'needsQueueWait': line_on() and not G.holds()}


def set_line(body):
    """POST /api/line/settings: {"on": true | false}."""
    on = body.get('on')
    if not isinstance(on, bool):
        raise ValueError('on must be true or false')
    if on:
        save_config(**{LINE_SETTING: True})
    else:
        save_config(remove=(LINE_SETTING,))     # off is the default: nothing to keep
    return line_state()


def line_can_skip(lane):
    """Whether "don't wait" is offered while waiting in `lane`: only when something else can do the job, so leaving
    the line never strands the player. Keys: the maintainer relay (or the player's own PS5); a save job: a crypt
    fallback the player allows (the backup service, the pool with its consent, or their own PS5)."""
    try:
        if lane == 'transfer':
            return OWN is not None or bool(key_fallback_ready())
        side = _garlic_side()
        return isinstance(side, garlic.FailoverGarlic) and side._can_failover()
    except Exception:
        return False


def line_reserve(kind):
    """Before a download's or a send-back's PS5 step: wait for a transfer turn in the Save Garage line, so the keys
    are asked for when GarlicSaves can give them in time (the PS5 gives up after about 30 s, NW-102254-4). The page
    says "Get your PS5 ready, you're next", then "It's your turn" with a start window. Nothing to do when the line is
    off or can't be reached (fail-open), or when the player's own PS5 gives the keys first."""
    if not (LINE.usable() and G.holds()) or own_first_now():
        return None
    if keys_slow() and line_can_skip('transfer'):
        # 02-research 3.2: keys that take 10 s or more can't make a PS5 transfer, so a turn would be wasted. Another key
        # source can do it (the player's own PS5, the backup relay or the pool, with their consent): the relay asks
        # it first while GarlicSaves' keys are slow (OracleRelay._degraded), so go ahead without a turn.
        log('GarlicSaves\' transfer keys are slow right now, so Save Garage asks its other key sources first.')
        with LOCK:
            JOB['keyNote'] = 'sources'
        return None
    stage('line_wait')
    limit = G.hold_limit()
    TURN['since'] = time.monotonic()
    try:
        turn = LINE.wait_turn('transfer', 'keys', stop=CANCEL, limit=None if math.isinf(limit) else limit)
    except saveline.LineSkipped:
        log('Not waiting in the Save Garage line: going ahead now.')
        return None
    if not turn.real and not math.isinf(limit) and time.monotonic() - TURN['since'] >= limit:
        # the line used up the wait the player allows (02-research 2.7.1): say so, never start a fresh wait
        raise Fail('key_queue_cap', "waited %d min in the Save Garage line, the most Save Garage is set to wait"
                   % max(1, round(limit / 60)))
    if turn.express or turn.ticket is not None:     # an express turn's ticket comes from a join made in parallel
        TURN['p'] = turn
        log('Your turn in the Save Garage line: %s.'
            % ('start Data Transfer on the PS5 now' if kind == 'upload' else 'connecting to the PS5'))
    else:
        log('The Save Garage line is off or can\'t be reached: going to GarlicSaves directly, as before.')
    return turn


# what a download's or a send-back's ending means for the line: its keys came in time, or not (sgqueue line.SIGNALS)
TURN_OUTCOMES = {'key_timeout': 'timeout', 'key_queue_cap': 'timeout', 'key_rate_limited': 'rate_limited',
                 'garlic_unreachable': 'down', 'garlic_unavailable': 'down', 'cancelled': 'cancelled'}


def line_turn_end():
    """Report the transfer turn this job held, if any, when the job ends (start_job). Never raises."""
    turn, TURN['p'], TURN['since'] = TURN['p'], None, None
    if turn is None:
        return
    try:
        err = JOB.get('error') or {}
        outcome = 'ok' if JOB.get('status') == 'done' else TURN_OUTCOMES.get(err.get('code'), 'unused')
        if outcome == 'ok' and not turn.started:
            outcome = 'unused'                  # no key was asked for: nothing to learn about GarlicSaves
        turn.done(outcome, key_seconds=_key_seconds())
    except Exception:
        pass


HOME = os.path.expanduser('~')
CONSOLE_DIR_RE = re.compile(r'(consoles[\\/])[0-9A-Fa-f]{12}(?![0-9A-Fa-f])')


def scrub(msg):
    """Text for the details, which people paste into bug reports: the data folder becomes <data>, the home folder (it
    holds the computer's user name) ~, and a PS5's ID in a consoles/ path <console>."""
    s = str(msg)
    for path, short in ((str(DATA), '<data>'), (HOME, '~')):
        if len(path) > 3:
            s = s.replace(path, short)
    return CONSOLE_DIR_RE.sub(r'\1<console>', s)


def log(msg):
    with LOCK:
        JOB['log'].append({'t': round(time.time(), 1), 'm': scrub(msg)[:300]})
        del JOB['log'][:-200]
        JOB['activeMono'] = time.monotonic()    # the stale-job check (reap_stale_job): the job last did something


def key_line(msg):
    """The transfer-key relay's line for the job log. A key that came too late or not at all during a send-back also
    marks the job (keyBusy), for the Send back step's note (issue #48): the PS5 gives up after about 30 seconds and can
    show NW-102254-4 while GarlicSaves' key service is busy. The first file that moves clears it."""
    log(msg)
    if msg.startswith('Key service: your PS5 answered'):       # the user's own worker gave the keys (1.56.0)
        own_did('keys')
        return
    if msg.startswith('Key service:') and not msg.startswith('Key service: answered in'):
        with LOCK:
            if JOB.get('kind') == 'upload' and JOB.get('status') == 'running':
                JOB['keyBusy'] = True


TRACE_PART = 2000           # the most the job log keeps of one part of a traceback: a frame, or the exception's text


def log_traceback(e):
    """The whole traceback of the exception that ended a job, as one entry of the job log, which the page shows under
    "Show details" for bug reports: every frame, scrubbed as every entry is. Only a part longer than TRACE_PART is cut
    (an exception's text can quote a whole value)."""
    parts = [scrub(p) for p in traceback.format_exception(type(e), e, e.__traceback__)]
    text = ''.join(p if len(p) <= TRACE_PART else p[:TRACE_PART] + '…\n' for p in parts).rstrip()
    with LOCK:
        JOB['log'].append({'t': round(time.time(), 1), 'm': text})
        del JOB['log'][:-200]


LIMITS_FILE = 'garlic-limits.json'             # in the data folder: GarlicSaves' rate limit and pauses (garlic.LimitStore)


def keep_limits():
    """From now on keep GarlicSaves' rate limit, the backup-first span and the key relay's pause in the data folder
    (garlic.LimitStore, 1.56.0), and take up the ones still on from before a restart, so a restart doesn't ask GarlicSaves
    again during a limit. Called once as Save Garage starts (main), before the key relay is made. Says in the log what
    it took up: times only."""
    got = G.keep_limits(garlic.LimitStore(DATA / LIMITS_FILE))
    now = time.monotonic()
    words = {'limited': 'GarlicSaves rate limit', 'queueBusy': 'backup first', 'relayPause': 'key relay pause'}
    for k, until in sorted(got.items()):
        log('Kept from before the restart: %s, %d s left' % (words[k], math.ceil(until - now)))
    return got


def key_backup_allowed():
    """Whether the maintainer key relay may be asked (1.52.0): a worker on the user's own console always; Save Garage's
    relay at savegarage.dev (the backup key service) only while the user lets the backup service step in (backup_on).
    The pool has its own, separate consent (pool_keys_allowed). KEY_CHAIN wires these as per-member gates; this helper
    stays as the maintainer-relay gate the chain uses and the one the page and tests read."""
    return getattr(LOCAL_WORKER, 'SERVICE', '') != 'the Save Garage relay' or backup_on()


# ---------------- the transfer keys before a send-back (1.56.0) ----------------
# 8 Dec 2026, four players on 1.55.0: a send-back started while GarlicSaves had no worker free ("no worker free after
# 30 s"), then Save Garage paused its key requests, and the PS5 showed "can't transfer data" or NW-102254-4. They had
# deleted the save on the PS5 first, as the Send back step says, so the console was left with none (the edits were
# safe on the computer). Now the Send back step asks key_service_check before it shows the delete step, and job_upload
# refuses to start (key_service_busy) while the keys can't come: the relay's pause, a rate limit, or GarlicSaves' newest
# key request no more than KEY_BUSY_RECENT seconds ago that got no keys in time.
KEY_BUSY_RECENT = 180


def _own_answers():
    """What the user's own worker last said about its key port, at the Test connection button or a key check no more
    than KEY_BUSY_RECENT seconds ago: True (it answered), False (it didn't), or None (not asked lately)."""
    c = OWN_CHECK
    if OWN is None or c['result'] is None or c['setting'] != own_setting_key(OWN) \
            or time.monotonic() - c['at'] > KEY_BUSY_RECENT:
        return None
    return bool(c['result'].get('keys'))


def key_service_state():
    """state.keyService: {'ready', 'why': None, 'paused' (the relay's pause), 'limited' (GarlicSaves' rate limit),
    'busy' (its newest key request got no keys in time, KEY_BUSY_RECENT) or 'worker' (the user's own worker didn't
    answer and there is no GarlicSaves sign-in), 'seconds': left of the pause or the limit, or None}. From what Save
    Garage knows already: nothing is sent to find out. Ready whenever the keys can come from the user's own worker
    (unless it didn't answer when last asked), or from a fallback the user lets step in (key_fallback_ready: the
    maintainer relay with the backup switch, or the pool with its keys consent; the relay asks it first while
    GarlicSaves can't). The pool counts here only with that consent, so it never hides a limited/paused/busy
    GarlicSaves by default."""
    if OWN is not None:
        answers = _own_answers()
        if answers is not False:
            return {'ready': True, 'why': None, 'seconds': None}
        if not G.key:
            return {'ready': False, 'why': 'worker', 'seconds': None}
    if key_fallback_ready():
        return {'ready': True, 'why': None, 'seconds': None}
    if G.limited():
        return {'ready': False, 'why': 'limited', 'seconds': G.limit_left()}
    r = RELAY['r']
    left = r.paused() if r is not None else 0
    if left:
        return {'ready': False, 'why': 'paused', 'seconds': math.ceil(left)}
    keys = G.health.recent('keys')
    if keys and keys['state'] == 'busy' and keys['ago'] <= KEY_BUSY_RECENT:
        return {'ready': False, 'why': 'busy', 'seconds': None}
    return {'ready': True, 'why': None, 'seconds': None}


def key_service_check():
    """GET /api/key-check, asked by the Send back step before it tells the player to delete their PS5 save:
    key_service_state, and when that is ready, whether GarlicSaves answers at all (G.reachable, its home page: no job,
    no key request). why 'unreachable' when it doesn't. With a worker of the user's own (1.56.0) that worker is asked
    first (own_check: its key port takes a connection, its job port greets; no keys are asked for): when it answers the
    keys can come from it, ready; when it doesn't, GarlicSaves' side decides, as without it. 'worker' then says
    whether it answered. A non-own key fallback (key_fallback_ready: the maintainer relay or the pool, each with its
    own gate) means the keys can still come, so GarlicSaves is not asked whether it is reachable."""
    if OWN is not None:
        if own_check(OWN)['keys']:
            return {'ready': True, 'why': None, 'seconds': None, 'worker': True}
        st = dict(key_service_state(), worker=False)
    else:
        st = key_service_state()
    if st['ready'] and not key_fallback_ready():
        if not G.reachable():
            return dict(st, ready=False, why='unreachable', seconds=None)
        if G.limited():                         # the probe got a 429: GarlicSaves is up but busy, not unreachable
            return dict(st, ready=False, why='limited', seconds=G.limit_left())
    return st


def relay():
    if RELAY['r'] is None:
        key_fb = _key_fallback(LOCAL_WORKER)            # the key fallback with the pool folded in when it is on
        RELAY['r'] = garlic.OracleRelay(
            G, key_line, wait=key_wait, local=key_fb,
            local_allowed=(key_fb.any_allowed if isinstance(key_fb, poolrouting.KeyChain) else key_backup_allowed),
            first=OWN, first_allowed=own_first_now)
    return RELAY['r']


def vendor_env(extra=None):
    e = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUNBUFFERED='1')
    e.pop(garlic.DEV_KEY_ENV, None)             # the tools get their keys from the relay, never a worker key
    e.update(extra or {})
    return e


PAIRING_TMP = {'dir': None}
FW_PAIR_RE = re.compile(r'^pairing-([0-9a-fA-F]{8})\.bin$')
GT_PAIR_RE = re.compile(r'^([0-9a-fA-F]{12})-([0-9a-fA-F]{8})$')


def remember_pairing():
    """Whether PS5 pairings are kept in the data folder across restarts (config.json rememberPairing, default True)."""
    return CFG.get('rememberPairing', True) is not False


def session_pairing_dir():
    """Private temp folder for session-only pairings, created on first use and removed on exit."""
    if PAIRING_TMP['dir'] is None:
        d = Path(tempfile.mkdtemp(prefix='savegarage-pairing-'))
        if os.name != 'nt':
            os.chmod(str(d), 0o700)
        PAIRING_TMP['dir'] = d
    return PAIRING_TMP['dir']


def cleanup_session_pairings():
    d = PAIRING_TMP.get('dir')
    PAIRING_TMP['dir'] = None
    if d is not None:
        shutil.rmtree(d, ignore_errors=True)


atexit.register(cleanup_session_pairings)


def _valid_prefix(path):
    try:
        return path.exists() and not path.is_symlink() and path.is_file() and path.stat().st_size == 32
    except OSError:
        return False


def console_dir():
    return DATA / 'consoles' / STATE['console']['hostId']


def prefix_path(persistent=None):
    c = STATE['console']
    keep = remember_pairing() if persistent is None else persistent
    if keep:
        return console_dir() / ('pairing-%s.bin' % c['firmware'])
    return session_pairing_dir() / c['hostId'] / ('pairing-%s.bin' % c['firmware'])


def _existing_prefix(c, persistent=None):
    keep = remember_pairing() if persistent is None else persistent
    if keep:
        p = DATA / 'consoles' / c['hostId'] / ('pairing-%s.bin' % c['firmware'])
    else:
        root = PAIRING_TMP.get('dir')
        if root is None:
            return None
        p = root / c['hostId'] / ('pairing-%s.bin' % c['firmware'])
    return p if _valid_prefix(p) else None


def _has_previous_pairing(c):
    """True if this console has a saved 32-byte pairing for a different firmware version."""
    fw = c['firmware'].upper()
    host = c['hostId'].upper()
    keep = remember_pairing()
    cdir = (DATA / 'consoles' / c['hostId']) if keep else (PAIRING_TMP['dir'] / c['hostId'] if PAIRING_TMP.get('dir') else None)
    if cdir is not None and cdir.is_dir() and not cdir.is_symlink():
        try:
            for entry in cdir.iterdir():
                m = FW_PAIR_RE.match(entry.name)
                if m and m.group(1).upper() != fw and _valid_prefix(entry):
                    return True
        except OSError:
            pass
    if keep:
        gt_root = GT_DIR / 'pairings'
        if gt_root.is_dir() and not gt_root.is_symlink():
            try:
                for entry in gt_root.iterdir():
                    m = GT_PAIR_RE.match(entry.name)
                    if m and m.group(1).upper() == host and m.group(2).upper() != fw and not entry.is_symlink():
                        if _valid_prefix(entry / 'pairing-prefix.bin'):
                            return True
            except OSError:
                pass
    return False


def account_registry(sess, user_id):
    """The account registry values to send back with (lib/Transfer-Metadata/user-registry.json, issue #43): this
    download's when they hold the PS5 user, else those of the newest download from this console that does. A save
    deleted from the PS5 can't be downloaded again, but any later download, even one that found no GTA VI save, reads
    them. None when no download has them."""
    name = Path('lib', 'Transfer-Metadata', 'user-registry.json')
    others = sorted((console_dir() / 'sessions').glob('*/' + name.as_posix()), reverse=True)
    for path in [Path(sess) / name] + others:
        try:
            if json.loads(path.read_text('utf-8')).get(str(user_id).lower()):
                return path
        except (OSError, ValueError, AttributeError):
            continue
    return None


def account_prefix(account_id):
    """The pairing a PS5 gives for its owner's account, worked out from that account's PSN account ID (a decimal number)
    instead: its power request carries SHA-256 of the 8-byte account ID (vendor/poc/dt_backend.power_request_prefix; checked
    against a real pairing). None for anything that isn't a 64-bit decimal number."""
    v = str(account_id or '').strip()
    if not re.fullmatch(r'[0-9]{1,20}', v) or int(v) >= 1 << 64:
        return None
    return hashlib.sha256(int(v).to_bytes(8, 'big')).digest()


# Experimental, for a host that can't take the PS5's pairing connection (Save Garage for Android, where the PS5 may not
# follow other ports): SAVEGARAGE_PSN_ACCOUNT_ID, the console owner's PSN account ID, stands in for a pairing. A download
# connects only out to the PS5, so with it nothing has to reach the phone. Sending back still needs the PS5 to connect in.
PSN_ACCOUNT_PREFIX = account_prefix(os.environ.get('SAVEGARAGE_PSN_ACCOUNT_ID'))


def refresh_paired():
    c = STATE['console']
    if not c:
        STATE['paired'] = False
        STATE['pairingStatus'] = 'unpaired'
        return
    if remember_pairing():
        p = prefix_path(persistent=True)
        if not _valid_prefix(p):                      # reuse a pairing GarlicTransfer already made on this computer
            old = GT_DIR / 'pairings' / ('%s-%s' % (c['hostId'].upper(), c['firmware'].upper())) / 'pairing-prefix.bin'
            if _valid_prefix(old) and not old.parent.is_symlink():
                p.parent.mkdir(parents=True, exist_ok=True)
                write_private(p, old.read_bytes())
        if not _valid_prefix(p) and PSN_ACCOUNT_PREFIX:    # no pairing, but the owner's account ID was given
            p.parent.mkdir(parents=True, exist_ok=True)
            write_private(p, PSN_ACCOUNT_PREFIX)
            log('Paired from the PSN account ID given in the app (Experimental): no pairing connection was needed.')
    paired = _existing_prefix(c) is not None
    STATE['paired'] = paired
    STATE['pairingStatus'] = 'paired' if paired else ('previous' if _has_previous_pairing(c) else 'unpaired')


def set_remember_pairing(remember):
    if not isinstance(remember, bool):
        raise ValueError('remember must be true or false')
    with LOCK:
        if JOB['status'] == 'running':
            raise Fail('busy')
    save_config(rememberPairing=remember)
    with LOCK:
        refresh_paired()


def forget_pairing():
    with LOCK:
        if JOB['status'] == 'running':
            raise Fail('busy')
        c = STATE['console']
        if not c:
            raise Fail('no_console')
        for root in (DATA / 'consoles', PAIRING_TMP.get('dir')):
            if root is None:
                continue
            p = root / c['hostId'] / ('pairing-%s.bin' % c['firmware'])
            try:
                if p.exists() or p.is_symlink():
                    p.unlink()
            except OSError:
                pass
        STATE['paired'] = False
        STATE['pairingStatus'] = 'previous' if _has_previous_pairing(c) else 'unpaired'


# ---------------- background jobs ----------------
class Fail(Exception):
    """part and field: for save_bad_request, the part of the edit that was refused and what in it (savedit.named), which
    the page's message names. slot: the save a refusal is about (save_autosave_too_big: always the Autosave), in the job's
    error, so the page can say which save it was when another one is open (1.51.0: "I'm not editing my autosave")."""
    def __init__(self, code, detail='', part=None, field=None, slot=None, info=None):
        super().__init__(code); self.code, self.detail, self.part, self.field, self.slot = code, detail, part, field, slot
        self.info = info or {}                  # more for the page, in the job's error as it is (disk_full: 'free', 'need')


# ---------------- a full drive, or a data folder this computer won't let Save Garage write in (1.57.0) ----------------
# jriftq (Discord, 1.56.0, Windows): opening the editor ended with "Problem: internal ... OSError(28, 'No space left on
# device')" and a traceback: the drive was full. Any OSError a job, a background decrypt or a request ends with goes
# through os_fail first: a full drive (ENOSPC, EDQUOT; Windows ERROR_DISK_FULL 112, ERROR_HANDLE_DISK_FULL 39) is
# disk_full, with how much is free on the data folder's drive; a write in the data folder refused (EACCES, EPERM: an
# antivirus, Windows' Controlled Folder Access, a file another program holds) is data_folder_denied. A refusal outside
# the data folder, or with no file at all (a port on Linux: the page's own permission card), stays as it was. Before a
# download or a decrypt of one, need_room refuses at once with disk_full when the drive has less than DISK_MIN_FREE left,
# and before an edited or recovered save is written with less than EDIT_MIN_FREE, rather than failing half way.
DISK_FULL_ERRNO = {errno.ENOSPC} | ({errno.EDQUOT} if hasattr(errno, 'EDQUOT') else set())
DISK_FULL_WINERROR = {112, 39}                  # ERROR_DISK_FULL, ERROR_HANDLE_DISK_FULL
DENIED_ERRNO = {errno.EACCES, errno.EPERM}
DISK_MIN_FREE = 500 * 1024 * 1024               # a download, its backup (orig/) and the decrypted copies, with room to spare
EDIT_MIN_FREE = 100 * 1024 * 1024               # an edited or recovered save's folder (at most a few tens of MB)


def disk_free(path=None):
    """The bytes free on the drive that holds path (the data folder by default; its nearest folder that exists), or None
    when that can't be read."""
    p = Path(path or DATA)
    try:
        while not p.exists() and p.parent != p:
            p = p.parent
        return shutil.disk_usage(str(p)).free
    except (OSError, ValueError):
        return None


def _in_data(name, root=None):
    """Whether a file name an OSError gives is in the data folder (or in root). A name in Windows' extended form
    (\\\\?\\C:\\..., winpath) counts as the path it stands for."""
    if not name:
        return False
    try:
        path, data = Path(os.path.abspath(winpath.strip(os.fsdecode(name)))), Path(os.path.abspath(str(root or DATA)))
    except (TypeError, ValueError):
        return False
    return path == data or data in path.parents


def os_error_kind(e):
    """'disk_full', 'data_folder_denied' or None for an exception, or the OSError it was raised from or during."""
    seen = set()
    while e is not None and id(e) not in seen:
        seen.add(id(e))
        if isinstance(e, OSError):
            if e.errno in DISK_FULL_ERRNO or getattr(e, 'winerror', None) in DISK_FULL_WINERROR:
                return 'disk_full'
            if e.errno in DENIED_ERRNO and (_in_data(e.filename) or _in_data(getattr(e, 'filename2', None))):
                return 'data_folder_denied'
        e = e.__cause__ or e.__context__
    return None


def disk_full_fail(what='', free=None, need=DISK_MIN_FREE):
    """Fail('disk_full'): the detail says what was being written and how much is free, info gives the page the free
    bytes ('free', None when unknown) and what Save Garage asks for ('need')."""
    free = disk_free() if free is None else free
    said = '%s; ' % what if what else ''
    room = 'free on the data folder\'s drive: %s' % ('unknown' if free is None else '%d MB' % (free // (1024 * 1024)))
    return Fail('disk_full', '%s%s (%s)' % (said, room, DATA), info={'free': free, 'need': need})


def os_fail(e):
    """The Fail an exception is (os_error_kind), or None when it isn't one of these."""
    kind = os_error_kind(e)
    if kind == 'disk_full':
        return disk_full_fail(repr(e))
    if kind == 'data_folder_denied':
        return Fail('data_folder_denied', '%r (%s)' % (e, DATA))
    return None


# ---------------- a folder that isn't there, or a path too long for Windows (1.57.0) ----------------
# wilmer789. (Discord, Windows in Portuguese, version unknown): decrypting ended with "Error code: internal" and
# FileNotFoundError(2, 'O sistema não pode encontrar o caminho especificado'), Windows' "The system cannot find the path
# specified" (ERROR_PATH_NOT_FOUND, 3, which Python gives as errno 2), and was taken for the GarlicSaves outage. Windows
# says that for a folder that isn't there (removed by a cleaner or an antivirus while Save Garage used it, or never made)
# and for a path past MAX_PATH when long paths aren't on. The paths Save Garage builds that long now use the extended
# form (winpath; slotreuse's caches, the decrypted folders) and curl gets its files by name from their folder
# (garlic.curl_file). What is left ends with data_path_missing, not internal: path_fail names the folder (as scrub
# shows it: no user name) and how long the path was, and the page's card says what to do (a shorter data folder for a
# long one). It is never a GarlicSaves code: no service took part. In a download, a decrypt in the background or an
# encrypted save opened (PATH_JOBS) any such error in the data folder or the temp folder counts; in any other job only
# curl's own (garlic.LocalFileError: it couldn't read the save it was to send or write the answer it got), which
# before ended as garlic_unreachable.
PATH_ERRNO = {errno.ENOENT, errno.ENAMETOOLONG}
PATH_WINERROR = {3, 206}                        # ERROR_PATH_NOT_FOUND, ERROR_FILENAME_EXCED_RANGE
PATH_JOBS = ('download', 'enc-open')


def path_error(e, broad=True):
    """The OSError e is, or was raised from or during, that is a path this computer couldn't find (path_fail), else
    None. broad: any such error on a file in the data folder or the temp folder (or with no file named, when Windows
    said path not found); else only curl's (garlic.LocalFileError)."""
    seen = set()
    while e is not None and id(e) not in seen:
        seen.add(id(e))
        if isinstance(e, garlic.LocalFileError):
            return e
        if broad and isinstance(e, OSError):
            win = getattr(e, 'winerror', None)
            if e.errno in PATH_ERRNO or win in PATH_WINERROR:
                names = [n for n in (e.filename, getattr(e, 'filename2', None)) if n]
                if any(_in_data(n) or _in_data(n, tempfile.gettempdir()) for n in names) or (not names and win in PATH_WINERROR):
                    return e
        e = e.__cause__ or e.__context__
    return None


def path_fail(e, broad=True):
    """Fail('data_path_missing') for an error path_error finds, else None. info: the folder (scrubbed: <data> for the
    data folder, ~ for the home folder), the path's length, and long: whether it is at or past what Windows takes
    (winpath.LONG_AT, ERROR_FILENAME_EXCED_RANGE, ENAMETOOLONG). curl that couldn't write its answer on a drive with less
    than DISK_MIN_FREE left is disk_full."""
    err = path_error(e, broad)
    if err is None:
        return None
    name = err.filename or getattr(err, 'filename2', None) or ''
    name = winpath.strip(os.fsdecode(name)) if name else ''
    if isinstance(err, garlic.LocalFileError) and err.writing:
        free = disk_free()
        if free is not None and free < DISK_MIN_FREE:
            return disk_full_fail(repr(err), free)
    long = (getattr(err, 'winerror', None) == 206 or err.errno == errno.ENAMETOOLONG
            or bool(name) and winpath.WINDOWS and winpath.too_long(name))
    folder = scrub(os.path.dirname(name)) if name else ''
    detail = '%r: %s' % (err, scrub(name) if name else 'no file named')
    return Fail('data_path_missing', detail, info={'folder': folder[:240], 'length': len(name) if name else None,
                                                   'long': bool(long)})


PATH_INFO = ('folder', 'length', 'long')       # what a data_path_missing error carries for the page


def need_room(what, need=DISK_MIN_FREE):
    """Refuse with disk_full, before anything is written, when the data folder's drive has less than need free. A drive
    whose free space can't be read goes on (a failed write still ends as disk_full)."""
    free = disk_free()
    if free is not None and free < need:
        log('Only %d MB free on the data folder\'s drive, %d MB needed: %s not started' % (free // 2 ** 20, need // 2 ** 20, what))
        raise disk_full_fail('not enough room for ' + what, free, need)


# 1.57.0 (fishman3757, Discord, 1.56.0, Windows, PS5): Send back stopped at "preparing" with tool_failed and dt_metadata's
# traceback, "OSError: [Errno 28] No space left on device": a PS5 tool (a process of its own, or a thread in process-free
# mode) ends with its error as text, never as an exception here, so os_fail never saw it. tool_os_fail reads that text
# for the same errors: a full drive ([Errno 28], ENOSPC, EDQUOT, [WinError 112] or [WinError 39], their messages, or
# SQLite's "database or disk is full") is disk_full, and a write refused ([Errno 13], [Errno 1], [WinError 5]) on a file
# in the data folder is data_folder_denied (a tool's relative names are in the data folder: it runs there). Anything else
# stays the tool's own error. run_tool and the download worker's error go through it.
TOOL_FULL = re.compile(r'\[Errno (?:%s)\]|\[WinError (?:%s)\]|OSError\((?:%s),|\bENOSPC\b|\bEDQUOT\b|No space left on device'
                       r'|Disk quota exceeded|not enough space on the disk|The disk is full|database or disk is full'
                       % ('|'.join(map(str, sorted(DISK_FULL_ERRNO))), '|'.join(map(str, sorted(DISK_FULL_WINERROR))),
                          '|'.join(map(str, sorted(DISK_FULL_ERRNO)))), re.I)
TOOL_DENIED = re.compile(r'\[Errno (?:%s)\]|\[WinError 5\]' % '|'.join(map(str, sorted(DENIED_ERRNO))))
TOOL_NAME = re.compile(r"""'((?:[^'\\\n]|\\.)+)'|"((?:[^"\\\n]|\\.)+)\"""")


def _tool_names(line):
    """The file names a tool's error line gives (as Python prints them: quoted, backslashes doubled), as absolute paths."""
    names = []
    for m in TOOL_NAME.finditer(line):
        name = m.group(1) if m.group(1) is not None else m.group(2)
        names.append(os.path.join(str(DATA), name.replace('\\\\', '\\')))
    return names


def tool_os_fail(text):
    """The Fail a PS5 tool's output says it ended with (disk_full, data_folder_denied; tool_os_fail above), or None."""
    lines = [s.strip() for s in (text or '').splitlines() if s.strip()]
    full = [s for s in lines if TOOL_FULL.search(s)]
    if full:
        return disk_full_fail(full[-1][-200:])
    for s in reversed(lines):
        if TOOL_DENIED.search(s) and any(_in_data(n) for n in _tool_names(s)):
            return Fail('data_folder_denied', '%s (%s)' % (s[-200:], DATA))
    return None


def write_whole(path, data, sync=False):
    """Write a file so it is either whole or not there: a temporary file next to it, then renamed over it. A write that
    fails (a full drive) leaves the earlier file, or none, never half of one. sync: on the disk itself before it is renamed
    and the rename after it (fsync), so a power cut can't leave it empty either (what swap_in writes)."""
    path = Path(path)
    tmp = path.with_name('.%s.%s.part' % (path.name, secrets.token_hex(4)))
    try:
        with open(tmp, 'wb') as f:
            f.write(data if isinstance(data, bytes) else data.encode('utf-8'))
            if sync:
                f.flush()
                os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    if sync:
        sync_dir(path.parent)


def sync_dir(path):
    """fsync a folder, so the renames in it are on the disk; where a folder can't be (Windows), nothing."""
    if os.name == 'nt':
        return
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def sync_tree(path):
    """fsync every file and folder in path, as far as it can be: what a swap plan says is whole is then whole after a
    power cut, not just in the cache."""
    for root, dirs, names in os.walk(path):
        for name in names:
            try:
                fd = os.open(os.path.join(root, name), os.O_RDWR if os.name == 'nt' else os.O_RDONLY)
            except OSError:
                continue
            try:
                os.fsync(fd)
            except OSError:
                pass
            finally:
                os.close(fd)
        sync_dir(root)


def _beside(path, tag):
    """.<name>.<tag> next to path: what a swap stages (part) or keeps until it is done (old)."""
    return path.with_name('.%s.%s' % (path.name, tag))


def _remove(path):
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    elif path.exists() or path.is_symlink():
        path.unlink()


def stage_folder(src, dest, fill=None):
    """A copy of the folder src made next to dest (.<name>.part) and changed by fill(copy) when given (its answer is
    returned), for swap_in to put in dest's place. Anything that can fail (a full drive, a check the encrypt needs) runs
    here, on the copy: a failure leaves dest, and all that goes with it, as it was, and no half-made copy. What an earlier
    swap cut short left in dest's folder is settled first (settle_swaps)."""
    dest = Path(dest)
    dest.parent.mkdir(exist_ok=True)
    settle_swaps(dest.parent)
    work = _beside(dest, 'part')
    try:
        shutil.copytree(src, work)
        return fill(work) if fill else None
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)
        raise


def swap_in(folder, files, mark):
    """1.57.0 (issue #276): an edited save's folder staged by stage_folder, what its edits were (files: {path: text, or
    None for a file to remove}) and its mark (made last), put in place together or not at all. Each new file is written
    whole beside its place first and a plan (.<folder>.swap.json) says what goes where; then only renames are left, the
    mark's last. A failure before the plan is written changes nothing; one after it is undone here (undo_swap), and a
    power cut is finished as Save Garage starts (settle_swaps), the new folder being whole by then. Until 1.57.0 the
    folder was swapped first and the checks ran after it, so a failed second edit left its folder marked to be sent with
    the first edit's changes on the page. Everything staged, then the plan, is on the disk (fsync) before the first rename:
    a plan a power cut left is never empty, nor are the parts it points to."""
    folder = Path(folder)
    parts = [folder] + list(files) + [mark]
    plan = _beside(folder, 'swap.json')
    try:
        sync_tree(_beside(folder, 'part'))
        for path, text in files.items():
            if text is not None:
                write_whole(_beside(path, 'part'), text, sync=True)
        write_whole(_beside(mark, 'part'), '1', sync=True)
        write_whole(plan, json.dumps({'parts': [p.name for p in parts],
                                      'put': [p.name for p in parts if files.get(p, '') is not None],
                                      'had': [p.name for p in parts if p.exists() or p.is_symlink()]}), sync=True)
    except BaseException:
        for path in [plan] + [_beside(path, 'part') for path in parts]:     # the plan first: never one without its parts
            try:
                _remove(path)
            except OSError:
                pass
        raise
    try:
        _put_in(plan)
    except BaseException:
        try:
            undo_swap(plan)
        except OSError as e:                    # left for settle_swaps, as after a power cut
            log('Could not undo an unfinished save of %s: %s' % (folder.name, e))
        raise
    _drop_old(plan)                             # all in: from here a failure is only something left to clear


class BadPlan(ValueError):
    """A swap plan that can't be read (empty or cut short by a power cut before 1.57.0 wrote it to the disk)."""


def _swap_plan(plan):
    try:
        p = json.loads(plan.read_text('utf-8'))
        parts, put, had = p['parts'], p['put'], p['had']
        names = [*parts, *put, *had]
        if not parts or not all(isinstance(n, str) and n and n not in ('.', '..') and '/' not in n and '\\' not in n
                                for n in names):
            raise ValueError('names it can not have')
    except (ValueError, KeyError, TypeError) as e:
        raise BadPlan('%s: %s' % (plan.name, e)) from e
    return [plan.parent / n for n in parts], set(put), set(had)


def _put_in(plan):
    """finish_swap's renames: the earlier mark set aside first, then the folder, the files and the new mark last, each
    renamed over what was there (kept as .<name>.old until all are in), a file the edits drop set aside too. Done again
    after a power cut, it goes on from where it stopped."""
    parts, put, _ = _swap_plan(plan)

    def retire(path):
        if path.exists() or path.is_symlink():
            old = _beside(path, 'old')
            _remove(old)
            path.rename(old)
    mark = parts[-1]
    if _beside(mark, 'part').exists():          # nothing waits to be sent while the parts change
        retire(mark)
    for path in parts:
        new = _beside(path, 'part')
        if path.name not in put:
            retire(path)
        elif new.exists():
            retire(path)
            new.rename(path)


def _drop_old(plan):
    """What _put_in set aside (.<name>.old, a file the edits drop among them) removed, and only then the plan: a power
    cut on the way leaves the plan, so startup finishes the clearing (finish_swap) and never puts back a dropped file as
    if the swap had been cut before its renames. Something that can't be removed (a file another program holds) keeps
    the plan for the next time; nothing fails for it. True when all is cleared."""
    try:
        parts = _swap_plan(plan)[0]
        sync_dir(plan.parent)                   # the renames on the disk before the plan goes
        left = []
        for path in parts:
            try:
                _remove(_beside(path, 'old'))
            except OSError as e:
                left.append('%s (%s)' % (path.name, e))
        if not left:
            plan.unlink()
            sync_dir(plan.parent)
            return True
        log('Could not clear what the save of %s set aside, left for the next start: %s' % (parts[0].name, ', '.join(left)))
    except OSError as e:
        log('Could not clear the plan of a finished save, left for the next start: %s' % e)
    return False


def finish_swap(plan):
    """Put in place what swap_in staged (its plan, _put_in), then clear what was set aside (_drop_old). Done again after a
    power cut, at any point, it goes on from where it stopped."""
    _put_in(plan)
    _drop_old(plan)


def undo_swap(plan):
    """Put back what was there before swap_in's plan began (finish_swap failed half way). The plan is first renamed to
    .<folder>.unswap.json, so an undo a power cut stops is done to the end at startup, not finished the other way."""
    undo = plan.with_name('.%s.unswap.json' % plan.name[1:].rsplit('.', 2)[0])
    if plan != undo and plan.exists():
        os.replace(plan, undo)
        sync_dir(plan.parent)
    parts, _, had = _swap_plan(undo)
    for path in reversed(parts):
        old = _beside(path, 'old')
        if old.exists() or old.is_symlink():
            _remove(path)
            old.rename(path)
        elif path.name not in had:
            _remove(path)
        _remove(_beside(path, 'part'))
    sync_dir(plan.parent)
    undo.unlink()


def _settle_bad_plan(plan, err):
    """A plan that can't be read is taken as no plan: if anything it staged is still waiting (.part), it hadn't all gone
    in, so what it set aside (.old) is put back over it, the earlier save whole; if not, every rename was done and only
    the set-aside copies are left to clear. Either way the plan goes, so Save edits and Re-pack work again."""
    name = plan.name[1:].rsplit('.', 2)[0]
    mine = [p for p in plan.parent.iterdir() if p.name.startswith('.%s.' % name) and p.name.endswith(('.old', '.part'))]
    staged = [p for p in mine if p.name.endswith('.part')]
    for old in mine:
        if old.name.endswith('.old'):
            path = old.with_name(old.name[1:-len('.old')])
            if staged:
                _remove(path)
                old.rename(path)
            else:
                _remove(old)
    for left in staged:
        _remove(left)
    plan.unlink()
    sync_dir(plan.parent)
    log('A save plan for %s could not be read (%s); %s.' % (name, err, 'the earlier save was put back' if staged
                                                                     else 'its save was already in, set-aside copies cleared'))
    return ('put back %s as it was before (its plan could not be read)' % name if staged
            else 'finished saving the edits of %s (its plan could not be read)' % name)


def settle_swaps(mod):
    """What a swap cut short (a power cut, Save Garage closed) left in a download's mod/ folder, settled: one whose plan
    was written has its new parts whole, so it is finished (finish_swap); one being undone is undone to the end; one whose
    plan can't be read is put back, or cleared if it was all in (_settle_bad_plan); otherwise each part set aside
    (.<name>.old) comes back where its place is empty, and what was staged (.<name>.part) goes. Returns what was done,
    as log lines."""
    done = []
    mod = Path(mod)
    if not mod.is_dir() or mod.is_symlink():
        return done
    plans = [(p, undo_swap, 'put back %s as it was before') for p in sorted(mod.glob('.*.unswap.json'))]
    plans += [(p, finish_swap, 'finished saving the edits of %s') for p in sorted(mod.glob('.*.swap.json'))]
    for plan, settle, said in plans:
        if not plan.is_file():
            _remove(plan)
            continue
        try:
            settle(plan)
            done.append(said % plan.name[1:].rsplit('.', 2)[0])
        except BadPlan as e:
            done.append(_settle_bad_plan(plan, e))
    for old in sorted(mod.glob('.*.old')):
        path = old.with_name(old.name[1:-len('.old')])
        if path.exists() or path.is_symlink():
            _remove(old)
        else:
            old.rename(path)
            done.append('put back %s as it was before' % path.name)
    for left in sorted(mod.glob('.*.part')):
        _remove(left)
    return done


def settle_all_swaps():
    """settle_swaps for every download and recovery copy on this computer, as Save Garage starts (main): a save whose
    edits were being saved when it was closed is then either as it was or saved whole, never a mix. Says in the log
    what it did."""
    for mod in sorted([*DATA.glob('consoles/*/sessions/*/mod'), *DATA.glob('consoles/*/sessions/*/recoveries/*/mod')]):
        try:
            for line in settle_swaps(mod):
                log('Save cut short in %s: %s.' % (mod.parent.name, line))
        except (OSError, ValueError, KeyError) as e:
            log('Could not settle a save cut short in %s: %s' % (mod.parent.name, e))


def copy_whole(src, dst):
    """shutil.copyfile, whole or not at all (write_whole's way)."""
    dst = Path(dst)
    tmp = dst.with_name('.%s.%s.part' % (dst.name, secrets.token_hex(4)))
    try:
        shutil.copyfile(src, tmp)
        os.replace(tmp, dst)
    except BaseException:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


# A decrypt or encrypt job GarlicSaves turned down (garlic.GarlicRefused) ends with these codes; an invalid request is 'internal'.
# An HTTP 5xx or a save job that times out ends with garlic_unavailable. No answer at all after the tries garlic.py
# makes ends with garlic_unreachable.
GARLIC_REFUSED = {'rate_limited': 'garlic_rate_limited', 'key_disabled': 'garlic_key_disabled'}
# A save job the worker ran and failed (garlic.JobFailed, from GarlicSaves, the backup service or the PS5 helper) whose
# message is known gets its own code; any other stays 'internal' with its traceback. 'Cannot finalize the populated CoW
# image' is the encrypt worker's last step (GarlicTransfer worker.c, chives_ppr_convert_cow): the filled image could not
# be grown to its size and given its system region on the worker's console. What Save Garage sends is checked for that
# step before it goes (encsave.check_cow: enc_cow_layout, and from 1.57.0 enc_cow_size for a data region the worker
# can't finish, which normalize_allocation fixes on a geometry it knows), so this one is the worker's; nothing was made
# or changed.
JOB_FAILED_CODES = (('populated CoW image', 'enc_cow_failed'),)


def job_failed_code(error):
    """The code for a garlic.JobFailed whose message is known (JOB_FAILED_CODES), else None."""
    text = str(error)
    return next((code for known, code in JOB_FAILED_CODES if known in text), None)


# A job's endings that stay as they are when a relay refused a request of the job for this computer's clock (start_job's
# clock_first): a Cancel, and the player's own steps or the save, which no service caused.
CLOCK_KEEPS = ('cancelled', 'backup_clock', 'busy', 'not_signed_in', 'not_paired', 'no_console', 'no_session', 'no_change',
               'nothing_to_upload', 'no_gta_save', 'no_story_slot', 'no_pending_download', 'disk_full', 'data_folder_denied',
               'data_path_missing')


def start_job(kind, fn, slots=None):
    """slots: the save files a Save edits or an undo job is for (state.job.slotFiles), so the page says its progress, its
    outcome and its error for those saves only, and never for another save opened since (1.57.0, pendslot-157: a manual
    save's bar said the Autosave's "Edits saved and ready to send" while the manual save's edits weren't saved yet).
    None for every other job."""
    with LOCK:
        if JOB['status'] == 'running' or RESTART.is_set():      # nothing new starts while Save Garage restarts
            raise Fail('busy')
        JOB.update(id=JOB['id'] + 1, kind=kind, status='running', stage='starting', needPower=False, progress=None, error=None, hint=None, accounts=None,
                   wait=None, log=[], slotFile=None, slotFiles=list(slots) if slots else None, slotIndex=None, slotCount=None, keyBusy=False, backup=[], crypto={},
                   skipped=None, saved=None,
                   started=time.time(), stageSince=time.time(), timings=[], startedMono=time.monotonic(), queueWait=None,
                   ps5=None, ps5Answer=None, activeMono=time.monotonic())
        JOB.pop('worker', None)                 # what the user's own PS5 did, only once it did something (own_did)
        JOB.pop('keyNote', None)                # a send-back that skipped the line for the other key sources
        CANCEL.clear()
        job_id = JOB['id']
    LINE.warm()                                 # the Save Garage line's light, read now so no GarlicSaves job waits for it
    t0 = time.monotonic()

    def clock_first(code, detail):
        """1.55.0: when one of Save Garage's relays refused a request of this job for this computer's clock (HTTP 401,
        garlic.ClockRefused, either relay), the job ends with backup_clock whatever else failed after it (GarlicSaves'
        error, a timeout): the clock is the cause the player can fix. A Cancel stays a Cancel, and so do the endings that
        are about the player's own steps or the save, not a service (CLOCK_KEEPS)."""
        keep = code in CLOCK_KEEPS or code.startswith('save_')
        clock = garlic.clock_refused_since(t0) if not keep else None
        if clock is None:
            return code, detail
        log('Ended with %s %s; a refusal for this computer\'s clock came first' % (code, detail))
        return 'backup_clock', '%s; then %s' % (clock, code)

    def failed(code, detail, part=None, field=None, slot=None, info=None):
        with LOCK:
            if not mine():                      # ended already by the stale-job check: it said what happened
                return
        code, detail = clock_first(code, detail)
        log('FAIL %s %s' % (code, detail))
        error = {'code': code, 'detail': scrub(detail)[:300]}
        if code == 'disk_full' and info:        # the bytes free on the data folder's drive, and what Save Garage asks for
            error.update({k: info[k] for k in ('free', 'need') if k in info})
        if code == 'save_autosave_too_big' and info:  # how big the Autosave would get, and its limit (patch_prepare)
            error.update({k: info[k] for k in ('size', 'limit') if isinstance(info.get(k), int)})
        if code == 'data_path_missing' and info:  # the folder that wasn't there and how long its path was (path_fail)
            error.update({k: info[k] for k in PATH_INFO if k in info})
        if slot:                                # the save the refusal is about (Fail.slot)
            error['slot'] = str(slot)[:80]
        if part:                                # the part of the edit a save_bad_request was about, and what in it (savedit.named)
            error['part'] = str(part)[:80]
            if field:
                error['field'] = scrub(field)[:120]
        if code in LIMIT_CODES and G.limited():  # when the rate limit ends (issue #49: GarlicSaves can ask for an hour)
            error['until'] = round(time.time() + G.limit_left())
        with LOCK:
            if mine():
                JOB.update(status='error', error=error, needPower=False, accounts=None, wait=None)

    def mine():
        """Under LOCK: whether JOB is still this job, running. Not once the stale-job check ended it (reap_stale_job),
        nor when another job started after that: a worker that comes back late changes nothing then."""
        return JOB['id'] == job_id and JOB['status'] == 'running'

    def internal(e):                            # an error with no code: its traceback, unless the clock explains it
        log_traceback(e)
        if garlic.clock_refused_since(t0) is not None:
            return failed('internal', repr(e))
        with LOCK:
            if mine():
                JOB.update(status='error', error={'code': 'internal', 'detail': scrub(repr(e))[:300]}, needPower=False, accounts=None)

    def run():
        try:
            run_job()
        finally:
            line_turn_end()                     # the Save Garage line hears how a transfer turn went

    def run_job():
        try:
            fn()
            with LOCK:
                _stage_ended(time.time())
            remember_stage_times()              # before the job reads as done, so the next one has them
            with LOCK:
                if mine():
                    JOB.update(status='done', needPower=False, accounts=None)
        except Fail as e:
            failed(e.code, e.detail, e.part, e.field, e.slot, e.info)
        except garlic.NotSignedIn:              # a backstop: no job that needs the key starts without one, and Sign out waits
            failed('not_signed_in', '')
        except garlic.Cancelled:                # Cancel while a GarlicSaves save job was waited for
            failed('cancelled', '')
        except garlic.GarlicRefused as e:       # its text is the HTTP status and the wait, never GarlicSaves' words
            failed(GARLIC_REFUSED.get(e.reason, 'internal'), e)
        except garlic.QueueWaitOver as e:      # GitHub #253: waited in GarlicSaves' queue as long as the setting allows
            failed('garlic_queue_cap', e)
        except (garlic.Unavailable, garlic.JobTimedOut) as e:
            failed('garlic_unavailable', e)
        except garlic.NetworkError as e:        # no answer at all, after the tries garlic.py makes: the connection or GarlicSaves
            failed('tls_revocation_check' if garlic.revocation_error(e) else 'garlic_unreachable', e)
        except garlic.JobFailed as e:           # the worker's own message, when it is a known one (job_failed_code)
            code = job_failed_code(e)
            if code is None:
                internal(e)
            else:
                failed(code, str(e))
        except Exception as e:
            coded = os_fail(e)                  # a full drive, a data folder Windows won't let it write in: said plainly
            if coded is None:                   # a folder that isn't there, a path too long for Windows (path_fail)
                coded = path_fail(e, broad=kind in PATH_JOBS)
            if coded is None:
                internal(e)
            else:
                log_traceback(e)
                failed(coded.code, coded.detail, info=coded.info)
        except BaseException as e:              # noqa: B036 (1.57.0) a stopped thread still ends its job, never "running" for ever
            failed('job_lost', 'the task stopped (%s)' % type(e).__name__)
        finally:
            with LOCK:
                current = JOB['id'] == job_id
            if current:                         # never the process of a job that started after this one was ended
                kill_proc()
    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    with LOCK:                                  # once it runs: a thread not started yet reads as gone
        JOB_THREAD.update(t=worker, id=job_id)
    return job_id


# 1.57.0 (Discord, a Mac on 1.56.0: Send over IPv4 stayed greyed out after a send that stalled): a job that reads as
# running while nothing runs it any more is ended, with what happened, so the page never waits on it for ever: its worker
# thread is gone, or a send-back waiting for the PS5 (UPLOAD_WAITS) did nothing for well over UPLOAD_IDLE (the send-back
# ends itself after UPLOAD_IDLE; this is for one whose worker got stuck). Checked on each state poll.
JOB_THREAD = {'t': None, 'id': None}
STALE_GRACE = 600


def reap_stale_job(now=None):
    """End a running job whose worker is gone or that has done nothing for far too long (see JOB_THREAD). Returns the
    error code it was ended with, or None."""
    now = time.monotonic() if now is None else now
    with LOCK:
        if JOB['status'] != 'running':
            return None
        t = JOB_THREAD['t'] if JOB_THREAD['id'] == JOB['id'] else None
        quiet = now - (JOB.get('activeMono') or now)
        if t is not None and not t.is_alive():
            code, detail = 'job_lost', 'the task stopped without finishing (at %s)' % (JOB.get('stage') or 'its start')
        elif JOB.get('kind') == 'upload' and JOB.get('stage') in UPLOAD_WAITS and quiet > UPLOAD_IDLE + STALE_GRACE:
            code, detail = 'upload_no_ps5', idle_detail(int(quiet // 60), JOB.get('ps5'))
        else:
            return None
        JOB['log'].append({'t': round(time.time(), 1), 'm': 'FAIL %s %s (ended by the stale-task check)' % (code, detail)})
        JOB.update(status='error', error={'code': code, 'detail': detail[:300]}, needPower=False, accounts=None, wait=None)
    CANCEL.set()                                # a worker still waiting somewhere stops at its next check
    kill_proc()
    return code


def stage(s, **kw):
    with LOCK:
        now = time.time()
        if s != JOB.get('stage') or kw.get('slotIndex', JOB.get('slotIndex')) != JOB.get('slotIndex'):
            _stage_ended(now)
            JOB['stageSince'] = now
        JOB.update(stage=s, **kw)
    log('stage: ' + s)


# ---------------- how long a save takes, for the page's estimate (1.53.0) ----------------
# The time each stage of a Save edits job took, the last STAGE_TIMES_KEEP of each, kept in <DATA>/stage-times.json (only
# seconds: nothing about the save). public_state turns them into state.job.estimate while a save of one file runs:
# about how long is left, from this computer's own recent saves, or None until there is one of each stage.
STAGE_TIMES = None
STAGE_TIMES_KEEP = 8
TIMED_STAGES = ('patching', 'encrypting', 'importing')


def _stage_ended(now):
    """Under LOCK: the stage that ends now, with how long it took, in JOB['timings'] (a Save edits job of one save)."""
    if JOB.get('kind') == 'patch' and JOB.get('stage') in TIMED_STAGES and (JOB.get('slotCount') or 1) == 1 \
            and JOB.get('stageSince'):
        JOB.setdefault('timings', []).append((JOB['stage'], max(0.0, now - JOB['stageSince'])))


def stage_times():
    """{stage: [seconds, ...]} of the last Save edits jobs (stage-times.json), read once."""
    global STAGE_TIMES
    if STAGE_TIMES is None:
        try:
            got = json.loads((DATA / 'stage-times.json').read_text('utf-8'))
            STAGE_TIMES = {k: [float(x) for x in got.get(k, [])][-STAGE_TIMES_KEEP:] for k in TIMED_STAGES}
        except (OSError, ValueError, TypeError, AttributeError):
            STAGE_TIMES = {k: [] for k in TIMED_STAGES}
    return STAGE_TIMES


def remember_stage_times():
    """The stage times of the job that just ended well, added to stage-times.json (a job that reused an encrypted
    image or kept its edits on this computer is left out: it says nothing about the next send-back)."""
    with LOCK:
        done = list(JOB.get('timings') or [])
    if {k for k, _ in done} != set(TIMED_STAGES):
        return
    times = stage_times()
    for k, secs in done:
        times[k] = (times[k] + [round(secs, 2)])[-STAGE_TIMES_KEEP:]
    try:
        write_private(DATA / 'stage-times.json', json.dumps(times))
    except OSError:
        pass


def job_estimate(job, now):
    """{'seconds': about how long is left, 'late': the current stage is taking much longer than usual} for a running
    Save edits job of one save, from stage_times() (GarlicSaves' own ETA for the encrypt when it gives one); None when
    there is nothing to go on yet, or for any other job."""
    if job.get('kind') != 'patch' or job.get('status') != 'running' or (job.get('slotCount') or 1) != 1:
        return None
    cur = job.get('stage')
    if cur in ('starting', 'patching'):
        return None                             # 1.56.0: Save edits doesn't encrypt (the send-back does): seconds, no estimate
    if cur not in TIMED_STAGES:
        return None
    times = stage_times()
    if not all(times[k] for k in TIMED_STAGES):
        return None
    med = {k: sorted(v)[len(v) // 2] for k, v in times.items()}
    spent = max(0.0, now - (job.get('stageSince') or now))
    left = med[cur] - spent
    late = spent > max(2 * med[cur], med[cur] + 15)
    etas = [c.get('eta') for c in (job.get('crypto') or {}).values() if c.get('eta') is not None]
    if cur == 'encrypting' and etas:
        left = max(etas)
        late = False
    rest = TIMED_STAGES[TIMED_STAGES.index(cur) + 1:]
    return {'seconds': int(round(max(1.0, left) + sum(med[k] for k in rest))), 'late': late}


def kill_proc():
    p = PROC['p']; PROC['p'] = None
    if p and p.poll() is None:
        try:
            subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True, creationflags=NOWIN) if os.name == 'nt' else p.kill()
        except Exception:
            pass


def spawn(args, env=None, stdin_text=None):
    p = subprocess.Popen(py_cmd(*args), cwd=str(DATA), env=vendor_env(env), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         stdin=subprocess.PIPE, text=True, encoding='utf-8', errors='replace', creationflags=NOWIN)
    PROC['p'] = p
    if stdin_text is not None:
        p.stdin.write(stdin_text); p.stdin.flush()
    return p


def run_tool(args, timeout=120):
    r = subprocess.run(py_cmd(*args), cwd=str(DATA), env=vendor_env(), capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, creationflags=NOWIN)
    if r.returncode != 0:                       # a full drive, the data folder refused: said plainly (tool_os_fail)
        raise tool_os_fail(r.stdout + r.stderr) or Fail('tool_failed', (r.stdout + r.stderr)[-300:])
    return r.stdout


# ---------------- GarlicSaves sign-in (docs/API.md, "Signing in to GarlicSaves")
# One sign-in at a time, in a thread: status idle, starting (asking for a code), waiting (the code is shown until the
# user approves it on GarlicSaves), done or error (with the reason and HTTP status). Each run has a number, so a run that
# was cancelled or replaced changes nothing when it ends.
# detail: for an unreachable GarlicSaves, what curl did (garlic.Garlic.diagnose, scrubbed), for Show details (GitHub #190).
SIGNIN = {'run': 0, 'status': 'idle', 'code': None, 'link': None, 'until': None, 'error': None, 'http': None, 'detail': None,
          'stop': None}
# the jobs that go through GarlicSaves (the key relay, decrypt, encrypt): refused with not_signed_in without a key
NEEDS_SIGNIN = ('/api/pair', '/api/download', '/api/retry-decrypt', '/api/patch', '/api/patch-many', '/api/upload', '/api/cloud-fix',
                '/api/decrypt-slot', '/api/send-prep')


def signin_start():
    """Start signing in to GarlicSaves, unless a sign-in is already under way."""
    with LOCK:
        if SIGNIN['status'] in ('starting', 'waiting'):
            return
        stop = threading.Event()
        SIGNIN.update(run=SIGNIN['run'] + 1, status='starting', code=None, link=None, until=None, error=None, http=None, detail=None,
                      stop=stop)
        run = SIGNIN['run']
    threading.Thread(target=signin_run, args=(run, stop), daemon=True).start()


def signin_end(run, status, error=None, http=None, detail=None):
    with LOCK:
        if SIGNIN['run'] == run:
            SIGNIN.update(status=status, code=None, link=None, until=None, error=error, http=http,
                          detail=scrub(detail)[:1200] if detail else None)


def signin_run(run, stop):
    def mine():
        return SIGNIN['run'] == run and not stop.is_set()

    def on_code(code, link, seconds):
        with LOCK:
            if mine():
                SIGNIN.update(status='waiting', code=code, link=link, until=time.monotonic() + seconds)
    try:
        got = G.sign_in(on_code, stop)
    except garlic.SignInError as e:             # the reason and the HTTP status only, never GarlicSaves' words
        if e.code == 'cancelled':
            signin_end(run, 'idle')
        else:
            signin_end(run, 'error', e.code, e.status, e.detail)
            if e.detail:                        # in the terminal too: before 1.56.0 nothing showed there (GitHub #190)
                print('GarlicSaves sign-in: %s\n%s' % (e.code, scrub(e.detail)), file=sys.stderr, flush=True)
        return
    except Exception:
        signin_end(run, 'error', 'internal')
        return
    with LOCK:
        if not mine():
            return                              # cancelled while the last answer came: its key isn't kept
        try:
            keep_signin(got)
        except (Fail, OSError):                 # config.json couldn't be written: nothing is kept
            signin_end(run, 'error', 'not_saved')
            return
        SIGNIN.update(status='done', code=None, link=None, until=None, error=None, http=None, detail=None)


def keep_signin(got):
    """Store a new sign-in in config.json (mode 600) and use its key from now on."""
    with LOCK:
        save_config(**{SIGNED_IN: {'workerKey': got['worker_key'], 'installationId': got['installation_id'],
                                   'username': got['username']}})
        ACCOUNT['signin'] = {'key': got['worker_key'], 'installation': got['installation_id'], 'username': got['username']}
        G.set_signin(DEV_KEY or got['worker_key'], None if DEV_KEY else got['installation_id'])


def signin_cancel():
    with LOCK:
        if SIGNIN['status'] in ('starting', 'waiting'):
            SIGNIN['stop'].set()
            SIGNIN.update(run=SIGNIN['run'] + 1, status='idle', code=None, link=None, until=None, error=None, http=None, detail=None)


def sign_out():
    """Forget the GarlicSaves sign-in on this computer: its entry in config.json and its key. Refused while a job runs,
    which may still need the key."""
    with LOCK:
        if JOB['status'] == 'running':
            raise Fail('busy')
        signin_cancel()
        save_config(remove=(SIGNED_IN,))
        ACCOUNT['signin'] = None
        G.set_signin(DEV_KEY, None)
        SIGNIN.update(status='idle', error=None, http=None, detail=None)


def garlic_state():
    """state.garlic for the page (docs/API.md): whether Save Garage is signed in to GarlicSaves, and how a sign-in is
    going. Never the key."""
    with LOCK:
        a, s = ACCOUNT['signin'], dict(SIGNIN)
    waiting = s['status'] == 'waiting'
    return {'signedIn': bool(G.key), 'username': (a['username'] or None) if a and not DEV_KEY else None, 'stored': bool(a),
            'devKey': bool(DEV_KEY), 'refused': G.refused(),
            'signin': {'status': s['status'], 'code': s['code'] if waiting else None, 'link': s['link'] if waiting else None,
                       'expiresIn': max(0, math.ceil(s['until'] - time.monotonic())) if waiting and s['until'] else None,
                       'error': s['error'], 'http': s['http'], 'detail': s['detail'] if s['status'] == 'error' else None}}


def garlic_health():
    """state.garlicHealth for the status pill (docs/API.md): how GarlicSaves has been answering Save Garage's own requests
    lately (garlic.Health: nothing is sent to find out), or the rate limit it has put on this sign-in. Timings only.
    None until there is something to say."""
    if G.limited():
        return {'state': 'limited', 'minutes': max(1, math.ceil(G.limit_left() / 60))}
    h = G.health.state()
    if not h:
        return None
    return {'state': h['state'], 'kind': h['kind'], 'seconds': h['seconds'], 'minutes': h['ago'] // 60}


def failover_state():
    """state.failover for the usage view (private): only present when a local worker is configured. How GarlicSaves is
    answering, and how many key requests the local worker has served because GarlicSaves couldn't. Counts and timings
    only; nothing about a save or an account. With a worker of the user's own (1.56.0): how it is used ('use'), what it
    has done since Save Garage started ('own': keys and save jobs) and the save jobs GarlicSaves' side did in its place
    ('toGarlic', "first" only)."""
    if OWN is not None:
        r = RELAY['r']
        out = {'worker': True, 'kind': 'worker', 'use': OWN_USE, 'localKeys': OWN_STATS['keys'], 'garlic': garlic_health(),
               'host': OWN.host, 'own': dict(OWN_STATS), 'crypto': _CRYPTO_FALLBACK is not None}
        if OWN_USE == 'first' and LOCAL_WORKER is not None:
            out['relayKeys'] = getattr(r, 'local_keys', 0) if r else 0   # Save Garage's relay, behind GarlicSaves
        side = _garlic_side()
        if isinstance(side, garlic.FailoverGarlic) and side.fallback is OWN:
            out['saveJobs'] = dict(side.failovers)         # tries it made because GarlicSaves couldn't
        if isinstance(W, garlic.FailoverGarlic) and W.first:
            out['toGarlic'] = dict(W.failovers)            # jobs GarlicSaves' side did because it couldn't
        return out
    if LOCAL_WORKER is None:
        return None
    r = RELAY['r']
    kind = 'relay' if getattr(LOCAL_WORKER, 'SERVICE', '') == 'the Save Garage relay' else 'worker'
    out = {'worker': True, 'kind': kind, 'localKeys': getattr(r, 'local_keys', 0) if r else 0,
           'garlic': garlic_health(), 'host': (CFG.get('worker') or {}).get('host') if kind == 'worker' else None}
    if isinstance(W, garlic.FailoverGarlic):            # decrypt/encrypt/resign the worker did because GarlicSaves couldn't
        out['saveJobs'] = dict(W.failovers)
    return out


# ---------------- the user's own jailbroken PS5 (1.56.0, GitHub #200) ----------------
# The Sign in step's "Use my own jailbroken PS5 (GarlicTransfer helper)": the address and ports of GarlicTransfer's
# save helper on the user's PS5, a Test connection button, and whether it is asked first. Saved in config.json as
# "worker" (see build_backends), and used at once: the services are built again (apply_worker_setting), which is safe
# because each job takes the services it uses when it starts and the key relay is updated in place; a change is
# refused while a job or a decrypt runs (busy), so nothing in flight switches service half-way.
WORKER_SETTING, WORKER_LAST = 'worker', 'workerLast'        # in config.json: the setting, and the last one switched off


def own_setting_key(w):
    """What identifies a worker's address: (host, key port, job port)."""
    return (getattr(w, 'host', None), getattr(w, 'key_port', None), getattr(w, 'job_port', None))


def worker_form(body, use=True):
    """The worker setting the page sent, checked: {'host', 'keyPort', 'jobPort'} (and 'use' with use=True). A host must
    be an IP address on the home network (private, link-local or loopback) or a host name, without a scheme, a path or a
    port: Fail('worker_host', 'empty' | 'url' | 'invalid' | 'not_lan'); a port a whole number from 1 to 65535:
    Fail('worker_port', 'keyPort' | 'jobPort')."""
    import localworker
    host = body.get('host')
    host = host.strip() if isinstance(host, str) else ''
    if not host:
        raise Fail('worker_host', 'empty')
    if '://' in host or '/' in host or host.lower().startswith(('http:', 'https:')):
        raise Fail('worker_host', 'url')
    if not localworker.valid_host(host):
        raise Fail('worker_host', 'invalid')
    if not localworker.lan_address(host):
        raise Fail('worker_host', 'not_lan')
    out = {'host': host}
    for name, default in (('keyPort', localworker.KEY_PORT), ('jobPort', localworker.JOB_PORT)):
        v = body.get(name, default)
        if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 65535:
            raise Fail('worker_port', name)
        out[name] = v
    if use:
        u = body.get('use', 'first')
        if u not in localworker.USES:
            raise Fail('worker_use', 'first or busy')
        out['use'] = u
    return out


def own_check(worker):
    """localworker.diagnose at a worker's address (a short timeout per port; nothing is asked of either port), kept as
    the worker's latest answer (OWN_CHECK) when it is the one in use."""
    import localworker
    host, kp, jp = own_setting_key(worker)
    names = localworker.lan_names(host, jp)
    if names is False:
        raise Fail('worker_host', 'not_lan')
    if names is None:
        res = {'ok': False, 'jobs': False, 'keys': False, 'jobsWhy': 'not_found', 'keysWhy': 'not_found', 'hello': None,
               'error': "network: no connection to the local worker's job port (address not found)"}
    else:
        res = localworker.diagnose(host, kp, jp)
    if OWN is not None and own_setting_key(OWN) == (host, kp, jp):
        with LOCK:
            OWN_CHECK.update(result=res, at=time.monotonic(), setting=(host, kp, jp))
    return res


def worker_test(body):
    """POST /api/worker/test: Test connection, for the address and ports the page has (saved or not)."""
    import localworker
    f = worker_form(body, use=False)
    res = own_check(localworker.LocalWorker(f['host'], f['keyPort'], f['jobPort']))
    return {k: res[k] for k in ('ok', 'jobs', 'keys', 'jobsWhy', 'keysWhy', 'hello')}


def apply_worker_setting():
    """Build the services again from config.json (build_backends) and use them, without a restart."""
    b = build_backends()
    with LOCK:
        _use_backends(b)
        OWN_CHECK.update(result=None, at=None, setting=None)


def set_worker(body):
    """POST /api/worker/settings: {"on": false} stops using the user's own worker (its address is kept as workerLast,
    for the form); {"on": true, "host", "keyPort", "jobPort", "use"} saves and uses it. Refused while a job or a decrypt
    runs (busy). Returns own_state()."""
    on = body.get('on')
    if not isinstance(on, bool):
        raise ValueError('on must be true or false')
    f = worker_form(body) if on else None
    with LOCK:
        if JOB['status'] == 'running' or DECRYPTS['workers'] or DECRYPTS['queue']:
            raise Fail('busy')
        if on:
            save_config(remove=(WORKER_LAST,), **{WORKER_SETTING: dict({'mode': 'local'}, **f)})
        else:
            cur = CFG.get(WORKER_SETTING)
            last = {k: cur[k] for k in ('host', 'keyPort', 'jobPort', 'use') if k in cur} if isinstance(cur, dict) else None
            save_config(remove=(WORKER_SETTING,), **({WORKER_LAST: last} if last else {}))
        apply_worker_setting()
    log('Your own PS5: %s' % ('set, asked %s' % ('first' if f['use'] == 'first' else 'only when GarlicSaves is busy')
                              if on else 'switched off'))
    return own_state()


def own_state():
    """state.ownPs5 for the Sign in step (docs/API.md): whether the user's own worker is in use, its address, ports and
    use (or, while off, the last ones, for the form), whether it does the save crypto too ('crypto') and so can work
    without a GarlicSaves sign-in ('alone'), and its latest answer ('last', with 'ago' in seconds)."""
    import localworker
    if OWN is not None:
        cur = CFG.get(WORKER_SETTING) or {}
        out = {'on': True, 'host': OWN.host, 'keyPort': OWN.key_port, 'jobPort': OWN.job_port,
               'use': localworker.use_of(cur), 'crypto': _CRYPTO_FALLBACK is not None,
               'alone': _CRYPTO_FALLBACK is not None}
        c = OWN_CHECK
        out['last'] = None if c['result'] is None or c['setting'] != own_setting_key(OWN) else dict(
            {k: c['result'][k] for k in ('ok', 'jobs', 'keys', 'jobsWhy', 'keysWhy')}, ago=int(time.monotonic() - c['at']))
        return out
    last = CFG.get(WORKER_LAST) if isinstance(CFG.get(WORKER_LAST), dict) else {}
    return {'on': False, 'host': last.get('host') if isinstance(last.get('host'), str) else None,
            'keyPort': last.get('keyPort', localworker.KEY_PORT), 'jobPort': last.get('jobPort', localworker.JOB_PORT),
            'use': localworker.use_of(last) if last else 'first', 'crypto': None, 'alone': False, 'last': None}


def own_alone():
    """Whether the jobs that go through GarlicSaves can run without a sign-in: the user's own worker does the whole flow
    (its keys and its save crypto)."""
    return OWN is not None and _CRYPTO_FALLBACK is not None


# ---------------- steps ----------------
def local_ipv4s():
    """(IP, broadcast) for each local interface. On macOS gethostbyname_ex often returns only 127.0.0.1, so read ifconfig."""
    import socket
    if NETIFS:
        # a phone (see NETIFS): the interfaces themselves, from getifaddrs() (engine/netifs.py); the host name, which
        # knows only loopback there, if they can't be read
        try:
            import netifs
            found = netifs.ipv4_with_broadcast()
        except OSError:
            found = []
        if found:
            return found
        try:
            return [(ip, ip.rsplit('.', 1)[0] + '.255') for ip in set(socket.gethostbyname_ex(socket.gethostname())[2])]
        except OSError:
            return []
    if MAC:
        txt = subprocess.run(['/sbin/ifconfig'], capture_output=True, text=True, timeout=5).stdout
        return re.findall(r'inet (\d+\.\d+\.\d+\.\d+) netmask \S+ broadcast (\d+\.\d+\.\d+\.\d+)', txt)
    return [(ip, ip.rsplit('.', 1)[0] + '.255') for ip in set(socket.gethostbyname_ex(socket.gethostname())[2])]


def sweep(timeout=2.5):
    """If nobody answers the broadcast, unicast SRCH to every address in this computer's /24. Some routers don't pass broadcasts on (seen with a Mac on Wi-Fi)."""
    import socket, select
    from poc.dt_discovery import SRCH, parse_response
    found, socks = {}, []
    try:
        for ip, _ in local_ipv4s():
            if ip.startswith(('127.', '169.254.', '198.18.')):
                continue
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); socks.append(s)
            s.bind((ip, 0)); s.setblocking(False)
            for n in range(1, 255):
                host = ip.rsplit('.', 1)[0] + '.%d' % n
                if host != ip:
                    try:
                        s.sendto(SRCH, (host, 1006))
                    except OSError:
                        pass
        end = time.time() + timeout
        while socks and time.time() < end:
            for s in select.select(socks, [], [], 0.2)[0]:
                try:
                    d, a = s.recvfrom(4096)
                except OSError:
                    continue
                if d.startswith(b'HTTP/1.1'):
                    found[a[0]] = parse_response(d, a)
    finally:
        for s in socks:
            s.close()
    return list(found.values())


def discover():
    routes = [{'bind': '', 'target': '255.255.255.255'}]
    try:                                        # one broadcast per interface; the global broadcast often leaves through the wrong interface with VPNs or virtual adapters
        for ip, bc in local_ipv4s():
            if not ip.startswith(('127.', '169.254.', '198.18.')):
                routes.append({'bind': ip, 'target': bc})
    except (OSError, subprocess.SubprocessError):
        pass
    out = run_tool(['poc.dt_discovery', '--timeout', '3', '--routes', json.dumps(routes)], timeout=30)
    cons = json.loads(out.strip().splitlines()[-1])['consoles']
    try:                                        # probe the last console used directly (a broadcast cannot reach it from another subnet)
        last = json.loads((DATA / 'last_console.json').read_text('utf-8'))['host']
        if not any(c['host'] == last for c in cons):
            c = probe_host(last)
            if c:
                cons.append(c)
    except Exception:
        pass
    if not cons:
        try:
            cons = sweep()
        except (OSError, subprocess.SubprocessError):
            pass
    # drop transfer processes on this computer that pose as a console (hostId 02000000xxxx)
    return [{'host': c['host'], 'name': c['name'], 'hostId': c['hostId'], 'firmware': c['firmware']} for c in cons
            if c.get('hostId') and not c['hostId'].startswith('0200000000') and not c['host'].startswith('127.')]


def probe_host(host):
    out = run_tool(['poc.dt_discovery', '--broadcast', host, '--timeout', '3'], timeout=30)
    cons = json.loads(out.strip().splitlines()[-1])['consoles']
    return cons[0] if cons else None


def _select_console(c):
    """Make c (probe_host's answer) the console in use: what POST /api/console and /api/console/last do. Picks up its
    latest download only as restore_session() does after a restart (restorable(): at most RESTORE_HOURS old and never
    sent back), so a save sent back since, or one the player may have played on since, is never opened without asking:
    sending it would put every save of that old download back on the PS5. An older download is opened from the list,
    where the page warns first."""
    with LOCK:
        STATE['console'] = {'host': c['host'], 'name': c['name'], 'hostId': c['hostId'], 'firmware': c['firmware']}
        STATE.update(session=None, slots=[], skipped=[], users=[], readyToUpload=False, user=None, entryId=None, reuseSummary=None,
                     titleCopy=None)
        remember_console(STATE['console'])
        refresh_paired()
        try:
            restore_session()
        except Exception as e:
            log('restore skipped: %r' % e)
        if JOB['status'] != 'running':      # what a recovery cut short by closing Save Garage left
            sweep_recoveries(console_dir() / 'sessions')
        (DATA / 'last_console.json').write_text(json.dumps({'host': c['host']}), 'utf-8')


def refused_key_request(t0):
    """Pairing and sending back can't go on without the keys of a transfer-key request either: when one GarlicSaves
    turned down (KEY_REFUSED) has ended since t0, a time.monotonic() value, raise its code, with its line as the detail."""
    for d in relay().derivations.since(t0):
        why = d.reason()
        if d.answered is False and why in KEY_REFUSED:
            raise Fail(KEY_REFUSED[why], d.summary())


def job_pair():
    c = STATE['console']; prefix_path().parent.mkdir(parents=True, exist_ok=True)
    opts = {'ps5Ip': c['host'], 'hostId': c['hostId'], 'systemVersion': c['firmware'], 'oracleHost': '127.0.0.1', 'oraclePort': relay().port,
            'prefixPath': str(prefix_path()), 'duration': 300}
    if DT_PORTS['command'] != 1004 or DT_PORTS['discovery'] != 1006:
        opts.update(commandPort=DT_PORTS['command'], discoveryPort=DT_PORTS['discovery'])
    if DT_ANNOUNCE and not MAC:     # a Mac pairs on the wildcard address and hears the search; see DT_ANNOUNCE
        opts['announce'] = True
    if G.holds():               # GitHub #253: a PS5 that gives up on slow keys doesn't end the pairing (dt_pair keyRetry)
        opts['keyRetry'] = min(G.hold_limit(), QUEUE_WAIT_MAX * 60)
    t0 = time.monotonic()
    p = spawn(['poc.dt_pair', '-'], env=oracle_env(), stdin_text=json.dumps(opts) + '\n')
    stage('pair_waiting_console')
    ok = False
    for line in p.stdout:
        line = line.strip(); log(line)
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get('type') == 'status' and 'connected' in ev.get('message', ''):
            stage('pair_reading')
        if ev.get('type') == 'keywait':         # the PS5 gave up on slow keys: the page asks for Save Garage Pairing again
            with LOCK:
                JOB['queueWait'] = {'since': (JOB.get('queueWait') or {}).get('since') or t0}
            stage('pair_key_retry')
        if ev.get('type') == 'paired':
            ok = True
        if ev.get('type') == 'error':
            refused_key_request(t0)             # GarlicSaves turned the sign-in down: say so, not just "pairing failed"
            raise Fail('pair_failed', ev.get('message'))
    p.wait()
    if not ok:
        refused_key_request(t0)
        raise Fail('pair_failed')
    refresh_paired(); stage('paired')


def sfo_fields(path):
    p = Path(path).read_bytes(); out = {}
    magic, ver, kt, dt, n = struct.unpack_from('<4sIIII', p, 0)
    for i in range(n):
        ko, fmt, ln, mx, do = struct.unpack_from('<HHIII', p, 20 + 16 * i)
        k = p[kt + ko:p.index(b'\0', kt + ko)].decode()
        d = p[dt + do:dt + do + ln]
        out[k] = d.rstrip(b'\0').decode('utf-8', 'replace') if fmt == 0x204 else d
    acct = b''
    for off in (0x1b8, 0x15c):
        v = p[off:off + 8]
        if any(v):
            acct = v; break
    out['_account'] = acct.hex()
    return out


DECRYPT_TRIES = 3                       # decrypts of one slot, in all, before it is left out as unreadable


class Unreadable(Exception):
    """A story slot that can't be read: why is 'damaged' (GarlicSaves kept sending back a copy that isn't a save),
    'decrypt' (the decrypt job itself failed on this file, garlic.JobFailed: 'No saves could be decrypted' for an
    Autosave whose manual saves decrypted fine), 'layout' (a save, but not laid out the way Save Garage knows) or
    'empty' (1.53.0: a good copy of a slot the game hasn't saved anything in, empty_copy()).
    backup: Save Garage's backup service was asked for this slot too and sent back a damaged copy as well (1.52.0)."""

    def __init__(self, name, why, detail='', backup=False):
        super().__init__('%s: %s %s' % (name, why, detail))
        self.why, self.backup = why, backup


class DamagedCopy(Exception):
    """load_slot's check of a decrypted copy (W's check=): the copy at path isn't a readable save, and why (damaged()).
    garlic.FailoverGarlic takes it as a refused result and asks its fallback for the slot (1.52.0)."""

    def __init__(self, problem, path):
        super().__init__(problem)
        self.path = path


def inner_name(name):
    return 'memory.dat' if name == 'sdimg_sce_sdmemory' else name.replace('sdimg_SAVEDATA', '')


EMPTY_HEAD = 0x170                      # an ASAV header's size: the game writes its save from the file's first byte


def empty_copy(name, top):
    """Whether a decrypted slot folder is a good copy of a slot with no save in it (1.53.0, GitHub #157). The Autosave's
    memory.dat is a fixed 2 MiB file that starts out as zeros, and the game writes its save container (ASAV) from byte 0
    (every Autosave seen, 40 copies from three title IDs, holds one at 0 and only there). Until the game saves there, or
    for a PS5 account that opened the game without saving, the file is still zeros. GarlicSaves and Save Garage's backup
    service both hand such a file back as it is, so asking them again can't help: its first EMPTY_HEAD bytes are zero
    and chives.dat (the file as the game wrote it, when the service keeps it) holds no ASAV either. A damaged copy
    (issue #11: a save file starting with ASAV, chives.dat missing) never looks like this."""
    f = top / inner_name(name)
    if not f.is_file() or not (top / 'sce_sys' / 'param.sfo').is_file():
        return False
    with open(f, 'rb') as fh:
        head = fh.read(EMPTY_HEAD)
    if not head or any(head):
        return False
    chives = top / 'chives.dat'
    if chives.is_file():
        try:
            with open(chives, 'rb') as fh:
                wrapped = fh.read(xboxsave.MAX_FILE + xboxsave.PS5_AUTOSAVE_SIZE + 64)
        except OSError:
            return False
        if xboxsave.unwrap_slayer(wrapped) is not None:
            return False                    # the game's save is in there: a copy that wasn't taken apart, so damaged
    return True


def extract_marker(top):
    """The file that says a slot's decrypted folder (dec/<slot>) is being written (1.57.0, GitHub #279): made before its
    old copy goes and the decrypt starts (decrypt_now), removed once the folder is whole. Beside the folder, not in it,
    so the decrypt's own extract never sees it."""
    return top.parent / ('.%s.extracting' % top.name)


def extracting(top):
    """A slot's decrypted folder that isn't whole: being written now, or cut short by a crash or a failed decrypt."""
    return extract_marker(top).exists()


def damaged(name, top):
    """Why a slot's decrypted folder (dec/<slot>) isn't a readable save copy, or None: half written (extracting(), 1.57.0,
    GitHub #279: a folder caught mid-extract has a save file and its JSAV header, but not every file the encrypt needs),
    else copy_problem()."""
    if extracting(top):
        return 'it is being written, or its decrypt was cut short'
    return copy_problem(name, top)


def copy_problem(name, top):
    """Why a decrypted slot folder isn't a readable save copy, or None. GarlicSaves has sent back a damaged copy now and
    then (issue #11: the slot's save file replaced by a 450 KB file starting with ASAV and its chives.dat missing), while
    the same image decrypted fine before and after. A good copy of an empty slot (empty_copy()) isn't damaged: None, and
    the caller leaves it out as 'empty' instead of asking for it again (1.53.0). damaged() is this and whether the folder
    is whole; a decrypt's own check of the copy it just made (load_slot) is this alone."""
    f = top / inner_name(name)
    if not f.is_file():
        return 'no %s in it' % inner_name(name)
    if not (top / 'sce_sys' / 'param.sfo').is_file():
        return 'no param.sfo in it'
    with open(f, 'rb') as fh:
        head = fh.read(4)
    if head != b'JSAV':
        if empty_copy(name, top):
            return None
        return 'its save file starts with %r, not JSAV' % head
    return None


def load_slot(sess, name, enc_path, backend=None, progress=True):
    """Decrypt one save slot and read its balances. A damaged copy is asked for again, up to DECRYPT_TRIES decrypts in all;
    raises Unreadable when the slot still can't be read. A decrypt job that fails (garlic.JobFailed) is about this file
    only and isn't asked for again: Unreadable 'decrypt' at once, so the download goes on with the other slots. Refusals,
    a GarlicSaves that is down and no connection still end the whole job (they would fail every slot the same way).
    backend: what decrypts it, W unless given (an encrypted save file opened on its own picks its own, enc_backend).
    On W with a fallback the user lets step in (garlic.FailoverGarlic), each copy is checked as it comes back (1.52.0):
    a damaged one from GarlicSaves has the fallback (Save Garage's backup service, or the user's own worker) asked for
    the slot at once, and the first good copy is used. When the fallback's copy is damaged too, the slot is left out
    without asking again (Unreadable 'damaged', backup=True when it was Save Garage's backup service). A good copy of
    an empty slot (empty_copy()) is Unreadable 'empty' at once, without asking anyone again (1.53.0).
    progress: say in the running job's state which service has it (crypto_kw); False for a decrypt in the background
    (request_decrypt), which isn't part of whatever job runs meanwhile."""
    dec_root = sess / 'dec'
    via = backend or W
    for n in range(1, DECRYPT_TRIES + 1):
        refused = []

        def check(path, refused=refused):
            problem = copy_problem(name, Path(path))       # its extract_marker is there until decrypt_now is done
            if problem:
                refused.append(problem)
                raise DamagedCopy(problem, path)
        try:
            try:
                top = Path(via.decrypt(str(enc_path), str(dec_root), on_status=lambda s: log('decrypt %s: %s' % (name, s)),
                                       **(crypto_kw(name, 'decrypt', check=check, progress=progress) if via is W else {})))
            finally:
                if progress:
                    crypto_end(name)
        except DamagedCopy as e:                # refused by the check: the fallback was off, busy or damaged too
            problem, top = str(e), Path(e.path)
        except garlic.JobFailed as e:
            log('decrypt %s: the decrypt job failed (%s)' % (name, scrub(str(e))[:200]))
            raise Unreadable(name, 'decrypt', scrub(str(e))[:200])
        else:
            problem = copy_problem(name, top)
            if not problem and empty_copy(name, top):
                log('decrypt %s: the slot is empty, the game hasn\'t saved anything in it' % name)
                raise Unreadable(name, 'empty')
            if not problem:
                try:
                    return read_slot(name, top)
                except Exception as e:          # a JSAV copy laid out in a way the reader doesn't know
                    raise Unreadable(name, 'layout', repr(e))
        if top.parent == dec_root and top.is_dir():
            shutil.rmtree(top)              # so the next copy isn't mixed with this one's files
        if len(refused) > 1:                # GarlicSaves' copy and the fallback's: both damaged, so not asked again
            service = getattr(getattr(W, 'fallback', None), 'SERVICE', 'the worker')
            log('decrypt %s: GarlicSaves and %s both sent back a damaged copy (%s)' % (name, service, problem))
            raise Unreadable(name, 'damaged', problem, backup=offdevice_service(service))
        log('decrypt %s: GarlicSaves sent back a damaged copy (%s)%s' % (name, problem, '; asking again' if n < DECRYPT_TRIES else ''))
    raise Unreadable(name, 'damaged')


def skipped_slot(sess, name, why):
    """How the page lists a slot left out: its file, and its title and when it was saved (savedAt) when the copy's
    param.sfo can be read. Without one, job_download and restore_session take the time from the download's headers."""
    try:
        sfo = sfo_fields(sess / 'dec' / name / 'sce_sys' / 'param.sfo')
    except Exception:
        sfo = {}
    subtitle = sfo.get('SUBTITLE', '')
    return {'file': name, 'subtitle': subtitle if isinstance(subtitle, str) else '', 'why': why,
            'savedAt': savetimes.from_params(sfo.get('PARAMS'))}



# ---------------- sending to another account on the same PS5 ----------------
def ps5_users(lib):
    """The users of the PS5 the session came from (its transfer data): [{'id': 8-hex user ID, 'name'}]. No account IDs."""
    try:
        db = sqlite3.connect((Path(lib) / 'Transfer-Metadata' / 'metadata.db').as_uri() + '?mode=ro', uri=True)
        try:
            rows = db.execute('SELECT user_id, user_name, login_id, online_id FROM user_info_tbl ORDER BY user_id').fetchall()
        finally:
            db.close()
    except sqlite3.Error:
        return []
    return [{'id': '%08x' % u, 'name': n or l or o or 'user'} for u, n, l, o in rows if isinstance(u, int)]


def sfo_account_of(metadata, user_id):
    """The PSN account ID of a PS5 user, in the byte order param.sfo stores it (what GarlicSaves' encrypt and resign take).
    The transfer data holds it as a 64-bit number whose hex digits run the other way."""
    db = sqlite3.connect(Path(metadata).as_uri() + '?mode=ro', uri=True)
    try:
        row = db.execute('SELECT account_id FROM user_info_tbl WHERE user_id = ?', (int(user_id, 16),)).fetchone()
    finally:
        db.close()
    if not row or not isinstance(row[0], int) or not row[0]:
        raise Fail('resign_failed', 'no account ID for that user')
    return (row[0] & 0xffffffffffffffff).to_bytes(8, 'big')[::-1].hex()


RESIGN_TRIES = 3                        # a resign job GarlicSaves rate-limits is sent again after its wait, this many times


def copy_to_user(sess, lib, entry_id, target):
    """The library entry's saves as another PS5 user's: every file re-signed for that user's account by GarlicSaves (one
    resign job a file), registered as a new entry under /user/home/<target>/savedata_prospero/<title>/. Each file keeps
    the PS5's own GFP5 header with only the entry ID and the user in its path changed. Before anything is sent, one
    re-signed file is decrypted again to check it carries the new account. Returns (new entry ID, {'id', 'name'}). A copy
    already made in this session from the same files is used again."""
    users = {u['id']: u for u in ps5_users(lib)}
    if target not in users:
        raise Fail('bad_request')
    meta = Path(lib) / 'Transfer-Metadata' / 'metadata.db'
    account = sfo_account_of(meta, target)
    root_manifest = Path(lib) / 'Transfer-Metadata' / 'manifest.json'
    doc = json.loads(root_manifest.read_text('utf-8'))
    entry = doc[str(entry_id)]
    owner, title = STATE['user']['id'], STATE['title']
    src_dir = Path(lib) / 'Saves' / owner / title
    sources = [src_dir / it['file'] for it in entry['files']]
    if not sources or not all(s.is_file() for s in sources):
        raise Fail('resign_failed', 'a save file of the entry is missing')
    digests = [slotreuse.digest(src) for src in sources]
    work = sess / 'copies' / target
    marker = work / 'copy.json'
    if marker.is_file():
        try:
            m = json.loads(marker.read_text('utf-8'))
            target_entry = doc.get(str(m.get('entry')), {})
            if (m.get('source') == digests and m.get('account') == account
                    and len(target_entry.get('files', [])) == len(sources)
                    and all(slotreuse.digest(lib / 'Saves' / target / title / f['file']) == f['sha256']
                            for f in target_entry['files'])):
                log('copy for %s: using the one made earlier in this session' % users[target]['name'])
                entry_row(meta, int(m['entry']), target, title, int(m.get('size') or 0))
                return int(m['entry']), dict(users[target])
        except (OSError, ValueError, KeyError, TypeError):
            pass
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    out = []
    fresh = []
    account_cache = slotreuse.cache_scope(console_dir(), 'resigned-cache', slotreuse.account_key(owner), title,
                                         slotreuse.account_key(target), slotreuse.account_key(account))
    for i, src in enumerate(sources):
        with LOCK:
            JOB['progress'] = {'files': i, 'total': len(sources)}
        stage('resigning')
        dest = work / src.name
        cached = account_cache / digests[i] / src.name
        try:
            if cached.is_file() and slotreuse.digest(cached) == cached.with_suffix('.sha256').read_text('ascii'):
                shutil.copyfile(cached, dest)
                out.append(dest)
                continue
        except (OSError, ValueError):
            pass
        for attempt in range(RESIGN_TRIES + 1):
            try:
                try:
                    W.resign(str(src), account, str(dest), on_status=lambda s, n=src.name: log('resign %s: %s' % (n, s)),
                             **crypto_kw(src.name, 'resign'))
                finally:
                    crypto_end(src.name)
                break
            except garlic.RateLimited as e:
                if attempt == RESIGN_TRIES:
                    raise
                wait = min(e.retry_after or 60, 75)
                log('resign %s: GarlicSaves is limiting this sign-in (its own per-sign-in limit), trying again in %d s' % (src.name, wait))
                if pause(wait):
                    raise Fail('cancelled')
            except (garlic.GarlicRefused, garlic.Unavailable, garlic.NetworkError, garlic.JobTimedOut):
                raise
            except garlic.GarlicError as e:
                raise Fail('resign_failed', '%s: %s' % (src.name, e))
        # A re-sign keeps the image's own param.sfo, which is encrypted inside it, so its block counts can't be checked
        # here (CE-100028-1; encsave.check_allocation): only that the copy is the size of the image it came from.
        if dest.stat().st_size != src.stat().st_size:
            log('Image allocation of %s: unchecked; the re-signed copy is %d bytes, the original %d.'
                % (src.name, dest.stat().st_size, src.stat().st_size))
        fresh.append((dest, cached))
        out.append(dest)
    with LOCK:
        JOB['progress'] = {'files': len(sources), 'total': len(sources)}
    # check one copy: decrypted again, it must carry the new account (the smallest story slot, else the first file)
    if fresh:
        created = [src for src, _ in fresh]
        probe = min((d for d in created if SLOT_RE.fullmatch(d.name)), key=lambda d: d.stat().st_size, default=created[0])
        stage('resign_check')

        def readable(path):                     # a damaged copy from GarlicSaves: the fallback decrypts it (1.52.0)
            problem = damaged(probe.name, Path(path)) if SLOT_RE.fullmatch(probe.name) else None
            if problem:
                raise DamagedCopy(problem, path)
        try:
            G.line_lane = 'quick'               # the Save Garage line: a short check never waits behind big jobs
            try:
                top = Path(W.decrypt(str(probe), str(work / 'check'), on_status=lambda s: log('check %s: %s' % (probe.name, s)),
                                     **crypto_kw(probe.name, 'decrypt', check=readable)))
            finally:
                G.line_lane = 'normal'
                crypto_end(probe.name)
        except DamagedCopy as e:
            log('check %s: the decrypted copy is damaged (%s)' % (probe.name, e))
            raise Fail('resign_failed', "the copy couldn't be checked: its decrypted copy is damaged")
        got = sfo_fields(top / 'sce_sys' / 'param.sfo').get('_account')
        if got != account:
            raise Fail('resign_failed', 'the copy is still signed for another account')
        resign_allocation_check(top, probe)
    for src, cachefile in fresh:
        try:
            slotreuse.private_dir(cachefile.parent)
            with tempfile.TemporaryDirectory(dir=cachefile.parent) as tmp:
                staged = Path(tmp) / 'image'
                shutil.copyfile(src, staged)
                checksum = Path(tmp) / 'hash'
                checksum.write_text(slotreuse.digest(staged), 'ascii')
                os.replace(staged, cachefile)
                os.replace(checksum, cachefile.with_suffix('.sha256'))
            slotreuse.prune_cache(console_dir() / 'resigned-cache' / 'v2')
        except OSError:
            log('Could not cache a re-signed slot.')
    new_id = register_copy(lib, entry_id, entry, target, title, out)
    marker.write_text(json.dumps({'source': digests, 'account': account, 'entry': new_id, 'size': sum(f.stat().st_size for f in out)}), 'utf-8')
    log('copy for %s: %d files re-signed and checked, entry %d' % (users[target]['name'], len(out), new_id))
    return new_id, dict(users[target])


def register_copy(lib, entry_id, entry, target, title, files):
    """Add the re-signed files as a library entry of user target: payloads under Saves/<target>/<title>/, the entry in
    both manifests (as dt_metadata.persist_manifest_entry writes them) and its row in the transfer data. Returns its ID."""
    lib = Path(lib)
    meta = lib / 'Transfer-Metadata' / 'metadata.db'
    root_manifest = lib / 'Transfer-Metadata' / 'manifest.json'
    doc = json.loads(root_manifest.read_text('utf-8'))
    db = sqlite3.connect(str(meta))
    try:
        used = {int(k) for k in doc if k.isdigit()} | {r[0] for r in db.execute('SELECT id FROM dir_entry_info_tbl')}
        new_id = max(used | {99999}) + 1       # above any ID a console browse gives
        dest = lib / 'Saves' / target / title
        dest.mkdir(parents=True, exist_ok=True)
        items, total = [], 0
        for it, f in zip(entry['files'], files):
            data = f.read_bytes()
            (dest / it['file']).write_bytes(data)
            path = '/user/home/%s/savedata_prospero/%s/%s' % (target, title, it['file'])
            header = bytearray.fromhex(it['header'])
            if len(header) != 1304 or header[276:1300].split(b'\0', 1)[0].decode() != it['path']:
                raise Fail('resign_failed', 'unexpected transfer header for ' + it['file'])
            struct.pack_into('<I', header, 4, new_id)
            header[276:1300] = bytes(1024)
            header[276:276 + len(path)] = path.encode()
            struct.pack_into('<Q', header, 0x20, len(data))
            struct.pack_into('<Q', header, 0xF0, len(data))
            items.append({'path': path, 'file': it['file'], 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
                          'header': header.hex()})
            total += len(data)
        final = bytearray.fromhex(entry['final_header'])
        struct.pack_into('<I', final, 4, new_id)
        new_entry = {'files': items, 'final_header': final.hex()}
        doc[str(new_id)] = new_entry
        tmp = root_manifest.with_name(root_manifest.name + '.copy.tmp')
        tmp.write_text(json.dumps(doc, indent=2) + '\n', 'utf-8')
        os.replace(tmp, root_manifest)
        em = lib / 'Transfer-Metadata' / str(new_id)
        em.mkdir(parents=True, exist_ok=True)
        (em / 'manifest.json').write_text(json.dumps({'entry_id': new_id, 'files': items, str(new_id): new_entry}, indent=2) + '\n', 'utf-8')
    finally:
        db.close()
    entry_row(meta, new_id, target, title, total)
    return new_id


def entry_row(meta, new_id, target, title, total):
    """Make the transfer data hold exactly one row for the target user's save folder of this title: dt_metadata's upload
    builder matches the copy to that row and sends it under the PS5's own entry ID. When the PS5 already listed the folder
    (the account had a save of this title when the saves were downloaded), its row is the one, and a row of ours for the
    same folder is taken out again; otherwise the copy gets a row of its own."""
    path = '/user/home/%s/savedata_prospero/%s/' % (target, title)
    db = sqlite3.connect(str(meta))
    try:
        rows = [r[0] for r in db.execute('SELECT id FROM dir_entry_info_tbl WHERE target_type = 3 AND lower(path) = lower(?)', (path,))]
        console = [r for r in rows if r != new_id]
        if console:
            db.execute('DELETE FROM dir_entry_info_tbl WHERE id = ?', (new_id,))
        elif not rows:
            db.execute('INSERT INTO dir_entry_info_tbl (id, path, partition, target_type, target_subtype, title_id, content_id, actual_size, '
                       'transfer_size, required_size, required_zone_size) VALUES (?, ?, 1, 3, 0, \'\', \'\', ?, ?, ?, 0)',
                       (new_id, path, total, total, total))
        db.commit()
    finally:
        db.close()


# sce_sdmemory is the game's autosave (what Continue loads); its memory.dat has the same format as manual saves
SLOT_RE = re.compile(r'sdimg_(SAVEDATASARC\d+|sce_sdmemory)')


def read_slot(name, top, standalone=False):
    """Read a save slot's balances from its decrypted folder, and when the PS5 last wrote it (savedAt, from its param.sfo:
    savetimes.py; None for a file on its own, which has none)."""
    inner = inner_name(name)
    f = top / inner
    if not f.is_file():
        raise Fail('unexpected_save_layout', name)
    sfo = {'_account': None, 'SUBTITLE': inner} if standalone else sfo_fields(top / 'sce_sys' / 'param.sfo')
    data = f.read_bytes()
    info = money.scan(data)
    try:                                        # ammo each protagonist carries
        ammo = savedit.ammo(savedit.section(data, money.SEC_INV))
    except Exception:
        ammo = []
    return {'file': name, 'inner': inner, 'subtitle': sfo.get('SUBTITLE', ''), 'revision': sfo.get('SAVEDATA_REVISION', b'').hex() if isinstance(sfo.get('SAVEDATA_REVISION'), bytes) else '',
            'dir': str(top), 'account': sfo['_account'], 'items': info['items'], 'ledger': info['ledger'], 'ammo': ammo,
            'size': len(data), 'sizeLimit': savedit.AUTOSAVE_MAX if name == savedit.AUTOSAVE_FILE else None,
            'savedAt': savetimes.from_params(sfo.get('PARAMS')), 'modified': False, 'changes': [], 'applied': None,
            'draftKey': drafts.key_for(name, data)}     # which save the page's unsaved edits belong to (drafts.py)


def draft_store():
    """The unsaved edits the page keeps here across a restart (drafts.py), in the data folder."""
    return drafts.Store(DATA / 'drafts')


_NOTE_STORES = {}


def note_store():
    """A save slot's own name and note (slotnotes.py, GitHub #306), kept in the data folder, never in the save."""
    with LOCK:
        return _NOTE_STORES.setdefault(str(DATA), slotnotes.Store(DATA))


def download_owner(sess):
    """The PS5 user whose saves a download holds: its lib/Saves/<user> folder with a GTA VI title in it, or the one its
    download-entry.txt names when there are several. None when it can't tell."""
    saves = sess / 'lib' / 'Saves'
    try:
        owners = sorted({p.parent.name for p in saves.glob('*/*') if p.name in GTA_TITLES and p.is_dir()})
    except OSError:
        return None
    if len(owners) < 2:
        return owners[0] if owners else None
    try:
        entry = int((sess / 'download-entry.txt').read_text('utf-8').strip())
        db = sqlite3.connect((sess / 'lib' / 'Transfer-Metadata' / 'metadata.db').as_uri() + '?mode=ro', uri=True)
        try:
            row = db.execute('SELECT path FROM dir_entry_info_tbl WHERE id = ?', (entry,)).fetchone()
        finally:
            db.close()
    except (OSError, ValueError, sqlite3.Error):
        return None
    parts = str(row[0]).strip('/').split('/') if row and row[0] else []
    return parts[2] if len(parts) > 2 and parts[2] in owners else None


def download_note_key(sess, slot, owner=None):
    """A save of a download: its note's key (slotnotes.py) from the PS5 it came from (the download's consoles/<hostId>
    folder), its user and the slot; a download whose user can't be told keys its notes to itself."""
    orig = source_snapshot(Path(sess))
    host = orig.parent.parent.name if orig.parent.name == 'sessions' else ''
    if not re.fullmatch(r'[0-9a-fA-F]{12}', host):
        host = (STATE.get('console') or {}).get('hostId') or ''
    owner = owner or download_owner(orig)
    if host and owner:
        return slotnotes.key_for('ps5', host + '/' + owner, slot)
    return slotnotes.key_for('ps5-download', (host + '/' if host else '') + str(orig.resolve() if not host else orig.name), slot)


def file_note_key(folder, slot):
    """A file opened on its own (decrypted-edits/<id>): the key it keeps (the download save it came from), else its own."""
    return slotnotes.read_key_file(folder) or slotnotes.key_for('file', Path(folder).name, slot)


def slot_note_key(slot):
    """The note key of a save open now (state.slots[].noteKey). Called with LOCK held."""
    if slot.get('noteKey'):                     # set where the save was read (the Xbox cloud transfer's)
        return slot['noteKey']
    sess = STATE.get('session')
    if not sess:
        return None
    if STATE.get('localEdit'):
        return file_note_key(sess, slot.get('inner') or slot.get('file'))
    return download_note_key(sess, slot.get('inner') or slot.get('file'), (STATE.get('user') or {}).get('id'))


def set_slot_note(body):
    """POST /api/slot-note: keep a save's own name and note ({key, name, note}; both empty remove them), for a save open
    now only (its state.slots[].noteKey), so a note never lands on a save the page doesn't show. Kept on this computer,
    never written into the save. {'ok', 'key', 'note': {'name', 'note'} or None}."""
    if not isinstance(body, dict) or not isinstance(body.get('key'), str):
        raise Fail('bad_request')
    with LOCK:
        open_now = set()
        for sl in STATE.get('slots') or []:
            try:
                open_now.add(slot_note_key(sl))
            except (OSError, ValueError):
                pass
    if body['key'] not in open_now:
        raise Fail('selection_changed')
    try:
        kept = note_store().put(body['key'], body.get('name'), body.get('note'))
    except slotnotes.NoteError as e:
        raise Fail('bad_request', str(e))
    except OSError as e:
        raise os_fail(e) or Fail('internal', repr(e))
    return {'ok': True, 'key': body['key'], 'note': kept}


def draft_keys():
    """The draftKeys of the saves open now: the only drafts the page may read or write."""
    with LOCK:
        return {s.get('draftKey') for s in STATE.get('slots') or [] if s.get('draftKey')}


# ---------------- detail data for the editor ----------------
CACHE = {}


def slot_by_file(name):
    """The open save `name`, ready to read and edit; None for one that isn't decrypted yet (any_slot, 1.56.0), so
    nothing reads or edits a save that isn't there yet."""
    return next((s for s in STATE['slots'] if s['file'] == name and not s.get('decrypt')), None)


def any_slot(name):
    """The save `name` of the open download, decrypted or not (state.slots[].decrypt, 1.56.0), or None."""
    return next((s for s in STATE['slots'] if s['file'] == name), None)


def ready_slots():
    """The saves of the open download that are decrypted and can be read (all of them, but for one being decrypted on
    demand)."""
    return [s for s in STATE['slots'] if not s.get('decrypt')]


MM_BASE = {}


def mm_base_words(slot):
    """MY MODS: every car's part words in the downloads made before My Mods first wrote a part swap on this console
    (all saves of those sessions, joined): what a car had before any merge. {car key: [words]}; {} when none is left."""
    import glob as _gl
    import json as _js
    import garage as _g
    try:
        sess = Path(slot['dir']).parents[2]
    except (IndexError, KeyError, TypeError):
        return {}
    dirs = sorted(d for d in sess.iterdir() if d.is_dir())
    pre = []
    for d in dirs:
        pre.append(d)
        hit = False
        for f in _gl.glob(str(d / 'mod' / '*.edits.json')):
            try:
                ga = _js.load(open(f, encoding='utf-8')).get('garage') or {}
                if ga.get('mmSwaps') or any(isinstance(x, dict) and ('put' in x or 'drop' in x) for x in ga.get('partSwaps') or ()):
                    hit = True
            except Exception:
                pass
        if hit:
            break
    key = tuple(str(d) for d in pre)
    if key in MM_BASE:
        return MM_BASE[key]
    out = {}
    for d in pre:
        for f in _gl.glob(str(d / 'dec' / '*' / 'SARC*')):
            try:
                for v in _g.read(Path(f).read_bytes())['vehicles']:
                    w = (v.get('mods') or {}).get('words')
                    if v.get('key') and w:
                        out.setdefault(v['key'], set()).update(w)
            except Exception:
                continue
    MM_BASE[key] = res = {k: sorted(v) for k, v in out.items()}
    return res


def slot_bytes(slot):
    return (Path(slot['dir']) / slot['inner']).read_bytes()


CACHE_BUILDING = {}                             # key -> the lock its one build holds (cached)
_MISSING = object()


def cached(key, fn):
    """fn() for this session, built once: the page asks for the same data from several places at once (four GET
    /api/items when Wardrobe and gear opened, each building it, 1.53.0), so a second request for a key being built
    waits for that build instead of starting its own."""
    k = (STATE['session'],) + key
    got = CACHE.get(k, _MISSING)
    if got is not _MISSING:
        return got
    with LOCK:
        building = CACHE_BUILDING.setdefault(k, threading.Lock())
    with building:
        try:
            got = CACHE.get(k, _MISSING)
            if got is _MISSING:
                got = CACHE[k] = fn()
        finally:
            with LOCK:
                CACHE_BUILDING.pop(k, None)
    return got


def is_ps5_session():
    """Whether the open save is a PS5 one (a console transfer or a PS5 file): recording optional tasks (sidemissions.py,
    experimental) is offered on PS5 saves only, the only platform it was tried on. False for Xbox Series, VIctory and
    Whiplash saves."""
    if STATE.get('xboxCloudSession'):
        return False
    plat = STATE.get('platform')
    if not isinstance(plat, dict):
        return True
    return str(plat.get('source') or 'ps5').lower() == 'ps5'


def completion_readers(b, parts=None):
    """(key, reader) for every part of the Completion tab. The checklist comes last: run in order with parts = the dict
    the results go into, it checks each line against the other parts' items (itemsAgree) without reading them again."""
    import compendium, discovery, challenges, gyms, activities, checklist, tasks, gangs, robberies, fencing, activities2, hoops, vehicles_compendium, socialposts, storyfixes, sidemissions, hideoutwatches, heistprep, shopintros, rangerewards, storyblock, encounters
    import collectibles2 as collectibles
    readers = [('stunts', lambda: savedit.stunts(savedit.section(b, money.SEC_STAT))), ('compendium', lambda: compendium.read(b)),
               ('discovery', lambda: discovery.read(b)), ('challenges', lambda: challenges.read(b)), ('gyms', lambda: gyms.read(b)),
               ('activities', lambda: activities.read(b)), ('tasks', lambda: tasks.read(b)),
               ('gangs', lambda: gangs.read(b)), ('robberies', lambda: robberies.read(b)), ('fencing', lambda: fencing.read(b)),
               ('activities2', lambda: activities2.read(b)), ('hoops', lambda: hoops.read(b)), ('vehicles', lambda: vehicles_compendium.read(b)),
               ('collectibles', lambda: collectibles.read(b)), ('missedEvents', lambda: socialposts.read(b)), ('storyFixes', lambda: storyfixes.read(b)),
               ('hideoutWatches', lambda: hideoutwatches.read(b)), ('heistPrep', lambda: heistprep.read(b)),
               ('shopIntros', lambda: shopintros.read(b)),
               ('rangeRewards', lambda: rangerewards.read(b)), ('storyBlock', lambda: storyblock.read(b)),
               ('encounters', lambda: encounters.read(b)),
               ('cheats', lambda: challenges.read_cheats(b))]
    if is_ps5_session():
        readers.append(('sidemissions', lambda: sidemissions.read(b)))
    readers.append(('checklist', lambda: checklist.read(b, parts=parts)))
    return readers


def completion_preview(slot, body):
    """The game's 100% checklist as it would be after these stat, gun, item, garage and Completion edits (guns, items and
    garage cars add to the compendium, which the checklist counts). Nothing is written."""
    import checklist
    c = body.get('completion') or {}
    if not isinstance(c, dict) or not isinstance(body.get('stats') or [], list) or not isinstance(body.get('guns') or {}, dict) \
            or not isinstance(body.get('items') or {}, dict) or not isinstance(body.get('garage') or {}, dict):
        raise ValueError('completion, guns, items and garage must be objects and stats a list')
    if c.get('sidemissions') and not is_ps5_session():
        return {'ok': False, 'failed': ['sidemissions'], 'detail': 'ps5_only'}
    edits = {'stats': body.get('stats') or [], 'completion': {k: c[k] for k in savedit.COMPLETION_KEYS if c.get(k)}}
    for part in ('guns', 'items', 'garage'):
        if body.get(part):
            edits[part] = body[part]
    for part in ('removeItems', 'removeClothing', 'slotsCleanup'):    # 1.57.1: the room they make counts for the adds
        if isinstance(body.get(part), dict) and body[part]:
            edits[part] = body[part]
    b = slot_bytes(slot)
    try:
        nb, _ = savedit.apply(b, edits)
    except Exception as e:                      # find which parts fail on their own, so the page can say which
        failed = []
        for k, v in edits['completion'].items():
            try:
                savedit.apply(b, {'completion': {k: v}})
            except Exception:
                failed.append(k)
        rooms = {k: edits[k] for k in ('removeItems', 'removeClothing', 'slotsCleanup') if k in edits}
        for part in ('guns', 'items', 'garage'):
            if edits.get(part):
                try:
                    savedit.apply(b, dict(rooms, **{part: edits[part]}))
                except Exception:
                    failed.append(part)
        if edits['stats']:
            try:
                savedit.apply(b, {'stats': edits['stats']})
            except Exception:
                failed.append('stats')
        # its repr, then its detail when it has one (item_limit's says who has how many: money.item_detail)
        return {'ok': False, 'failed': failed, 'detail': (repr(e)[:200] + (' %s' % e.detail if getattr(e, 'detail', None) else ''))[:300]}
    r = checklist.read(nb, items=False)
    return {'ok': True, 'overall': r['overall'],
            'lines': [{'key': l['key'], 'value': l.get('value'), 'of': l.get('of'), 'percent': l.get('percent'), 'done': l.get('done')} for l in r['lines']]}


def slot_featured(slot):
    return cached(('featured', slot['file']), lambda: savedit.featured(savedit.section(slot_bytes(slot), money.SEC_STAT)))


def varying_keys():
    """Stat keys whose value differs between the slots of this download (a sign the game actually uses them)."""
    slots = ready_slots()                       # the ones decrypted so far (1.56.0): built again as more come

    def build():
        vals = {}
        for s in slots:
            groups, _ = savedit.stat_rows(savedit.section(slot_bytes(s), money.SEC_STAT))
            for g, G in groups.items():
                for r in range(len(G['value'])):
                    vals.setdefault((g, G['base'][r], G['qual'][r], G['owner'][r]), set()).add(json.dumps(G['value'][r]))
        return {k for k, v in vals.items() if len(v) > 1}
    return cached(('varies',) + tuple(x['file'] for x in slots), build)


def slot_weapons(slot):
    return cached(('weapons', slot['file']), lambda: savedit.weapons(savedit.section(slot_bytes(slot), money.SEC_INV)))


def slot_guns(slot):
    """The guns each character can be given (guns.py), or None with the reason when the save can't show them."""
    def build():
        import guns
        try:
            return guns.read(slot_bytes(slot)), None
        except Exception as e:                  # a save this can't read leaves the rest of the Ammo tab working
            return None, repr(e)[:200]
    return cached(('guns', slot['file']), build)


def slot_consumables(slot):
    """Each character's consumables and the most it carries (consumables.py), or None with the reason when the save
    can't show them, for the Ammo tab."""
    def build():
        import consumables
        try:
            return consumables.read(slot_bytes(slot)), None
        except Exception as e:                  # a save this can't read leaves the rest of the Ammo tab working
            return None, repr(e)[:200]
    return cached(('consumables', slot['file']), build)


def slot_missing_ammo(slot):
    """Ordinary ammo types each character doesn't carry yet (ammo.py, experimental), or None with the reason when the
    save can't show them, for the Ammo tab."""
    def build():
        import ammo as ammo_add
        try:
            return ammo_add.read(slot_bytes(slot)), None
        except Exception as e:                  # a save this can't read leaves the rest of the Ammo tab working
            return None, repr(e)[:200]
    return cached(('missingAmmo', slot['file']), build)


def slot_items(slot):
    """What each character has of the item catalogue (items.py), for the Wardrobe and gear section, and the saved outfits
    each can be given (outfits.py, its Saved outfits part: None with the reason in errors when this save can't show them)."""
    def build():
        import items
        b = slot_bytes(slot)
        out = items.read(b)
        out['sizeLimit'] = slot.get('sizeLimit')
        out['removable'] = items.removable_status(b)       # shop cosmetics (hair, make-up, tattoos, piercings) Remove takes out
        try:                                    # 1.52.0: why the salon may be stuck (Show details under the Remove button)
            out['salonReport'] = items.salon_report(b)
        except Exception:
            out['salonReport'] = {'problem': 'items_layout', 'characters': {}}
        try:                                    # owned garments Remove owned clothing can take out (removeclothes.py, issue #129)
            import removeclothes
            out['removableClothing'] = removeclothes.status(b)
        except Exception as e:                  # a save this can't read leaves the rest of the section working
            out['removableClothing'] = {'lucia': {'problem': 'items_layout'}, 'jason': {'problem': 'items_layout'}}
        try:                                    # 1.57.1: what takes each character's inventory slots, and the bank rows
            import invslots                     # the game never uses that Tools & hair can take out (invslots.py)
            out['slots'] = invslots.status(b)
        except Exception:                       # a save this can't read leaves the rest of the section working
            out['slots'] = {'lucia': {'problem': 'items_layout'}, 'jason': {'problem': 'items_layout'}}
        try:                                    # what each gun holds, for its Remove buttons and Reset (gungear.py, GitHub #199)
            import gungear
            out['gunGear'] = gungear.read(b)
        except Exception:                       # a save this can't read leaves the rest of the section working
            out['gunGear'] = {'lucia': {'problem': 'items_layout'}, 'jason': {'problem': 'items_layout'}}
        try:                                    # 1.58.0: what the story missions not finished yet still give or sell (storyblock.py)
            import storyblock
            out['storyBlock'] = storyblock.read(b)
        except Exception:                       # a save this can't read leaves the rest of the section working
            out['storyBlock'] = None
        import weaponunlocks
        out['variantStates'] = weaponunlocks.status(b)     # owned weapon variants the locker won't equip yet (fixVariants)
        try:
            import outfits
            out['outfits'], out['errors'] = outfits.read(b), {}
        except Exception as e:                  # a save this can't read leaves the rest of the section working
            out['outfits'], out['errors'] = None, {'outfits': repr(e)[:200]}
        try:                                    # an inventory that breaks a rule: what is wrong and what can be repaired
            import invrepair
            out['invRepair'] = invrepair.read(b)
        except Exception as e:                  # a save this can't read leaves the rest of the section working
            out['invRepair'] = None
            out['errors']['invRepair'] = repr(e)[:200]
        try:                                    # Lucia's story hairstyle now and the ones on offer (storyhair.py)
            import storyhair
            out['storyHair'] = storyhair.read(b)
        except Exception as e:                  # a save this can't read leaves the rest of the section working
            out['storyHair'] = None
            out['errors']['storyHair'] = repr(e)[:200]
        try:                                    # the parlours' tattoos, and which ones each character has (tattoos.py)
            import tattoos
            out['tattoos'] = tattoos.read(b)
        except Exception as e:                  # a save this can't read leaves the rest of the section working
            out['tattoos'] = None
            out['errors']['tattoos'] = repr(e)[:200]
        try:                                    # the Barber: hair, colours, beards, brows and lashes now and on offer (barber.py)
            import barber
            out['barber'] = barber.read(b)
        except Exception as e:                  # a save this can't read leaves the rest of the section working
            out['barber'] = None
            out['errors']['barber'] = repr(e)[:200]
        try:                                    # the nail salon: Lucia's manicure and pedicure now, and the sets she owns (nails.py)
            import nails
            out['nails'] = nails.read(b)
        except Exception as e:                  # a save this can't read leaves the rest of the section working
            out['nails'] = None
            out['errors']['nails'] = repr(e)[:200]
        try:                                    # Character looks: the looks on offer and what each character's looks hold (charlooks.py)
            import charlooks
            out['charLooks'] = charlooks.read(b, lazy=True)     # the generated looks: GET /api/charlooks/presets, once
        except Exception as e:                  # a save this can't read leaves the rest of the section working
            out['charLooks'] = None
            out['errors']['charLooks'] = repr(e)[:200]
        return out
    return cached(('items', slot['file']), build)


def slot_garage(slot):
    """The Garage section's data for one save (garage.read): its vehicles, garages and spots, every property, the model
    catalogue and the budgets, with the Autosave's size limit."""
    def build():
        import garage
        out = garage.read(slot_bytes(slot))
        out['sizeLimit'] = slot.get('sizeLimit')
        return json.dumps(out, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return cached(('garage', slot['file']), build)


ITEM_CATALOG = {}


def item_catalog():
    """The item catalogue as JSON bytes, built once."""
    if 'b' not in ITEM_CATALOG:
        import items
        ITEM_CATALOG['b'] = json.dumps(items.catalog(), ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return ITEM_CATALOG['b']


def garment_catalog():
    """The clothing catalogue (garments.py, read only: names, categories, outfits, links) as JSON bytes, built once."""
    if 'g' not in ITEM_CATALOG:
        import garments
        ITEM_CATALOG['g'] = json.dumps(garments.build(), ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return ITEM_CATALOG['g']


def garment_names(lang):
    """The wardrobe's garment names in one of the page's languages (garmentnames_i18n.py, display only) as JSON bytes,
    built once per language: {"lang", "names": {item hash: name}, "types": {type token: word}, "gameText": whether the
    game ships text in it}. An unknown language (or English) answers empty maps."""
    key = 'n:' + lang
    if key not in ITEM_CATALOG:
        import garmentnames_i18n as N
        known = lang in N.LANGS
        ITEM_CATALOG[key] = json.dumps({'lang': lang if known else 'en', 'names': N.names(lang), 'types': N.types(lang),
                                        'gameText': bool(N.LANGS.get(lang))}, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return ITEM_CATALOG[key]


OUTFIT_ART_EXTS = {'.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg'}
OUTFIT_ART_ORDER = {'.webp': 0, '.png': 1, '.jpg': 2, '.jpeg': 3}
OUTFIT_ART_MAX = 16 * 1024 * 1024
_OUTFIT_ART_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._ -]{0,95}\.(?:webp|png|jpe?g)$', re.IGNORECASE)
_OUTFIT_ART_KEY = re.compile(r'^[a-z0-9][a-z0-9-]{0,63}$')


def _sniff_image_ext(data):
    """Identify PNG, JPEG or WebP from magic bytes, or None."""
    if not data or len(data) < 12:
        return None
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return '.png'
    if data.startswith(b'\xff\xd8\xff'):
        return '.jpg'
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return '.webp'
    return None


def outfit_art_save(key, data):
    """Save one validated user screenshot into <DATA>/outfit-art/<key>.<ext> and return the updated manifest."""
    clean = (key or '').strip().lower()
    if not _OUTFIT_ART_KEY.fullmatch(clean):
        raise Fail('bad_request')
    if not data or len(data) > OUTFIT_ART_MAX:
        raise Fail('bad_request')
    ext = _sniff_image_ext(data)
    if not ext:
        raise Fail('bad_image')
    folder = DATA / 'outfit-art'
    folder.mkdir(parents=True, exist_ok=True)
    target = (folder / f'{clean}{ext}').resolve()
    if folder.resolve() not in target.parents:
        raise Fail('bad_request')
    for old_ext in OUTFIT_ART_EXTS:
        old = (folder / f'{clean}{old_ext}').resolve()
        if folder.resolve() in old.parents and old != target:
            old.unlink(missing_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix='.tmp-art-', dir=str(folder))
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(data)
        os.replace(tmp_name, target)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return outfit_art_manifest()


def outfit_art_remove(key):
    """Delete any user-uploaded screenshot for <key> in <DATA>/outfit-art/ and return the updated manifest."""
    clean = (key or '').strip().lower()
    if not _OUTFIT_ART_KEY.fullmatch(clean):
        raise Fail('bad_request')
    folder = DATA / 'outfit-art'
    if folder.is_dir():
        root = folder.resolve()
        for ext in OUTFIT_ART_EXTS:
            p = (folder / f'{clean}{ext}').resolve()
            if root in p.parents and p.is_file():
                p.unlink(missing_ok=True)
    return outfit_art_manifest()


def outfit_art_manifest():
    """Local user-supplied outfit screenshots in ui/art/outfits/ or <DATA>/outfit-art/ (read only: stem -> URL)."""
    items = {}
    sources = ((UI / 'art' / 'outfits', 'art/outfits/'), (DATA / 'outfit-art', '/api/outfit-art/'))
    for folder, prefix in sources:
        if not folder.is_dir():
            continue
        found = {}
        try:
            entries = sorted(folder.iterdir(), key=lambda p: (OUTFIT_ART_ORDER.get(p.suffix.lower(), 9), p.name.lower()))
        except OSError:
            continue
        for f in entries:
            if not f.is_file() or not _OUTFIT_ART_NAME.fullmatch(f.name):
                continue
            ext = f.suffix.lower()
            if ext not in OUTFIT_ART_EXTS:
                continue
            try:
                st = f.stat()
            except OSError:
                continue
            if st.st_size <= 0 or st.st_size > OUTFIT_ART_MAX:
                continue
            stem = f.stem.lower()
            if stem not in found:
                found[stem] = f'{prefix}{quote(f.name)}?m={int(st.st_mtime)}'
        items.update(found)
    return {'items': items}


def outfit_art_file(name):
    """Serve one validated image file from <DATA>/outfit-art/, or None if missing or invalid."""
    clean = unquote(name or '')
    if not _OUTFIT_ART_NAME.fullmatch(clean):
        return None
    ext = Path(clean).suffix.lower()
    ctype = OUTFIT_ART_EXTS.get(ext)
    if not ctype:
        return None
    folder = (DATA / 'outfit-art').resolve()
    if not folder.is_dir():
        return None
    target = (folder / clean).resolve()
    if folder not in target.parents or not target.is_file():
        return None
    try:
        st = target.stat()
        if st.st_size <= 0 or st.st_size > OUTFIT_ART_MAX:
            return None
        data = target.read_bytes()
    except OSError:
        return None
    if OUTFIT_ART_EXTS.get(_sniff_image_ext(data) or '') != ctype:     # a file dropped in by hand that isn't the image its name says
        return None
    return data, ctype


def slot_storyblock(slot):
    """What the story missions this save hasn't finished still give or sell (storyblock.py), for the Guns tab's bulk
    picks; None when the save can't show it."""
    def build():
        import storyblock
        try:
            return storyblock.read(slot_bytes(slot))
        except Exception:                       # a save this can't read leaves the rest of the Ammo tab working
            return None
    return cached(('storyBlock', slot['file']), build)


def slot_detail(slot):
    guns, err = slot_guns(slot)
    cons, cerr = slot_consumables(slot)
    mammo, merr = slot_missing_ammo(slot)
    errors = {k: v for k, v in (('guns', err), ('consumables', cerr), ('missingAmmo', merr)) if v}
    return {'file': slot['file'], 'storyBlock': slot_storyblock(slot), 'featured': slot_featured(slot), 'ammo': slot.get('ammo') or [], 'weapons': slot_weapons(slot),
            'guns': guns, 'consumables': cons, 'missingAmmo': mammo, 'errors': errors, 'applied': slot.get('applied'), 'modified': slot['modified']}


def slot_stats(slot):
    def build():
        t = savedit.stats_table(savedit.section(slot_bytes(slot), money.SEC_STAT))
        vk = varying_keys()
        for G in t['groups']:
            G['varies'] = [r for r in range(len(G['value'])) if (G['key'], G['base'][r], G['qual'][r], G['owner'][r]) in vk]
        return json.dumps(t, ensure_ascii=False).encode('utf-8')
    return cached(('stats', slot['file']), build)


def _completion_label(x):
    """A readable line for a Completion feature's log entry that has no label of its own."""
    if x.get('gym'):
        return 'Gym membership added'
    if x.get('title') or x.get('category') and x.get('n'):
        return 'Challenge completed: ' + str(x.get('category', '')).capitalize()
    if 'added' in x and x.get('group'):
        return 'Compendium: %s added' % x['group']
    if x.get('step') == 'compendium_vehicles':                 # the Completion tab's vehicles, or garage cars it lacked
        return 'Vehicle compendium'
    if 'score' in str(x.get('step', '')):
        return 'Challenge progress kept in step'
    return str(x.get('category') or x.get('feature') or 'Change')


def summarize(plog):
    out = []
    overall = None
    for x in plog:
        w = x.get('what')
        if w == 'money':
            out.append({'kind': x.get('kind'), 'from': x.get('from'), 'to': x.get('to')})
        elif w == 'ammo':
            out.append({'kind': 'ammo', 'label': '%s (%s)' % (x.get('label') or x['type'] + ' ammo', 'Lucia' if x['inv'] == 0 else 'Jason'),
                        'from': x['from'], 'to': x['to']})
        elif w in ('world', 'raw', 'completion', 'guns', 'items', 'consumables', 'missing_ammo', 'outfits', 'equip', 'garage', 'storyhair', 'tattoos', 'barber', 'charlooks', 'mmchar'):
            label = str(x.get('label') or _completion_label(x))
            if w == 'completion' and x.get('step') == 'stat' and label in ('100% completion (overall figure)', '100% completion'):
                # The feature modules and the final checklist refresh use different labels for the same figure.
                if overall is None:
                    overall = {'kind': 'stat', 'label': label, 'from': x['from'], 'to': x['to']}
                    out.append(overall)
                else:
                    overall['to'] = x['to']
                continue
            same = next((c for c in out if c.get('kind') == 'stat' and c['label'] == label), None)
            if same and w == 'completion':
                same['count'] = same.get('count', 1) + 1
            else:
                to = x.get('to', ('%s added' % x['added']) if 'added' in x else 'done')
                out.append({'kind': 'stat', 'label': label, 'from': x.get('from', ''), 'to': to})
        elif w == 'stat':
            label = x.get('label') or 'Stat'
            same = next((c for c in out if c.get('kind') == 'stat' and c['label'] == label), None)
            if same:                                   # bulk edits (such as every stunt) collapse into one line
                same['count'] = same.get('count', 1) + 1
            else:
                out.append({'kind': 'stat', 'label': label, 'from': x['from'], 'to': x['to']})
    return out


RESTORE_HOURS = float(os.environ.get('SAVEGARAGE_RESTORE_HOURS', 6))


def restorable(made, snapshot):
    """Whether the automatic restore after a restart may pick up a download (snapshot), or a recovery made from it: made,
    when it was downloaded or recovered (Unix time), at most RESTORE_HOURS ago and not later than now (a clock that went
    back); not sent back since; not an earlier download used again (reused-from.txt, pull request #33)."""
    return (0 <= time.time() - made <= RESTORE_HOURS * 3600 and not (snapshot / 'uploaded').exists()
            and not (snapshot / 'reused-from.txt').exists())


# What a save's edits were and what they changed (its "changes", which the Send step lists) are kept next to it in the
# session's mod/ folder when they are saved, so both are there again after a restart; restoring the save removes them.
SAVED_EDITS = ('.edits.json', '.changes.json')
SAVED_EDIT_DATE = '.edited-at.txt'


def saved_edits(sess, name):
    """(applied, changes) kept for the save name in sess/mod: None and [] for one that isn't there or can't be read."""
    def kept(suffix, kind):
        try:
            v = json.loads((sess / 'mod' / (name + suffix)).read_text('utf-8'))
        except (OSError, ValueError):
            return None
        return v if isinstance(v, kind) else None
    return kept(SAVED_EDITS[0], dict), kept(SAVED_EDITS[1], list) or []


def saved_edit_date(sess, name):
    """The timestamp of a successfully imported edit, independent of a later encryption attempt's workspace."""
    try:
        return savetimes.checked((sess / 'mod' / (name + SAVED_EDIT_DATE)).read_text('ascii').strip())
    except (OSError, UnicodeError):
        return None


def title_copy(lib, title):
    """Which GTA VI copy a download's saves are from (issue #159), for the page: {'title': its title ID, 'region': the
    store region gtatitles reads from the catalogue, or None when it isn't known, 'several': True when the PS5 has GTA VI
    saves under more than one title ID}. None when the catalogue can't be read."""
    try:
        with closing(sqlite3.connect((Path(lib) / 'Transfer-Metadata' / 'metadata.db').resolve().as_uri() + '?mode=ro', uri=True)) as db:
            info = gtatitles.read(db)
            found = {t for _, _, t in gtatitles.save_entries(db, info['titles'])}
    except (sqlite3.Error, OSError, ValueError):
        return None
    return {'title': title, 'region': gtatitles.region_of(info['content'].get(title)), 'several': len(found | {title}) > 1}


def _session_download_entry(sess):
    """The downloaded GTA VI entry of `sess`: (entry_id, owner, title, user_name), or None. Uses download-entry.txt
    written for the chosen PS5 account; without that file, only matches when there is unambiguously one GTA entry
    with downloaded files."""
    lib = sess / 'lib'
    meta = lib / 'Transfer-Metadata' / 'metadata.db'
    if not meta.is_file():
        return None
    try:
        db = sqlite3.connect(meta.as_uri() + '?mode=ro', uri=True)
        try:
            rows = db.execute('SELECT id, path FROM dir_entry_info_tbl ORDER BY id').fetchall()
            names = {'%08x' % u: n or l or o for u, n, l, o in db.execute('SELECT user_id, user_name, login_id, online_id FROM user_info_tbl')}
            titles = gtatitles.read(db)['titles']
        finally:
            db.close()
    except sqlite3.Error:
        return None
    candidates = []
    for entry_id, path in rows:
        parts = path.strip('/').split('/')
        if len(parts) > 2 and parts[-1] in titles and (lib / 'Saves' / parts[2] / parts[-1]).is_dir():
            candidates.append((entry_id, parts[2], parts[-1]))
    selected = sess / 'download-entry.txt'
    if selected.is_file():
        try:
            picked = selected.read_text('utf-8').strip()
        except OSError:
            return None
        candidates = [c for c in candidates if str(c[0]) == picked]
    elif len(candidates) != 1:
        return None                             # multiple accounts without download-entry.txt: never guess
    if not candidates:
        return None
    entry_id, owner, title = candidates[0]
    return entry_id, owner, title, names.get(owner.lower(), 'user')


def _pending_decrypt():
    """Latest restorable download for the selected PS5 that still has story saves to decrypt (e.g. after a GarlicSaves
    outage), using the account the download was made for. Runs on demand outside LOCK, never in public_state(). The
    download that is open already (the active session) is never offered here: its still-encrypted saves are decrypted
    on demand as the player opens them (1.56.0). A download that is not open but only partly decrypted is still offered,
    so the Decrypt action finishes the saves that are still encrypted rather than reporting it already decrypted
    (GitHub #213): the test is whether every expected story save has a decrypted copy, not whether any one does."""
    with LOCK:
        console = dict(STATE['console']) if STATE.get('console') else None
        active = STATE.get('session')
        local_edit = bool(STATE.get('localEdit'))
    if not console or local_edit:
        return None
    sess_root = DATA / 'consoles' / console['hostId'] / 'sessions'
    if not sess_root.is_dir():
        return None
    active_snap = source_snapshot(Path(active)) if active else None
    sessions = sorted(p for p in sess_root.glob('*') if p.is_dir() and re.fullmatch(r'[0-9]{8}-[0-9]{6}', p.name))
    for sess in reversed(sessions):
        try:
            made = time.mktime(time.strptime(sess.name, '%Y%m%d-%H%M%S'))
        except ValueError:
            continue
        if time.time() - made > RESTORE_HOURS * 3600:
            break
        if time.time() < made:
            continue
        if not (sess / 'orig').is_dir():
            continue                            # aborted attempt before transfer finished
        if (sess / 'uploaded').exists() or (sess / 'reused-from.txt').exists():
            return None                         # a newer download was already sent back or reused
        if active_snap and active_snap == sess:
            return None
        found = _session_download_entry(sess)
        if not found:
            continue
        entry_id, owner, title, uname = found
        save_dir = sess / 'lib' / 'Saves' / owner / title
        imgs = transfer_files(save_dir) if save_dir.is_dir() else []
        slot_imgs = [f for f in imgs if SLOT_RE.fullmatch(f.name)]
        if not slot_imgs:
            continue
        def has_copy(f):                        # a good decrypted copy of this story save is already on disk (an empty
            return (sess / 'dec' / f.name).is_dir() and not damaged(f.name, sess / 'dec' / f.name)   # slot's good copy counts)
        already_ok = sum(1 for f in slot_imgs if has_copy(f))
        if all(has_copy(f) for f in slot_imgs):
            return None                         # every expected story save has a decrypted copy: nothing left to decrypt
        # A partial decrypt (GarlicSaves stopped part way through, GitHub #213): the download is still offered so the
        # Decrypt action finishes the saves that are still encrypted, instead of the whole download counting as done
        # once the first few decrypted. The decrypted copies are reused at no cost and the originals are never touched.
        return {'session': sess, 'date': sess.name, 'entryId': entry_id, 'owner': owner, 'userName': uname,
                'title': title, 'imgs': imgs, 'slotImgs': slot_imgs, 'decryptedCount': already_ok}
    return None


def pending_decrypt_public():
    """What GET /api/pending-decrypt returns for the Download page: no local paths, hex IDs or section names."""
    p = _pending_decrypt()
    if not p:
        return None
    return {'date': p['date'], 'user': p['userName'], 'slotCount': len(p['slotImgs']), 'decryptedCount': p['decryptedCount']}


def page_order(names):
    """Story slot files in the order the page lists them (ui/app.js sortedSlots): the Autosave first, then the manual
    saves from the highest number down. The first is the save the page opens after a download."""
    return sorted(sorted(names, reverse=True), key=lambda n: n != savedit.AUTOSAVE_FILE)


def waiting_slot(name):
    """A story slot of the download that isn't decrypted yet (1.56.0): what the page lists for it (the slot's label
    comes from its file, the time from the PS5's header, filled in by the caller) until it is decrypted on demand.
    decrypt: 'waiting', then 'queued' and 'running' (request_decrypt), or 'failed' with decryptError."""
    return {'file': name, 'inner': inner_name(name), 'subtitle': '', 'revision': '', 'dir': None, 'account': None,
            'items': [], 'ledger': None, 'ammo': [], 'size': None,
            'sizeLimit': savedit.AUTOSAVE_MAX if name == savedit.AUTOSAVE_FILE else None, 'savedAt': None,
            'modified': False, 'changes': [], 'applied': None, 'draftKey': None, 'decrypt': 'waiting'}


def reuse_slot(sess, f, cache):
    """A story slot read from a copy decrypted before, at no cost: this download's own (dec/), or the slot cache's for the
    same image (slotreuse). None when there is none, and it needs a decrypt. Unreadable 'empty' for this download's copy
    of a slot the game hasn't saved anything in."""
    dest = sess / 'dec' / f.name
    if dest.is_dir() and not damaged(f.name, dest) and empty_copy(f.name, dest):
        raise Unreadable(f.name, 'empty')       # decrypted before: still no save in it, not asked for again
    if dest.is_dir() and not damaged(f.name, dest):
        try:
            return read_slot(f.name, dest)
        except Exception as exc:
            log('Reading the already-decrypted slot failed; retrying the downloaded image: %r' % exc)
    try:
        if slotreuse.cached_dec(cache, f, dest) and not damaged(f.name, dest):
            return read_slot(f.name, dest)
    except Exception as exc:
        log('Reading the cached slot failed; retrying the downloaded image: %r' % exc)
    return None


def decrypt_now(sess, f, cache, progress=True):
    """Decrypt one story slot of a download (load_slot) and keep the copy in the slot cache. Unreadable as load_slot."""
    dest = sess / 'dec' / f.name
    mark = extract_marker(dest)                 # 1.57.0 (GitHub #279): the folder isn't whole until this is gone
    dest.parent.mkdir(parents=True, exist_ok=True)
    mark.touch()
    try:
        if dest.exists():
            shutil.rmtree(dest)
        slot = load_slot(sess, f.name, f, progress=progress)
    except Unreadable:
        mark.unlink(missing_ok=True)            # whole (an empty slot's copy, one the reader can't lay out) or gone
        raise
    except BaseException:
        if not dest.exists():
            mark.unlink(missing_ok=True)
        raise                                   # a folder left behind may be half written: damaged() says so
    mark.unlink(missing_ok=True)
    try:
        slotreuse.remember_pair(cache, f, Path(slot['dir']), slot['account'])
    except (OSError, ValueError):
        log('Could not cache the decrypted slot.')
    return slot


def prefetch_choice(slots):
    """The waiting slot to decrypt in the background right after a download, the one the player is likely to open next:
    the save the page opens first when it isn't decrypted yet, else the newest of the others (by the PS5's time; the
    first in the page's order when that can't tell) while only one save is decrypted. None when there is nothing more
    to do: so a download costs at most two decrypt jobs, and one whose saves were seen before none."""
    waiting = [s for s in slots if s.get('decrypt') == 'waiting']
    if not waiting:
        return None
    order = page_order([s['file'] for s in slots])
    first = next(s for s in slots if s['file'] == order[0])
    if first.get('decrypt') == 'waiting':
        return first['file']
    if sum(1 for s in slots if not s.get('decrypt')) > 1:
        return None                             # two are open already (seen before): nothing more until one is opened
    ranked = sorted(waiting, key=lambda s: order.index(s['file']))
    return max(ranked, key=lambda s: s.get('savedAt') or '')['file']


def _left_out(f_name, u):
    if u.why == 'empty':
        log('%s: left out, the game hasn\'t saved anything in it yet' % f_name)
    else:
        log('%s: left out, it can\'t be read (%s)' % (f_name, u))


def _decrypt_download(sess, lib, entry_id, owner, uname, title, imgs, reuse_source=None, local_group=False):
    """Get a downloaded session ready to edit, publish it in STATE and end at stage 'ready'. 1.56.0: decrypt on demand.
    Before, every story slot was decrypted here, one GarlicSaves job each: up to 16 for a full set (15 manual saves and
    the Autosave), 8 to 20 MiB uploaded for each, while most players edit one save. Now:
      * a slot with a copy decrypted before (this download's dec/, or the slot cache's for the same image) is read at
        no cost, as before;
      * when none can be read that way, the save the page opens first (page_order: the Autosave, else the highest manual
        save) is decrypted now, and the next one in that order when it can't be read, until one can;
      * every other slot is listed as waiting (waiting_slot), with the time the PS5's header gives, and is decrypted when
        the player opens it (request_decrypt); one of them, the save the player is likely to open next
        (prefetch_choice), is decrypted in the background right away.
    So a download costs one or two decrypt jobs instead of one for every slot, and none for saves seen before. A slot
    that can't be read is left out (state.skipped) as before; the download fails only when no slot can be read.
    Refusals, a GarlicSaves that is down and no connection still end the job (they would fail every slot the same
    way), and the download can then be decrypted again without the PS5 (job_retry_decrypt)."""
    reused = 0
    stage('decrypting')
    by_name = {f.name: f for f in imgs if SLOT_RE.fullmatch(f.name)}
    order = page_order(by_name)
    ready, skipped = {}, []
    backup_bad = False                          # Save Garage's backup service sent back a damaged copy of one too
    cache_of = {n: slotreuse.scope(console_dir(), owner, title, n) for n in order}
    for n in order:                             # what can be read without a decrypt job
        try:
            got = reuse_slot(sess, by_name[n], cache_of[n])
        except Unreadable as u:
            _left_out(n, u)
            skipped.append(skipped_slot(sess, n, u.why))
            continue
        if got is not None:
            ready[n] = got
            reused += 1
    left_out = {x['file'] for x in skipped}
    if not ready:
        for n in order:                         # the save the page opens first, or the next one that can be read
            if n in left_out:
                continue
            try:
                ready[n] = decrypt_now(sess, by_name[n], cache_of[n])
                break
            except Unreadable as u:             # left as it is: the PS5 gets its own copy back unchanged
                _left_out(n, u)
                skipped.append(skipped_slot(sess, n, u.why))
                left_out.add(n)
                backup_bad = backup_bad or u.backup
    if not ready:
        if skipped:
            whys = {s['why'] for s in skipped}
            bad = 'decrypt_bad_backup' if backup_bad else 'decrypt_bad'     # the backup service sent a damaged copy too
            raise Fail(bad if 'damaged' in whys else 'decrypt_failed' if 'decrypt' in whys
                       else 'save_layout_changed' if 'layout' in whys else 'story_slots_empty',
                       ', '.join(s['file'] for s in skipped))
        raise Fail('no_story_slot')
    slots = list(ready.values()) + [waiting_slot(n) for n in order if n not in ready and n not in left_out]
    slots.sort(key=lambda s: s['file'])
    try:                                        # a time param.sfo couldn't give: the PS5's header of the file
        savetimes.fill_from_headers(slots + skipped, lib, entry_id)
    except Exception as exc:                    # never a reason to fail the download
        log('Could not read when the saves were written: %r' % exc)
    waiting = len(slots) - len(ready)
    if waiting:
        log('%d of %d saves decrypted; the others are decrypted when you open them' % (len(ready), len(slots)))
    with LOCK:
        STATE['reuseSummary'] = {'decrypted': reused, 'total': len(slots) + len(skipped),
                                 'sourceDate': reuse_source, 'localGroup': bool(local_group)}
        STATE.update(selectionId=secrets.token_hex(12), session=str(sess), user={'id': owner, 'name': uname}, entryId=entry_id, title=title, slots=slots, skipped=skipped,
                     users=ps5_users(lib), readyToUpload=False, fileCount=len(imgs), titleCopy=title_copy(lib, title))
    remember_recovery(None)
    stage('ready')
    nxt = prefetch_choice(slots)
    if nxt:
        request_decrypt(nxt, prefetch=True)


# ---------------- decrypt on demand (1.56.0) ----------------
# A save of the open download that isn't decrypted yet (state.slots[].decrypt) is decrypted in the background when the
# player opens it (POST /api/decrypt-slot) or, for one save right after a download, when they are likely to (prefetch).
# Not a job: the page goes on working, and saves already decrypted can be edited and saved meanwhile. At most
# DECRYPT_AT_ONCE at a time, so a player clicking through the list never has more than that waiting at GarlicSaves; a
# save the player opened goes before a prefetch.
DECRYPT_AT_ONCE = 2
# queue: decrypt items waiting, running: those at work. moved: {download: the recovery copy made of it} (job_recover,
# 1.57.0, GitHub #279), so a decrypt asked for the download ends in the copy.
DECRYPTS = {'queue': [], 'workers': 0, 'running': [], 'moved': {}}
DECRYPT_STALE = 25 * 60                 # seconds a save may wait or run before Try again (past a save job's 20 minutes)


def decrypt_error(e, t0=None):
    """{'code', 'detail'} for a background decrypt that failed, the codes a job ends with for the same error (start_job),
    and 'until' for a GarlicSaves rate limit."""
    info = {}
    if not isinstance(e, Fail) and os_fail(e) is not None:     # a full drive, the data folder refused (os_fail)
        e = os_fail(e)
    elif not isinstance(e, (Fail, garlic.GarlicError, garlic.Cancelled)) and path_fail(e) is not None:
        e = path_fail(e)                                        # a folder that isn't there, a path too long (path_fail)
    if isinstance(e, Fail):
        code, detail, info = e.code, e.detail, e.info
    elif isinstance(e, garlic.NotSignedIn):
        code, detail = 'not_signed_in', ''
    elif isinstance(e, garlic.Cancelled):
        code, detail = 'cancelled', ''
    elif isinstance(e, garlic.GarlicRefused):
        code, detail = GARLIC_REFUSED.get(e.reason, 'internal'), str(e)
    elif isinstance(e, garlic.QueueWaitOver):
        code, detail = 'garlic_queue_cap', str(e)
    elif isinstance(e, (garlic.Unavailable, garlic.JobTimedOut)):
        code, detail = 'garlic_unavailable', str(e)
    elif isinstance(e, garlic.NetworkError):
        code, detail = 'tls_revocation_check' if garlic.revocation_error(e) else 'garlic_unreachable', str(e)
    elif isinstance(e, garlic.JobFailed):
        code, detail = job_failed_code(e) or 'internal', str(e)
    else:
        code, detail = 'internal', repr(e)
    if t0 is not None and code not in CLOCK_KEEPS and garlic.clock_refused_since(t0) is not None:
        code, detail = 'backup_clock', str(garlic.clock_refused_since(t0))
    out = {'code': code, 'detail': scrub(str(detail))[:300]}
    if code == 'disk_full':
        out.update({k: info[k] for k in ('free', 'need') if k in info})
    if code == 'data_path_missing':
        out.update({k: info[k] for k in PATH_INFO if k in info})
    if code in LIMIT_CODES and G.limited():
        out['until'] = round(time.time() + G.limit_left())
    return out


def _moved_to(session):
    """The session a decrypt asked for `session` now belongs to: the recovery copy job_recover made of it (DECRYPTS'
    'moved', 1.57.0, GitHub #279), and so on, else the session itself. Under LOCK."""
    seen = set()
    while session in DECRYPTS['moved'] and session not in seen:
        seen.add(session)
        session = DECRYPTS['moved'][session]
    return session


def _item_slot(item):
    """The save of the open download that the decrypt item is for, or None: another download is open now, or the save
    was asked for again since (its decryptRun is another item's). Under LOCK."""
    if not STATE.get('session') or STATE.get('localEdit') or _moved_to(item['session']) != STATE['session']:
        return None
    slot = any_slot(item['file'])
    return slot if slot is not None and slot.get('decryptRun') == item['id'] else None


def _decrypt_live(slot):
    """A queued or running save has a decrypt item waiting or at work for it (1.57.0, GitHub #279). Under LOCK."""
    run = slot.get('decryptRun')
    return any(it['id'] == run and _moved_to(it['session']) == STATE.get('session')
               for it in DECRYPTS['queue'] + DECRYPTS['running'])


def decrypt_stale(slot):
    """A save shown as being decrypted that has made no progress for a long time (1.57.0, GitHub #279): nothing is
    waiting or at work for it, or it has waited or run for DECRYPT_STALE. The page offers Try again for it. Under LOCK."""
    if slot.get('decrypt') not in ('queued', 'running'):
        return False
    return not _decrypt_live(slot) or time.monotonic() - slot.get('decryptSince', time.monotonic()) > DECRYPT_STALE


def _queue_decrypt(slot, prefetch, front=None):
    """Put a decrypt item for the save `slot` of the open download in the queue and mark the save queued. Under LOCK."""
    user = STATE.get('user') or {}
    item = {'id': secrets.token_hex(8), 'session': STATE['session'], 'file': slot['file'], 'owner': user.get('id'),
            'title': STATE.get('title'), 'console': str(console_dir()), 'entry': STATE.get('entryId'), 'prefetch': prefetch}
    slot.update(decrypt='queued', decryptRun=item['id'], decryptSince=time.monotonic())
    slot.pop('decryptError', None)
    if prefetch and not front:
        DECRYPTS['queue'].append(item)
    else:
        DECRYPTS['queue'].insert(0, item)
    return item


def request_decrypt(name, prefetch=False, retry=False):
    """Decrypt the waiting save `name` of the open download in the background: the player opened it, or prefetch, they
    are likely to. It reads decrypt 'queued', then 'running', and becomes a save like any other once it is decrypted;
    one that can't be read moves to state.skipped like any save left out of a download; any other problem (GarlicSaves
    down or limiting, the sign-in) leaves it 'failed' with decryptError, to be asked for again. A save already queued
    that the player opens goes to the front. True when it is queued (or was already), False when there is nothing to
    decrypt (no such save waiting in the open download).
    1.57.0 (GitHub #279): a save shown as queued or running that nothing is waiting or at work for any more is queued
    again; retry (the page's Try again) also queues again one stuck for DECRYPT_STALE (decrypt_stale), beside the
    decrypt that hangs, whose outcome is then dropped."""
    with LOCK:
        slot = any_slot(name) if STATE.get('session') and not STATE.get('localEdit') else None
        state = slot.get('decrypt') if slot else None
        extra = False
        if state in ('queued', 'running') and _decrypt_live(slot):
            if not (retry and decrypt_stale(slot)):
                if state == 'queued' and not prefetch:
                    q = DECRYPTS['queue']
                    i = next((k for k, it in enumerate(q) if it['id'] == slot.get('decryptRun')), None)
                    if i:
                        q.insert(0, q.pop(i))
                return True
            extra = True                        # the workers may all hang: one more for this save
        elif state not in ('waiting', 'failed', 'queued', 'running'):
            return False
        _queue_decrypt(slot, prefetch, front=extra)
        start = extra or DECRYPTS['workers'] < DECRYPT_AT_ONCE
        if start:
            DECRYPTS['workers'] += 1
    if start:
        threading.Thread(target=_decrypt_worker, daemon=True).start()
    return True


def requeue_lost_decrypts():
    """Queue again each save of the open download shown as queued or running that nothing is waiting or at work for
    (1.57.0, GitHub #279: it read 'Decrypting this save…' for good). public_state calls it, so it takes a second."""
    with LOCK:
        if not STATE.get('session') or STATE.get('localEdit'):
            return
        lost = [s['file'] for s in STATE.get('slots') or []
                if s.get('decrypt') in ('queued', 'running') and not _decrypt_live(s)]
    for name in lost:
        log('%s: shown as being decrypted with nothing at work for it; asking for it again' % name)
        request_decrypt(name)


def decrypts_idle(timeout=None):
    """Wait until no save is being decrypted in the background (tests, and a send-back that must not race one). True
    when none is."""
    end = None if timeout is None else time.monotonic() + timeout
    while True:
        with LOCK:
            if not DECRYPTS['workers'] and not DECRYPTS['queue']:
                return True
        if end is not None and time.monotonic() >= end:
            return False
        time.sleep(0.02)


def _decrypt_worker():
    while True:
        with LOCK:
            if not DECRYPTS['queue']:
                DECRYPTS['workers'] -= 1
                return
            # 1.57.0 (GitHub #279): none starts while a recovery copies the download (job_recover); they go on after
            hold = JOB.get('kind') == 'recover' and JOB.get('status') == 'running'
            if not hold:
                item = DECRYPTS['queue'].pop(0)
                slot = _item_slot(item)
                if not slot or slot.get('decrypt') != 'queued':
                    continue                    # another download is open now, it is decrypted already, or asked again
                item['session'] = STATE['session']      # the recovery copy made of its download since it was queued
                slot.update(decrypt='running', decryptSince=time.monotonic())
                DECRYPTS['running'].append(item)
                if JOB['status'] != 'running':
                    CANCEL.clear()              # a Cancel is for a running job: one left set by an earlier job would stop this at once
        if hold:
            time.sleep(0.1)
            continue
        try:
            _decrypt_item(item)
        except Exception as e:                  # never a worker gone with saves left in the queue, nor a save left running
            with LOCK:
                slot = _item_slot(item)
                if slot is not None and slot.get('decrypt') == 'running':
                    slot.update(decrypt='failed', decryptError=decrypt_error(e))
        finally:
            with LOCK:
                DECRYPTS['running'] = [it for it in DECRYPTS['running'] if it is not item]


def _decrypt_item(item):
    """Decrypt one save for request_decrypt and put the outcome in STATE, while the same download is still open, or the
    recovery copy job_recover made of it meanwhile (1.57.0, GitHub #279). A save decrypted into the download the
    recovery was made from is queued again for the copy, with the folder it got (copyFrom): read there at no cost."""
    sess, name = Path(item['session']), item['file']
    f = sess / 'lib' / 'Saves' / str(item['owner']) / str(item['title']) / name
    log('Decrypting %s (%s)' % (name, 'likely to be opened next' if item['prefetch'] else 'opened on the page'))
    t0 = time.monotonic()
    got = why = error = None
    try:
        cache = slotreuse.scope(Path(item['console']), item['owner'], item['title'], name)
        if item.get('copyFrom'):
            take_decrypted(Path(item['copyFrom']), sess / 'dec' / name)
        got = reuse_slot(sess, f, cache)
        if got is None:
            got = decrypt_now(sess, f, cache, progress=False)
    except Unreadable as u:
        _left_out(name, u)
        why = u.why
    except Exception as e:                      # GarlicSaves, the sign-in, the connection: asked for again from the page
        error = decrypt_error(e, t0)
        if error['code'] == 'internal':
            log_traceback(e)
        log('Decrypting %s failed: %s %s' % (name, error['code'], error['detail']))
    with LOCK:
        slot = _item_slot(item)
        if not slot or slot.get('decrypt') != 'running':
            return
        if STATE['session'] != item['session'] and why is None:
            # the download was copied for a recovery while this ran: again for the copy, not dropped (GitHub #279)
            again = _queue_decrypt(slot, item['prefetch'])
            if got is not None:
                again['copyFrom'] = str(sess / 'dec' / name)
            log('%s: a recovery was made meanwhile; again for the recovery copy' % name)
            return
        if got is not None:
            if got.get('savedAt') is None:
                got['savedAt'] = slot.get('savedAt')    # the PS5's header time, as the download gave it
            STATE['slots'] = [got if s is slot else s for s in STATE['slots']]
        elif why is not None:
            left = skipped_slot(sess, name, why)
            if left.get('savedAt') is None:
                left['savedAt'] = slot.get('savedAt')
            STATE['slots'] = [s for s in STATE['slots'] if s is not slot]
            STATE['skipped'] = sorted((STATE.get('skipped') or []) + [left], key=lambda x: x['file'])
        else:
            slot.update(decrypt='failed', decryptError=error)
    if got is not None:
        log('%s is decrypted' % name)


def take_decrypted(src, dest):
    """A whole decrypted folder (src, not damaged()) copied to dest when dest has none: staged beside it, then renamed in,
    so dest is never half there. Nothing when it can't be (src gone, a full drive): the caller decrypts again."""
    try:
        if dest.exists() or not src.is_dir() or damaged(dest.name, src):
            return
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent, prefix='.take-') as tmp:
            staged = Path(tmp) / 'dec'
            shutil.copytree(src, staged)
            staged.rename(dest)
    except (OSError, shutil.Error) as e:
        log('Could not take the decrypted copy over: %s' % e)


def job_retry_decrypt():
    """Retry GarlicSaves decryption on the latest already-downloaded session without reconnecting to the PS5."""
    if not backend_reachable():
        raise Fail(unreachable_code())
    p = _pending_decrypt()
    if not p:
        raise Fail('no_pending_download')
    sess, lib, imgs = p['session'], p['session'] / 'lib', p['imgs']
    need_room('decrypting the download')
    log('Retrying decryption of the downloaded save')
    orig = sess / 'orig'
    orig.mkdir(exist_ok=True)
    for f in imgs:                              # the backup's files, each whole or not there (1.57.0: copy_whole)
        dst = orig / f.name
        if not dst.is_file():
            copy_whole(f, dst)
    if not (orig / 'hashes.json').is_file():
        write_whole(orig / 'hashes.json', json.dumps({f.name: backup_digest(orig / f.name) for f in imgs}))
    if not (orig / 'sizes.json').is_file():
        write_whole(orig / 'sizes.json', json.dumps({f.name: f.stat().st_size for f in imgs}))
    if not (sess / 'download-entry.txt').is_file():
        (sess / 'download-entry.txt').write_text(str(p['entryId']), 'utf-8')
    _decrypt_download(sess, lib, p['entryId'], p['owner'], p['userName'], p['title'], imgs)


def restore_session(selected_session=None):
    """After a restart, pick up the latest download so the power button doesn't have to be pressed again, or the recovery
    made from one that was in use (active-recovery.txt). Reads local files only. That automatic restore skips what
    restorable() rules out: the player may have saved new progress since; a recovery's window starts when it was made.
    selected_session: a download ("YYYYMMDD-HHMMSS") or a recovery ("YYYYMMDD-HHMMSS/<id>") the player picked, opened
    whatever its age (the page warns about older and already sent downloads). True once a session is restored."""
    sessions = sorted(p for p in (console_dir() / 'sessions').glob('*') if p.is_dir() and re.fullmatch(r'[0-9]{8}-[0-9]{6}', p.name))
    recovery = None
    automatic = not selected_session
    if selected_session and '/' in selected_session:
        recovery = resolve_recovery(selected_session, snapshot_history())
        if not recovery:
            return
        selected_session = source_snapshot(recovery).name
    elif not selected_session:
        recovery = resolve_recovery(active_recovery(), snapshot_history())
        if recovery and not restorable(recovery_made(recovery), source_snapshot(recovery)):
            recovery = None                     # too old, sent back or from a reused download: the latest download decides
        if recovery:
            selected_session = source_snapshot(recovery).name
    if selected_session:
        sessions = [s for s in sessions if s.name == selected_session]
    if not sessions:
        return
    sess = sessions[-1]
    try:
        made = time.mktime(time.strptime(sess.name, '%Y%m%d-%H%M%S'))
    except ValueError:
        return
    if automatic and not recovery and not restorable(made, sess):
        return
    if recovery:
        sess = recovery
    lib = sess / 'lib'
    db = sqlite3.connect((lib / 'Transfer-Metadata' / 'metadata.db').as_uri() + '?mode=ro', uri=True)
    try:
        rows = db.execute('SELECT id, path FROM dir_entry_info_tbl ORDER BY id').fetchall()
        names = {'%08x' % u: n or l or o for u, n, l, o in db.execute('SELECT user_id, user_name, login_id, online_id FROM user_info_tbl')}
        titles = gtatitles.read(db)['titles']
    finally:
        db.close()
    candidates = []
    for entry_id, path in rows:
        parts = path.strip('/').split('/')
        if len(parts) > 2 and parts[-1] in titles and (lib / 'Saves' / parts[2] / parts[-1]).is_dir():
            candidates.append((entry_id, parts[2], parts[-1]))
    selected = sess / 'download-entry.txt'
    if selected.is_file():
        picked = selected.read_text('utf-8').strip()
        candidates = [c for c in candidates if str(c[0]) == picked]
    elif len(candidates) > 1:
        return                                  # several accounts or GTA VI copies without download-entry.txt: never guess
    if not candidates:
        return
    entry_id, owner, title = candidates[0]
    slots, skipped = [], []
    for f in sorted((lib / 'Saves' / owner / title).glob('sdimg_*')):
        top = sess / 'dec' / f.name
        if SLOT_RE.fullmatch(f.name) and (not top.is_dir() or extracting(top)):
            slots.append(waiting_slot(f.name))  # not decrypted yet (or cut short, 1.57.0): when it is opened (1.56.0)
            continue
        if SLOT_RE.fullmatch(f.name) and top.is_dir():
            why = 'damaged' if damaged(f.name, top) else 'empty' if empty_copy(f.name, top) else None
            if not why:
                try:
                    s = read_slot(f.name, top)
                except Exception:
                    why = 'layout'
            if why:                             # left out when it was downloaded, as job_download does
                skipped.append(skipped_slot(sess, f.name, why))
                continue
            orig = sess / 'orig' / f.name
            pending = encrypt_pending_path(sess, f.name).is_file()     # edits saved, encrypted at the send-back (1.56.0)
            s['modified'] = pending or orig.is_file() and orig.read_bytes() != f.read_bytes()   # the transfer library already holds an edited save
            s['recovered'] = (sess / 'before-recovery' / f.name).is_file()
            s['modified'] |= s['recovered']
            if s['modified']:                   # the page's CE-100028-1 warning, after a restart too
                made_from = sess / 'mod' / f.name
                s['cloudRisk'] = False if pending else cloud_risk(f, made_from if made_from.is_dir() else top)
            if s['modified']:                   # edits saved before a restart, and what they changed
                s['applied'], s['changes'] = saved_edits(sess, f.name)
                s['editedAt'] = saved_edit_date(sess, f.name)
            slots.append(s)
    if automatic and not any(not s.get('decrypt') for s in slots):
        return                                  # nothing decrypted: the Download step offers to decrypt it (_pending_decrypt)
    # 1.57.0: one the player picked from the list opens even with nothing decrypted yet (a download GarlicSaves couldn't
    # decrypt in an outage, listed since): its saves wait, and each is decrypted when it is opened, as after a download
    try:                                        # as job_download: a time param.sfo couldn't give, from the PS5's headers
        savetimes.fill_from_headers(slots + skipped, lib, entry_id)
    except Exception as exc:
        log('Could not read when the saves were written: %r' % exc)
    with LOCK:
        STATE.update(selectionId=secrets.token_hex(12), session=str(sess), user={'id': owner, 'name': names.get(owner.lower(), 'user')}, entryId=entry_id, title=title,
                     slots=slots, skipped=skipped, users=ps5_users(lib), readyToUpload=any(s['modified'] for s in slots),
                     fileCount=len(list((lib / 'Saves' / owner / title).glob('sdimg_*'))), reuseSummary=None,
                     titleCopy=title_copy(lib, title))
    if selected_session:
        remember_recovery(recovery)
    log('restored session ' + sess.name)
    return True


# The transfer code waits 30 s for each set of keys from the relay (derive_with_oracle in vendor/poc/dt_ppr_client.py),
# so a derivation that hasn't answered by then has failed it. How long the PS5 itself waits in that handshake isn't
# known, so these waits stay as they are.
KEY_WAIT = 30
KEY_RETRY_WAIT = 5                      # seconds before the one automatic second try when the key service was too slow
# GitHub #253: while Save Garage waits in GarlicSaves' queue (G.holds()), the transfer code of a download or a pairing
# waits up to KEY_HOLD seconds for each set of keys (DT_ORACLE_WAIT), and a download stops waiting at once when the PS5
# closes its connection meanwhile. How long a PS5 keeps its side of the handshake open isn't known, so each try is held
# at most this long; when the PS5 gave up, the download tries again by itself (QUEUE_RETRY_WAITS apart, the last one on
# and on, or once GarlicSaves' rate limit is over) for as long as the queue-wait setting allows. Each new try is one new
# key job at GarlicSaves (a new handshake has new values), so they are spaced out.
KEY_HOLD = 120
QUEUE_RETRY_WAITS = (5, 15, 30, 60)


def key_wait():
    """Seconds the transfer code waits for one set of keys: KEY_HOLD while waiting in GarlicSaves' queue (at most the
    queue-wait limit), else KEY_WAIT. The key relay's `wait`, so keys that come within it aren't called late."""
    if not G.holds():
        return KEY_WAIT
    return max(KEY_WAIT, min(KEY_HOLD, G.hold_limit()))


def oracle_env():
    """The transfer code's environment for its key wait (vendor/poc/dt_ppr_client.py oracle_wait): set only while
    waiting in GarlicSaves' queue, so the send-back's transfer code, which the PS5 drives, waits as before."""
    return {'DT_ORACLE_WAIT': str(int(key_wait()))} if G.holds() else {}
# ... and when GarlicSaves rate limited a key request: until its Retry-After is over (60 s when it gave none), at most 75 s
KEY_LIMIT_WAIT, KEY_LIMIT_MAX = garlic.RATE_WINDOW, 75
# A key request GarlicSaves refused ends the download with the code for its reason. A refused invalid request has none:
# the transfer code's own error gives the code then.
KEY_REFUSED = {'key_disabled': 'key_disabled', 'rate_limited': 'key_rate_limited'}
LIMIT_CODES = ('key_rate_limited', 'garlic_rate_limited')     # the error codes of a rate limit GarlicSaves announced


def download_try(opts):
    """Run the download worker once. Returns what it reported, with the last stage it reached."""
    p = spawn(['dl_worker', json.dumps(opts)], env=oracle_env())
    r = {'entries': [], 'users': [], 'nosave': False, 'err': None, 'files': 0, 'chosen': None, 'stage': None}

    def at(s, **kw):
        r['stage'] = s; stage(s, **kw)
    at('connecting')
    for line in p.stdout:
        line = line.rstrip()
        if line.startswith('[file] saved'):
            r['files'] += 1
            with LOCK:
                JOB['progress'] = {'files': r['files']}
            log('saved file %d' % r['files']); continue
        try:
            ev = json.loads(line)
        except ValueError:
            if line and not line.startswith(('[ddp]', 'host-', 'device-', 'system-', '[file]')):   # [file] paths hold the PS5 user ID
                log(line)
            continue
        t = ev.get('type')
        if t == 'powerRequired':
            at('need_power', needPower=True)
        elif t == 'status' and ev.get('step') == 3:
            at('reading_list', needPower=False)
        elif t == 'status' and ev.get('step') == 4:
            at('downloading', needPower=False)
        elif t == 'entries':
            r['entries'], r['users'] = ev['entries'], ev.get('users') or []
        elif t == 'accounts':                   # several PS5 accounts or GTA VI copies have a save: ask which, then tell the worker
            CHOICE['owner'] = CHOICE['title'] = None; CHOICE['event'].clear()
            at('choose_account', accounts=ev.get('accounts') or [])
            while not CHOICE['event'].wait(0.5):
                if p.poll() is not None:        # cancelled or the worker died
                    break
            if p.poll() is not None or not CHOICE['owner']:
                raise Fail('download_failed', 'cancelled while choosing the account')
            p.stdin.write(json.dumps({'owner': CHOICE['owner'], 'title': CHOICE['title']}) + '\n'); p.stdin.flush()
            at('downloading', accounts=None)
        elif t == 'reused':
            r.setdefault('reusedEntries', []).append(ev['entryId'])
            r.setdefault('reuseDates', {})[ev['entryId']] = ev.get('sourceDate')
        elif t == 'owner':
            r['chosen'], r['chosenTitle'] = ev.get('owner'), ev.get('title')
        elif t == 'nosave':
            r['nosave'] = True
        elif t == 'error':
            r['err'] = ev.get('message')
        elif t == 'log':
            msg = ev.get('message') or ''
            log('Encrypted channel: open' if msg.startswith('Encrypted channel:') else msg)    # not the PS5's address: details get shared in bug reports
    p.wait()
    return r


def queue_retry(tries, held, code, refused, detail):
    """GitHub #253: a download try before the power prompt ended because GarlicSaves' key service kept it waiting (code
    key_timeout or key_rate_limited) while Save Garage waits in GarlicSaves' queue. The seconds until the next try
    (QUEUE_RETRY_WAITS by try, or until GarlicSaves' rate limit is over), with the page's waiting state set; Fail
    key_queue_cap once the next try would come after the queue-wait limit, counted from `held` (a time.monotonic())."""
    if code == 'key_rate_limited' and refused is not None:
        wait = refused.limit_left(KEY_LIMIT_WAIT) or KEY_LIMIT_WAIT
    else:
        wait = QUEUE_RETRY_WAITS[min(tries, len(QUEUE_RETRY_WAITS)) - 1]
    limit = G.hold_limit()
    waited = time.monotonic() - held
    if waited + wait > limit:
        log('Stopped waiting in GarlicSaves\' queue after %d min (the queue-wait setting)' % max(1, round(waited / 60)))
        raise Fail('key_queue_cap', "%s; waited %d min in GarlicSaves' queue, the most Save Garage is set to wait"
                   % (detail, max(1, round(limit / 60))))
    log('GarlicSaves is very busy: still waiting in its queue (%d min %d s so far), trying again in %d s'
        % (waited // 60, waited % 60, math.ceil(wait)))
    with LOCK:
        JOB['queueWait'] = {'since': held, 'tries': tries}
    stage('key_queue_wait')
    return wait


def download_error(err, reached, late, refused=None):
    """The error code for a failed download try. A key request GarlicSaves refused decides it (refused: that derivation's
    reason, see KEY_REFUSED): the transfer code can't go on without those keys. The PS5's own refusal of the power request
    is console_rejected, whatever its name says (1.56.0: result 0x12 is AUTH_TIMEOUT, the PS5's wait for its button; the
    page names each result from the detail). The PS5 closing the connection while the power prompt is up is power_closed
    (1.56.0: "EOFError: connection closed after 0/24 bytes", lllsicxzerlll): it went into rest mode or turned off, so a
    try straight away can't reach it and none is made. Otherwise a timeout while the power prompt is up is the power
    button's; any other timeout is the key service's when a derivation of this try gave the transfer code no keys in time
    (late), else the PS5's, which didn't answer."""
    if refused in KEY_REFUSED:
        return KEY_REFUSED[refused]
    m = err.lower()
    if 'rejected' in m:
        return 'console_rejected'
    if reached == 'need_power' and (m.startswith(('eoferror', 'connectionreseterror', 'connectionabortederror', 'brokenpipeerror'))
                                    or 'connection closed' in m):
        return 'power_closed'
    if 'timed out' not in m and 'timeout' not in m:
        return 'download_failed'
    if reached == 'need_power':
        return 'power_timeout'
    return 'key_timeout' if late else 'console_timeout'


def pause(seconds):
    """Wait before the automatic second try, with the seconds left in job.wait for the page. True when Cancel ended it."""
    end = time.monotonic() + seconds
    try:
        while True:
            left = end - time.monotonic()
            if left <= 0:
                return False
            with LOCK:
                JOB['wait'] = math.ceil(left)
            if CANCEL.wait(min(1.0, left)):
                return True
    finally:
        with LOCK:
            JOB['wait'] = None


def chosen_entry(entries, owner, title):
    """The downloaded entry of the account and GTA VI copy the worker downloaded (issue #159: an account can have a save
    under two title IDs, and the first one isn't the one picked). Without a choice, only an unambiguous single entry."""
    if owner:
        found = [x for x in entries if x['owner'].lower() == owner.lower() and (not title or x['title'] == title)]
    else:
        found = list(entries)
    if len(found) != 1:
        raise Fail('download_failed', 'the chosen save is not in the download')
    return found[0]


def keep_originals(sess, imgs):
    """The download's backup, sess/orig: the files the PS5 sent, their hashes and sizes. Made whole in orig.part, then
    renamed (1.57.0): a download is listed and kept as a backup by its orig/ (kept_download), so a full drive must
    never leave one with half of a file in it."""
    part = sess / 'orig.part'
    if part.exists():
        shutil.rmtree(part)
    try:
        part.mkdir()
        for f in imgs:
            shutil.copyfile(f, part / f.name)
        (part / 'hashes.json').write_text(json.dumps({f.name: backup_digest(part / f.name) for f in imgs}), 'utf-8')
        (part / 'sizes.json').write_text(json.dumps({f.name: f.stat().st_size for f in imgs}), 'utf-8')
        part.rename(sess / 'orig')
    except BaseException:
        shutil.rmtree(part, ignore_errors=True)
        raise


def job_download(reuse=False):
    c = STATE['console']
    if not STATE['paired']:
        raise Fail('not_paired')
    if not backend_reachable():
        raise Fail(unreachable_code())
    need_room('a download')
    timestamp = time.time()
    while True:
        sess = (console_dir() / 'sessions') / time.strftime('%Y%m%d-%H%M%S', time.localtime(timestamp))
        try:
            sess.mkdir(parents=True)
            break
        except FileExistsError:
            timestamp += 1
    lib = sess / 'lib'
    lib.mkdir()
    keys = relay()
    line_reserve('download')                   # the Save Garage line (off by default): a transfer turn first
    opts = {'oracleHost': '127.0.0.1', 'oraclePort': keys.port, 'clientHost': c['host'], 'output': str(lib), 'interface': '',
            'hostId': c['hostId'], 'systemVersion': c['firmware'], 'hardware': 0, 'approvalPrefixPath': str(prefix_path()),
            'waitForSelection': True, 'reuseDownloads': reuse, 'titles': GTA_TITLES}
    tries = 0
    held = TURN.get('since') if TURN.get('p') is not None else None   # GitHub #253: when this download first waited in
    while True:                                 # GarlicSaves' queue, or in the Save Garage line (the line's wait counts)
        first = tries == 0
        tries += 1
        t0 = time.monotonic()
        r = download_try(opts)
        if not r['err']:
            break
        coded = tool_os_fail(r['err'])          # the worker's drive filled up, or the data folder refused it (1.57.0)
        if coded is not None:
            raise coded
        tried = keys.derivations.since(t0)
        late = [d for d in tried if d.late(key_wait())]
        for d in late:                          # the worker stopped waiting for these: say so in the details
            line = d.report_unanswered()
            if line:
                log(line)
        refused = why = None; detail = r['err']
        for d in tried:                         # a key request GarlicSaves refused: the detail says why, not the closed connection it led to
            w = d.reason()
            if w in KEY_REFUSED:
                refused, why, detail = d, w, d.summary()
                break
        code = download_error(r['err'], r['stage'], late, why)
        # before the power prompt with nothing downloaded yet, one more try: 5 s later when the key service was too slow,
        # once the rate limit is over when GarlicSaves limited the requests. While waiting in GarlicSaves' queue (#253):
        # more tries, spaced out, until the queue-wait limit (queue_retry).
        early = r['stage'] == 'connecting' and not (r['files'] or r['entries'])
        again = first and early
        if G.holds() and early and code in ('key_timeout', 'key_rate_limited'):
            held = t0 if held is None else held
            wait = queue_retry(tries, held, code, refused, detail)
        elif again and code == 'key_timeout':
            log('The key service was slow, trying again')
            stage('key_retry')
            wait = KEY_RETRY_WAIT
        elif again and code == 'key_rate_limited' and (refused.limit_left(KEY_LIMIT_WAIT) or 0) <= KEY_LIMIT_MAX:
            left = refused.limit_left(KEY_LIMIT_WAIT)      # a longer limit (GarlicSaves can ask for an hour) ends the job at once
            wait = min(KEY_LIMIT_WAIT if left is None else left, KEY_LIMIT_MAX)
            log('GarlicSaves is limiting this sign-in (its own per-sign-in limit), trying again in %d s' % math.ceil(wait))
            stage('key_rate_wait')
        else:
            raise Fail(code, detail)
        if pause(wait):
            raise Fail('cancelled' if held is not None else code, detail)
    entries, users, chosen = r['entries'], r['users'], r['chosen']
    if r['nosave'] or not entries:
        raise Fail('no_gta_save')
    e = chosen_entry(entries, chosen, r.get('chosenTitle')); owner = e['owner']
    uname = next((u['name'] for u in users if u['id'].lower() == owner.lower()), 'user')
    save_dir = lib / 'Saves' / owner / e['title']
    imgs = transfer_files(save_dir) if save_dir.is_dir() else []        # no folder: the PS5 sent no file of the save
    if not imgs:
        raise Fail('download_failed', 'no files')
    keep_originals(sess, imgs)
    (sess / 'download-entry.txt').write_text(str(e['id']), 'utf-8')
    try:
        if e['id'] not in r.get('reusedEntries', []):
            slotreuse.remember_download(sess, e['id'], owner, e['title'])
        else:
            (sess / 'reused-from.txt').write_text(r['reuseDates'][e['id']], 'ascii')
    except (OSError, ValueError, KeyError, sqlite3.Error):
        log('This download has no reusable metadata snapshot.')
    _decrypt_download(sess, lib, e['id'], owner, uname, e['title'], imgs,
                      reuse_source=r.get('reuseDates', {}).get(e['id']),
                      local_group=e['id'] in r.get('reusedEntries', []))


def choose_account(owner, title=None):
    """Called when the user picks a PS5 account, and the GTA VI copy (title ID) when it has saves under several, during
    a download; unblocks job_download. title may be left out only when the account has one copy in job.accounts."""
    with LOCK:
        if JOB['status'] != 'running' or JOB['stage'] != 'choose_account':
            raise Fail('bad_request')
        if title is not None and not isinstance(title, str):
            raise Fail('bad_request')
        found = [a for a in JOB['accounts'] or [] if str(a.get('id')).lower() == str(owner or '').lower()
                 and (title is None or a.get('title') == title)]
        if len(found) != 1:
            raise Fail('bad_request')
        CHOICE['owner'], CHOICE['title'] = str(found[0]['id']), found[0].get('title')
    CHOICE['event'].set()


def patch_edits(body):
    """The edits of a /api/patch body (or one item of /api/patch-many) in the form savedit.apply takes; ValueError for a
    malformed one."""
    if not isinstance(body, dict):
        raise ValueError('edits must be an object')
    edits = {'money': body.get('money', body.get('changes')) or [], 'ammo': body.get('ammo') or [], 'stats': body.get('stats') or []}
    if not all(isinstance(v, list) for v in edits.values()):
        raise ValueError('edits must be lists')
    if any(isinstance(c, dict) and not isinstance(c.get('stacks', False), bool) for c in edits['money']):
        raise ValueError('stacks must be true or false')    # the bank's opt-in to its extra 85,000 stacks
    if any(isinstance(c, dict) and not isinstance(c.get('repair', False), bool) for c in edits['money']):
        raise ValueError('repair must be true or false')    # the BuckMe limit fix (issue #19)
    if body.get('completion'):
        c = body['completion']
        if not isinstance(c, dict):
            raise ValueError('completion must be an object')
        edits['completion'] = {k: c[k] for k in savedit.COMPLETION_KEYS if c.get(k)}
    if body.get('guns'):
        if not isinstance(body['guns'], dict):
            raise ValueError('guns must be an object')
        edits['guns'] = body['guns']
    if body.get('items'):
        if not isinstance(body['items'], dict):
            raise ValueError('items must be an object')
        edits['items'] = body['items']
    if body.get('removeItems'):                 # take out the shop cosmetics that break the hair/make-up/tattoo shops (items.remove)
        if not isinstance(body['removeItems'], dict):
            raise ValueError('removeItems must be an object')
        edits['removeItems'] = body['removeItems']
    if body.get('gunGear'):                     # items taken out from under a gun, or a gun reset (gungear.py, GitHub #199)
        if not isinstance(body['gunGear'], dict):
            raise ValueError('gunGear must be an object')
        edits['gunGear'] = body['gunGear']
    if body.get('removeClothing'):              # take owned garments back out of the wardrobe (removeclothes.py, issue #129)
        if not isinstance(body['removeClothing'], dict):
            raise ValueError('removeClothing must be an object')
        edits['removeClothing'] = body['removeClothing']
    if body.get('slotsCleanup'):                # bank rows the game never uses, taken out (invslots.py, 1.57.1, experimental)
        if not isinstance(body['slotsCleanup'], dict):
            raise ValueError('slotsCleanup must be an object')
        edits['slotsCleanup'] = body['slotsCleanup']
    if body.get('fixVariants') is not None:     # owned weapon variants made equippable (weaponunlocks.py)
        if body['fixVariants'] is not True and body['fixVariants'] is not False:
            raise ValueError('fixVariants must be true or false')
        if body['fixVariants']:
            edits['fixVariants'] = True
    if body.get('consumables'):                 # the Ammo tab's consumables, to the most a character carries (consumables.py)
        if not isinstance(body['consumables'], dict):
            raise ValueError('consumables must be an object')
        edits['consumables'] = body['consumables']
    if body.get('missingAmmo'):                 # missing ordinary ammo types, at a full load (ammo.py, experimental)
        if not isinstance(body['missingAmmo'], dict):
            raise ValueError('missingAmmo must be an object')
        edits['missingAmmo'] = body['missingAmmo']
    if body.get('outfits'):                     # the Wardrobe's saved outfits, into empty outfit slots (outfits.py, experimental)
        if not isinstance(body['outfits'], dict):
            raise ValueError('outfits must be an object')
        edits['outfits'] = body['outfits']
    if body.get('outfitEditor'):                # the Custom Outfit Editor's saved-outfit slots (outfiteditor.py, experimental)
        if not isinstance(body['outfitEditor'], dict):
            raise ValueError('outfitEditor must be an object')
        edits['outfitEditor'] = body['outfitEditor']
    if body.get('equip'):                       # equip/unequip an item by hash (equip.py, experimental)
        if not isinstance(body['equip'], dict):
            raise ValueError('equip must be an object')
        edits['equip'] = body['equip']
    if body.get('fixInventory'):                # a character's inventory repaired (invrepair.py, experimental)
        if not isinstance(body['fixInventory'], dict):
            raise ValueError('fixInventory must be an object')
        edits['fixInventory'] = body['fixInventory']
    if body.get('storyHair'):                   # Lucia's story hairstyle and colour (storyhair.py)
        if not isinstance(body['storyHair'], dict):
            raise ValueError('storyHair must be an object')
        edits['storyHair'] = body['storyHair']
    if body.get('tattoos'):                     # the parlours' tattoos, added or taken off (tattoos.py, 1.55.0)
        if not isinstance(body['tattoos'], dict):
            raise ValueError('tattoos must be an object')
        edits['tattoos'] = body['tattoos']
    if body.get('barber'):                      # the Barber: hair, colours, beards, brows and lashes (barber.py, experimental)
        if not isinstance(body['barber'], dict):
            raise ValueError('barber must be an object')
        edits['barber'] = body['barber']
    if body.get('charLooks'):                   # Character looks: another character's face, hair and body (charlooks.py, experimental)
        if not isinstance(body['charLooks'], dict):
            raise ValueError('charLooks must be an object')
        edits['charLooks'] = body['charLooks']
    if body.get('nails'):                       # the nail salon: keep one manicure/pedicure, or take them off (nails.py, experimental)
        if not isinstance(body['nails'], dict):
            raise ValueError('nails must be an object')
        edits['nails'] = body['nails']
    if body.get('mmChar'):                      # Character glitches (mmchar.py, My Mods by expcodes, experimental)
        if not isinstance(body['mmChar'], dict):
            raise ValueError('mmChar must be an object')
        edits['mmChar'] = body['mmChar']
    if body.get('garage'):                      # the Garage section's cars and properties (garage.py)
        if not isinstance(body['garage'], dict):
            raise ValueError('garage must be an object')
        edits['garage'] = body['garage']
    if body.get('raw'):
        if not isinstance(body['raw'], list):
            raise ValueError('raw must be a list')
        edits['raw'] = body['raw']
    if body.get('world'):
        if not isinstance(body['world'], dict):
            raise ValueError('world must be an object')
        edits['world'] = {k: body['world'][k] for k in WORLD_KEYS if body['world'].get(k) is not None}
    return edits


# Saves encrypted at the same time at the send-back (encrypt_pending). Each encrypt waits in GarlicSaves' queue, so one
# after the other several saves waited for the queue once per save; two at a time they wait about half as long. The
# backup service still gets one request at a time (garlic.FailoverGarlic's gate). The saves are still imported, and their
# outcome decided, in order. (1.51.0 to 1.55: "Save edits to all saves" encrypted them; 1.56.0: the send-back does.)
ENCRYPT_AT_ONCE = 2


def job_patch_many(items):
    """Several saves' edits in one job (issue #27). A save whose edits change nothing is passed over. An Autosave that
    would get too big (save_autosave_too_big) is passed over too: the other saves are still saved (1.51.0: a manual
    save's edits copied to the Autosave by Copy to other saves stopped "Save edits to all saves" before the manual save
    was saved). Any other refusal stops the job there, and the saves before it stay saved. 1.56.0: the edits are applied
    and kept, and each save's checks run (patch_finish); the saves are encrypted once, when they are sent back
    (encrypt_pending).

    1.57.0 (autosavebig-157; rkebk23, Discord, 1.56.0 on PS5: "2382144 bytes, at most 2080000 (save 2 of 2)"): when
    another save was saved, an Autosave passed over for its size no longer fails the job. It ends done, ready to send,
    with the Autosave in JOB['skipped'] ({'file', 'code', 'detail', 'size', 'limit'}) and the saves saved in
    JOB['saved']: nothing was written for the Autosave, its edits stay a draft on the page, and it is sent as it was
    (unedited, or with the edits saved to it before). The job's log says which saves were saved, which were passed over
    and why (the page's Show details). With no other save saved, the job still ends with the Autosave's refusal."""
    if len(items) == 1:                          # one save: as Save edits does it
        return _patch_one_of_many(items)
    done, local, too_big, failure = [], False, None, None

    def where(e, n, slot_file):
        return Fail(e.code, (e.detail + ' ' if e.detail else '') + '(save %d of %d: %s)' % (n, len(items), slot_file),
                    e.part, e.field, slot_file, e.info)
    for n, (slot_file, edits) in enumerate(items, 1):
        stage('patching', slotFile=slot_file, slotIndex=n, slotCount=len(items))
        try:
            ready = patch_prepare(slot_file, edits)
            if ready is None:                    # kept on this computer (an encrypted-file session): saved already
                local = True
            else:
                patch_finish(ready)
        except Fail as e:
            if e.code == 'no_change':
                continue
            f = where(e, n, slot_file)
            if e.code == 'save_autosave_too_big':
                log('The Autosave would get too big, so its edits were not saved; the other saves go on.')
                too_big = f
                continue
            failure = f
            break
        done.append(slot_file)
    if local:
        xbox_sync()                              # Xbox cloud saves: the ones saved go into the download, once (1.53.0)
    if failure is not None:
        raise failure
    if too_big and not done:                     # slotCount stays: the page says the Autosave's part of several saves didn't fit
        stage('patching', slotFile=None, slotIndex=None)
        raise too_big
    if not done:
        raise Fail('no_change')
    if too_big:                                  # the others saved: done, the Autosave passed over (1.57.0)
        skipped = {'file': too_big.slot, 'code': too_big.code, 'detail': scrub(too_big.detail)[:300],
                   'size': too_big.info.get('size'), 'limit': too_big.info.get('limit', savedit.AUTOSAVE_MAX)}
        for f in done:
            log('Saved: %s' % f)
        log('Not saved: %s, %s (%s); its edits stay unsaved on the page, and it is sent without them'
            % (too_big.slot, too_big.code, too_big.detail))
        with LOCK:
            JOB.update(skipped=[skipped], saved=list(done))
    stage('ready_to_upload', slotFile=None, slotIndex=None, slotCount=None)


def _patch_one_of_many(items):
    """job_patch_many for one save: its edits applied and kept as Save edits does it."""
    (slot_file, edits), = items
    stage('patching', slotFile=slot_file, slotIndex=1, slotCount=1)
    try:
        ready = patch_prepare(slot_file, edits)
    except Fail as e:
        if e.code == 'no_change':
            raise Fail('no_change')
        raise Fail(e.code, (e.detail + ' ' if e.detail else '') + '(save 1 of 1: %s)' % slot_file, e.part, e.field, slot_file, e.info)
    if ready is None:
        xbox_sync()
    else:
        try:
            patch_finish(ready)
        except Fail as e:
            raise Fail(e.code, (e.detail + ' ' if e.detail else '') + '(save 1 of 1: %s)' % slot_file, e.part, e.field, slot_file, e.info)
    stage('ready_to_upload', slotFile=None, slotIndex=None, slotCount=None)


def job_patch(slot_file, edits):
    """edits: what savedit.apply takes (money, ammo, stats, guns, items, consumables, outfits, garage, completion, world, raw), always applied
    to the original slot. An Autosave whose memory.dat would pass savedit.AUTOSAVE_MAX is refused (save_autosave_too_big),
    whatever the edits are."""
    ready = patch_prepare(slot_file, edits)
    if ready is None:
        xbox_sync()                              # an Xbox cloud save's edits: into its download now (1.53.0)
        return
    patch_finish(ready)
    stage('ready_to_upload')


def patch_prepare(slot_file, edits):
    """A save's edits applied in its mod/ copy, ready to encrypt: {'slot', 'mod', 'edits', 'plog'}; None when the session
    keeps edits on this computer (an encrypted-file session: saved already, stage local_saved)."""
    sess = Path(STATE['session'])
    slot = slot_by_file(slot_file)
    if not slot:
        raise Fail('bad_slot')
    if (edits.get('completion') or {}).get('sidemissions') and not is_ps5_session():
        raise Fail('save_ps5_only', 'recording optional tasks is offered on PS5 saves only')
    need_room('saving the edits', EDIT_MIN_FREE)
    stage('patching')
    src = Path(slot['dir']) / slot['inner']
    try:
        data, plog = savedit.apply(src.read_bytes(), edits)
    except money.SaveError as e:                     # its detail, when it has one, names the item it was about; a
        # bad_request's names the part of the edit and the field (savedit.named), its part goes to the page too
        raise Fail('save_' + str(e), str(getattr(e, 'detail', '') or ''),
                   getattr(e, 'part', None), getattr(e, 'field', None))
    for x in plog:                                   # picks left out (a saved outfit no longer offered): in the job's log too
        if x.get('skippedPicks'):
            log('Skipped: %s' % x['label'])
        if x.get('what') == 'charlooks' and x.get('note'):   # a look written without its render cache (1.58.0, looksfix)
            log(str(x['note']))
    if not plog:
        raise Fail('no_change')
    if slot['file'] == savedit.AUTOSAVE_FILE and len(data) > savedit.AUTOSAVE_MAX:
        # the Autosave goes back into a fixed 2 MiB chives.dat; past this it may not fit a re-pack without compression
        raise Fail('save_autosave_too_big', '%d bytes, at most %d' % (len(data), savedit.AUTOSAVE_MAX), slot=slot['file'],
                   info={'size': len(data), 'limit': savedit.AUTOSAVE_MAX})
    if STATE.get('localEdit'):
        folder = sess / 'edited'
        folder.mkdir(exist_ok=True)
        tmp = folder / 'pending.tmp'
        # The editor can shrink a JSON section while preserving the old file length.
        # Export the meaningful bytes, then the zero bytes the game writes after them (money.jsav_padding; padding
        # only to 16 bytes left none when the JSON ended on a 16-byte boundary). The size guard above has measured
        # at least this much.
        data = money.repad(data)
        try:
            tmp.write_bytes(data)
            os.replace(tmp, folder / slot['inner'])
        except BaseException:                   # a full drive: the earlier edited file stays, never half of one
            tmp.unlink(missing_ok=True)
            raise
        with LOCK:
            slot.update(modified=True, applied=edits, changes=summarize(plog))
            enc_refresh()                       # an encrypted export made before this is out of date now
        stage('local_saved')
        return None
    mod = sess / 'mod' / Path(slot['dir']).name

    def fill(work):                              # the edited save in the copy, dated now, with the encrypt's checks
        (work / slot['inner']).write_bytes(data)
        when = date_edited(work, slot['file'])
        fresh_revision(work, slot['file'], when)
        prepare_encrypt(work, slot)
        return when
    # 1.57.0: made whole beside it (stage_folder), checks and all, and put in place with what the edits were only by
    # patch_finish (swap_in): a full drive or a check that fails leaves the earlier edits, their mark and the page's
    # list of changes as they were (issue #276)
    dated = stage_folder(slot['dir'], mod, fill)
    if slot['file'] == savedit.AUTOSAVE_FILE:            # 1.52.0: the one edit players lost; the page says it too
        log('This is the Autosave: start the game with Continue and load nothing else first, or the game autosaves over '
            'these edits. A manual save keeps them for sure.')
    return {'slot': slot, 'mod': mod, 'edits': edits, 'plog': plog, 'dated': dated}


def date_edited(mod, name):
    """1.52.0: an edited save sent back to the PS5 dated now (encsave.newer_chives on mod/chives.dat, the template whose
    header the encrypt copies: title, slot, time). Until 1.52.0 a send-back kept the time of the save it was made from, so
    the game took the edited save as older than any save it wrote after it: Continue loaded a newer, unedited save, and
    the game's next autosave went over an edited Autosave (presidentsdaughter, scaryie and others on 1.51.0: "changes
    aren't appearing", outfits and piercing removal). The encrypted-file export (encsave.build_workspace) and the
    VIctory export (platforms.newest) date an edited save the same way. Only the container's time and header checksum
    change; a chives.dat without a container that checks out is left as it is, and said in the log. Returns the new
    time, or None."""
    path = mod / 'chives.dat'
    try:
        out, when = encsave.newer_chives(path.read_bytes())
    except (OSError, encsave.EncSaveError) as e:
        log('Could not date the edited save %s now (%s); it keeps the time of the save it came from.'
            % (name, getattr(e, 'detail', None) or type(e).__name__))
        return None
    write_whole(path, out)
    log('Edited save %s dated %s, so the game lists it as the newest save.' % (name, savetimes.iso(when) or when))
    return when


def fresh_revision(mod, name, when):
    """1.58.0, Experimental, off unless SAVEGARAGE_FRESH_REVISION=1 (research cloudsize-158, GitHub #218 and #319): the
    edited save's param.sfo given a new SAVEDATA_REVISION, its PARAMS time when (date_edited's, else now) and its commit
    count one more, as a game save gives it (encsave.refresh_revision). Without it a send-back keeps the revision of the
    save it was made from with other contents, which may be why a PS Plus cloud copy made after it won't download back
    (CE-107174-0). Logged while it is on; nothing else changes. Returns refresh_revision's info, or None."""
    if not encsave.fresh_revision_on():
        return None
    try:
        info = encsave.refresh_revision(str(mod), when)
    except (OSError, encsave.EncSaveError) as e:
        log('Save revision of %s: kept as it was (%s).' % (name, getattr(e, 'detail', None) or type(e).__name__))
        return None
    log(encsave.revision_line(name, info))
    return info


ENCRYPT_PENDING = '.encrypt-pending'           # in a download's mod/: that save's edits wait to be encrypted (1.56.0)


def encrypt_pending_path(sess, name):
    """The mark of a save whose edited folder (mod/<file>) waits to be encrypted at the send-back (encrypt_pending)."""
    return sess / 'mod' / (name + ENCRYPT_PENDING)


def prepare_encrypt(mod, slot):
    """The checks and fixes an edited save's folder gets on this computer before it is encrypted, run as the edits are
    saved (1.56.0), so a folder the encrypt would refuse is said then and not at the send-back: room for the save packed
    (make_room) and its param.sfo declaring the image (normalize_allocation, which also checks the encrypt worker can
    rebuild it: encsave.check_cow, enc_cow_layout and enc_cow_size). This is before the Send back step says to delete
    the PS5 save. encrypt_slot does both again; a second time changes nothing. 1.57.0: run on the copy stage_folder
    makes, before it takes the earlier folder's place (issue #276)."""
    make_room(mod, slot['inner'], slot['file'])
    normalize_allocation(mod, slot['file'])


def saved_edit_files(sess, slot, edits, changes, edited_at):
    """What swap_in writes next to an edited save's folder: {path: text, or None for one to remove}."""
    mod = sess / 'mod'
    return {mod / (slot['file'] + SAVED_EDITS[0]): json.dumps(edits), mod / (slot['file'] + SAVED_EDITS[1]): json.dumps(changes),
            mod / (slot['file'] + SAVED_EDIT_DATE): edited_at or None}


def mark_encrypt(sess, slot):
    """Mark the save's edited folder as waiting to be encrypted at the send-back."""
    path = encrypt_pending_path(sess, slot['file'])
    path.parent.mkdir(exist_ok=True)
    write_whole(path, '1')


def patch_finish(ready):
    """Keep an edited save's edits and mark the save saved, its folder waiting to be encrypted when it is sent back
    (1.56.0: encrypt once, at send time; until then every Save edits encrypted the save there and then, a GarlicSaves job
    each time, however often the player saved while trying things out). The checks the encrypt needs ran on the folder
    patch_prepare staged (prepare_encrypt); 1.57.0: the folder, what the edits were and the mark go in together or not
    at all (swap_in, issue #276), and the page's list of changes follows only once they have."""
    sess, slot, edits = Path(STATE['session']), ready['slot'], ready['edits']
    changes = summarize(ready['plog'])
    edited_at = savetimes.iso(ready.get('dated'))
    swap_in(ready['mod'], saved_edit_files(sess, slot, edits, changes, edited_at), encrypt_pending_path(sess, slot['file']))
    with LOCK:
        slot['modified'] = True; slot['applied'] = edits; slot['changes'] = changes
        # the time the edited save now carries (date_edited), as the game's Load Game lists it: the Done screen names it
        slot['editedAt'] = edited_at
        slot['cloudRisk'] = False               # known once it is encrypted, at the send-back
        STATE['readyToUpload'] = True


LOCAL_PREVIOUS = {}
SAVED_AT = 'saved-at.txt'                       # in a decrypted-edits folder: when the PS5 wrote the save (open_decrypted)
SESSION_FIELDS = ('session', 'slots', 'user', 'users', 'title', 'fileCount', 'selectionId',
                  'entryId', 'readyToUpload', 'skipped', 'reuseSummary', 'platform', 'encrypted', 'titleCopy')


def open_decrypted(filename, data, subtitle='', platform=None, saved_at=None, encrypted=None, in_job=False, note_key=None):
    """Open a decrypted save on its own (localEdit). platform, for a save that came from another platform or with its
    container (docs/API.md, "Saves from other platforms"): {'info': what state.platform shows, 'container': the ASAV it
    came in or None, 'base': the profile zip it came from or None}; kept in the session's platform/ folder, so the
    edited save can go back the way it came. saved_at: when the PS5 wrote the save (savedAt), for one from a download
    on this computer; kept in saved-at.txt, so the list of saves edited here and opening one again have it too.
    encrypted: for a save opened from an encrypted PS5 image (docs/API.md, "Encrypted PS5 saves"), the folder that keeps
    what its export needs (enc_keep lays it out: the image, its whole decrypted folder and info.json); copied into the
    session's encrypted/ folder, and state.encrypted says what it is. in_job: called from the job that decrypted it, which
    is the job running then. note_key: the key of the save's own name and note (slotnotes.py) when the file is a save of
    a download, or a file edited here opened again, so its note follows it; else the file has a key of its own."""
    if not re.fullmatch(r'SARC[0-9]{4}|memory\.dat', filename):
        raise Fail('invalid_recovery_file')
    validate_recovery(data)
    opened = data
    if len(data) - len(data.rstrip(b'\0')) > 17:
        # more zero bytes after the JSON than the game writes (a GarlicSaves website decrypt): it goes on with the game's
        # own (money.repad); one the game wrote stays byte for byte as it is
        data = money.repad(data)
    name = 'sdimg_sce_sdmemory' if filename == 'memory.dat' else 'sdimg_SAVEDATA' + filename
    with LOCK:
        if (JOB['status'] == 'running' and not in_job) or STATE.get('localEdit'):
            raise Fail('busy')
        dest = DATA / 'decrypted-edits' / secrets.token_hex(12)
        folder = dest / 'dec' / name
        folder.mkdir(parents=True)
        (folder / filename).write_bytes(data)
        slotnotes.write_key_file(dest, note_key)
        slot = read_slot(name, folder, standalone=True)
        if subtitle:
            slot['subtitle'] = subtitle
        slot['savedAt'] = savetimes.checked(saved_at)
        if slot['savedAt']:
            try:
                (dest / SAVED_AT).write_text(slot['savedAt'], 'ascii')
            except OSError:                     # the list of edited saves goes without it
                pass
        public = platform_keep(dest, filename, opened, platform) if platform else None
        enc = None
        if encrypted is not None:
            shutil.copytree(encrypted, dest / ENC_DIR, ignore=shutil.ignore_patterns(*ENC_TRANSIENT))
            enc = enc_public(dest)
        LOCAL_PREVIOUS.update({key: STATE.get(key) for key in SESSION_FIELDS})
        STATE.update(localEdit=True, session=str(dest), slots=[slot], user=None, users=[], title=None, fileCount=1,
                     selectionId=secrets.token_hex(12), entryId=None, readyToUpload=False, skipped=[], reuseSummary=None,
                     platform=public, encrypted=enc, titleCopy=None)
        CACHE.clear()


def kept_download(path):
    """Whether path is a download kept on this computer: a session folder (YYYYMMDD-HHMMSS) with its original saves
    (orig/, copied as soon as the PS5 sent them, before any decrypt). 1.57.0: its decrypted copies (dec/) are no longer
    needed to list it. Until then a download GarlicSaves couldn't decrypt (the GarlicSaves outage of December 2026) had
    its original on disk but was left out of every list, so players thought their saves were gone."""
    try:
        return (re.fullmatch(r'[0-9]{8}-[0-9]{6}', path.name) is not None and not path.is_symlink() and path.is_dir()
                and (path / 'orig').is_dir())
    except OSError:
        return False


def has_decrypted(path):
    """Whether a download has a decrypted copy of any of its saves (dec/sdimg_*), so its saves open as files."""
    try:
        return any(p.is_dir() for p in (path / 'dec').glob('sdimg_*'))
    except OSError:
        return False


def offline_backups():
    """Every download on this computer, from every PS5 and whichever pairing made it: {"<console>/<date>": folder},
    read across all of DATA/consoles/<hostId>/sessions. Needs no PS5 chosen, so it lists them before pairing and after a
    restart too."""
    sessions = {}
    for path in (DATA / 'consoles').glob('*/sessions/*'):
        device = path.parent.parent.name
        if re.fullmatch(r'[0-9a-fA-F]{12}', device) and kept_download(path):
            sessions[device + '/' + path.name] = path
    return sessions


def console_names():
    """{hostId in capitals: the PS5's name} for each console folder with a console.json (remember_console), so the
    lists can say which PS5 a download came from."""
    names = {}
    for path in (DATA / 'consoles').glob('*/console.json'):
        try:
            name = json.loads(path.read_text('utf-8')).get('name')
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(name, str) and name.strip() and re.fullmatch(r'[0-9a-fA-F]{12}', path.parent.name):
            names[path.parent.name.upper()] = name.strip()[:64]
    return names


def remember_console(c):
    """Keep the chosen PS5's name next to its downloads (DATA/consoles/<hostId>/console.json): only adds or updates that
    small file, never moves or removes anything."""
    try:
        folder = DATA / 'consoles' / c['hostId']
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'console.json').write_text(json.dumps({'hostId': c['hostId'], 'name': c.get('name') or ''}), 'utf-8')
    except (OSError, KeyError, TypeError):
        pass


def saves_folder():
    """Where the downloads are kept: DATA/consoles (on the Windows desktop app LOCALAPPDATA\\SaveGarage\\consoles), or
    the data folder itself before the first download."""
    root = DATA / 'consoles'
    return root if root.is_dir() else DATA


def downloads_listing(exclude=None):
    """The downloads offline_backups() finds, for the page: their ids, the ones sent back, the ones not decrypted yet,
    the copies recovered into them and each console's name. exclude: a hostId whose downloads are left out (the chosen
    PS5's, which /api/local-history lists by date)."""
    backups = offline_backups()
    if exclude:
        backups = {k: v for k, v in backups.items() if k.split('/')[0].upper() != exclude.upper()}
    ordered = sorted(backups, key=lambda key: (key.split('/')[1], key), reverse=True)
    recoveries = [{'id': key + '/' + copy.name, 'date': key.split('/')[1], 'created': int(recovery_made(copy))}
                  for key in ordered for copy in recovery_copies(backups[key])]
    return {'backups': ordered, 'recoveries': recoveries,
            'sent': [key.split('/')[1] for key in ordered if (backups[key] / 'uploaded').exists()],
            'sentIds': [key for key in ordered if (backups[key] / 'uploaded').exists()],
            'notDecrypted': [key for key in ordered if not has_decrypted(backups[key])],
            'consoles': console_names()}


def kept_folder(item):
    """The folder POST /api/local-open-folder opens: none given, where every download is kept (saves_folder); 'open',
    the download open now; else a download or recovered copy the lists offer ("<date>" or "<date>/<copy>" of the chosen
    PS5, "<console>/<date>" or "<console>/<date>/<copy>" of any); 'data', the data folder itself (1.57.0: the disk_full
    and data_folder_denied cards). bad_slot for anything else."""
    if item is None or item == '':
        return saves_folder()
    if item == 'data':
        return DATA
    if not isinstance(item, str):
        raise Fail('bad_slot')
    if item == 'open':
        if not STATE.get('session') or STATE.get('localEdit'):
            raise Fail('no_session')
        return source_snapshot(Path(STATE['session']))
    found = None
    if STATE.get('console') and re.fullmatch(r'[0-9]{8}-[0-9]{6}', item):
        found = snapshot_history().get(item)
    elif STATE.get('console') and re.fullmatch(r'[0-9]{8}-[0-9]{6}/[0-9a-f]{24}', item):
        found = resolve_recovery(item, snapshot_history())
    elif re.fullmatch(r'[0-9a-fA-F]{12}/[0-9]{8}-[0-9]{6}(?:/[0-9a-f]{24})?', item):
        found = _resolve_offline_session(item)
    if found is None:
        raise Fail('bad_slot')
    return found


# A host app that shows folders its own way (Save Garage for Android and for iPhone share them): a function taking the path, set by the
# host after import. None: the computer's file manager, below.
SHELL_OPEN = None


def open_folder(path):
    """Show a folder in the computer's file manager (Explorer, Finder, the desktop's own). On Linux the packaged app's
    opener gets the library path the app was started with, as open_browser does. open_folder_failed, with the folder as
    the detail so the page can say where it is, when it can't."""
    path = str(path)
    try:
        if SHELL_OPEN is not None:
            SHELL_OPEN(path)
            return
        opener = getattr(os, 'startfile', None)
        if opener is not None:
            opener(path)
            return
        env = dict(os.environ)
        if sys.platform.startswith('linux') and FROZEN:
            orig = env.get('LD_LIBRARY_PATH_ORIG')
            if orig:
                env['LD_LIBRARY_PATH'] = orig
            else:
                env.pop('LD_LIBRARY_PATH', None)
        subprocess.run(['open', path] if MAC else ['xdg-open', path], check=True, timeout=30, env=env,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        raise Fail('open_folder_failed', path) from e


def _resolve_offline_recovery(key):
    if not isinstance(key, str) or not re.fullmatch(r'[0-9a-fA-F]{12}/[0-9]{8}-[0-9]{6}/[0-9a-f]{24}', key):
        return None
    device, date, rec_id = key.split('/')
    base = offline_backups().get(device + '/' + date)
    return next((p for p in recovery_copies(base) if p.name == rec_id), None) if base else None


def _resolve_offline_session(key):
    if not isinstance(key, str):
        return None
    return offline_backups().get(key) or _resolve_offline_recovery(key)


def backup_saves(session):
    """A download's decrypted story saves: {file name (SARC0001, memory.dat): {'title', 'savedAt'}}, savedAt as
    job_download gives it (the save's param.sfo, else the download's headers), or None."""
    saves = {}
    for folder in sorted((session / 'dec').glob('sdimg_*')):
        if not re.fullmatch(r'sdimg_(?:SAVEDATASARC[0-9]{4}|sce_sdmemory)', folder.name):
            continue
        name = inner_name(folder.name)
        if not (folder / name).is_file():
            continue
        try:
            sfo = sfo_fields(folder / 'sce_sys/param.sfo')
        except (OSError, ValueError, IndexError, struct.error):
            sfo = {}
        title = sfo.get('SUBTITLE', '')
        saves[name] = {'file': folder.name, 'title': title if isinstance(title, str) else '',
                       'savedAt': savetimes.from_params(sfo.get('PARAMS'))}
    try:
        savetimes.fill_from_headers(list(saves.values()), session / 'lib', (session / 'download-entry.txt').read_text('utf-8').strip())
    except (OSError, ValueError):                # a download from before 1.37.0 names no entry: param.sfo's time only
        pass
    return {name: {'title': s['title'], 'savedAt': s['savedAt']} for name, s in saves.items()}


def backup_slots(session):
    """A download's decrypted story saves: {file name: mission title}."""
    return {name: s['title'] for name, s in backup_saves(session).items()}


def local_edit_files():
    """The files edited on their own: {'id', 'name', 'modified', 'platform', 'savedAt', 'encrypted'}, platform being where
    a save opened from another platform came from (its platform/info.json), else None, savedAt when the PS5 wrote the
    save it was opened from (its saved-at.txt), else None, and encrypted whether it was opened from an encrypted PS5
    image, so it can be exported encrypted again (its encrypted/info.json). noteKey and note: the save's own name and
    note (slotnotes.py, 1.58.0)."""
    entries = []
    for f in (DATA / 'decrypted-edits').glob('*/edited/*'):
        if re.fullmatch(r'SARC[0-9]{4}|memory\.dat', f.name) and re.fullmatch('[0-9a-f]{24}', f.parents[1].name):
            try:
                source = json.loads((f.parents[1] / 'platform' / 'info.json').read_text('utf-8')).get('source')
            except (OSError, ValueError, AttributeError):
                source = None
            try:
                saved = savetimes.checked((f.parents[1] / SAVED_AT).read_text('ascii').strip())
            except (OSError, ValueError):
                saved = None
            key = file_note_key(f.parents[1], f.name)
            entries.append({'id': f.parents[1].name, 'name': f.name, 'modified': int(f.stat().st_mtime),
                            'platform': source if source in ('ps5', 'xbox', 'victory', 'whiplash', 'pcport') else None, 'savedAt': saved,
                            'encrypted': (f.parents[1] / ENC_DIR / 'info.json').is_file(),
                            'noteKey': key, 'note': note_store().get(key)})      # 1.58.0 (#306): its own name and note
    return sorted(entries, key=lambda e: e['modified'], reverse=True)


def close_decrypted(selection):
    with LOCK:
        if JOB['status'] == 'running':
            raise Fail('busy')
        if not STATE.get('localEdit') or selection != STATE['selectionId']:
            raise Fail('selection_changed')
        if STATE.get('xboxCloudSession'):
            xbox_cloud().leave_editor()
            return
        STATE.update(LOCAL_PREVIOUS, localEdit=False)
        LOCAL_PREVIOUS.clear()
        STATE['selectionId'] = secrets.token_hex(12)
        CACHE.clear()


def _clear_session_fields(target):
    target.update(session=None, slots=[], skipped=[], readyToUpload=False, user=None, entryId=None,
                  title=None, fileCount=0, reuseSummary=None, selectionId=secrets.token_hex(12), titleCopy=None)


def _inside(target, root):
    """Whether the folder target is safe to delete as something kept under root (DATA's decrypted-edits or consoles):
    neither it nor any folder between it and root is a symlink (or a Windows junction), and it resolves to a folder
    strictly inside root. A link planted anywhere on that path would otherwise send shutil.rmtree outside the data."""
    try:
        rel = target.relative_to(root)
        p = root
        for part in rel.parts:
            p = p / part
            if p.is_symlink() or (hasattr(p, 'is_junction') and p.is_junction()):
                return False
        real, top = target.resolve(), root.resolve()
        return real != top and real.is_relative_to(top) and real.is_dir()
    except (OSError, ValueError):
        return False


def delete_local_item(kind, item_id):
    """POST /api/local-delete (pull request #88, NexusRisen; loopback only, as every /api/local- path is): delete from
    this computer a file edited on its own ('edited', its 24-hex id), a download ('download': "<date>" with a PS5
    chosen, "<console>/<date>" before one is) with its backups and the recovered copies in it, or one recovered copy
    ('recovery': "<date>/<copy>", or "<console>/<date>/<copy>"). The id must name an entry the lists offer
    (local_edit_files, snapshot_history, offline_backups, recovery_copies: fixed-pattern names, symlinks left out),
    and the folder must be inside DATA with no link on the way (_inside); else bad_slot. busy while a job runs. What
    was open from it is closed first (the state, the copy a file opened on its own returns to, active-recovery.txt).
    delete_failed when the folder can't be removed (a file in use on Windows): what was removed by then stays removed."""
    if kind not in ('edited', 'download', 'recovery') or not isinstance(item_id, str):
        raise Fail('bad_slot')
    with LOCK:
        if JOB['status'] == 'running':
            raise Fail('busy')
        device_dir = None
        if kind == 'edited':
            if not re.fullmatch(r'[0-9a-f]{24}', item_id) or not any(e['id'] == item_id for e in local_edit_files()):
                raise Fail('bad_slot')
            root = (DATA / 'decrypted-edits').resolve()
            target = DATA / 'decrypted-edits' / item_id
            if target.is_symlink() or not target.is_dir() or target.resolve().parent != root:
                raise Fail('bad_slot')
            if not _inside(target, DATA / ('decrypted-edits' if kind == 'edited' else 'consoles')):
                raise Fail('bad_slot')
            target_res = target.resolve()
            if STATE.get('localEdit') and STATE.get('session') and Path(STATE['session']).resolve() == target_res:
                STATE.update(LOCAL_PREVIOUS, localEdit=False)
                LOCAL_PREVIOUS.clear()
                STATE['selectionId'] = secrets.token_hex(12)
                CACHE.clear()
        elif kind == 'download':
            target = None
            if STATE.get('console') and re.fullmatch(r'[0-9]{8}-[0-9]{6}', item_id):
                target = snapshot_history().get(item_id)
                device_dir = console_dir()
            elif re.fullmatch(r'[0-9a-fA-F]{12}/[0-9]{8}-[0-9]{6}', item_id):
                target = offline_backups().get(item_id)
                device_dir = target.parent.parent if target else None
            if target is None or target.is_symlink() or target.resolve().parent != (device_dir / 'sessions').resolve():
                raise Fail('bad_slot')
            if not _inside(target, DATA / ('decrypted-edits' if kind == 'edited' else 'consoles')):
                raise Fail('bad_slot')
            target_res = target.resolve()
            if not STATE.get('localEdit') and STATE.get('session') and source_snapshot(Path(STATE['session'])).resolve() == target_res:
                _clear_session_fields(STATE)
                JOB.update(id=JOB['id'] + 1, kind=None, stage=None, status='idle', progress=None,
                           error=None, hint=None, log=[], needPower=False, accounts=None, wait=None)
                CACHE.clear()
            elif STATE.get('localEdit') and LOCAL_PREVIOUS.get('session') and source_snapshot(Path(LOCAL_PREVIOUS['session'])).resolve() == target_res:
                _clear_session_fields(LOCAL_PREVIOUS)
            ptr = device_dir / 'active-recovery.txt'
            try:
                if ptr.is_file() and ptr.read_text('ascii').strip().startswith(target.name + '/'):
                    ptr.unlink(missing_ok=True)
            except (OSError, UnicodeError):
                pass
        else:
            target = None
            if STATE.get('console') and re.fullmatch(r'[0-9]{8}-[0-9]{6}/[0-9a-f]{24}', item_id):
                target = resolve_recovery(item_id, snapshot_history())
                device_dir = console_dir()
            elif re.fullmatch(r'[0-9a-fA-F]{12}/[0-9]{8}-[0-9]{6}/[0-9a-f]{24}', item_id):
                target = _resolve_offline_recovery(item_id)
                device_dir = source_snapshot(target).parent.parent if target else None
            if target is None or target.is_symlink() or target.resolve().parent != (source_snapshot(target) / 'recoveries').resolve():
                raise Fail('bad_slot')
            if not _inside(target, DATA / ('decrypted-edits' if kind == 'edited' else 'consoles')):
                raise Fail('bad_slot')
            target_res = target.resolve()
            if not STATE.get('localEdit') and STATE.get('session') and Path(STATE['session']).resolve() == target_res:
                _clear_session_fields(STATE)
                JOB.update(id=JOB['id'] + 1, kind=None, stage=None, status='idle', progress=None,
                           error=None, hint=None, log=[], needPower=False, accounts=None, wait=None)
                CACHE.clear()
            elif STATE.get('localEdit') and LOCAL_PREVIOUS.get('session') and Path(LOCAL_PREVIOUS['session']).resolve() == target_res:
                _clear_session_fields(LOCAL_PREVIOUS)
            ptr = device_dir / 'active-recovery.txt'
            try:
                if ptr.is_file() and ptr.read_text('ascii').strip() == recovery_key(target):
                    ptr.unlink(missing_ok=True)
            except (OSError, UnicodeError):
                pass
        try:
            shutil.rmtree(target)
        except OSError as exc:
            raise Fail('delete_failed', str(exc)) from exc


def local_result(slot):
    output = Path(STATE['session']) / 'edited' / slot['inner']
    return output if output.exists() else Path(slot['dir']) / slot['inner']


def make_room(mod, inner, name=None):
    """mod/chives.dat with room for the edited save mod/<inner> packed (encsave.roomy_chives), so GarlicSaves packs it
    compressed, as the game does, rather than three times as big (an edited save then won't come back from PS Plus cloud
    storage, CE-100028-1). Done before the slot cache is asked, so its key covers the room. Anything unreadable leaves
    chives.dat as it is."""
    path = mod / 'chives.dat'
    try:
        chives, jsav = path.read_bytes(), (mod / inner).read_bytes()
        out, before, after = encsave.roomy_chives(chives, jsav, inner)
    except (OSError, ValueError, struct.error, xboxsave.XboxSaveError):
        return
    if out != chives:
        write_whole(path, out)
        log('Re-pack room: the save file of %s goes from %d to %d bytes.' % (name or mod.name, before, after))


def image_size_note(sess, name, out):
    """Log it when the encrypted image isn't the size of the one downloaded: that size is what the save's param.sfo
    declares (SAVEDATA_BLOCKS + SYSTEM_BLOCKS, 64 KiB each), and GarlicSaves has given back bigger ones (pull request
    #87). Nothing is refused here; the line is for support and the PS Plus cloud test (gta-main-50)."""
    try:
        want, got = (source_snapshot(sess) / 'orig' / name).stat().st_size, out.stat().st_size
    except OSError:
        return
    if got != want:
        log('Encrypted image size: %s is %d bytes, the downloaded image and its param.sfo say %d.' % (name, got, want))


def resign_allocation_check(top, probe):
    """The one re-signed copy decrypted again (top), against what its param.sfo declares (encsave.check_allocation). A
    re-sign can't change param.sfo, so a mismatch is only logged (the copy loads as the original did); the other copies
    are not decrypted, so they stay unchecked. Fail for a geometry that contradicts itself (enc_bad_layout)."""
    try:
        report = encsave.check_allocation(str(top))
    except encsave.EncSaveError as e:
        log('Image allocation of %s: refused (%s).' % (probe.name, e.detail))
        raise Fail(e.code, e.detail)
    log(encsave.allocation_line(probe.name, report))
    if report['status'] in ('ok', 'repair', 'mismatch'):
        declared = (report['savedata'] + report['system']) * encsave.PFS_BLOCK
        if probe.stat().st_size != declared:
            log('Image allocation of %s: the re-signed copy is %d bytes, its param.sfo declares %d; a PS Plus cloud copy '
                'of it may not download back (CE-100028-1).' % (probe.name, probe.stat().st_size, declared))


def normalize_allocation(mod, name):
    """mod's param.sfo made to declare the image it becomes when the mismatch is the known one (encsave.
    normalize_allocation, someasshole's CE-100028-1 finding): SAVEDATA_BLOCKS + SYSTEM_BLOCKS blocks of 64 KiB, the size
    chives.json gives the image. Done on the copy that is encrypted, before the slot cache is asked, so its key covers
    it. Any other mismatch is left as it is and only logged; Fail('enc_bad_layout') for a geometry that contradicts
    itself. Returns the report for allocation_warning."""
    try:
        report = encsave.normalize_allocation(str(mod))
    except encsave.EncSaveError as e:
        log('Image allocation of %s: refused (%s).' % (name, e.detail))
        raise Fail(e.code, e.detail)
    except (OSError, ValueError) as e:
        raise os_fail(e) or Fail('enc_bad_layout', '%s: %s' % (name, type(e).__name__))
    log(encsave.allocation_line(name, report))
    return report


def allocation_warning(path, report, name=None):
    """encsave.check_allocation_result for the encrypted image at path: None when it is the size its param.sfo declares
    (or the folder was unchecked), else the warning, logged when name is given. Fail('enc_bad_result') for an image that
    contradicts itself."""
    try:
        warning = encsave.check_allocation_result(str(path), report)
    except encsave.EncSaveError as e:
        if name:
            log('Image allocation of %s: the encrypted image is refused (%s).' % (name, e.detail))
        raise Fail(e.code, e.detail)
    if warning and name:
        log('Image allocation of %s: %s; sent as it is, but a PS Plus cloud copy of it may not download back '
            '(CE-100028-1).' % (name, warning))
    return warning


def cloud_risk(image, folder):
    """Whether the encrypted image (a send-back's) is not the size the param.sfo of the folder it was made from (its mod/
    copy, else dec/) declares: state.slots[].cloudRisk, for the page's warning after a restart too. False when it
    can't be told."""
    try:
        report = encsave.check_allocation(str(folder))
        return bool(encsave.check_allocation_result(str(image), report)) if report['status'] != 'repair' else False
    except (encsave.EncSaveError, OSError, ValueError):
        return False


def encrypt_and_import(sess, slot, mod):
    """Encrypt an edited save's folder (or reuse its cached image) and import it into the transfer; the image's path."""
    return import_slot(sess, slot, encrypt_slot(sess, slot, mod))


def crypto_kw(key, op, check=None, progress=True):
    """What a save job on W takes for the page (state.job.crypto[key]: which service is working on it, its place in
    GarlicSaves' queue or its ETA when GarlicSaves gives them, and since when) and, with GarlicSaves' backup, the check
    each service's result must pass before it is used (garlic.FailoverGarlic). progress False: the check only, nothing
    in the job's state (a decrypt in the background, request_decrypt)."""
    since = time.time()
    if not progress:
        fn = getattr(getattr(W, op, None), '__func__', None)
        own = isinstance(W, garlic.FailoverGarlic) and fn is getattr(garlic.FailoverGarlic, op)
        return {'check': check} if own and check is not None else {}

    def tell(info):
        service = info.get('service') or 'garlic'
        fb = getattr(_garlic_side(), 'fallback', None)   # the save-crypto fallback (own console, backup, or the chain)
        if OWN is not None and service in ('backup', 'both') and fb is OWN:
            service = {'backup': 'worker', 'both': 'bothWorker'}[service]     # the user's own PS5 is GarlicSaves' fallback
        with LOCK:
            if JOB.get('status') != 'running':
                return
            # when a fallback worked (service 'backup' or 'both'), name which off-device one, so the page can say it was
            # a community console in the pool and not the maintainer backup (state.job.crypto[key].by). The chain's
            # SERVICE is the member that worked; the own console isn't off-device (it was remapped to 'worker' above).
            by = getattr(fb, 'SERVICE', None) if service in ('backup', 'both') else None
            JOB.setdefault('crypto', {})[key] = {
                'op': op, 'service': service, 'by': by, 'status': info.get('status'),
                'position': info.get('position'), 'eta': info.get('eta'), 'since': since}
    kw = {}
    fn = getattr(getattr(W, op, None), '__func__', None)     # only W's own job methods take these (not a stand-in)
    if isinstance(W, garlic.FailoverGarlic) and fn is getattr(garlic.FailoverGarlic, op):
        kw['on_progress'] = tell
        if check is not None:
            kw['check'] = check
    elif isinstance(W, garlic.Garlic) and fn is getattr(garlic.Garlic, op):
        kw['on_progress'] = lambda info: tell(dict(info, service='garlic'))
    tell({'service': 'garlic', 'status': 'sending'})
    return kw


def crypto_end(key):
    with LOCK:
        (JOB.get('crypto') or {}).pop(key, None)


def encrypt_slot(sess, slot, mod, announce=True):
    """An edited save's folder -> its encrypted image, or the cached one when the same folder was encrypted for the same
    account before (slotreuse). {'path', 'reused', 'alloc', 'cache', 'mod'} for import_slot. announce: set the job's
    stage to encrypting (not while job_patch_many applies the next saves' edits meanwhile)."""
    make_room(mod, slot['inner'])

    alloc = normalize_allocation(mod, slot['file'])
    cache = slotreuse.scope(console_dir(), STATE['user']['id'], STATE['title'], slot['file'])
    try:
        saved = slotreuse.cached_image(cache, mod, slot['account'])
    except (OSError, ValueError):
        saved = None
    if saved:
        try:
            stale = allocation_warning(saved, alloc)
        except Fail:
            stale = True
        if stale:
            log('The packaged slot cached for %s is not the size its param.sfo declares; encrypting it again.' % slot['file'])
            saved = None
    if saved:
        slot['cloudRisk'] = False
        return {'path': Path(saved), 'reused': True, 'alloc': alloc, 'cache': cache, 'mod': mod}
    (sess / 'mod').mkdir(exist_ok=True)
    z = sess / 'mod' / (slot['file'] + '.zip')
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for root, ds, fs in os.walk(mod):
            ds.sort()
            for f in sorted(fs):
                fp = Path(root) / f
                zf.write(fp, fp.relative_to(mod.parent).as_posix())
    if announce:
        stage('encrypting')
    enc = sess / 'enc'; enc.mkdir(exist_ok=True)
    many = (JOB.get('slotCount') or 1) > 1
    try:
        out = W.encrypt(str(z), slot['account'], str(enc / slot['file']),
                        on_status=lambda s: log('encrypt%s: %s' % (' ' + slot['file'] if many else '', s)),
                        **crypto_kw(slot['file'], 'encrypt', check=lambda p: allocation_warning(p, alloc)))
    finally:
        crypto_end(slot['file'])
    image_size_note(sess, slot['file'], Path(out))
    slot['cloudRisk'] = bool(allocation_warning(out, alloc, slot['file']))
    return {'path': Path(out), 'reused': False, 'alloc': alloc, 'cache': cache, 'mod': mod}


def import_slot(sess, slot, enc):
    """Import encrypt_slot's image into the transfer (and remember a new one in the slot cache); its path."""
    stage('importing')
    run_tool(['poc.dt_local_saves', 'import', str(sess / 'lib'), str(STATE['entryId']), slot['file'], str(enc['path'])])
    if enc['reused']:
        log('Reused packaged slot ' + slot['file'])
        return enc['path']
    try:
        slotreuse.remember_pair(enc['cache'], enc['path'], enc['mod'], slot['account'])
    except (OSError, ValueError):
        log('Could not cache the packaged slot.')
    return enc['path']


def pending_encrypts(sess):
    """The saves of the open download whose saved edits wait to be encrypted (mark_encrypt), in file order."""
    return [s for s in ready_slots() if encrypt_pending_path(sess, s['file']).is_file()]


def encrypt_pending(sess):
    """1.56.0: encrypt once, at the send-back. Every save whose edits were saved since it was last encrypted (patch_finish,
    job_repack and job_recover mark it) is encrypted from its edited folder, or its cached image is used when the same
    folder was encrypted for the same account before (slotreuse), and imported into the transfer, as the send-back
    starts. ENCRYPT_AT_ONCE encrypts at a time; the saves are imported in order, and each one's mark goes as it is
    imported, so a send-back tried again after a failure doesn't encrypt those again. The first failure ends the job
    there, naming the save: the saves after it are not imported, and no new encrypt starts. A recovered save's image
    must be at most the bigger of its downloaded image and MAX_RECOVERY (recovery_import_failed), as job_recover checked
    until 1.56.0. Returns how many saves were encrypted."""
    todo = pending_encrypts(sess)
    if not todo:
        return 0
    results = [None] * len(todo)
    ended = [threading.Event() for _ in todo]
    at, lock = {'next': 0, 'stop': False}, threading.Lock()

    def worker():
        while True:
            with lock:
                if at['stop'] or at['next'] >= len(todo):
                    return
                i = at['next']
                at['next'] += 1
            try:
                slot = todo[i]
                results[i] = ('ok', encrypt_slot(sess, slot, sess / 'mod' / Path(slot['dir']).name, announce=False))
            except BaseException as e:          # noqa: B036 - raised in the job's own thread below
                results[i] = ('err', e)
                with lock:
                    at['stop'] = True           # no new encrypt starts after one failed
            finally:
                ended[i].set()

    def step(name, i):
        kw = {'slotFile': todo[i]['file']}
        if len(todo) > 1:
            kw.update(slotIndex=i + 1, slotCount=len(todo))
        stage(name, **kw)
    step('encrypting', 0)
    threads = [threading.Thread(target=worker, daemon=True) for _ in range(min(ENCRYPT_AT_ONCE, len(todo)))]
    for t in threads:
        t.start()
    try:
        for i, slot in enumerate(todo):
            while not ended[i].wait(0.2):
                if not any(t.is_alive() for t in threads):
                    break
            kind, val = results[i] or ('err', None)
            if kind == 'err':
                if isinstance(val, Fail):
                    raise Fail(val.code, (val.detail + ' ' if val.detail else '') + '(%s)' % slot['file'],
                               val.part, val.field, slot['file'])
                raise val if val is not None else Fail('internal', 'the encrypt of %s did not run' % slot['file'])
            step('importing', i)
            if slot.get('recovered'):
                most = max((sess / 'orig' / slot['file']).stat().st_size, MAX_RECOVERY)
                size = Path(val['path']).stat().st_size
                if not 0 < size <= most:
                    log('recovery import rejected: encrypted image size %d out of range (max %d)' % (size, most))
                    raise Fail('recovery_import_failed')
            import_slot(sess, slot, val)
            encrypt_pending_path(sess, slot['file']).unlink(missing_ok=True)
            if i + 1 < len(todo):
                step('encrypting', i + 1)
    finally:
        with lock:
            at['stop'] = True
        for t in threads:                       # an encrypt still running ends (or is cancelled) before the job does
            t.join()
    return len(todo)


# ---------------- Check my saves for cloud problems (engine/cloudcheck.py, 1.51.0) ----------------
REPACK_LABEL = 'Re-packed for PS Plus cloud'


def cloud_check():
    """What an older send-back left in the saves of the open download (cloudcheck.check), for the page. Fail('no_slot')
    without a download from a PS5 (a file opened on its own has no image to check)."""
    if not STATE.get('session') or STATE.get('localEdit') or not STATE.get('slots'):
        raise Fail('no_slot')
    sess = Path(STATE['session'])
    title = sess / 'lib' / 'Saves' / str((STATE.get('user') or {}).get('id', '')) / str(STATE.get('title') or '')
    slots = [(s['file'], s['dir'], bool(s.get('modified'))) for s in ready_slots()]   # not a save still to decrypt
    import cloudcheck
    report = cloudcheck.public(cloudcheck.check(slots, str(source_snapshot(sess) / 'orig'), str(title)))
    for row in report['slots']:                 # a re-pack or a send-back of this session that came back the wrong size
        s = slot_by_file(row['file'])
        if row['repacked'] and s and s.get('cloudRisk'):
            row['problems'].append('allocation_mismatch')
            row['unfixable'].append('allocation_mismatch')
            row['flagged'] = True
    report['flagged'] = sum(r['flagged'] for r in report['slots'])
    report['waiting'] = len(STATE['slots']) - len(slots)    # not decrypted yet, so not checked (1.56.0)
    return report


# ---------------- Earlier clothing edits that aren't on the PS5 (engine/wardrobecheck.py, 1.52.0) ----------------
def earlier_wardrobe_edit(sess, uid):
    """The newest clothing edit saved in a download of this PS5 before sess, for the same account: {'file', 'download',
    'garments'} (wardrobecheck.check's earlier), or None. A download's recovery copies count as that download."""
    import wardrobecheck
    for name, path in sorted(snapshot_history().items(), reverse=True):
        if name >= sess.name or (uid and not (path / 'lib' / 'Saves' / uid).is_dir()):
            continue
        found = []
        for root in [path] + sorted(recovery_copies(path), key=recovery_made):
            mod = root / 'mod'
            for f in (sorted(mod.glob('*' + SAVED_EDITS[0])) if mod.is_dir() and not mod.is_symlink() else []):
                image = f.name[:-len(SAVED_EDITS[0])]
                edits, _ = saved_edits(root, image)
                if wardrobecheck.total(wardrobecheck.added(edits)) < wardrobecheck.MIN_GARMENTS:
                    continue
                before = _jsav_in(root / 'dec' / image) or _jsav_in(path / 'dec' / image)
                g = wardrobecheck.given(edits, before, _jsav_in(mod / image))
                if wardrobecheck.total(g) >= wardrobecheck.MIN_GARMENTS:
                    found.append((f.stat().st_mtime, image, g))
        if found:
            _, file, g = max(found, key=lambda x: x[0])
            return {'file': file, 'download': name, 'garments': g}
    return None


def _jsav_in(folder):
    """The story save file (JSAV) directly in a save's folder, as bytes, or None."""
    try:
        for f in sorted(folder.iterdir()):
            if f.is_file() and not f.is_symlink():
                with f.open('rb') as fh:
                    if fh.read(4) == b'JSAV':
                        return f.read_bytes()
    except OSError:
        pass
    return None


def wardrobe_check():
    """Whether the clothes an earlier edit added are in the saves of the open download (wardrobecheck.check), for the
    page; worked out once a download. Fail('no_slot') without a download from a PS5."""
    if not STATE.get('session') or STATE.get('localEdit') or not STATE.get('slots') or not STATE.get('console'):
        raise Fail('no_slot')
    import wardrobecheck
    sess = source_snapshot(Path(STATE['session']))
    slots = ready_slots()
    key = ('wardrobe-check', str(sess), STATE.get('selectionId'), len(slots))     # again as saves are decrypted (1.56.0)
    if key not in CACHE:
        uid = str((STATE.get('user') or {}).get('id', '') or '')
        earlier = earlier_wardrobe_edit(sess, uid)
        saves = [(s['file'], (lambda s=s: slot_bytes(s))) for s in slots] if earlier else []
        CACHE[key] = wardrobecheck.check(earlier, saves, incomplete=bool(STATE.get('skipped')) or len(slots) < len(STATE['slots']))
    return CACHE[key]


def job_repack(files, selection):
    """Re-pack the saves named in files for PS Plus cloud (cloudcheck): each one re-encrypted from its own decrypted
    folder with the save file as it is, through the send-back's own steps (room for the save packed, 1.49.0; param.sfo
    declaring the image, 1.50.0), then ready to send back like an edit; since 1.56.0 the encrypt itself runs at the
    send-back, as for an edit (encrypt_pending). Only a slot the check flags
    and can fix is taken: one that is already edited or re-packed, or has a problem a re-pack can't fix, is refused
    (cloud_not_fixable), before anything is encrypted."""
    if selection != STATE.get('selectionId'):
        raise Fail('selection_changed')
    report = cloud_check()
    rows = {r['file']: r for r in report['slots']}
    if not files or any(f not in rows or not rows[f]['fixable'] for f in files):
        raise Fail('cloud_not_fixable')
    sess = Path(STATE['session'])
    for n, name in enumerate(files, 1):
        stage('repacking', slotFile=name, slotIndex=n, slotCount=len(files))
        slot = slot_by_file(name)
        mod = sess / 'mod' / Path(slot['dir']).name
        log('Re-pack for PS Plus cloud: %s (%s).' % (name, ', '.join(rows[name]['problems'])))
        # encrypted at the send-back, as an edit is (1.56.0); 1.57.0: checked on a copy made beside it, then put in place
        # with what it changed and its mark together or not at all, as Save edits does (patch_finish, issue #276)
        stage_folder(slot['dir'], mod, lambda work: prepare_encrypt(work, slot))
        changes = [{'kind': 'stat', 'label': REPACK_LABEL, 'from': '', 'to': 'done'}]
        swap_in(mod, saved_edit_files(sess, slot, {}, changes, None), encrypt_pending_path(sess, slot['file']))
        with LOCK:
            slot['modified'] = True; slot['applied'] = {}; slot['changes'] = changes
            slot['editedAt'] = None; slot['cloudRisk'] = False
            STATE['readyToUpload'] = True
    stage('ready_to_upload', slotFile=None, slotIndex=None, slotCount=None)


def backup_digest(path):
    with path.open('rb') as stream:
        result = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(chunk)
        return result.hexdigest()


@lru_cache(maxsize=256)
def _poll_digest(path, signature):
    return backup_digest(path)


def poll_digest(path):
    status = path.stat()
    return _poll_digest(path, (status.st_ino, status.st_size, status.st_mtime_ns, status.st_ctime_ns))


def snapshot_history():
    """The chosen PS5's downloads on this computer, {date: folder}: every one whose original is kept (kept_download),
    decrypted or not."""
    history = {}
    if STATE.get('console') and not STATE.get('localEdit'):
        for root in (console_dir() / 'sessions',):
            for path in root.glob('????????-??????'):
                if kept_download(path):
                    history.setdefault(path.name, path)
    return history


def recovery_copies(original):
    """A download's recovery copies, the newest first, by when each was made."""
    root = original / 'recoveries'
    if root.is_symlink() or not root.is_dir():
        return []
    return sorted((p for p in root.iterdir() if re.fullmatch('[0-9a-f]{24}', p.name)
                   and not p.is_symlink() and p.resolve().parent == root.resolve()
                   and (p / 'before-recovery').is_dir() and (p / 'lib').is_dir()),
                  key=recovery_made, reverse=True)


def recovery_made(path):
    """When a recovery copy was made (Unix time): "created" in its recovery-source.json. A copy without one, from a build
    of pull request #34 before its merge, falls back to when its folder last changed (which a send-back changes too)."""
    try:
        made = json.loads((path / 'recovery-source.json').read_text('utf-8'))['created']
        if isinstance(made, (int, float)) and not isinstance(made, bool) and math.isfinite(made):
            return float(made)
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return path.stat().st_mtime


def recovery_key(path):
    return source_snapshot(path).name + '/' + path.name


def active_recovery():
    try:
        return (console_dir() / 'active-recovery.txt').read_text('ascii').strip()
    except (OSError, UnicodeError):
        return ''


def remember_recovery(path):
    pointer = console_dir() / 'active-recovery.txt'
    if path is None:
        pointer.unlink(missing_ok=True)
        return
    pointer.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', dir=pointer.parent, delete=False) as tmp:
        tmp.write(recovery_key(path))
    os.replace(tmp.name, pointer)


def resolve_recovery(key, history):
    if not isinstance(key, str) or not re.fullmatch(r'[0-9]{8}-[0-9]{6}/[0-9a-f]{24}', key):
        return None
    date, name = key.split('/')
    original = history.get(date)
    return next((p for p in recovery_copies(original) if p.name == name), None) if original else None


def source_snapshot(session):
    return session.parent.parent if session.parent.name == 'recoveries' else session


BACKUP_MIGRATION = threading.Lock()


def transfer_file(name):
    return isinstance(name, str) and re.fullmatch(r'(?:sdimg_[A-Za-z0-9_]+|sce_bu_[A-Za-z0-9_.-]+\.bin)', name) is not None


def transfer_files(folder):
    return sorted(p for p in folder.iterdir() if transfer_file(p.name) and p.is_file())


def original_hashes(orig, live, rows, sizes):
    path = orig / 'hashes.json'
    with BACKUP_MIGRATION:
        existing = path.exists()
        hashes = json.loads(path.read_text('utf-8')) if existing else {}
        missing = {row['file'] for row in rows} - hashes.keys()
        if existing and (not missing or any(not name.startswith('sce_bu_') for name in missing)):
            return hashes
        # Older versions recorded only sdimg files. Preserve every existing baseline.
        # For a pre-hash backup, capture orig even when the working image has been edited.
        for row in rows:
            name = row['file']
            if name in hashes:
                continue
            source = orig / name
            if not source.exists() and name.startswith('sce_bu_'):
                # Older builds only copied sdimg files. Backfill an untouched sidecar after verification.
                if backup_digest(live / name) != row['sha256']:
                    raise ValueError('unverified backup sidecar')
                with tempfile.NamedTemporaryFile(dir=orig, delete=False) as tmp:
                    with (live / name).open('rb') as stream:
                        shutil.copyfileobj(stream, tmp)
                os.replace(tmp.name, source)
            if source.stat().st_size <= 0 or (name in sizes and source.stat().st_size != int(sizes[name])):
                raise ValueError('unexpected original image size')
            hashes[name] = backup_digest(source)
            if name.startswith('sce_bu_') and hashes[name] != row['sha256']:
                raise ValueError('unverified backup sidecar')
        with tempfile.NamedTemporaryFile(mode='w', dir=orig, delete=False) as tmp:
            json.dump(hashes, tmp)
        os.replace(tmp.name, path)
        return hashes


def backup_ready(sess, user, title, entry_id, polling=False, originals_only=False):
    try:
        manifest = json.loads((sess / 'lib/Transfer-Metadata/manifest.json').read_text('utf-8'))
        rows = manifest[str(entry_id)]['files']
        names = {r['file'] for r in rows}
        if not rows or len(names) != len(rows) or not all(transfer_file(n) for n in names):
            return False
        live, orig = sess / 'lib/Saves' / user / title, sess / 'orig'
        sizes_file = orig / 'sizes.json'
        sizes = json.loads(sizes_file.read_text('utf-8')) if sizes_file.is_file() else {}
        hashes = original_hashes(orig, live, rows, sizes)
        if set(hashes) != names or {p.name for p in transfer_files(orig)} != names:
            return False
        if not originals_only and {p.name for p in transfer_files(live)} != names:
            return False
        digest = poll_digest if polling else backup_digest
        for row in rows:
            name = row['file']
            if (orig / name).stat().st_size <= 0 or digest(orig / name) != hashes[name]:
                return False
            if not originals_only and ((live / name).stat().st_size != int(row['size']) or digest(live / name) != row['sha256']):
                return False
        return True
    except (OSError, KeyError, ValueError, TypeError, AttributeError):
        return False


def validate_recovery(data, template=None):
    try:
        header = template[:8] if template is not None else struct.pack('<4sI', b'JSAV', 3)
        if not 16 <= len(data) <= MAX_RECOVERY or data[:4] != b'JSAV' or data[:8] != header:
            raise ValueError
        count = sum(struct.unpack_from('<II', data, 8))
        end = 16 + count * 20
        if not 0 < count <= 4096 or end > len(data):
            raise ValueError
        ids = set()
        for section, _, _, start, size in struct.iter_unpack('<IIIII', data[16:end]):
            if section in ids or start < end or not size or start + size > len(data):
                raise ValueError
            ids.add(section)
            end = start + size
            json.loads(data[start:end])
        tail = money._load(template)[4] if template is not None else b']\r\n}'
        # after the JSON only zero bytes: the game writes 2 to 17 there (money.jsav_padding), the GarlicSaves website's
        # decrypts thousands more; any number is taken (within MAX_RECOVERY), and the save goes on with the game's own
        if not {money.SEC_INV, money.SEC_LEDGER, money.SEC_STAT} <= ids or data[end:end+len(tail)] != tail or any(data[end+len(tail):]):
            raise ValueError
        money.scan(data)
    except (ValueError, KeyError, IndexError, TypeError, RecursionError, money.SaveError) as exc:
        raise Fail('invalid_recovery_file') from exc


def sweep_recoveries(sessions):
    """Take out the working copies (.recovery-*, about 230 MB each) that recoveries cut short left in a console's sessions
    folder, when Save Garage was closed mid-job. Call it only while no other job runs: one job at a time uses one."""
    for leftover in sessions.glob('.recovery-*'):
        if leftover.is_dir() and not leftover.is_symlink():
            try:
                shutil.rmtree(leftover)
            except OSError as e:
                log('Could not remove what a recovery cut short left: %s' % e)


def copy_whole_dec(src, dst):
    """A download's decrypted folders (dec/) copied for a recovery (job_recover), while a decrypt may write in it: one
    being written (extracting()), the markers, and the staging folders of a copy being taken in (slotreuse.cached_dec,
    take_decrypted) are left out, and so is one that changes under the copy (an error copying it). job_recover then
    makes sure each save's folder in the copy is whole (1.57.0, GitHub #279)."""
    dst.mkdir()
    for child in src.iterdir():
        if child.name.startswith(('.', 'tmp')) or (child.is_dir() and extracting(child)):
            continue
        target = dst / child.name
        try:
            if child.is_dir():
                shutil.copytree(child, target)
            else:
                shutil.copyfile(child, target)
        except (OSError, shutil.Error) as e:
            log('%s changed while it was copied for the recovery; left out (%s)' % (child.name, e))
            if target.is_dir():
                shutil.rmtree(target, ignore_errors=True)
            else:
                target.unlink(missing_ok=True)


def job_recover(name, selection_id, data):
    with LOCK:
        slot = slot_by_file(name)
        if not STATE['session']:
            raise Fail('no_session')
        if selection_id != STATE.get('selectionId'):
            raise Fail('selection_changed')
        if not slot:
            raise Fail('bad_slot')
        sess = Path(STATE['session'])
        owner, title, entry_id = STATE['user']['id'], STATE['title'], STATE['entryId']
    stage('recover_check')
    need_room('putting the file into the save', EDIT_MIN_FREE)
    if len(data) > (sess / 'orig' / name).stat().st_size:
        raise Fail('invalid_recovery_file')
    validate_recovery(data, slot_bytes(slot))
    # The save goes in with the zero bytes the game writes after its JSON (money.jsav_padding) in place of the file's
    # own, which may be none: a file saved on this computer had none when its JSON ended on a 16-byte boundary.
    data = money.repad(data)
    if slot['file'] == savedit.AUTOSAVE_FILE and len(data) > savedit.AUTOSAVE_MAX:
        # as job_patch: the Autosave goes back into a fixed 2 MiB chives.dat (a save from another platform can be bigger)
        raise Fail('save_autosave_too_big', '%d bytes, at most %d' % (len(data), savedit.AUTOSAVE_MAX), slot=slot['file'])
    if not backup_ready(sess, owner, title, entry_id):
        raise Fail('incomplete_backup')
    if not slot.get('modified') and data == slot_bytes(slot):
        # The template already contains exactly the requested content.
        with LOCK:
            STATE['readyToUpload'] = True
        log('The selected slot already contains this file; reusing its local image.')
        stage('ready_to_upload')
        return
    sweep_recoveries(source_snapshot(sess).parent)
    with LOCK:                                  # the saves not decrypted yet as the copy starts (1.57.0, GitHub #279)
        pending = {s['file'] for s in STATE['slots'] if s.get('decrypt')}
    with tempfile.TemporaryDirectory(prefix='.recovery-', dir=source_snapshot(sess).parent) as scratch:
        dest = Path(scratch) / 'session'
        dest.mkdir()
        for folder in ('lib', 'orig', 'before-recovery'):
            if (sess / folder).exists():
                shutil.copytree(sess / folder, dest / folder)
        if (sess / 'dec').exists():
            copy_whole_dec(sess / 'dec', dest / 'dec')
        for meta in ('download-entry.txt',):
            if (sess / meta).exists():
                shutil.copyfile(sess / meta, dest / meta)
        (dest / 'mod').mkdir()
        for suffix in (*SAVED_EDITS, SAVED_EDIT_DATE, ENCRYPT_PENDING):  # retain metadata for the other saves
            for meta in (sess / 'mod').glob('*' + suffix):
                if meta.name != name + suffix:
                    shutil.copyfile(meta, dest / 'mod' / meta.name)
                    other = sess / 'mod' / meta.name[:-len(suffix)]
                    if suffix == ENCRYPT_PENDING and other.is_dir():    # its edits, still to be encrypted (1.56.0)
                        shutil.copytree(other, dest / 'mod' / other.name)
        folder = dest / 'dec' / name
        before = dest / 'before-recovery' / name
        before.parent.mkdir(exist_ok=True)
        if not before.exists():
            shutil.copyfile(folder / slot['inner'], before)
        (folder / slot['inner']).write_bytes(data)
        recovered = read_slot(name, folder)
        # 1.56.0: encrypted at the send-back, as an edit is (encrypt_pending), from its own mod/ copy; the checks the
        # encrypt needs run now. The encrypted image may be larger than the one downloaded: GarlicSaves packs a
        # GarlicSaves-made 8 MiB manual save into a ~10.2 MiB PFS image (pull request #87, NexusRisen, Windows and PS5),
        # so encrypt_pending keeps the sanity limit for a recovered save, MAX_RECOVERY (32 MiB).
        mod = dest / 'mod' / name
        shutil.copytree(folder, mod)
        prepare_encrypt(mod, recovered)
        mark_encrypt(dest, recovered)
        if not backup_ready(dest, owner, title, entry_id):
            raise Fail('recovery_import_failed')
        with LOCK:
            if CANCEL.is_set() or selection_id != STATE.get('selectionId'):
                raise Fail('recovery_interrupted')
            recovery_root = source_snapshot(sess) / 'recoveries'
            recovery_root.mkdir(mode=0o700, exist_ok=True)
            final = recovery_root / secrets.token_hex(12)
            slots = [dict(recovered, modified=True, recovered=True, cloudRisk=False) if s['file'] == name else dict(s)
                     for s in STATE['slots']]
            # 1.57.0 (GitHub #279): the decrypts of the other saves go on, into this copy. A save not decrypted yet keeps
            # no folder here (one being written as it was copied would be half there); one decrypted while the job ran
            # is copied again, whole now. A decrypt queued or running for the download ends in the copy (DECRYPTS'
            # moved; _decrypt_item queues one that ran into the download again for the copy).
            for s in slots:
                there = dest / 'dec' / s['file']
                if s['file'] == name:
                    continue
                if s.get('decrypt'):
                    if there.exists():
                        shutil.rmtree(there)
                elif (s['file'] in pending or not there.is_dir()) and s.get('dir') and Path(s['dir']).is_dir():
                    if there.exists():
                        shutil.rmtree(there)
                    shutil.copytree(s['dir'], there)
            for s in slots:
                if not s.get('decrypt'):        # a save not decrypted yet has no folder (1.56.0)
                    s['dir'] = str(final / 'dec' / s['file'])
            (dest / 'recovery-source.json').write_text(json.dumps({     # created: when, for the restore window and the order
                'from': hashlib.sha256(str(sess).encode()).hexdigest()[:24], 'slot': name, 'created': round(time.time(), 3)}),
                encoding='utf-8')
            dest.rename(final)
            DECRYPTS['moved'][str(sess)] = str(final)
            remember_recovery(final)
            CACHE.clear()
            STATE.update(session=str(final), slots=slots, selectionId=secrets.token_hex(12), readyToUpload=True)
        # Keep the selected copy and the two most recent alternatives of this download.
        try:
            for old in [p for p in recovery_copies(source_snapshot(final)) if p != final][2:]:
                shutil.rmtree(old)
        except OSError as exc:
            log('Could not remove an older recovery: %s' % exc)
    stage('ready_to_upload')


def job_restore(slot_file=None):
    """Put the original saves back into the transfer library (then send as usual to restore). slot_file: only that
    save's original, and only its edits forgotten; the other saves keep theirs (job.slotFile names it)."""
    sess = Path(STATE['session']); stage('importing', slotFile=slot_file)
    owner, title, entry = STATE['user']['id'], STATE['title'], STATE['entryId']
    if not backup_ready(sess, owner, title, entry, originals_only=True):
        raise Fail('incomplete_backup')
    targets = [s for s in STATE['slots'] if slot_file is None or s['file'] == slot_file]
    if not targets:
        raise Fail('bad_slot')
    for s in targets:
        if s['modified']:
            run_tool(['poc.dt_local_saves', 'import', str(sess / 'lib'), str(STATE['entryId']), s['file'], str(sess / 'orig' / s['file'])])
            for suffix in (*SAVED_EDITS, SAVED_EDIT_DATE, ENCRYPT_PENDING):
                (sess / 'mod' / (s['file'] + suffix)).unlink(missing_ok=True)
            before = sess / 'before-recovery' / s['file']
            if before.is_file():
                shutil.copyfile(before, Path(s['dir']) / s['inner'])
                original = read_slot(s['file'], Path(s['dir']))
                with LOCK:
                    s.update(original, recovered=False)
                    STATE['selectionId'] = secrets.token_hex(12)
                    CACHE.clear()
                before.unlink()
            with LOCK:
                s.update(modified=False, changes=[], applied=None, editedAt=None)
    for original in transfer_files(sess / 'orig'):
        if slot_file is not None and original.name != slot_file:
            continue                            # one save put back: the other files stay as they are
        live = sess / 'lib/Saves' / owner / title / original.name
        if not live.is_file() or not filecmp.cmp(live, original, shallow=False):
            run_tool(['poc.dt_local_saves', 'import', str(sess / 'lib'), str(entry), original.name, str(original)])
    if not backup_ready(sess, owner, title, entry):
        raise Fail('incomplete_backup')
    with LOCK:
        STATE['readyToUpload'] = True
    stage('ready_to_upload')


def upload_network_hint(line):
    """job.hint for a [network] line of the transfer code: a PS5 asked for IPv6 data (issue #7) and the adapter carrying
    its connection has no link-local IPv6 address. The upload keeps waiting, so the player can turn IPv6 on and pick Save
    Garage on the PS5 again; the next connection clears the hint."""
    if not line.startswith('[network] '):
        return None
    try:
        event = json.loads(line[len('[network] '):])
    except ValueError:
        return None
    if not isinstance(event, dict) or event.get('issue') != 'local_ipv6':
        return None
    adapter = event.get('adapter')
    return {'code': 'local_ipv6', 'adapter': adapter if isinstance(adapter, str) else '',
            'platform': sys.platform}


def connection_note(line):
    """The transfer tool's "[data] connection from ('fe80::…', 51234, 0, 2)" as a Show details line: which connection
    (data or control) and over IPv4 or IPv6, without the address, which can identify the PS5. A send-back without a
    data line never got the PS5's data connection: network, firewall or VPN (issue #31)."""
    m = re.search(r"\[(data|tcp)\] connection from \('([^']*)'", line)
    if not m:
        return '[%s] connection from the PS5' % ('data' if '[data]' in line.lower() else 'tcp')
    host = m[2].lower()
    return '[%s] connection from the PS5 over %s' % (m[1], 'IPv6' if ':' in host and not host.startswith('::ffff:') else 'IPv4')


SEARCH_LINE = re.compile(r'\[ddp\] \S+: srch\b')       # dt_source's "[ddp] <address>: SRCH", lower-cased


def transfer_path_note(line):
    """The transfer tool's line for the answer the PS5 got to its console-info request, as a Show details line (issue
    #48): whether its data was to come over IPv6 (the newer answer, which some PS5s ask for) or IPv4. With the PS5
    searched line and connection_note's lines, a report shows how far the PS5 got. None for any other line."""
    low = line.lower()
    if low.startswith('[compat] the ps5 asked for the newer console info'):
        return 'The PS5 asked for the newer kind of answer: its data comes over IPv6.'
    if low.startswith('[compat] ipv4 fallback'):
        return 'The PS5 asked for the newer kind of answer and got the older one (the IPv4 fallback): its data comes over IPv4.'
    if low.startswith('[compat] ipv4 send-back'):
        return 'The PS5 asked for the newer kind of answer and got the older one (IPv4 send-back): its data comes over IPv4.'
    if low.startswith('[compat] legacy console info'):
        return 'The PS5 got the older kind of answer: its data comes over IPv4.'
    return None


def ps5_answer(low):
    """1.58.0 (GitHub #305): the answer the PS5 got to its console-info request, from the transfer tool's line (lower
    case), for the page's "PS5 connected" checklist (state.job.ps5Answer): 'newer' (it asked for the newer answer and got
    it, its data over IPv6), 'older' (it asked for the newer answer and got the older one: Send over IPv4, the automatic
    IPv4 fallback or a pinned IPv4 address), 'legacy' (it asked for the older answer). None for any other line. Only what
    the page says changes with it."""
    if not low.startswith('[compat] '):
        return None
    if low.startswith('[compat] the ps5 asked for the newer console info'):
        return 'newer'
    if low.startswith(('[compat] ipv4 fallback', '[compat] ipv4 send-back', '[compat] pinned ipv4 data address')):
        return 'older'
    if low.startswith('[compat] legacy console info'):
        return 'legacy'
    return None


def data_address_note(line):
    """The transfer tool's lines for the data address a console-info answer gives the PS5, and for its data connections,
    as Show details lines (issue #158): which kind of address (IPv4, link-local or global IPv6, never the address
    itself), why, which one a data connection reached, and when none came after an answer. On 14.40 a send-back takes a
    second answer and a second data connection for the files, so a report that stops there shows what that answer said.
    None for any other line."""
    low = line.lower()
    m = re.match(r'\[compat\] console info advertises data address (ipv6 link-local|ipv6 local-only|ipv6|ipv4) \S+ '
                 r'port (\d+)$', low)
    if m:
        # 1.57.0 (#291): a unique local fd... address is local-only, not global (dt_source address_kind)
        kind = {'ipv6 link-local': 'link-local IPv6', 'ipv6 local-only': 'local-only IPv6 (fd..)', 'ipv6': 'global IPv6',
                'ipv4': 'IPv4'}[m[1]]
        return 'The answer points the PS5 at this computer\'s %s address, port %s.' % (kind, m[2])
    m = re.match(r"\[compat\] advertising the ipv6 data address the ps5's last data connection reached \(([\w-]+)\)", low)
    if m:
        return 'The PS5 gets the same %s IPv6 address its last data connection reached.' % m[1]
    m = re.match(r'\[compat\] advertising a global ipv6 data address \((.*)\)$', low)
    if m:
        why = m[1].replace('the console', 'the PS5')
        if why == 'dt_advertise=global':
            why = 'Send over global IPv6 is on'
        return 'The PS5 gets this computer\'s global IPv6 address (%s).' % why
    if low.startswith('[compat] wanted a global ipv6 data address but found none'):
        return 'This computer has no global IPv6 address, so the PS5 gets its link-local one.'
    if low.startswith('[compat] this computer has no global ipv6 address'):
        return 'This computer has no global IPv6 address on the network the PS5 uses, only a link-local one.'
    m = re.match(r"\[compat\] the data connection reached this pc's ([\w-]+) ipv6 address", low)
    if m:
        return 'The data connection reached this computer\'s %s IPv6 address.' % m[1]
    if low.startswith('[compat] no data connection ') and 'after the ipv6 answer' not in low:     # the fallback's: said already
        return 'No data connection ' + line[len('[compat] no data connection '):].replace(' PC', ' computer') + '.'
    return None


def registry_note(line):
    """The transfer tool's line for an account registry value the PS5 asked for (0xB5) as a Show details line, without
    the PS5 user's ID: the key, its type and whether it went from the download or empty (issue #43). None for others."""
    m = re.match(r'\[data\] (no )?registry value for user=\S+ key=(0x[0-9a-f]+) type=(\d+)', line)
    if not m:
        return None
    return 'The PS5 asked for account registry value %s (type %s): %s' % (
        m[2], m[3], 'the download has none, sent empty' if m[1] else 'sent the one from the download')


UPLOAD_RECEIPT_WAIT = 120
# The stall watchdog (GitHub #189, 1.56.0): once the PS5 has started on the data connection (the transfer catalogue, the
# Echo), the send-back stops with upload_stalled when nothing more comes from it for this long. #189 sat 297 minutes
# after "echo done": the PS5 never asked for the save, and Save Garage waited. Before the first file it leaves room for a
# player who reads the PS5's Start Transfer screen (the catalogue and the Echo come before it, the files after); while
# files stream it allows for 14.40's slowest send-backs (#126: about 10 KB/s, a chunk line every 2 MiB).
UPLOAD_STALL = 900
UPLOAD_STALL_FILES = 1800
# 1.57.0 (Discord, a Mac on 1.56.0: the send waited on with its switches greyed out): a send-back that has heard nothing
# from the PS5 for this long while it waits for one (no control or data connection, nothing on either; its searches
# don't count) ends with upload_no_ps5, so a forgotten or stuck send never keeps every other task waiting.
UPLOAD_IDLE = 1200
# the stages where only the PS5 moves a send-back on: Cancel is offered there, and the stale-job check watches them
UPLOAD_WAITS = ('waiting_console', 'console_connected')
# dt_source's lines for the data channel's 0x92 (Echo), which the PS5 on system software 14.40 asks for with 4,000,000
# bytes and then sends nothing (issue #126): what was asked and how far it got go in the details as they are (sizes,
# flags and timings only). Each record's own line ("echo record") stays out.
ECHO_LINES = ('[data] echo request:', '[data] echo stopped:', '[data] echo done:')
# the transfer code's lines for a request from the PS5 it had no answer for (pull request #40, GitHub issue #43): a
# control or data request it doesn't support, or a user registry key it has no value for. They name the request without
# its payload or the PS5 user's ID, and go in the details as they are.
UNSUPPORTED_REQUEST = ('[compat] unsupported control request ', '[compat] unsupported data request ',
                       '[compat] no registry value ')


def receipt_name(path):
    """A transfer path's file name alone, for a detail people paste into bug reports: never its folders, which hold the
    PS5 user's ID."""
    return re.split(r'[\\/]', str(path).strip())[-1]


def receipt_mismatch(path, got, want):
    """upload_incomplete's detail for a file the PS5 confirmed with another size than the upload's, or that isn't one of
    its files."""
    if want is None:
        return '%s: %d bytes arrived, not one of the files sent' % (receipt_name(path), got)
    return '%s: %d bytes arrived, %d expected' % (receipt_name(path), got, want)


def receipts_short(files, total, missing):
    """upload_incomplete's detail when the PS5 stopped short: the files confirmed, and the names of those it wasn't."""
    names = sorted(receipt_name(p) for p in missing)
    if not names:
        return '%d of %d files arrived; the PS5 didn\'t finish the transfer' % (files, total)
    more = ' and %d more' % (len(names) - 4) if len(names) > 4 else ''
    return '%d of %d files arrived; missing %s%s' % (files, total, ', '.join(names[:4]), more)


def idle_detail(minutes, seen):
    """upload_no_ps5's detail: how long nothing came from the PS5, and how far it had got (seen: None, 'search',
    'control' or 'data')."""
    got = {'search': 'the PS5 searched for Whiteshark but never connected',
           'control': 'the PS5 connected, but never opened the data connection',
           'data': 'the PS5 opened the data connection, then stopped'}.get(seen, 'no PS5 connected')
    return 'nothing from the PS5 for %d min; %s' % (minutes, got)


def upload_fallback_event(line):
    """dt_source's "[fallback] {...}" line (the automatic IPv4 fallback, 1.57.0): {'issue': 'ipv6_stall', 'advertised':
    'link-local' | 'global', 'seconds': n, 'to': 'ipv4' | None}, or None for any other line."""
    if not line.startswith('[fallback] '):
        return None
    try:
        event = json.loads(line[len('[fallback] '):])
    except ValueError:
        return None
    return event if isinstance(event, dict) and event.get('issue') == 'ipv6_stall' else None


# The PS5s that send back over IPv4 (config.json "sendIpv4": {hostId: {"at": epoch seconds, "worked": bool}}): set when
# the automatic IPv4 fallback was needed for that PS5, so its next send-back gives the IPv4 answer from the start.
# "worked": a data connection came over IPv4 since. Send over IPv4 switched off on the Send back step forgets it, and so
# does a send that gave the remembered IPv4 answer and got no data connection while it had never worked.
def ipv4_remembered(c):
    table = CFG.get('sendIpv4')
    rec = table.get((c or {}).get('hostId') or '') if isinstance(table, dict) else None
    return rec if isinstance(rec, dict) else None


def remember_ipv4(c, worked=False):
    host = (c or {}).get('hostId')
    if not host:
        return
    with LOCK:
        cur = dict(CFG.get('sendIpv4') or {}) if isinstance(CFG.get('sendIpv4'), dict) else {}
        old = cur.get(host) if isinstance(cur.get(host), dict) else {}
        cur[host] = {'at': old.get('at') or int(time.time()), 'worked': bool(worked or old.get('worked'))}
    try:
        save_config(sendIpv4=cur)
    except Fail:
        CFG['sendIpv4'] = cur                  # an unreadable config.json: remembered until Save Garage closes


def forget_ipv4(c):
    host = (c or {}).get('hostId')
    if not host or ipv4_remembered(c) is None:
        return False
    with LOCK:
        cur = {k: v for k, v in (CFG.get('sendIpv4') or {}).items() if k != host}
    try:
        save_config(sendIpv4=cur) if cur else save_config(remove=('sendIpv4',))
    except Fail:
        CFG['sendIpv4'] = cur
    return True


# 1.57.0 (GitHub #286, v6answer-157): the PS5s that asked for the newer kind of answer (their data over IPv6) and what
# happened when the answer gave this computer's link-local IPv6 address (config.json "ipv6Answer": {hostId: {"at": epoch
# seconds, "linkLocal": "stalled" | "reached"}}). "stalled": no data connection came after a link-local answer, "reached":
# one did. A PS5 that stalled on link-local, on a computer with no global IPv6 address on the network it uses for that
# PS5, has no send-back path known to work (the IPv4 answer is turned down by such PS5s, #7: NW-102265-6), so the Send
# back step says so before the delete step (state.console.ipv6Path), while nothing on the PS5 has been deleted yet.
NO_GLOBAL_IPV6 = ('[compat] this computer has no global ipv6 address',
                  '[compat] wanted a global ipv6 data address but found none')


def ipv6_answer(c):
    table = CFG.get('ipv6Answer')
    rec = table.get((c or {}).get('hostId') or '') if isinstance(table, dict) else None
    return rec if isinstance(rec, dict) else None


def remember_ipv6_answer(c, link_local):
    """How this PS5's last link-local answer (the newer answer) went: 'stalled' (no data connection came) or 'reached'.
    A PS5 is written down when it stalls; 'reached' only updates one already there, so a PS5 that just works never adds
    anything to config.json. Written only when something changes."""
    host = (c or {}).get('hostId')
    if not host or link_local not in ('stalled', 'reached'):
        return
    with LOCK:
        cur = dict(CFG.get('ipv6Answer') or {}) if isinstance(CFG.get('ipv6Answer'), dict) else {}
        old = cur.get(host) if isinstance(cur.get(host), dict) else None
        if old is None and link_local == 'reached':
            return
        rec = dict(old or {'at': int(time.time())})
        rec['linkLocal'] = link_local
        if rec == old:
            return
        cur[host] = rec
    try:
        save_config(ipv6Answer=cur)
    except Fail:
        CFG['ipv6Answer'] = cur                # an unreadable config.json: remembered until Save Garage closes


GLOBAL_IPV6 = ipaddress.ip_network('2000::/3')   # global unicast; fc00::/7 (fd...) is local-only (#291)
_IPV6_SEEN = {}                                 # host -> (monotonic time, computer_ipv6's answer), for the state polls


def interface_addresses():
    """{adapter name: [IP address text]} for this computer, from psutil (or getifaddrs() on a phone, NETIFS). None when
    neither can be read: on Windows without psutil the transfer tool asks PowerShell, which is too slow for a state poll."""
    if NETIFS:
        try:
            import netifs
            return {name: [a.address for a in rows] for name, rows in netifs.addresses().items()}
        except (ImportError, OSError, AttributeError):
            pass
    try:
        import psutil
        import socket
        return {name: [a.address for a in rows if a.family in (socket.AF_INET, socket.AF_INET6)]
                for name, rows in psutil.net_if_addrs().items()}
    except (ImportError, OSError):
        return None


def computer_ipv6(host, ttl=15.0):
    """The IPv6 addresses this computer has on the network adapter it uses to reach the PS5 at host (an IPv4 address):
    {'adapter': name, 'global': a global IPv6 address (2000::/3, not a unique local fd... one) there, 'linkLocal': a link-local one there}, the
    same test the transfer tool makes before its answer (local_global_ipv6). None when it can't tell. Kept ttl seconds."""
    now = time.monotonic()
    hit = _IPV6_SEEN.get(host)
    if hit and now - hit[0] < ttl:
        return hit[1]
    out = None
    try:
        import socket
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as r:
            r.connect((host, 1006))
            mine = ipaddress.ip_address(r.getsockname()[0])
        for name, rows in (interface_addresses() or {}).items():
            ips = []
            for text in rows:
                try:
                    ips.append(ipaddress.ip_address(str(text).split('%')[0]))
                except ValueError:
                    continue
            if mine not in ips:
                continue
            v6 = [a for a in ips if a.version == 6]
            out = {'adapter': str(name),       # global: 2000::/3 only, a unique local fd... address is not (#291)
                   'global': any(a in GLOBAL_IPV6 for a in v6),
                   'linkLocal': any(a.is_link_local for a in v6)}
            break
    except (OSError, ValueError, TypeError):
        out = None
    _IPV6_SEEN[host] = (now, out)
    return out


def ipv6_path(c):
    """state.console.ipv6Path: {'adapter': name} when this PS5 asked for the newer answer and stalled on this computer's
    link-local address, and this computer still has no global IPv6 address on the network it uses for the PS5. None
    otherwise, or when that can't be told."""
    rec = ipv6_answer(c)
    if not rec or rec.get('linkLocal') != 'stalled' or not (c or {}).get('host'):
        return None
    net = computer_ipv6(c['host'])
    if not net or net['global']:
        return None
    return {'adapter': net['adapter']}


def stall_detail(minutes, files, total, echo_done, catalogue):
    """upload_stalled's detail (GitHub #189): how long nothing came from the PS5, after what, and the files so far."""
    after = ('file %d of %d' % (files, total) if files else 'the speed check (echo done)' if echo_done
             else 'the transfer catalogue' if catalogue else 'the data connection opened')
    return 'nothing from the PS5 for %d min after %s; %d of %d files arrived' % (minutes, after, files, total)


def upload_lines(stream, deadline):
    """Read independent control/data notifications with a deadline only while draining a closed session."""
    events = queue.SimpleQueue()

    def pump():
        try:
            for line in stream:
                events.put(line)
        finally:
            events.put(None)

    threading.Thread(target=pump, daemon=True).start()
    while True:
        until = deadline()
        timeout = max(0., until - time.monotonic()) if until is not None else None
        try:
            line = events.get(timeout=timeout)
        except queue.Empty:
            return
        if line is None:
            return
        yield line


def b2_request_type(line):
    """If line is dt_source's "[data] body (8 bytes): ..." for a 0xB2 request, return its little-endian u32 file_type
    (1 = transfer catalogue metadata.db, 2 = save files, 3 = save file headers only); else None."""
    m = re.match(r'\[data\] body \(\d+ bytes\): ([0-9a-fA-F]{8,})$', line.strip())
    if not m:
        return None
    try:
        return struct.unpack_from('<I', bytes.fromhex(m[1][:8]), 0)[0]
    except (ValueError, struct.error):
        return None


def prepare_overwrite_upload(meta_db, manifest_path, now=None):
    """Experimental overwrite test: update the temporary upload catalogue and GFP5 file headers so the outgoing save
    carries a non-future timestamp strictly newer than the console's existing save, clears PS Plus cloud auto-sync
    flags, and assigns a fresh source device ID. Leaves the downloaded library's metadata.db and manifests untouched."""
    now_ts = int(time.time() if now is None else now)
    meta_db = Path(meta_db)
    manifest_path = Path(manifest_path)
    doc = json.loads(manifest_path.read_text('utf-8'))

    old_times = []
    db = sqlite3.connect(str(meta_db))
    try:
        for (ts,) in db.execute('SELECT last_modified_time FROM users_savedata_tbl'):
            if isinstance(ts, int) and savetimes.EARLIEST <= ts < savetimes.LATEST:
                old_times.append(ts)
    finally:
        db.close()

    for entry in doc.values():
        if not isinstance(entry, dict):
            continue
        for item in entry.get('files') or ():
            hdr_hex = item.get('header')
            if not isinstance(hdr_hex, str):
                continue
            try:
                hdr = bytes.fromhex(hdr_hex)
            except ValueError:
                continue
            if len(hdr) == savetimes.HEADER_SIZE and struct.unpack_from('<I', hdr, 0)[0] == savetimes.HEADER_MAGIC:
                t = struct.unpack_from('<Q', hdr, savetimes.HEADER_MTIME)[0]
                if savetimes.EARLIEST <= t < savetimes.LATEST:
                    old_times.append(t)

    old_max = max(old_times) if old_times else 0
    # Stay strictly newer than the console's save without jumping into the future (+3600 caused PS5 Data Transfer
    # to reject the catalogue on live hardware). Only step +1s past old_max if the PC clock trails the console's.
    new_ts = now_ts if now_ts > old_max else old_max + 1
    if new_ts >= savetimes.LATEST:
        new_ts = savetimes.LATEST - 1

    db = sqlite3.connect(str(meta_db))
    try:
        db.execute('PRAGMA journal_mode = DELETE')
        db.execute(
            'UPDATE users_savedata_tbl SET last_modified_time = ?, already_exists = 0, upload_setting = 0',
            (new_ts,),
        )
        db.execute('UPDATE user_info_tbl SET savedata_auto_upload = 0, savedata_auto_sync = 0')
        db.execute('UPDATE device_info_tbl SET device_id = ?', (secrets.token_hex(16),))
        db.commit()
    finally:
        db.close()

    updated_headers = 0
    for entry in doc.values():
        if not isinstance(entry, dict):
            continue
        for item in entry.get('files') or ():
            hdr_hex = item.get('header')
            if not isinstance(hdr_hex, str):
                continue
            try:
                hdr = bytearray.fromhex(hdr_hex)
            except ValueError:
                continue
            if len(hdr) != savetimes.HEADER_SIZE or struct.unpack_from('<I', hdr, 0)[0] != savetimes.HEADER_MAGIC:
                continue
            struct.pack_into('<Q', hdr, savetimes.HEADER_MTIME, new_ts)
            # Also advance adjacent stat timestamps (atime at 0xC0, ctime at 0xE0) only when they already hold a Unix time
            for off in (0xC0, 0xE0):
                t = struct.unpack_from('<Q', hdr, off)[0]
                if savetimes.EARLIEST <= t < savetimes.LATEST:
                    struct.pack_into('<Q', hdr, off, new_ts)
            item['header'] = hdr.hex()
            updated_headers += 1

    tmp = manifest_path.with_name(manifest_path.name + '.overwrite.tmp')
    tmp.write_text(json.dumps(doc, indent=2) + '\n', 'utf-8')
    os.replace(tmp, manifest_path)
    return old_max or None, new_ts, updated_headers


# ---------------- the save ready before the delete step (1.57.0, branch encfirst-157) ----------------
# 10 Dec 2026, about ten PS5 players on 1.56.0: they deleted the GTA VI save on their PS5 at the Send back step, then the
# send-back failed at its first stage, the encrypt, because GarlicSaves and the backup were busy or down
# (garlic_unavailable, HTTP 503, stage encrypting). The old save was gone from the PS5 and the new one couldn't be sent
# until the services came back. The encrypt needs nothing from the PS5: only the edited folder on this computer, the
# account from the download (slot['account']) and GarlicSaves or its backup. So the Send back step now runs
# job_send_prep first (POST /api/send-prep): every save edited since it was last encrypted is encrypted and imported
# into the transfer library (encrypt_pending, its cached image reused when the folder is the same: slotreuse), and for
# another account on this PS5 the copy is re-signed (copy_to_user). Only once state.sendPrep says nothing is left
# (pending 0, and the copy ready for that account) does the page show the delete step. The send-back then encrypts
# nothing (encrypt_for_send finds no mark) and copy_to_user reuses the copy (copy.json), so what is left after the delete
# is the PS5's own transfer and its keys (key_service_check, before the delete step since 1.56.0).


def encrypt_for_send(sess):
    """The saves edited since they were last encrypted, encrypted and imported into the transfer library (encrypt_pending),
    with the backup checked before (the originals) and after (the whole library). job_send_prep and job_upload."""
    todo = pending_encrypts(sess)
    stage('encrypting' if todo else 'preparing', encrypts=len(todo))
    if todo:
        if not backup_ready(sess, STATE['user']['id'], STATE['title'], STATE['entryId'], originals_only=True):
            raise Fail('incomplete_backup')     # before anything is sent to be encrypted
        encrypt_pending(sess)
        stage('preparing', slotFile=None, slotIndex=None, slotCount=None)
    if not backup_ready(sess, STATE['user']['id'], STATE['title'], STATE['entryId']):
        raise Fail('incomplete_backup')
    return len(todo)


def copy_ready(sess, target):
    """Whether this session holds a copy for user target (copy_to_user's copy.json) made from the library entry as it is
    now and signed for that user's account: from the manifest's hashes, so nothing is read in full (job_upload's
    copy_to_user checks the files themselves before it uses the copy)."""
    try:
        lib = sess / 'lib'
        m = json.loads((sess / 'copies' / target / 'copy.json').read_text('utf-8'))
        doc = json.loads((lib / 'Transfer-Metadata' / 'manifest.json').read_text('utf-8'))
        rows = doc[str(STATE['entryId'])]['files']
        if not rows or m.get('source') != [r['sha256'] for r in rows] or str(m.get('entry')) not in doc:
            return False
        return m.get('account') == sfo_account_of(lib / 'Transfer-Metadata' / 'metadata.db', target)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, sqlite3.Error, Fail):
        return False


def send_prep_state():
    """state.sendPrep, for the Send back step: {'pending': how many saves wait to be encrypted, 'copies': the other users
    of this PS5 whose copy is ready (copy_ready)}, or None without a PS5 download open. The page shows the delete step only
    once pending is 0 (and, sending to another user, that user is in copies)."""
    if not STATE.get('session') or STATE.get('localEdit') or not STATE.get('user'):
        return None
    sess = Path(STATE['session'])
    try:
        pending = len(pending_encrypts(sess))
    except OSError:
        pending = 0
    own = str(STATE['user'].get('id', '')).lower()
    others = [u['id'] for u in STATE.get('users') or [] if str(u.get('id', '')).lower() != own]
    return {'pending': pending, 'copies': [u for u in others if (sess / 'copies' / u / 'copy.json').is_file() and copy_ready(sess, u)]}


def job_send_prep(target=None):
    """Get the open download's saves ready to send before the player deletes anything on the PS5: every step of the
    send-back that goes through GarlicSaves or its backup and not through the PS5 (encrypt_for_send; for target, another
    user on this PS5, its copy re-signed and checked: copy_to_user). Ends at send_ready. A failure (GarlicSaves busy or
    down) ends the job with that service's code, and the page keeps the delete step hidden: the PS5 still has its save."""
    sess = Path(STATE['session'])
    need_room('getting the saves ready to send', EDIT_MIN_FREE)
    encrypt_for_send(sess)
    user = STATE['user']
    if target and target.lower() != str(user['id']).lower():
        copy_to_user(sess, sess / 'lib', STATE['entryId'], target.lower())
    stage('send_ready', slotFile=None, slotIndex=None, slotCount=None)


def job_upload(target=None, ipv4=False, global_ipv6=False, overwrite=False):
    """Send the session's saves back to the PS5: to the account they came from, or, with target (another user on this PS5,
    an 8-hex user ID), as that account's saves, signed for it first (copy_to_user)."""
    c = STATE['console']; sess = Path(STATE['session']); lib = sess / 'lib'; up = sess / 'upload'; up.mkdir(exist_ok=True)
    keys = key_service_state()                  # 1.56.0: no send-back while the PS5 can't get its keys
    if not keys['ready']:
        raise Fail('key_service_busy', keys['why'] + (' %d s' % keys['seconds'] if keys['seconds'] else ''))
    # 1.57.0 (fishman3757): a nearly full drive is refused here, before the saves are encrypted and the upload's files
    # written, and before the page asks for anything on the PS5 (deleting its save first), not half way through
    need_room('sending the saves back', EDIT_MIN_FREE)
    # 1.56.0: the edited saves are encrypted now, once (encrypt_pending). 1.57.0 (encfirst-157): the Send back step had
    # them encrypted already (job_send_prep), before it showed the delete step, so normally there is none left here
    encrypt_for_send(sess)
    user, entry_id = STATE['user'], STATE['entryId']
    if target and target.lower() != str(user['id']).lower():
        entry_id, user = copy_to_user(sess, lib, entry_id, target.lower())
    run_tool(['poc.dt_metadata', '--output', str(up / 'generated-metadata.db'), '--user-id', user['id'], '--assets', str(lib),
              '--user-name', user['name'], '--manifest-output', str(up / 'generated-upload-manifest.json'),
              '--source', str(lib / 'Transfer-Metadata' / 'metadata.db'), '--entry-id', str(entry_id)])
    if overwrite:
        old_ts, new_ts, hdr_count = prepare_overwrite_upload(
            up / 'generated-metadata.db', up / 'generated-upload-manifest.json'
        )
        log('Replace without deleting is on (Experimental): stamped current time %s (was %s), cleared auto-sync flags, and updated %d file headers with a fresh source device ID.'
            % (savetimes.iso(new_ts) or str(new_ts), savetimes.iso(old_ts) or 'none', hdr_count))
    manifest = json.loads((up / 'generated-upload-manifest.json').read_text('utf-8'))
    expected = {(str(key), row['path']): int(row['size']) for key, entry in manifest.items() for row in entry['files']}
    total = len(expected)
    completed = set()
    if not total:
        raise Fail('upload_incomplete', 'empty manifest')
    env = {'DT_METADATA': str(up / 'generated-metadata.db'), 'DT_ASSETS': str(lib), 'DT_MANIFEST': str(up / 'generated-upload-manifest.json'),
           'DT_UPLOAD_KIND': 'save', 'DT_LOG': str(up / 'dt-source.log'), 'DT_PAIRING_PREFIX': str(prefix_path()), 'DT_EXPECTED_HOST_ID': c['hostId'],
           'DT_AUTO_POWER': '1', 'DT_PORT': str(DT_PORTS['command']), 'DT_DATA_PORT': str(DT_PORTS['data']),
           'DT_DISCOVERY_PORT': str(DT_PORTS['discovery']), "DT_HOST_NAME": "Whiteshark",
           'DT_ORACLE_HOST': '127.0.0.1', 'DT_ORACLE_PORT': str(relay().port), 'DT_SYSTEM_VERSION': c['firmware']}
    if DT_ANNOUNCE:     # a Mac on Wi-Fi often misses the console's search broadcast, so the source announces itself
        env['DT_CONSOLE_IP'] = c['host']
    registry = account_registry(sess, user['id'])
    if registry:                # a PS5 that takes only accounts from Japan asks for one of them (issue #43)
        env['DT_USER_REGISTRY'] = str(registry)
    # 1.57.0: a PS5 the automatic IPv4 fallback was needed for gets the IPv4 answer from the start (ipv4_remembered),
    # unless the player asked for global IPv6 for this send
    remembered = ipv4_remembered(c)
    auto_ipv4 = bool(remembered) and not ipv4 and not global_ipv6
    if auto_ipv4:
        ipv4 = True
        log('Sending over IPv4 for this PS5: an earlier send over IPv6 got no data connection from it, so Save Garage '
            'remembers IPv4 for it. Turn off Send over IPv4 on the Send back step to try IPv6 again.')
    elif ipv4:                  # IPv4 send-back (issue #48): every PS5 gets the answer 1.30.0 gave, the data comes over IPv4
        log('IPv4 send-back is on (Experimental): the PS5 gets the older kind of answer, with its data over IPv4.')
    if ipv4:
        env['DT_FORCE_LEGACY'] = '1'
    if global_ipv6:             # global IPv6 send-back (issue #56): advertise a global IPv6 data address, not link-local
        env['DT_ADVERTISE'] = 'global'
        log('Send over global IPv6 is on (Experimental): the PS5 is pointed at this computer’s global IPv6 address for the save data.')
    elif DT_ADVERTISE:          # a pinned data address (SAVEGARAGE_DT_ADVERTISE): a helper or relay in front of this device
        env['DT_ADVERTISE'] = DT_ADVERTISE
        log('Send-back data address pinned to %s (SAVEGARAGE_DT_ADVERTISE).' % DT_ADVERTISE)
    before = ipv6_path(c)                       # 1.57.0 (#286): what the Send back step showed before the delete step
    if before:
        log('This PS5 asked for the newer kind of answer before (its data over IPv6) and did not fetch the save from this '
            'computer\'s link-local IPv6 address, and this computer still has no global IPv6 address on the network '
            'adapter it uses for the PS5 (%s). PS5s like this have turned the older IPv4 answer down too (NW-102265-6). '
            'What is known to work: IPv6 turned on in the router, or a phone hotspot that gives IPv6.' % before['adapter'])
    line_reserve('upload')                     # the Save Garage line (off by default): a transfer turn first
    t0 = time.monotonic()
    slotreuse.invalidate_group(console_dir() / 'sessions')
    p = spawn(['poc.dt_source'], env=env)
    stage('waiting_console')
    files = 0; finished = False
    closed = False
    drain_until = None
    # the stall watchdog (#189): when the PS5 last sent anything on the data connection; None until it starts there, and
    # again after it closed without a file (the page then waits for the player, with the steps that hint gives)
    progress_at = None
    streaming = False               # a file of this attempt has started: the longer limit
    echo_done = got_catalogue = False
    pending_94 = False

    def stall_at():
        return None if progress_at is None else progress_at + (UPLOAD_STALL_FILES if streaming else UPLOAD_STALL)

    # 1.57.0: when anything last came from the PS5 (UPLOAD_IDLE), and how far it got (idle_detail)
    idle_at = time.monotonic()
    seen = None

    def idle_due():
        return idle_at + UPLOAD_IDLE if progress_at is None and drain_until is None else None

    def deadline():
        times = [t for t in (drain_until, stall_at(), idle_due()) if t is not None]
        return min(times) if times else None
    fell_back = False               # the automatic IPv4 fallback switched this send to IPv4 (upload_fallback_event)
    v4_answered = False             # the PS5 got an answer with the IPv4 data address
    waiting_for_data = False
    data_seen = False
    no_global_ipv6 = False          # ipv6detect: the PS5 wants IPv6 data and this PC has no global IPv6, only link-local
    # 1.57.0 (#286): dt_source said its last IPv6 answer could only give a link-local address (no global IPv6 on the
    # adapter facing the PS5), and whether that answer gave link-local. The card (no_global_ipv6) waits for the PS5 to
    # show it is stuck there: a PS5 that reaches the link-local address connects within a second and never sees it.
    no_global_known = False
    link_local_answer = False

    def no_global_card():
        nonlocal no_global_ipv6
        if not no_global_ipv6:          # the log line goes once
            no_global_ipv6 = True
            log('The PS5 asked for the save over IPv6 (the newer kind of answer), and this computer has no global IPv6 '
                'address on the network it uses for the PS5, only a link-local one the PS5 is not reaching. PS5s that '
                'ask for this have turned the older IPv4 answer down too (NW-102265-6), so Send over IPv4 rarely helps '
                'here. Nothing is lost: the save stays on this computer. What is known to work: IPv6 turned on in the '
                'router, or a phone hotspot that gives IPv6, then Send over your main IPv6 address.')
        hint = {'code': 'ipv6_no_global', 'platform': sys.platform}
        if fell_back:
            hint['ipv4Tried'] = True
        stage('waiting_console', hint=hint)
    unsupported = False
    disconnects = 0
    searched = False
    pending_b2 = False
    catalogue_sent = False
    stat_seen = False
    transfer_logged = False
    for line in upload_lines(p.stdout, deadline):
        line = line.rstrip(); low = line.lower()
        if line and not low.startswith('[ddp]'):     # its searches and the announcements don't count (UPLOAD_IDLE)
            idle_at = time.monotonic()
        if seen is None and SEARCH_LINE.match(low):
            seen = 'search'
        if '[tcp] connection from' in low and seen in (None, 'search'):
            seen = 'control'
        if '[data] connection from' in low:
            seen = 'data'
        answer = ps5_answer(low)
        with LOCK:
            JOB['ps5'] = seen
            if answer:
                JOB['ps5Answer'] = answer
        # anything the PS5 sends or asks for on the data connection is progress; its close isn't (after a close before
        # any file the watchdog stays off, below)
        if (low.startswith('[data] ') and not low.startswith(('[data] session ended', '[data] connection ended'))
                or 'gfp5 file complete' in low):
            progress_at = time.monotonic()
            if low.startswith('[data] echo done'):
                echo_done = True
        if low.startswith('[cmd] 0x94 '):
            pending_94 = True
        elif pending_94 and low.startswith('[cmd] body: '):
            # the PS5's end of the session: 0100000000000000 after a send-back that worked, 0000000000000000 after one
            # that failed in the one pair of logs seen so far (#126). Logged for reports, not acted on.
            pending_94 = False
            log('The PS5 ended the transfer session (0x94, body %s).' % line[len('[cmd] body: '):].strip()[:32])
        elif low.startswith('[cmd] '):
            pending_94 = False
        if low.startswith('[data] cmd='):
            pending_b2 = low.startswith('[data] cmd=0xb2 ')
        elif pending_b2 and low.startswith('[data] body ('):
            pending_b2 = False
            ftype = b2_request_type(line)
            if ftype == 1 and not catalogue_sent:
                catalogue_sent = got_catalogue = True
                log('The PS5 downloaded the transfer catalogue.')
            elif ftype == 3 and not stat_seen:
                stat_seen = True
                log('The PS5 requested save file headers before transferring.')
        if low.startswith(UNSUPPORTED_REQUEST):
            # a note for the hint of a close before any file. The source ends the control connection after a request it
            # doesn't support, so the PS5 closes on a new one: the note waits for that close, or goes with a file.
            unsupported = True
            log(line)
        event = upload_fallback_event(line)
        if event is not None:
            secs, where = event.get('seconds') or 20, {'global': 'global', 'local-only': 'local-only (fd..)'}.get(
                event.get('advertised'), 'link-local')
            waiting_for_data = False            # the close that ends this try is the switch, not a PS5 giving up
            if where != 'global' and not data_seen:
                remember_ipv6_answer(c, 'stalled')
            if event.get('to') == 'ipv4':
                fell_back = True
                remember_ipv4(c)
                log('No data connection came %d s after the PS5 was told to fetch the save over IPv6 (this computer\'s '
                    '%s address). Save Garage ended that try and switched this send to IPv4, and remembers IPv4 for '
                    'this PS5. If the PS5 shows an error, pick Whiteshark on it again.' % (secs, where))
                if no_global_known:     # #286: the IPv4 answer is still tried, but the card says what is known to work
                    no_global_card()
                else:
                    stage('waiting_console', hint={'code': 'ipv4_fallback', 'platform': sys.platform})
            else:
                log('No data connection came %d s after the PS5 was told to fetch the save over IPv6 (this computer\'s '
                    '%s address), and the PS5 did not reach this computer over IPv4, so there is no IPv4 address to '
                    'switch to.' % (secs, where))
                if no_global_known:
                    no_global_card()
                else:
                    stage('waiting_console', hint={'code': 'ipv6_data_unreached', 'platform': sys.platform})
            continue
        if low.startswith('[compat] console info advertises data address ipv4 '):
            v4_answered = True
        if low.startswith('[compat] console info advertises data address '):
            # link-local, or a unique local fd... address (#291): neither is a global one
            link_local_answer = low.startswith(('[compat] console info advertises data address ipv6 link-local ',
                                                '[compat] console info advertises data address ipv6 local-only '))
            if low.startswith('[compat] console info advertises data address ipv6 ') and not link_local_answer:
                no_global_known = False         # a global IPv6 answer: this computer has one after all
        if 'asked for the newer console info' in low and low.startswith('[compat] '):
            if no_global_ipv6 and not data_seen:
                no_global_card()                # the card stays over the PS5's next try (its reconnect cleared it)
        if low.startswith(("[compat] the data connection reached this pc's link-local",
                           "[compat] the data connection reached this pc's local-only")):
            remember_ipv6_answer(c, 'reached')
        if low.startswith(NO_GLOBAL_IPV6[0]):
            no_global_known = True
        if (low.startswith('[compat] no data connection ') and not data_seen
                and ('after the answer: it advertised a link-local' in low
                     or 'after the answer: it advertised a local-only' in low)):
            remember_ipv6_answer(c, 'stalled')  # the 30 s watch: no data connection after a link-local answer
            if no_global_known:
                no_global_card()
        hint = upload_network_hint(line)
        if hint:
            stage('waiting_console', hint=hint)
            log('The console connection needs a local IPv6 address. Waiting for reconnection.')
            continue
        if not searched and SEARCH_LINE.match(low):     # the first search only: the PS5 looks every few seconds
            searched = True
            log('The PS5 searched for Whiteshark.')
        if 'srch' in low or not line:
            continue
        note = transfer_path_note(line) or data_address_note(line)
        if note:
            log(note)
        if not data_seen and low.startswith(NO_GLOBAL_IPV6[1]):
            # ipv6detect: the PS5 asked over IPv6 and re-sent its power request without opening the data connection, and
            # dt_source found no global IPv6 on the adapter facing the PS5, so it can only point the console at a
            # link-local address a stuck console (the CFI-71xx pattern, #56) won't reach. Steer to the IPv4 path up front
            # (this fires around the second power request, seconds in, well before the ~30 s console timeout), rather than
            # waiting for the two-disconnect ipv6_data_unreached hint. The send-back keeps waiting and the transport is
            # unchanged: a console that does accept the link-local address still opens its data connection and the next
            # '[data] connection from' clears this hint, so a send-back that already works is untouched. The hint is
            # re-set on each reconnection (a fresh control connection clears it to console_connected first); the log line
            # goes once.
            # 1.57.0 (#286): the card no longer steers to IPv4, which PS5s asking for the newer answer turn down (#7)
            no_global_known = True
            no_global_card()
        if '[data] connection from' in low or '[tcp] connection from' in low:
            log(connection_note(line))
        note = registry_note(line)
        if note:
            log(note)
        if low.startswith(ECHO_LINES):          # the data channel's 0x92 (issue #126): its size, how far it got
            log(line[len('[data] '):])
        if 'session ended' in low or 'connection ended' in low or 'traceback' in low or 'error' in low:
            refused_key_request(t0)             # a channel closed because GarlicSaves turned its key request down
        if 'could not read windows network adapters' in low:
            raise Fail('adapter_query_failed', line)
        if 'psutil package is missing' in low:
            raise Fail('tool_failed', line)     # a source checkout that predates the psutil requirement
        if '[compat] the ps5 asked for the newer console info' in low:
            waiting_for_data = not data_seen
        elif '[data] connection from' in low:
            data_seen = True
            waiting_for_data, disconnects, no_global_ipv6 = False, 0, False
            if (fell_back or auto_ipv4) and 'over IPv4' in connection_note(line):
                remember_ipv4(c, worked=True)
                if fell_back:
                    log('The PS5 opened its data connection over IPv4 after the switch.')
            stage('console_connected', hint=None)
        elif waiting_for_data and not files and '[cmd] session ended: connection closed' in low:
            waiting_for_data = False
            disconnects += 1
            if link_local_answer:               # the PS5 gave up on this computer's link-local address (#286)
                remember_ipv6_answer(c, 'stalled')
                if no_global_known:
                    no_global_card()
            if disconnects >= 2 and not no_global_ipv6:     # the specific no-global-IPv6 steer wins over the generic one
                stage('waiting_console', hint={'code': 'ipv6_data_unreached', 'platform': sys.platform})
                log('The console reconnected without opening the IPv6 data connection (TCP 1005).')
        if '[tcp] connection from' in low:
            # A new control connection starts a fresh attempt. Never pool receipts across attempts.
            if (files or finished or closed) and not (finished and files == total):
                completed.clear()
                files, finished, closed = 0, False, False
                streaming = False
                with LOCK:
                    JOB['progress'] = {'files': 0, 'total': total}
            pending_b2 = False
            catalogue_sent = False
            stat_seen = False
            transfer_logged = False
            drain_until = None
            if disconnects < 2:
                stage('console_connected', hint=None)
        elif 'gfp5 id=' in low and ' path=' in low and files == 0:
            if ' type=3 ' in low:
                if not stat_seen:
                    stat_seen = True
                    log('The PS5 requested save file headers before transferring.')
            else:
                if overwrite and not transfer_logged:
                    transfer_logged = True
                    log('The PS5 accepted the catalogue and started transferring save files.')
                unsupported = False
                streaming = True
                stage('transferring', hint=None, keyBusy=False)
        elif drain_until is not None and '[data] gfp5 chunk' in low:
            drain_until = time.monotonic() + UPLOAD_RECEIPT_WAIT
        elif 'gfp5 file complete' in low:
            match = re.search(r'GFP5 file complete id=(\d+) bytes=(\d+) path=(.+)$', line)
            if not match:
                continue
            key = (match[1], match[3])
            if expected.get(key) != int(match[2]):
                raise Fail('upload_incomplete', receipt_mismatch(match[3], int(match[2]), expected.get(key)))
            if key not in completed:
                completed.add(key)
                files = len(completed)
                streaming = True
                if closed and not (finished and files == total):
                    if drain_until is None:     # the first file since a close with none: that close's hint goes
                        stage('waiting_receipts', hint=None)
                    drain_until = time.monotonic() + UPLOAD_RECEIPT_WAIT
                elif files == 1:
                    stage('transferring', hint=None, keyBusy=False)
            with LOCK:
                JOB['progress'] = {'files': files, 'total': total}
        elif 'response complete cmd=0xb3' in low:
            finished = True
        elif 'response complete cmd=0x94' in low:
            closed = True
            if files and not (finished and files == total):
                stage('waiting_receipts', hint=None)
                # Data and control lines come from different threads. A late receipt or
                # a new control connection can still arrive after this notification.
                drain_until = time.monotonic() + UPLOAD_RECEIPT_WAIT
            elif not files:
                # A control-session close does not report what is on the destination console.
                with LOCK:
                    network_hint = isinstance(JOB.get('hint'), dict)
                if not network_hint:
                    if overwrite and not unsupported and (catalogue_sent or stat_seen):
                        hint_code = 'upload_overwrite_rejected'
                        if stat_seen:
                            log('Replace without deleting: the PS5 read the catalogue and save headers, then stopped before transferring files (0 of %d).' % total)
                        else:
                            log('Replace without deleting: the PS5 downloaded the catalogue and stopped without requesting save files (0 of %d).' % total)
                    elif not unsupported and (catalogue_sent or stat_seen):
                        # the PS5 read what Save Garage offers and stopped without asking for a file: the PS5's "no data
                        # to transfer" (CE-120064-3, exho.service, 1.50.0), which a GTA VI save still on it causes
                        hint_code = 'upload_save_on_ps5'
                        log('The PS5 read the save list%s and stopped before asking for any file (0 of %d): a GTA VI save '
                            'is most likely still on the PS5 (CE-120064-3). Delete it on the PS5, then start Data Transfer again.'
                            % (' and save headers' if stat_seen else '', total))
                    else:
                        hint_code = 'upload_no_files_unsupported' if unsupported else 'upload_no_files_yet'
                        log('Control session ended before the first file completed (0 of %d).' % total)
                    stage('waiting_console', hint=hint_code)
                unsupported = False             # it was this close's: a later attempt starts without it
                progress_at = None              # the PS5 closed: the page waits for the player, not for the PS5
        elif 'address already in use' in low or 'winerror 10048' in low:
            raise Fail('port_in_use', line)
        elif 'traceback' in low or 'error' in low:
            log(line)
        if closed and finished and files == total:
            break
    if auto_ipv4 and v4_answered and not data_seen and not (remembered or {}).get('worked') and not CANCEL.is_set():
        # the remembered IPv4 answer never worked for this PS5, and didn't now: the next send tries IPv6 again
        forget_ipv4(c)
        log('The PS5 opened no data connection over IPv4 either, so Save Garage no longer remembers IPv4 for it. '
            'The next send tries IPv6 again.')
    if CANCEL.is_set() and files != total:
        raise Fail('cancelled', 'send-back cancelled (%d of %d files)' % (files, total))
    due = idle_due()
    if due is not None and time.monotonic() >= due and files != total:
        # 1.57.0: nothing from the PS5 for UPLOAD_IDLE while waiting for it: the send ends, so it can be started again
        detail = idle_detail(UPLOAD_IDLE // 60, seen)
        log('Stopped waiting: %s.' % detail)
        raise Fail('upload_no_ps5', detail)
    if drain_until is None and stall_at() is not None and time.monotonic() >= stall_at() and files != total:
        # GitHub #189: the PS5 went quiet on the data connection and never asked for (the rest of) the save
        limit = UPLOAD_STALL_FILES if streaming else UPLOAD_STALL
        detail = stall_detail(limit // 60, files, total, echo_done, got_catalogue)
        log('Stopped waiting: %s.' % detail)
        raise Fail('upload_stalled', detail)
    if files and (files != total or not finished or not closed):
        # Every file arrived whole (each receipt is checked against the manifest) but the PS5 never sent its finish or
        # close: GitHub issue #125's save was in the game with every edit. Say that, not "only part of the save".
        code = 'upload_unconfirmed' if files == total else 'upload_incomplete'
        raise Fail(code, receipts_short(files, total, [p for k, p in expected if (k, p) not in completed]))
    if not (closed and finished and files == total):
        refused_key_request(t0)
        raise Fail('upload_failed', 'process ended')
    time.sleep(3)
    remember_recovery(None)
    (source_snapshot(sess) / 'uploaded').touch()                 # a download that was sent back is not picked up again
    stage('uploaded')
    with LOCK:
        STATE['readyToUpload'] = False


# ---------------- HTTP ----------------
def same_subnet(host):
    """Whether this computer and the console share a /24. If not, downloads work but the console can't find the computer when sending back."""
    import socket
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as r:
            r.connect((host, 1006)); mine = r.getsockname()[0]
        return mine.rsplit('.', 1)[0] == host.rsplit('.', 1)[0]
    except OSError:
        return None


# ---------------- Xbox cloud saves: EXPERIMENTAL, Windows only (engine/xbox_cloud, by LotteWS; docs/API.md) ----------------
# Tested on Xbox by players (LotteWS on a Series X, NeoK182, jays8043; Bruh Momentum, иииии on a Series X and mezy on a
# Series S on Discord, 5-6 Dec 2026), not by us. The /api/xbox-cloud/ endpoints answer this computer only
# (H._local_only), and state.xboxCloud (the Xbox account's gamertag and XUID, and local folders) goes only to a page on
# this computer.
_XBOX_CLOUD = None
REQUEST = threading.local()                     # .loopback: whether the request being answered comes from this computer


def xbox_cloud():
    global _XBOX_CLOUD
    with LOCK:
        if _XBOX_CLOUD is None:
            from xbox_cloud.controller import Controller
            _XBOX_CLOUD = Controller(sys.modules[__name__])
        return _XBOX_CLOUD


def xbox_sync():
    """In the Xbox cloud editor: the edits just saved (or undone) written into the download's editable files at once
    (Controller.sync), so they survive closing or restarting Save Garage before Send to Xbox. Until 1.53.0 they only got
    there on Send, and a restart in between left nothing to send (xbox_no_changes, Discord, 6 Dec 2026). A failure here
    leaves the edits in the editor as before: Send to Xbox writes them again and says what is wrong."""
    if not STATE.get('xboxCloudSession'):
        return
    try:
        xbox_cloud().sync()
    except Exception as e:
        log('The edits are saved in the editor, but could not be written into the Xbox download yet (%s). Send to Xbox '
            'tries again.' % (getattr(e, 'code', None) or str(e) or type(e).__name__))


def public_state(polling=False):
    reap_stale_job()
    requeue_lost_decrypts()
    with LOCK:
        s = json.loads(json.dumps({k: v for k, v in STATE.items()}))
        stale = {sl['file'] for sl in STATE['slots'] if decrypt_stale(sl)}
        notes = note_store()
        for sl in s['slots']:
            sl.pop('dir', None); sl.pop('account', None); sl.pop('decryptRun', None); sl.pop('decryptSince', None)
            # 1.58.0 (#306): the save's own name and note, kept on this computer only (slotnotes.py)
            try:
                sl['noteKey'] = slot_note_key(sl)
            except (OSError, ValueError):
                sl['noteKey'] = None
            sl['note'] = notes.get(sl['noteKey'])
            if sl['file'] in stale:
                sl['decryptStale'] = True       # no progress for a long time: the page offers Try again (GitHub #279)
            for it in sl['items']:
                it.pop('type', None)
        verify = (Path(s['session']), s['user']['id'], s['title'], s['entryId']) if s.get('session') and s.get('user') else None
        if s.get('session'):
            active = Path(s['session'])
            s['draftSession'] = hashlib.sha256(str(active).encode()).hexdigest()[:24]
            if active.parent.name == 'recoveries':
                try:
                    source = json.loads((active / 'recovery-source.json').read_text(encoding='utf-8'))
                    s.update(recoveredFrom=source['from'], recoveredSlot=source['slot'])
                except (OSError, ValueError, KeyError, TypeError):
                    pass
            if not s.get('localEdit'):
                snapshot = source_snapshot(active)
                s['snapshot'] = {'date': snapshot.name, 'sent': (snapshot / 'uploaded').exists(),
                                 'older': snapshot.name < max(snapshot_history(), default=snapshot.name)}
                if active.parent.name == 'recoveries':
                    s['snapshot']['recovery'] = recovery_key(active)
        s.pop('session', None)
        s['hasSession'] = bool(STATE['session'])
        if s['console']:
            s['console']['sameSubnet'] = same_subnet(s['console']['host'])
            rec = ipv4_remembered(STATE['console'])     # 1.57.0: this PS5 sends back over IPv4 (the automatic fallback)
            s['console']['sendIpv4'] = {'worked': bool(rec.get('worked'))} if rec else None
            # 1.57.0 (#286): this PS5 stalled on the link-local address and this computer has no global IPv6 for it
            s['console']['ipv6Path'] = ipv6_path(STATE['console'])
            # 1.58.0 (#305): while a send-back runs, whether this computer has a global IPv6 address on the network it uses
            # for the PS5 (True, False, None when it can't tell), for the "PS5 connected" checklist's advice
            if JOB.get('kind') == 'upload' and JOB.get('status') == 'running' and STATE['console'].get('host'):
                net = computer_ipv6(STATE['console']['host'])
                s['console']['globalIpv6'] = net['global'] if net else None
        s['job'] = json.loads(json.dumps(JOB)); s['job']['log'] = s['job']['log'][-40:]
        now = time.time()
        for c in (s['job'].get('crypto') or {}).values():      # seconds since the save job started, for the page
            c['elapsed'] = max(0, int(now - c.pop('since', now)))
        job = s['job']                                          # seconds since the job and its stage started, and the estimate
        job['estimate'] = job_estimate(job, now)
        started, since = job.pop('started', None), job.pop('stageSince', None)
        running = job.get('status') == 'running'
        job['elapsed'] = int(max(0, now - started)) if running and started else None
        job['stageElapsed'] = int(max(0, now - since)) if running and since else None
        job.pop('timings', None)
        job['queue'] = job_queue(job)                           # GitHub #253: waiting in GarlicSaves' queue
        job['line'] = line_view(job)                            # the Save Garage line, while this job waits in it
        job.pop('startedMono', None); job.pop('queueWait', None); job.pop('activeMono', None)
        s['xboxCloud'] = xbox_cloud().public() if getattr(REQUEST, 'loopback', False) else {'supported': False}
        s['titles'] = GTA_TITLES
        s['rememberPairing'] = remember_pairing()
        s['canQuit'] = DESKTOP
        s['shell'] = SHELL or None
        s['version'] = VERSION
        s['update'] = update_state()
        s['garlic'] = garlic_state()
        s['garlicHealth'] = garlic_health()
        s['encryptedCrypto'] = enc_crypto_ready()      # an encrypted PS5 save can be opened and exported (sign-in or worker)
        s['backupService'] = backup_state()
        s['ownPs5'] = own_state()
        s['pool'] = pool_state()
        s['keyService'] = key_service_state()
        s['queueWait'] = queue_state()
        s['saveLine'] = line_state()
        fo = failover_state()
        if fo is not None:
            s['failover'] = fo
    # Polls snapshot the state under LOCK; hashing must not block other requests.
    s['backupReady'] = None if s['job']['status'] == 'running' else bool(verify and backup_ready(*verify, polling=polling))
    # 1.57.0 (encfirst-157): what is left to do on this computer and at GarlicSaves before the delete step can show
    s['sendPrep'] = None if s['job']['status'] == 'running' else send_prep_state()
    # 1.57.0: how many downloads this computer keeps (every PS5's), and where, so the page can say they are safe before a
    # PS5 is found; to this computer only, as the lists are
    here = getattr(REQUEST, 'loopback', False)
    s['savesHere'] = len(offline_backups()) if here else None
    s['savesFolder'] = str(saves_folder()) if here else None
    s['dataFolder'] = str(DATA) if here else None       # 1.57.0: where a full drive or a refused write is (disk_full)
    return s


# GitHub #253: the page's "Waiting in the GarlicSaves queue" (state.job.queue) while a pairing, download or send-back
# waits for its transfer keys there: shown once a key request has waited QUEUE_SHOW seconds, and between a download's
# tries (key_queue_wait) or a pairing's (pair_key_retry).
QUEUE_SHOW = 5
QUEUE_KINDS = ('pair', 'download', 'upload')
QUEUE_STAGES = ('connecting', 'key_queue_wait', 'pair_waiting_console', 'pair_reading', 'pair_key_retry', 'waiting_console',
                'console_connected')


def job_queue(job):
    """state.job.queue: {'waited' (seconds since this job first waited in GarlicSaves' queue), 'status' ('queued',
    'running', 'limited' (GarlicSaves' rate limit), 'held' (Save Garage's own pause) or 'retry' (between tries)),
    'position', 'eta' (when GarlicSaves gives them), 'retryIn' (seconds to the next try), 'tries', 'limit' (the
    queue-wait setting in minutes, None: no limit)}, or None. job: the copy public_state sends, before the times it
    keeps for this are taken out. Only while Save Garage waits in the queue (the setting is on)."""
    if job.get('status') != 'running' or job.get('kind') not in QUEUE_KINDS or job.get('stage') not in QUEUE_STAGES:
        return None
    if not G.holds():
        return None
    q, t0, now = job.get('queueWait') or {}, job.get('startedMono'), time.monotonic()
    r = RELAY['r']
    live = r.live(t0) if r is not None and t0 is not None else None
    if live and now - live['started'] < QUEUE_SHOW:
        live = None
    between = job.get('stage') in ('key_queue_wait', 'pair_key_retry')
    if not live and not between:
        return None
    since = [x for x in (q.get('since'), live['started'] if live else None) if x is not None]
    status = ({'rate_limited': 'limited'}.get(live['status'], live['status']) if live else 'retry')
    return {'waited': int(max(0, now - min(since))) if since else 0, 'status': status,
            'position': live['position'] if live else None, 'eta': live['eta'] if live else None,
            'retryIn': job.get('wait') if job.get('stage') == 'key_queue_wait' else None,
            'tries': q.get('tries', 0), 'limit': queue_wait_minutes()}


def line_view(job):
    """state.job.line: where this job stands in the Save Garage line (saveline.Line.public, plus 'canSkip' and the
    job's kind), or None when it isn't waiting there."""
    if job.get('status') != 'running':
        return None
    v = LINE.public()
    if v is None:
        return None
    if v['state'] == 'admitted' and not (v['lane'] == 'transfer' and v.get('startIn') is not None):
        return None                             # its turn: the job goes on as usual
    v['canSkip'] = v['state'] != 'admitted' and line_can_skip(v['lane'])
    v['limit'] = queue_wait_minutes()          # the player's wait limit: the page says so when the ETA is past it
    return v


def update_state():
    """state.update for the page (docs/API.md): the updater's status, plus whether Restart now can be used."""
    u = UPDATER.public()
    u['canRestart'] = u['status'] == 'ready' and JOB['status'] != 'running' and not RESTART.is_set()
    u['restarting'] = RESTART.is_set()
    return u


# ---------------- Xbox-format saves: EXPERIMENTAL, not tested on an Xbox yet (docs/API.md, "Xbox saves") ----------------
# engine/xboxsave.py reads and writes the game's own save container. The /api/xbox/ endpoints answer this computer only,
# send nothing anywhere (the one download, the key file, happens only when the user asks for it), and keep their files
# in the data folder's xbox/ folder. Save Garage has no key values of its own: the user gives them (xbox_install_keys).
import xboxsave

XBOX_KEEP = 20                                  # imports kept in the data folder; the oldest go first
XBOX_ID_RE = re.compile(r'[0-9a-f]{24}')
XBOX_NOTE = '''GTA VI story save in the Xbox Series format, made by Save Garage {version}.

EXPERIMENTAL: NOT TESTED ON AN XBOX. Keep a copy of anything you replace with it.

{slot}/Save Game Data      the save: the game's ASAV container, version 2 (Xbox), "{title}"
{slot}/Save Game Header    the 296-byte header the game keeps next to it

On an Xbox the game keeps these two blobs in a connected-storage container named {slot}. There is no known way to copy
a save to or from a retail Xbox Series console, so this is for tools that can, now or later.
'''


def xbox_dir():
    return DATA / 'xbox'


def xbox_keys():
    """The key values the user gave (xbox/keys.json in the data folder, mode 600), or None."""
    try:
        return xboxsave.parse_keys((xbox_dir() / 'keys.json').read_bytes())
    except (OSError, xboxsave.XboxSaveError):
        return None


def xbox_imports():
    """The imports kept, newest first."""
    out = []
    for d in (xbox_dir() / 'imports').glob('*'):
        if XBOX_ID_RE.fullmatch(d.name) and (d / 'info.json').is_file():
            try:
                info = json.loads((d / 'info.json').read_text('utf-8'))
            except ValueError:
                continue
            out.append({k: info.get(k) for k in ('id', 'name', 'slot', 'title', 'platform', 'created')})
    return sorted(out, key=lambda i: i.get('created') or 0, reverse=True)


def xbox_status():
    return {'experimental': True, 'tested': False, 'keys': xbox_keys() is not None, 'keysSource': xboxsave.KEYS_SOURCE_URL,
            'keysSourceSha256': xboxsave.KEYS_SOURCE_SHA256, 'maxBytes': xboxsave.MAX_FILE, 'imports': xbox_imports()}


def xbox_install_keys(data):
    """Keep the four values of a key file the user gave, once they match xboxsave.KEYS_FINGERPRINT (nothing in the file
    runs: the values are read as text)."""
    keys = xboxsave.parse_keys(data)
    xbox_dir().mkdir(parents=True, exist_ok=True)
    write_private(xbox_dir() / 'keys.json', xboxsave.keys_json(keys))
    own_keys_changed()


def own_keys_changed():
    """The key file just came: a worker of the user's own that gave the transfer keys only can do the save crypto now
    (an official build), so the services are built again, unless a job or a decrypt runs (then at the next start or the
    next change of the setting)."""
    with LOCK:
        if OWN is None or OWN.keys is not None or JOB['status'] == 'running' or DECRYPTS['workers'] or DECRYPTS['queue']:
            return
        apply_worker_setting()


XBOX_KEYS_TRIES = 3                     # attempts for the key-file download: a transient network failure is tried again
XBOX_KEYS_BACKOFF = 1.5                 # seconds before a retry, times the attempt number (tests set it to 0)


def xbox_fetch_keys():
    """Only when the user asks on the page: download the published file once (HTTPS, at most 256 KiB, through the proxy
    Save Garage uses, with Save Garage's own User-Agent so GitHub does not turn curl away, GitHub #190/#209) and keep
    its values when it is exactly that file. A transient network failure is retried a couple of times; the exact curl
    error is surfaced in the detail so a real block can be diagnosed (Show details). Nothing about the user or the saves
    goes out, and the manual 'Load the file myself' path stays."""
    fetcher = updater.Fetcher(G.proxy, user_agent=garlic.user_agent(VERSION))
    data = None
    for attempt in range(XBOX_KEYS_TRIES):
        try:
            data = fetcher.get(xboxsave.KEYS_SOURCE_URL, xboxsave.MAX_KEY_FILE, 60, accept='text/plain')
            break
        except updater.UpdateError as e:
            if e.code == 'network' and attempt < XBOX_KEYS_TRIES - 1:
                time.sleep(XBOX_KEYS_BACKOFF * (attempt + 1))
                continue
            # Windows couldn't check GitHub's certificate's revocation (garlic.revocation_failure): not tried again,
            # since a blocked revocation server stays blocked; the page says what to do
            raise Fail('tls_revocation_check' if e.code == 'tls_revocation_check' else 'xbox_keys_download', e.detail or e.code)
    if hashlib.sha256(data).hexdigest() != xboxsave.KEYS_SOURCE_SHA256:
        raise Fail('xbox_keys_unknown', 'the downloaded file is not the one expected')
    xbox_install_keys(data)


def xbox_import(data):
    """An Xbox-format save file (the "Save Game Data" blob; a PS5 container or a GarlicSaves chives.dat holding one is read
    the same way) -> its JSAV, kept under xbox/imports/<id> in the data folder with the container it came in, and what
    the page shows (docs/API.md)."""
    info = xboxsave.detect(data)
    fmt = info.get('format')
    if fmt == 'jsav':
        raise Fail('xbox_already_decoded')              # open it as a local file instead
    if fmt not in ('asav', 'slayer'):
        raise Fail(info.get('why') or 'xbox_not_a_save')
    if fmt == 'slayer':
        data = xboxsave.unwrap_slayer(data)
    jsav, h = xboxsave.decode(data, xbox_keys())
    root = xbox_dir() / 'imports'
    iid = secrets.token_hex(12)
    d = root / iid
    d.mkdir(parents=True)
    (d / 'source.asav').write_bytes(data[:h.end])
    (d / 'save.jsav').write_bytes(jsav)
    menu = xboxsave.ps5_menu_fields(h)
    out = dict(xboxsave.describe(h), id=iid, created=int(time.time()), source=fmt, experimental=True, tested=False,
               ps5={'subtitle': menu['SUBTITLE'], 'listParam': menu['SAVEDATA_LIST_PARAM'].hex()})
    (d / 'info.json').write_text(json.dumps(out), 'utf-8')
    kept = sorted((p for p in root.glob('*') if XBOX_ID_RE.fullmatch(p.name)), key=lambda p: p.stat().st_mtime, reverse=True)
    for p in kept[XBOX_KEEP:]:
        shutil.rmtree(p, ignore_errors=True)
    return out


def xbox_import_dir(iid):
    d = xbox_dir() / 'imports' / str(iid)
    if not isinstance(iid, str) or not XBOX_ID_RE.fullmatch(iid) or not (d / 'info.json').is_file():
        raise Fail('xbox_no_import')
    return d


def xbox_export_import(iid, jsav=None):
    """An import as an Xbox "Save Game Data" blob: as it came when jsav is None or unchanged (a PS5 container converted
    1 to 1), else jsav packed into a new container that keeps the import's header (title, slot, time, percentage)."""
    d = xbox_import_dir(iid)
    src = (d / 'source.asav').read_bytes()
    if jsav is None or jsav == (d / 'save.jsav').read_bytes():
        if xboxsave.parse_header(src).version == xboxsave.XBOX:
            return src
        return xboxsave.convert(src, xbox_keys(), xboxsave.XBOX)
    return xboxsave.encode(jsav, src, xbox_keys(), xboxsave.XBOX)


def xbox_export_slot(slot_file):
    """A slot of the PS5 download as an Xbox "Save Game Data" blob: as the game wrote it (its container from chives.dat,
    converted 1 to 1 and checked against the decrypted copy), or, once Save Garage edited it, the edited JSAV packed
    into a new container that keeps the slot's header."""
    slot = slot_by_file(slot_file) if STATE['session'] else None
    if not slot:
        raise Fail('no_slot')
    chives = Path(slot['dir']) / 'chives.dat'
    ps5 = xboxsave.unwrap_slayer(chives.read_bytes()) if chives.is_file() else None
    if ps5 is None:
        raise Fail('xbox_no_container')                 # GarlicSaves sent no chives.dat with this slot
    edited = Path(STATE['session']) / 'mod' / Path(slot['dir']).name / slot['inner']
    if slot.get('modified') and edited.is_file():
        return xboxsave.encode(edited.read_bytes(), ps5, xbox_keys(), xboxsave.XBOX)
    return xboxsave.convert(ps5, xbox_keys(), xboxsave.XBOX, expect=slot_bytes(slot))


def xbox_zip(data):
    """The two blobs of an Xbox slot's container and a note, as a zip: (bytes, file name)."""
    import io
    h = xboxsave.parse_header(data)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr('%s/%s' % (h.slot, xboxsave.BLOB_DATA), data)
        z.writestr('%s/%s' % (h.slot, xboxsave.BLOB_HEADER), xboxsave.save_game_header(data))
        z.writestr('README.txt', XBOX_NOTE.format(version=VERSION, slot=h.slot, title=h.title))
    return buf.getvalue(), '%s-xbox.zip' % h.slot


# ---------------- Saves from other platforms: Xbox Series, VIctory and Whiplash. EXPERIMENTAL, not tested there yet ----
# (docs/API.md, "Saves from other platforms"). engine/platforms.py finds the save in what the player has (a file, a slot
# folder, a profile zip, a backup) and writes an edited save back the way each platform takes it. The /api/platform/
# endpoints answer this computer only, as /api/xbox/ does; uploads and exports stay in the data folder's platform/
# folder, the newest PLATFORM_KEEP of each. Nothing is written to a game's own folders, and nothing goes anywhere.
import platforms

PLATFORM_KEEP = 12
PLATFORM_TARGETS = ('xbox', 'victory', 'whiplash', 'pcport', 'ps5-file', 'ps5-container')
# 'pcport' is the neutral PC port of the Xbox build (platforms.PCPORT): it keeps the VIctory-layout title folder, so a
# save goes back as that folder with one slot changed (whiplash_backup, the universal form), or as one slot's folder.
PLATFORM_MODES = {'xbox': ('blobs',), 'victory': ('profile', 'alone', 'folder'), 'whiplash': ('backup', 'folder'),
                  'pcport': ('backup', 'folder'), 'ps5-file': ('file',), 'ps5-container': ('container',)}
PLATFORM_NAMES = {'ps5': 'PS5', 'xbox': 'Xbox Series', 'victory': 'VIctory', 'whiplash': 'Whiplash', 'pcport': 'PC port'}
PLATFORM_README = {
    'victory': '''GTA VI story save for VIctory, made by Save Garage {version}: {what}.

EXPERIMENTAL: NOT TESTED ON VICTORY YET. Keep the zip VIctory makes of your saves before an import.

1. Put this zip in the Saves folder beside game_scarlett_master.exe (where F1 > EXPORT SAVE puts its zips).
2. In the game, press F1 > IMPORT SAVE and pick this zip.
3. Close the game and start it again. VIctory puts the import in place at the start, after zipping your old saves into
   the Saves folder ("backup before import ..."). No new "backup before import" zip there means the import didn't run,
   and the game is still on your old saves: import again and restart.
4. Open Load Game and load this save ({what}) before you play. The game rewrites its Autosave as you play, and
   loading another save brings back that save's look. Once it is loaded, save to a manual slot.

Save Garage dates an edited save with the time you made it, so it is the newest save the game lists.

{keeps}
''',
    'victory-folder': '''GTA VI story save, made by Save Garage {version}: {what}.

EXPERIMENTAL: NOT TESTED ON VICTORY OR WHIPLASH YET. Keep a copy of your saves folder first.

The zip holds one slot's folder, {folder}, with a newer version (v{n}) than the
one you have. With the game closed, copy the 7952987A folder in this zip into the game's data folder (the one that holds
7952987A), and let it merge with the folders there or replace that slot's folder. The game reads the newest version.
''',
    'whiplash': '''GTA VI story save for Whiplash, made by Save Garage {version}: {what}.

EXPERIMENTAL: NOT TESTED ON WHIPLASH YET.

This is your backup of the game's 7952987A folder with that one save changed: {keeps}
1. Close the game.
2. In the game's data folder, rename the 7952987A folder (to 7952987A-before, for example), so you keep it.
3. Put the 7952987A folder from this zip in its place.
4. Start the game and load the save. To go back, delete the new folder and give the old one its name again.

A build with VIctory's F1 > IMPORT SAVE can import this zip instead: put it in the Saves folder beside the game.
''',
    'xbox': '''GTA VI story save in the Xbox Series format, made by Save Garage {version}: {what}.

EXPERIMENTAL: NOT TESTED ON AN XBOX.

{slot}/Save Game Data      the save: the game's ASAV container, version 2 (Xbox)
{slot}/Save Game Header    the 296-byte header the game keeps next to it

On an Xbox the game keeps these two blobs in a connected-storage container named {slot}. There is no known way yet to
copy a save to or from a retail Xbox Series console, so this is for tools that can, now or later.
''',
    'pcport': '''GTA VI story save for a PC port of the Xbox build, made by Save Garage {version}: {what}.

EXPERIMENTAL: NOT TESTED ON A REAL PORT YET. Keep a copy of your 7952987A folder before you replace it.

This is your 7952987A folder with that one save changed: {keeps}
1. Close the game.
2. In the game's data folder (the one that holds 7952987A), rename the 7952987A folder (to 7952987A-before, for
   example), so you keep it.
3. Put the 7952987A folder from this zip in its place.
4. Start the game and load the save. To go back, delete the new folder and give the old one its name again.

Save Garage dates an edited save with the time you made it, so it is the newest save the game lists.
''',
    'pcport-folder': '''GTA VI story save for a PC port of the Xbox build, made by Save Garage {version}: {what}.

EXPERIMENTAL: NOT TESTED ON A REAL PORT YET. Keep a copy of your saves folder first.

The zip holds one slot's folder, {folder}, with a newer version (v{n}) than the
one you have. With the game closed, copy the 7952987A folder in this zip into the game's data folder (the one that holds
7952987A), and let it merge with the folders there or replace that slot's folder. The game reads the newest version.
'''}


def platform_dir():
    return DATA / 'platform'


def platform_prune(root, keep=PLATFORM_KEEP):
    kept = sorted((p for p in root.glob('*') if XBOX_ID_RE.fullmatch(p.name)), key=lambda p: p.stat().st_mtime, reverse=True)
    for p in kept[keep:]:
        shutil.rmtree(p, ignore_errors=True)


def platform_status():
    return dict(xbox_status(), maxUpload=platforms.MAX_UPLOAD, platforms=list(platforms.PLATFORMS), targets=list(PLATFORM_TARGETS))


def platform_store(name, data):
    """Keep an upload (a file or a zip) and say what it is (platforms.inspect: no key needed)."""
    name = str(name or '')[-200:]
    info = platforms.inspect(name, data)
    root = platform_dir() / 'uploads'
    uid = secrets.token_hex(12)
    d = root / uid
    d.mkdir(parents=True)
    (d / 'upload.bin').write_bytes(data)
    public = dict(info, id=uid, fileName=name.replace('\\', '/').rsplit('/', 1)[-1], created=int(time.time()))
    (d / 'info.json').write_text(json.dumps(public), 'utf-8')
    platform_prune(root)
    return public


def platform_upload(uid):
    d = platform_dir() / 'uploads' / str(uid)
    if not isinstance(uid, str) or not XBOX_ID_RE.fullmatch(uid) or not (d / 'info.json').is_file():
        raise Fail('platform_no_upload')
    info = json.loads((d / 'info.json').read_text('utf-8'))
    return (d / 'upload.bin').read_bytes(), info


def platform_public(got, info, base=None):
    """What state.platform shows of a save opened from another platform (docs/API.md)."""
    out = {'source': got['platform'], 'platforms': got['platforms'], 'kind': got['kind'], 'slot': got['slot'],
           'name': got['name'], 'title': got.get('title'), 'container': got.get('container') is not None,
           'fileName': info.get('fileName'), 'experimental': True, 'tested': False, 'base': None}
    if base is not None:
        out['base'] = {'kind': info.get('kind'), 'profile': info.get('profile'),
                       'saves': [{k: s.get(k) for k in ('slot', 'name', 'title', 'percent', 'supported')} for s in info.get('saves', [])]}
    return out


def platform_keep(dest, filename, jsav, platform):
    """Keep what a save opened with platform info needs to go back: its container and profile, in dest/platform/."""
    d = dest / 'platform'
    d.mkdir()
    if platform.get('container'):
        (d / 'container.asav').write_bytes(platform['container'])
    if platform.get('base'):
        (d / 'base.zip').write_bytes(platform['base'])
    # the save the container holds: the one opened now, or, for a save edited earlier and opened again, the one it was
    # opened from first (an export of the edited save must never fall back on the container's 1-to-1 copy)
    sha = platform['containerSha256'] if 'containerSha256' in platform else \
        hashlib.sha256(jsav).hexdigest() if platform.get('container') else None
    info = dict(platform['info'], jsavSha256=sha)
    (d / 'info.json').write_text(json.dumps(info), 'utf-8')
    return {k: v for k, v in info.items() if k != 'jsavSha256'}


def platform_reload(folder):
    """The platform info of a save edited on this computer, to open it again with it (local-reopen)."""
    d = folder / 'platform'
    try:
        info = json.loads((d / 'info.json').read_text('utf-8'))
    except (OSError, ValueError):
        return None
    if not isinstance(info, dict):
        return None
    container = (d / 'container.asav').read_bytes() if (d / 'container.asav').is_file() else None
    base = (d / 'base.zip').read_bytes() if (d / 'base.zip').is_file() else None
    sha = info.pop('jsavSha256', None)
    return {'info': info, 'container': container, 'base': base, 'containerSha256': sha}


def platform_from_backup(folder, name, data, subtitle):
    """A PS5 save opened on its own from a download on this computer keeps the game's own container (chives.dat),
    so it can go to another platform 1 to 1."""
    try:
        container = xboxsave.unwrap_slayer((folder / 'chives.dat').read_bytes())
        if container is None:
            return None
        h = xboxsave.parse_header(container)
    except (OSError, xboxsave.XboxSaveError):
        return None
    got = {'platform': 'ps5', 'platforms': ['ps5'], 'kind': 'download', 'slot': h.slot, 'name': name, 'title': subtitle,
           'container': container}
    return {'info': platform_public(got, {'fileName': name}), 'container': container, 'base': None}


def platform_open(uid, save_id, source=None):
    """Open one save of an upload in the editor, as a local file with its platform. source: where the player says it
    comes from, one of the upload's platforms (the file alone can't tell an Xbox, VIctory or Whiplash save apart: a
    title-folder backup may be VIctory's as well as Whiplash's); else the one inspect gives."""
    if JOB['status'] == 'running' or STATE.get('localEdit'):
        raise Fail('busy')                          # a file open on its own is closed first, as for every local file
    data, info = platform_upload(uid)
    got = platforms.extract(info.get('fileName') or '', data, save_id, xbox_keys())
    if source is not None:
        if source not in got['platforms']:
            raise Fail('bad_request')
        got['platform'] = source
    base = data if got.get('profile') is not None else None
    public = platform_public(got, info, base)
    open_decrypted(got['name'], got['jsav'], got.get('title') or '', {'info': public, 'container': got.get('container'), 'base': base})


def platform_source(body):
    """The save an export starts from: the file open on its own, or a save of the PS5 download (body['file'])."""
    if STATE.get('localEdit'):
        if body.get('selectionId') != STATE.get('selectionId'):
            raise Fail('selection_changed')
        sl = STATE['slots'][0]
        sess = Path(STATE['session'])
        kept = platform_reload(sess) or {}
        info = kept.get('info') or {}
        jsav = local_result(sl).read_bytes()
        slot = info.get('slot') or (xboxsave.AUTOSAVE_SLOT if sl['inner'] == 'memory.dat' else sl['inner'])
        return {'jsav': jsav, 'slot': slot, 'title': info.get('title') or sl.get('subtitle') or '', 'container': kept.get('container'),
                'containerSha256': kept.get('containerSha256'), 'base': kept.get('base'), 'source': info.get('source') or 'ps5',
                'name': sl['inner']}
    if JOB['status'] == 'running':
        raise Fail('busy')
    sl = slot_by_file(body.get('file') or '') if STATE['session'] else None
    if not sl:
        raise Fail('no_slot')
    original = slot_bytes(sl)
    edited = Path(STATE['session']) / 'mod' / Path(sl['dir']).name / sl['inner']
    jsav = edited.read_bytes() if sl.get('modified') and edited.is_file() else original
    container = None
    try:
        container = xboxsave.unwrap_slayer((Path(sl['dir']) / 'chives.dat').read_bytes())
    except OSError:
        pass
    slot = xboxsave.AUTOSAVE_SLOT if sl['inner'] == 'memory.dat' else sl['inner']
    return {'jsav': jsav, 'slot': slot, 'title': sl.get('subtitle') or '', 'container': container,
            'containerSha256': hashlib.sha256(original).hexdigest() if container else None, 'base': None, 'source': 'ps5',
            'name': sl['inner']}


def platform_base(body, src):
    """The profile an export writes into: an upload the page names (body['base']), the one the save came from
    ('source', the default), or none ('none')."""
    b = body.get('base', 'source')
    if b == 'none':
        return None, None
    if b == 'source' or b is None:
        data = src.get('base')
        if data is None:
            return None, None
    else:
        data, info = platform_upload(b)
        if info.get('kind') not in ('profile', 'backup'):
            raise Fail('platform_not_a_profile')
    z, members = platforms.zip_members(data)
    return platforms.read_profile(z, members), data


def platform_percent(jsav):
    """The 100% checklist figure of a save, for a header made from nothing."""
    try:
        import checklist
        o = checklist.read(jsav, items=False)['overall']
        v = o.get('stored') if o.get('stored') is not None else o.get('computed')
        return float(v) if v is not None else 0.0
    except Exception:
        return 0.0


def platform_export(body):
    """Write the save for a platform (docs/API.md): the file kept in the data folder's platform/exports/, and what the
    page shows about it."""
    target = body.get('target')
    if target not in PLATFORM_TARGETS:
        raise Fail('bad_request')
    mode = body.get('mode') or None
    if mode is not None and mode not in PLATFORM_MODES[target]:
        raise Fail('bad_request')
    src = platform_source(body)
    dest = body.get('slot') or src['slot']
    if not isinstance(dest, str) or not platforms.STORY_RE.fullmatch(dest):
        raise Fail('platform_bad_slot')
    jsav = src['jsav']
    if target == 'ps5-file':
        # ending where its JSON does, with the zero bytes the game writes after it (money.jsav_padding): a save of a
        # PS5 download that an edit made shorter keeps its old length, and /api/recover-slot takes at most 17 zero bytes
        # there
        data, name = money.repad(jsav), xboxsave.name_for(dest)
        summary = {'how': 'file'}
    else:
        if target == 'ps5-container' and dest == xboxsave.AUTOSAVE_SLOT and len(jsav) > savedit.AUTOSAVE_MAX:
            raise Fail('save_autosave_too_big', '%d bytes, at most %d' % (len(jsav), savedit.AUTOSAVE_MAX))
        keys = xbox_keys()
        if keys is None:
            raise Fail('xbox_keys_missing')
        profile, _ = platform_base(body, src) if target in ('victory', 'whiplash', 'pcport') else (None, None)
        if mode is None:
            mode = {'xbox': 'blobs', 'ps5-container': 'container', 'victory': 'profile' if profile is not None else None,
                    'whiplash': 'backup' if profile is not None else 'folder',
                    'pcport': 'backup' if profile is not None else 'folder'}[target]
            if mode is None:
                raise Fail('platform_need_profile')
        if mode in ('profile', 'backup') and profile is None:
            raise Fail('platform_need_profile')
        container = src.get('container')
        unchanged = container is not None and src.get('containerSha256') == hashlib.sha256(jsav).hexdigest()
        template = None
        if container is None and profile is not None:
            found = next((s for s in platforms.profile_saves(profile) if s['slot'] == dest and s['asav']), None)
            template = found['asav'] if found else None
        version = xboxsave.PS5 if target == 'ps5-container' else xboxsave.XBOX
        asav = platforms.make_asav(jsav, keys, dest, version, container=container, original=jsav if unchanged else None,
                                   template=template, title=src['title'],
                                   percent=platform_percent(jsav) if container is None and template is None else None)
        fresh = target in ('victory', 'whiplash', 'pcport') and not (unchanged and dest == src['slot'])
        if fresh:          # 1.52.0: an edited save dated now, so the game lists it as the newest (platforms.newest)
            asav = platforms.newest(asav, jsav, keys)
        h = xboxsave.parse_header(asav)
        what = '%s, "%s"' % (dest, h.title)
        if target == 'xbox':
            data, summary = platforms.xbox_zip(asav, dest, jsav, keys, PLATFORM_README['xbox'].format(version=VERSION, what=what, slot=dest))
            name = '%s-xbox.zip' % dest
        elif target == 'ps5-container':
            data, summary = platforms.ps5_container(asav, jsav, keys)
            name = xboxsave.name_for(dest)
        elif mode == 'folder':
            folder = platforms.TITLE_ID + '/' + platforms.SAVES + platforms.container_folder(dest)
            readme = PLATFORM_README['pcport-folder' if target == 'pcport' else 'victory-folder'].format(
                version=VERSION, what=what, folder=folder, n=platforms.folder_version(profile, dest))
            data, summary = platforms.slot_folder_zip(asav, dest, jsav, keys, profile, readme)
            name = 'Save Garage - %s folder.zip' % dest
        elif target == 'pcport':
            readme = PLATFORM_README['pcport'].format(version=VERSION, what=what,
                                                      keeps='every other save, your profile and storage stay as they were in it.')
            data, summary = platforms.whiplash_backup(asav, dest, jsav, keys, profile, readme)
            name = 'Save Garage - %s PC port.zip' % dest
        elif target == 'victory':
            keeps = ('It keeps your other saves and your VIctory profile as they were in the zip you gave Save Garage.'
                     if mode == 'profile' else
                     'It holds only this save: VIctory replaces all your saves with it, and makes a new profile.')
            readme = PLATFORM_README['victory'].format(version=VERSION, what=what, keeps=keeps)
            data, summary = platforms.victory_import(asav, dest, jsav, keys, profile if mode == 'profile' else None, readme)
            name = 'Save Garage - %s for VIctory.zip' % dest
        else:
            readme = PLATFORM_README['whiplash'].format(version=VERSION, what=what,
                                                         keeps='every other save, your profile and storage stay as they were in it.')
            data, summary = platforms.whiplash_backup(asav, dest, jsav, keys, profile, readme)
            name = 'Save Garage - %s for Whiplash.zip' % dest
        summary.update(title=h.title, header='container' if container is not None else 'template' if template is not None else 'made',
                       unchanged=unchanged and dest == src['slot'], time=h.time, dated=fresh)
    root = platform_dir() / 'exports'
    eid = secrets.token_hex(12)
    d = root / eid
    d.mkdir(parents=True)
    (d / 'file').write_bytes(data)
    out = {'id': eid, 'name': name, 'size': len(data), 'target': target, 'mode': mode, 'slot': dest, 'from': src['slot'],
           'source': src['source'], 'summary': summary, 'experimental': True, 'tested': False, 'created': int(time.time())}
    (d / 'info.json').write_text(json.dumps(out), 'utf-8')
    platform_prune(root)
    return out


def platform_download(eid):
    d = platform_dir() / 'exports' / str(eid)
    if not isinstance(eid, str) or not XBOX_ID_RE.fullmatch(eid) or not (d / 'info.json').is_file():
        raise Fail('platform_no_export')
    info = json.loads((d / 'info.json').read_text('utf-8'))
    return (d / 'file').read_bytes(), info


# ---------------- Encrypted PS5 saves: a jailbroken PS5, or one that can't use Data Transfer. EXPERIMENTAL --------------
# (docs/API.md, "Encrypted PS5 saves"; engine/encsave.py). The player copies an encrypted save image off the PS5 over FTP
# (sdimg_SAVEDATASARC0001, sdimg_sce_sdmemory, or a zip of the title folder) and chooses it here. A job decrypts it with
# the player's own GarlicSaves sign-in (W, so the local worker steps in as it does for a download), or with the local
# worker alone when there is no sign-in, and opens it in the editor as a file on this computer (open_decrypted), keeping
# the image and its whole decrypted folder (sce_sys with the keystone, chives.json, chives.dat) in the session's
# encrypted/ folder. Export is a second job: the edited save goes back into that folder, chives.dat's header gets the
# current time, and it is encrypted for the account in param.sfo's ACCOUNT_ID (or one the player gives), to an image of
# the same size the player copies back over the original, with the game closed. Nothing is sent to the PS5.
# The /api/local-enc/ endpoints answer this computer only, as every /api/local- endpoint does (H._local_only).
import encsave

ENC_DIR = 'encrypted'                        # in a decrypted-edits session: what the export needs
ENC_TRANSIENT = ('work', 'export')           # not carried over when the save is opened again
ENC_KEEP = 6                                 # uploads kept in the data folder's encrypted/uploads/


def enc_root():
    return DATA / 'encrypted'


def enc_crypto_ready():
    """Whether an encrypted save can be decrypted and encrypted now: a GarlicSaves sign-in, or a local worker that does
    the save crypto (an official build with the codec keys). state.encryptedCrypto for the page."""
    return bool(G.key) or _CRYPTO_FALLBACK is not None


def enc_backend():
    """What decrypts and encrypts an encrypted save: W with a sign-in (GarlicSaves, with the local worker stepping in when
    GarlicSaves is busy or down), else the local worker on its own, else Fail('not_signed_in')."""
    if G.key:
        return W
    if _CRYPTO_FALLBACK is not None:
        return _CRYPTO_FALLBACK
    raise Fail('not_signed_in')


def enc_store(name, data):
    """Keep what the player chose (encsave.read_upload: one image, or the story images of a zip) in encrypted/uploads/<id>/,
    and say what it holds: {'id', 'fileName', 'saves': [{'name', 'inner', 'size', 'autosave'}], 'created'}."""
    try:
        saves = encsave.read_upload(name, data)
    except encsave.EncSaveError as e:
        raise Fail(e.code, e.detail, info={'found': e.found} if e.found else None)
    root = enc_root() / 'uploads'
    uid = secrets.token_hex(12)
    d = root / uid
    d.mkdir(parents=True)
    for n, b in saves.items():
        (d / n).write_bytes(b)
    public = {'id': uid, 'fileName': encsave.base_name(name), 'created': int(time.time()),
              'saves': [{'name': n, 'inner': encsave.inner_name(n), 'size': len(b), 'autosave': n == encsave.AUTOSAVE_IMAGE}
                        for n, b in saves.items()]}
    (d / 'info.json').write_text(json.dumps(public), 'utf-8')
    platform_prune(root, ENC_KEEP)
    return public


def enc_upload(uid, name):
    """One image of an upload: (its path, the upload's info), or Fail."""
    d = enc_root() / 'uploads' / str(uid)
    if not isinstance(uid, str) or not XBOX_ID_RE.fullmatch(uid) or not (d / 'info.json').is_file():
        raise Fail('enc_no_upload')
    info = json.loads((d / 'info.json').read_text('utf-8'))
    if not isinstance(name, str) or name not in [s['name'] for s in info.get('saves', [])] or not (d / name).is_file():
        raise Fail('bad_slot')
    return d / name, info


def enc_keep(keep, image, top, info):
    """Lay out what an export needs, as open_decrypted copies it into a session: image/<name> (the encrypted image as the
    player chose it), source/<name> (its whole decrypted folder, sce_sys and all) and info.json."""
    name = info['name']
    (keep / 'image').mkdir(parents=True)
    shutil.copyfile(image, keep / 'image' / name)
    shutil.copytree(top, keep / 'source' / name)
    (keep / 'info.json').write_text(json.dumps(info), 'utf-8')


def enc_info(enc):
    """A session's encrypted/info.json, or None."""
    try:
        info = json.loads((Path(enc) / 'info.json').read_text('utf-8'))
    except (OSError, ValueError):
        return None
    return info if isinstance(info, dict) and encsave.IMAGE_RE.fullmatch(str(info.get('name'))) else None


def enc_title(enc):
    """The mission title an encrypted save had when it was opened, or None."""
    return (enc_info(enc) or {}).get('subtitle') or None


def enc_export_info(enc):
    """The last export of a session (encrypted/export/export.json), or None."""
    try:
        meta = json.loads((Path(enc) / 'export' / 'export.json').read_text('utf-8'))
    except (OSError, ValueError):
        return None
    return meta if isinstance(meta, dict) and (Path(enc) / 'export' / str(meta.get('name'))).is_file() else None


def enc_public(dest):
    """state.encrypted for the page, for the session folder dest (docs/API.md): the image's name and size, the account
    its param.sfo names (16 hex digits) and the last export, with upToDate saying whether it holds the save as it is
    saved now. None when the session wasn't opened from an encrypted image."""
    dest = Path(dest)
    enc = dest / ENC_DIR
    info = enc_info(enc)
    if info is None:
        return None
    out = {k: info.get(k) for k in ('name', 'inner', 'size', 'account', 'titleId', 'fileName')}
    out.update(experimental=True, tested=False, export=None)
    meta = enc_export_info(enc)
    if meta:
        edited = dest / 'edited' / info['inner']
        current = edited if edited.is_file() else dest / 'dec' / info['name'] / info['inner']
        try:
            now = hashlib.sha256(current.read_bytes()).hexdigest()
        except OSError:
            now = None
        out['export'] = {k: meta.get(k) for k in ('name', 'size', 'account', 'accountChanged', 'time', 'created')}
        out['export']['cloudRisk'] = meta.get('cloudRisk') is True
        out['export']['upToDate'] = now is not None and now == meta.get('jsavSha256')
    return out


def enc_refresh():
    """After a save of the edits or an undo in a session opened from an encrypted image: state.encrypted again, so the
    page knows the last export is out of date. Under LOCK."""
    if STATE.get('localEdit') and STATE.get('encrypted') and STATE.get('session'):
        STATE['encrypted'] = enc_public(STATE['session'])


def enc_open_start(uid, name):
    """POST /api/local-enc/open: the job that decrypts one image of an upload and opens it in the editor."""
    with LOCK:
        if JOB['status'] == 'running' or STATE.get('localEdit'):
            raise Fail('busy')
    image, info = enc_upload(uid, name)
    backend = enc_backend()
    return start_job('enc-open', lambda: job_enc_open(image, name, info, backend))


def job_enc_open(image, name, upload, backend):
    """Decrypt image (as load_slot decrypts a download's slot: a damaged copy is asked for again), check that its folder
    can go back into an image (encsave.sce_sys_problem: the keystone above all), read its account from param.sfo's
    ACCOUNT_ID, check chives.dat's header, and open the save in the editor with what the export needs."""
    stage('enc_decrypting')
    work = enc_root() / 'work' / secrets.token_hex(12)
    work.mkdir(parents=True)
    try:
        try:
            slot = load_slot(work, name, image, backend)
        except Unreadable as u:
            raise Fail({'damaged': 'enc_decrypt_bad_backup' if u.backup else 'enc_decrypt_bad',
                        'decrypt': 'enc_decrypt_failed', 'empty': 'enc_save_empty'}.get(u.why, 'save_layout_changed'), name)
        stage('enc_checking')
        top = Path(slot['dir'])
        problem = encsave.sce_sys_problem(str(top))
        if problem:
            raise Fail(problem, 'the decrypted copy of %s' % name)
        sfo_raw = (top / 'sce_sys' / 'param.sfo').read_bytes()
        try:
            account = encsave.account_of(sfo_raw)
            encsave.newer_chives((top / 'chives.dat').read_bytes())    # a header that checks out, or refused now, not at export
        except encsave.EncSaveError as e:
            raise Fail(e.code, e.detail)
        size = image.stat().st_size
        said = encsave.image_size_of(str(top))
        if said is not None and said != size:
            log('chives.json says the image had %d bytes; the file has %d' % (said, size))
        try:
            # an image that isn't the size its param.sfo declares (CE-100028-1; encsave.check_allocation): the known
            # mismatch is repaired at export, any other only logged and warned about; a geometry that contradicts
            # itself is refused now, not at export
            log(encsave.allocation_line(name, encsave.check_allocation(str(top))))
        except encsave.EncSaveError as e:
            raise Fail(e.code, e.detail)
        sfo = sfo_fields(top / 'sce_sys' / 'param.sfo')
        subtitle = sfo.get('SUBTITLE') if isinstance(sfo.get('SUBTITLE'), str) else ''
        title_id = sfo.get('TITLE_ID') if isinstance(sfo.get('TITLE_ID'), str) else ''
        inner = slot['inner']
        info = {'name': name, 'inner': inner, 'size': size, 'account': account, 'titleId': title_id[:16], 'subtitle': subtitle,
                'fileName': upload.get('fileName'), 'sha256': backup_digest(image), 'created': int(time.time())}
        log('Encrypted save %s: %d bytes, %s, %s' % (name, size, title_id or 'no title ID',
                                                     'an account never activated for PSN' if account == '0' * 16 else 'an activated account'))
        keep = work / 'keep'
        enc_keep(keep, image, top, info)
        data = (top / inner).read_bytes()
        open_decrypted(inner, data, subtitle, platform_from_backup(top, inner, data, subtitle),
                       saved_at=savetimes.from_params(sfo.get('PARAMS')), encrypted=keep, in_job=True)
        stage('enc_opened')
    finally:
        shutil.rmtree(work, ignore_errors=True)


def enc_export_start(body):
    """POST /api/local-enc/export: the job that encrypts the edited save again. body: {'selectionId', 'account': 16 hex
    digits in param.sfo's order, or none for the account the save came with}."""
    with LOCK:
        if not STATE.get('localEdit') or body.get('selectionId') != STATE.get('selectionId'):
            raise Fail('selection_changed')
        if not STATE.get('encrypted'):
            raise Fail('enc_not_open')
        if JOB['status'] == 'running':
            raise Fail('busy')
        selection, info = STATE['selectionId'], enc_info(Path(STATE['session']) / ENC_DIR)
    if info is None:
        raise Fail('enc_not_open')
    given = body.get('account')
    try:
        account = info['account'] if given in (None, '') else encsave.checked_account(given)
    except encsave.EncSaveError as e:
        raise Fail(e.code, e.detail)
    backend = enc_backend()
    return start_job('enc-export', lambda: job_enc_export(selection, account, backend))


def job_enc_export(selection, account, backend):
    """The edited save (as saved: local_result) into a copy of the source image's decrypted folder, with chives.dat's
    header made the newest (encsave.build_workspace), encrypted for account, and checked to have the size of the image it
    came from. Kept in the session's encrypted/export/ under the image's own name, for /api/local-enc/download."""
    with LOCK:
        if not STATE.get('localEdit') or STATE.get('selectionId') != selection:
            raise Fail('selection_changed')
        sess, slot = Path(STATE['session']), STATE['slots'][0]
    enc = sess / ENC_DIR
    info = enc_info(enc)
    if info is None:
        raise Fail('enc_not_open')
    name = info['name']
    stage('enc_preparing')
    jsav = local_result(slot).read_bytes()
    if name == savedit.AUTOSAVE_FILE and len(jsav) > savedit.AUTOSAVE_MAX:
        # the Autosave goes back into a fixed 2 MiB memory.dat, as job_patch refuses it for a send-back
        raise Fail('save_autosave_too_big', '%d bytes, at most %d' % (len(jsav), savedit.AUTOSAVE_MAX))
    work = enc / 'work'
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    try:
        try:
            z, made = encsave.build_workspace(str(enc / 'source' / name), name, jsav, account, str(work))
        except encsave.EncSaveError as e:
            raise Fail(e.code, e.detail)
        log('Export: header time %d, %s account%s' % (made['time'], 'zero' if made['account'] == '0' * 16 else 'the',
                                                      ' (changed from the save\'s own)' if made['accountChanged'] else ''))
        log(encsave.allocation_line(name, made['allocation']))
        stage('encrypting')
        out = work / ('out-' + name)
        backend.encrypt(z, made['account'], str(out), on_status=lambda s: log('encrypt: ' + s))
        stage('enc_checking')
        # the size of the image it came from, or the one normalize_allocation made it so the encrypt worker can finish
        # it (1.57.0, encsave.cow_unaligned: 163 -> 160 blocks)
        blocks = made['allocation'].get('newImageBlocks')
        size = blocks * encsave.PFS_BLOCK if blocks and blocks != made['allocation'].get('imageBlocks') else info['size']
        try:
            encsave.check_result(str(out), size)
        except encsave.EncSaveError as e:
            raise Fail(e.code, e.detail)
        risk = bool(allocation_warning(out, made['allocation'], name))
        exp = enc / 'export'
        shutil.rmtree(exp, ignore_errors=True)
        exp.mkdir()
        os.replace(out, exp / name)
        meta = {'name': name, 'size': size, 'account': made['account'], 'accountChanged': made['accountChanged'],
                'time': made['time'], 'created': int(time.time()), 'jsavSha256': hashlib.sha256(jsav).hexdigest(),
                'cloudRisk': risk}
        (exp / 'export.json').write_text(json.dumps(meta), 'utf-8')
        with LOCK:
            if STATE.get('session') == str(sess):
                STATE['encrypted'] = enc_public(sess)
        stage('enc_exported')
    finally:
        shutil.rmtree(work, ignore_errors=True)


def enc_download(selection):
    """GET /api/local-enc/download: the last export of the save open now, (bytes, the image's own name)."""
    with LOCK:
        if not STATE.get('localEdit') or selection != STATE.get('selectionId') or not STATE.get('encrypted'):
            raise Fail('selection_changed')
        enc = Path(STATE['session']) / ENC_DIR
    meta = enc_export_info(enc)
    if meta is None:
        raise Fail('enc_no_export')
    return (enc / 'export' / meta['name']).read_bytes(), meta['name']


def content_disposition(name):
    """attachment, with an ASCII name and the exact one in RFC 5987 form."""
    from urllib.parse import quote
    plain = re.sub(r'[^A-Za-z0-9 ._()-]', '_', name) or 'save'
    return 'attachment; filename="%s"; filename*=UTF-8\'\'%s' % (plain, quote(name))


class H(BaseHTTPRequestHandler):
    server_version = "SaveGarage"

    def log_message(self, *a):
        pass

    def _send(self, code, obj=None, raw=None, ctype='application/json; charset=utf-8', headers=None):
        body = raw if raw is not None else json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code); self.send_header('Content-Type', ctype); self.send_header('Content-Length', str(len(body)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        if 'Cache-Control' not in (headers or {}):
            self.send_header('Cache-Control', 'no-store')
        self.end_headers(); self.wfile.write(body)

    def _octets(self, n, limit=xboxsave.MAX_FILE, empty=False):
        """The request body as raw bytes: application/octet-stream, at most limit bytes."""
        if self.headers.get_content_type() != 'application/octet-stream' or not (0 if empty else 1) <= n <= limit:
            raise Fail('xbox_bad_upload', 'application/octet-stream, 1 to %d bytes' % limit)
        data = self.rfile.read(n) if n else b''
        if len(data) != n:
            raise Fail('xbox_bad_upload', 'the upload ended early')
        return data

    def _json_body(self, n):
        if not 0 < n <= 65536:
            raise Fail('bad_request')
        body = json.loads(self.rfile.read(n) or b'{}')
        if not isinstance(body, dict):
            raise Fail('bad_request')
        return body

    def _xbox(self, method, url, n=0):
        """The /api/xbox/ endpoints (docs/API.md, "Xbox saves"). This computer only, whatever SAVEGARAGE_ALLOW says."""
        path, q = url.path, parse_qs(url.query)
        try:
            try:
                local = ipaddress.ip_address(self.client_address[0]).is_loopback
            except ValueError:
                local = False
            if not local:
                return self._send(403, {'error': 'forbidden'})
            if method == 'GET' and path == '/api/xbox/status':
                return self._send(200, xbox_status())
            if method == 'GET' and path == '/api/xbox/jsav':          # an import's JSAV, for the local-file editor
                d = xbox_import_dir((q.get('id') or [''])[0])
                name = json.loads((d / 'info.json').read_text('utf-8'))['name']
                return self._send(200, raw=(d / 'save.jsav').read_bytes(), ctype='application/octet-stream',
                                  headers={'Content-Disposition': 'attachment; filename="%s"' % name})
            if method == 'POST' and path == '/api/xbox/inspect':      # what a file is; no key needed, nothing kept
                return self._send(200, xboxsave.detect(self._octets(n)))
            if method == 'POST' and path == '/api/xbox/import':
                return self._send(200, xbox_import(self._octets(n)))
            if method == 'POST' and path == '/api/xbox/export':
                if q.get('slot'):                                     # a slot of the PS5 download
                    if JOB['status'] == 'running':
                        raise Fail('busy')
                    data = xbox_export_slot(q['slot'][0])
                elif q.get('id'):                                     # an import, unchanged or with the edited JSAV
                    data = xbox_export_import(q['id'][0], self._octets(n, empty=True) if n else None)
                else:
                    raise Fail('bad_request')
                z, name = xbox_zip(data)
                return self._send(200, raw=z, ctype='application/zip',
                                  headers={'Content-Disposition': 'attachment; filename="%s"' % name})
            if method == 'GET' and path == '/api/platform/status':
                return self._send(200, platform_status())
            if method == 'POST' and path == '/api/platform/inspect':     # what a file or zip is, kept for open and export
                return self._send(200, platform_store((q.get('name') or [''])[0], self._octets(n, limit=platforms.MAX_UPLOAD)))
            if method == 'POST' and path == '/api/platform/open':        # one save of an upload, in the editor
                body = self._json_body(n)
                platform_open(body.get('id'), body.get('save'), body.get('platform'))
                return self._send(200, public_state())
            if method == 'POST' and path == '/api/platform/export':      # the save written for a platform
                return self._send(200, platform_export(self._json_body(n)))
            if method == 'GET' and path == '/api/platform/download':
                data, info = platform_download((q.get('id') or [''])[0])
                return self._send(200, raw=data, ctype='application/zip' if info['name'].endswith('.zip') else 'application/octet-stream',
                                  headers={'Content-Disposition': content_disposition(info['name'])})
            if method == 'POST' and path == '/api/xbox/keys':
                if self.headers.get_content_type() == 'application/octet-stream':
                    if n > xboxsave.MAX_KEY_FILE:         # far bigger than the key file: say it's the wrong file, not "too big"
                        raise Fail('xbox_keys_unknown', 'file too big for the key file')
                    xbox_install_keys(self._octets(n, limit=xboxsave.MAX_KEY_FILE))
                else:
                    body = json.loads(self.rfile.read(n) or b'{}') if 0 < n <= 4096 else {}
                    if not isinstance(body, dict):
                        raise Fail('bad_request')
                    if body.get('forget') is True:
                        (xbox_dir() / 'keys.json').unlink(missing_ok=True)
                    elif body.get('fetch') is True:
                        xbox_fetch_keys()
                    else:
                        raise Fail('bad_request')
                return self._send(200, xbox_status())
            return self._send(404, {'error': 'not_found'})
        except xboxsave.XboxSaveError as e:
            return self._send(409, {'error': e.code, 'detail': e.detail})
        except Fail as e:
            return self._send_fail(e)
        except (KeyError, ValueError) as e:
            return self._send(400, {'error': 'bad_request', 'detail': repr(e)[:300]})
        except Exception as e:
            coded = os_fail(e)                  # a full drive, the data folder refused (1.57.0)
            if coded is not None:
                return self._send_fail(coded)
            return self._send(500, {'error': 'internal', 'detail': scrub(repr(e))[:300]})

    def _enc(self, method, url, n=0):
        """The /api/local-enc/ endpoints (docs/API.md, "Encrypted PS5 saves"). EXPERIMENTAL. This computer only: every
        /api/local- path is (_local_only)."""
        path, q = url.path, parse_qs(url.query)
        try:
            if method == 'POST' and path == '/api/local-enc/inspect':    # an image or a zip: kept, and what it holds
                return self._send(200, enc_store((q.get('name') or [''])[0], self._octets(n, limit=encsave.MAX_UPLOAD)))
            if method == 'POST' and path == '/api/local-enc/open':       # decrypt one image and open it (a job)
                body = self._json_body(n)
                return self._send(200, {'job': enc_open_start(body.get('id'), body.get('name'))})
            if method == 'POST' and path == '/api/local-enc/export':     # encrypt the edited save again (a job)
                return self._send(200, {'job': enc_export_start(self._json_body(n))})
            if method == 'GET' and path == '/api/local-enc/download':    # the last export, under the image's own name
                data, name = enc_download((q.get('selectionId') or [''])[0])
                return self._send(200, raw=data, ctype='application/octet-stream',
                                  headers={'Content-Disposition': content_disposition(name)})
            return self._send(404, {'error': 'not_found'})
        except xboxsave.XboxSaveError as e:
            return self._send(409, {'error': e.code, 'detail': e.detail})
        except Fail as e:
            return self._send_fail(e)
        except (KeyError, ValueError) as e:
            return self._send(400, {'error': 'bad_request', 'detail': repr(e)[:300]})
        except Exception as e:
            coded = os_fail(e)                  # a full drive, the data folder refused (1.57.0)
            if coded is not None:
                return self._send_fail(coded)
            return self._send(500, {'error': 'internal', 'detail': scrub(repr(e))[:300]})

    def _send_fail(self, e):
        """A Fail as the request's answer (409): its code and detail, and for disk_full the bytes free and needed."""
        body = {'error': e.code, 'detail': str(e.detail)}
        if e.code == 'disk_full':
            body['detail'] = scrub(body['detail'])
            body.update({k: e.info[k] for k in ('free', 'need') if k in e.info})
        elif e.code == 'data_folder_denied':
            body['detail'] = scrub(body['detail'])
        if isinstance(e.info.get('found'), dict):   # a zip with no story save: how many files and their names (1.57.0)
            body['found'] = e.info['found']
        return self._send(409, body)

    def _local_only(self, token=True):
        REQUEST.loopback = False
        try:                                    # only clients from SAVEGARAGE_ALLOW networks
            client = ipaddress.ip_address(self.client_address[0])
        except ValueError:
            return False
        REQUEST.loopback = client.is_loopback
        path = urlsplit(self.path).path
        if not client.is_loopback and (path.startswith(('/api/local-', '/api/xbox-cloud/', '/api/worker/')) or path in
                ('/api/open-history', '/api/recover-slot', '/api/offline-backups', '/api/open-backup-slot')
                or (getattr(self, 'command', '') == 'POST' and path.startswith('/api/outfit-art'))   # writes to the data folder
                or (STATE.get('localEdit') and path.startswith('/api/'))):
            return False
        if not any(client in net for net in ALLOW_NETS):
            return False
        host = (self.headers.get('Host') or '').split(':')[0]
        if host not in OK_HOSTS:
            return False
        o = self.headers.get('Origin')
        if o and re.fullmatch(r'https?://(%s)(:\d+)?' % '|'.join(re.escape(h) for h in OK_HOSTS), o) is None:
            return False
        return not (token and TOKEN) or self._has_token()      # no desktop token set: nothing more to check

    def _has_token(self):
        """With SAVEGARAGE_TOKEN set: whether the request carries it, as the X-SaveGarage-Token header or the cookie."""
        if not TOKEN:
            return True
        got = self.headers.get('X-SaveGarage-Token')
        if got is None:
            for part in (self.headers.get('Cookie') or '').split(';'):
                name, _, value = part.strip().partition('=')
                if name == COOKIE:
                    got = value
                    break
        return got is not None and secrets.compare_digest(got.encode('utf-8', 'replace'), TOKEN.encode('ascii'))

    def _start_session(self, given):
        """GET /?sg_token=<token>: a desktop app opens the page with its token. Sets the session cookie and goes on to
        the page, so the token doesn't stay in the address bar."""
        if not self._local_only(token=False) or not secrets.compare_digest(given.encode('utf-8', 'replace'), TOKEN.encode('ascii')):
            return self._send(403, {'error': 'forbidden'})
        self.send_response(303)
        self.send_header('Location', '/')
        self.send_header('Set-Cookie', '%s=%s; Path=/; HttpOnly; SameSite=Strict' % (COOKIE, TOKEN))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', '0')
        self.end_headers()

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/api/state' or not path.startswith('/api/'):
            with watch_slow('GET ' + path):        # these answer at once: a slow one says where it waits
                return self._get()
        return self._get()

    def _get(self):
        url = urlsplit(self.path)
        path = url.path
        if TOKEN and path == '/' and 'sg_token' in parse_qs(url.query):
            return self._start_session(parse_qs(url.query)['sg_token'][0])
        if not self._local_only():
            if TOKEN and not path.startswith('/api/') and self._local_only(token=False):
                return self._send(403, raw=CLOSED_PAGE, ctype='text/html; charset=utf-8')
            return self._send(403, {'error': 'forbidden'})
        if path.startswith(('/api/xbox/', '/api/platform/')):
            return self._xbox('GET', url)
        if path.startswith('/api/local-enc/'):
            return self._enc('GET', url)
        if path == '/api/local-file':
            with LOCK:
                if (not STATE.get('localEdit') or parse_qs(url.query).get('selectionId') != [STATE['selectionId']]):
                    return self._send(409, {'error': 'selection_changed'})
                return self._send(200, raw=local_result(STATE['slots'][0]).read_bytes(), ctype='application/octet-stream')
        if path == '/api/offline-backups':
            backups = offline_backups()
            query = parse_qs(url.query)
            if 'backup' in query:
                session = _resolve_offline_session(query['backup'][0])
                if session is None:
                    return self._send(404, {'error': 'bad_slot'})
                saves = backup_saves(session)
                notes, owner = note_store(), download_owner(source_snapshot(session))
                keys = {name: download_note_key(session, name, owner) for name in saves}
                return self._send(200, {'slots': {name: s['title'] for name, s in saves.items()},
                                        'savedAt': {name: s['savedAt'] for name, s in saves.items()},
                                        # 1.58.0 (#306): each save's own name and note, kept on this computer only
                                        'notes': {name: dict(notes.get(k) or {}, key=k) for name, k in keys.items() if k}})
            return self._send(200, dict(downloads_listing(), folder=str(saves_folder())))
        if path == '/api/drafts':                  # the unsaved edits kept for the saves open now (drafts.py)
            keys = [k for k in parse_qs(url.query).get('keys', [''])[0].split(',') if k][:64]
            mine = draft_keys()
            return self._send(200, {'drafts': draft_store().get([k for k in keys if k in mine])})
        if path == '/api/local-library':
            return self._send(200, {'files': local_edit_files()})
        if path == '/api/local-history':
            with LOCK:
                history = snapshot_history()
                recoveries = [{'id': recovery_key(copy), 'date': date, 'created': int(recovery_made(copy))}
                                  for date in sorted(history, reverse=True) for copy in recovery_copies(history[date])]
                host = (STATE.get('console') or {}).get('hostId')
                # 1.57.0: the other PS5s' downloads too (elsewhere, opened as files as before a PS5 is chosen), and the
                # chosen PS5's not decrypted yet, so no download on this computer is ever missing from the list
                others = downloads_listing(exclude=host) if host else downloads_listing()
                return self._send(200, {'sessions': sorted(history, reverse=True), 'recoveries': recoveries,
                                            'sent': [k for k, p in history.items() if (p / 'uploaded').exists()],
                                            'notDecrypted': [k for k, p in history.items() if not has_decrypted(p)],
                                            'console': host, 'consoles': others['consoles'],
                                            'elsewhere': others['backups'], 'elsewhereRecoveries': others['recoveries'],
                                            'elsewhereSent': others['sentIds'], 'elsewhereNotDecrypted': others['notDecrypted'],
                                            'folder': str(saves_folder())})
        if path == '/api/pending-decrypt':
            return self._send(200, {'pending': pending_decrypt_public()})
        if path == '/api/key-check':                   # the Send back step, before it says to delete the PS5 save (1.56.0)
            return self._send(200, key_service_check())
        if path == '/api/firewall':                    # Windows only: the inbound rules pairing needs, the network profile, third-party firewalls (read only)
            return self._send(200, winfirewall.status(FW_PROGRAM))
        if path == '/api/update/notes':                # the latest release's notes, as plain text, for the update prompt
            return self._send(200, UPDATER.notes())
        if path == '/api/state':
            LAST_SEEN['t'] = time.time()
            return self._send(200, public_state(polling=parse_qs(url.query).get('verifyBackup') != ['1']))
        if path == '/api/savedata':                     # browse any section of the save
            q = parse_qs(url.query)
            slot = slot_by_file((q.get('file') or [''])[0]) if STATE['session'] else None
            if not slot:
                return self._send(404, {'error': 'no_slot'})
            try:
                import savebrowse
                b = slot_bytes(slot)
                if not q.get('section'):
                    return self._send(200, {'sections': savebrowse.sections(b)})
                p = json.loads((q.get('path') or ['[]'])[0])
                if not isinstance(p, list) or not all(isinstance(x, (str, int)) for x in p):
                    raise ValueError('bad path')
                offset = int((q.get('offset') or ['0'])[0])
                if offset < 0:                  # a slice from the end, not a page of members
                    raise ValueError('bad offset')
                return self._send(200, savebrowse.node(b, int(q['section'][0], 16), p, offset, 200))
            except Exception as e:
                return self._send(400, {'error': 'bad_request', 'detail': repr(e)[:300]})
        if path == '/api/world':                        # time of day, health and armour, the characters, levels, capacities, the map and the position (the Teleport tab, while savedit.TELEPORT is on)
            slot = slot_by_file((parse_qs(url.query).get('file') or [''])[0]) if STATE['session'] else None
            if not slot:
                return self._send(404, {'error': 'no_slot'})
            try:
                import world, player, levels, growth, fog, teleport, radio, phonecontacts, newsapp
                b = slot_bytes(slot)
                out = world.read(b)
            except Exception as e:
                return self._send(500, {'error': 'internal', 'detail': repr(e)[:300]})
            out['errors'] = {}
            mods = (('player', player), ('levels', levels), ('growth', growth), ('fog', fog), ('radio', radio), ('contacts', phonecontacts),
                    ('news', newsapp)) + ((('teleport', teleport),) if savedit.TELEPORT else ())
            for key, mod in mods:   # each on its own: one that can't be read leaves the rest working
                try:
                    out[key] = mod.read(b)
                except Exception as e:
                    out[key], out['errors'][key] = None, repr(e)[:200]
            return self._send(200, out)
        if path == '/api/teleport/ground':              # where a marker on the Teleport tab's map puts the player (no save needed, nothing written)
            if not savedit.TELEPORT:
                return self._send(404, {'error': 'not_found'})
            q = parse_qs(url.query)
            try:
                import teleport
                x, y = (float((q.get(a) or [''])[0]) for a in ('x', 'y'))
                level = (q.get('level') or ['street'])[0]
                if level not in teleport.LEVELS:
                    raise ValueError(level)
                return self._send(200, dict(teleport.ground(x, y, level), problem=None))
            except ValueError:
                return self._send(400, {'error': 'bad_request'})
            except Exception as e:
                import featurelib
                if isinstance(e, featurelib.FeatureError):      # out_of_range, teleport_water, teleport_no_ground: said on the page
                    return self._send(200, {'problem': str(e)})
                return self._send(500, {'error': 'internal', 'detail': repr(e)[:300]})
        if path == '/api/completion':                   # the Completion tab: stunts and their counters
            slot = slot_by_file((parse_qs(url.query).get('file') or [''])[0]) if STATE['session'] else None
            if not slot:
                return self._send(404, {'error': 'no_slot'})
            try:
                b = slot_bytes(slot)
            except Exception as e:
                return self._send(500, {'error': 'internal', 'detail': repr(e)[:300]})
            # each part on its own: one a save can't show yet (an early save lacks some records) leaves the rest working
            out, errors = {}, {}
            for key, fn in completion_readers(b, out):
                try:
                    out[key] = fn()
                except Exception as e:
                    out[key], errors[key] = None, repr(e)[:200]
            out['errors'] = errors
            return self._send(200, out)
        if path == '/api/completion/reapply':           # done lines the same pick would still change (reapply.py)
            slot = slot_by_file((parse_qs(url.query).get('file') or [''])[0]) if STATE['session'] else None
            if not slot:
                return self._send(404, {'error': 'no_slot'})
            try:
                import reapply
                return self._send(200, {'lines': cached(('reapply', slot['file']), lambda: reapply.check(slot_bytes(slot)))})
            except Exception as e:
                return self._send(500, {'error': 'internal', 'detail': repr(e)[:300]})
        if path == '/api/trophies':                   # the Trophies tab: each story trophy's state and what can be set
            slot = slot_by_file((parse_qs(url.query).get('file') or [''])[0]) if STATE['session'] else None
            if not slot:
                return self._send(404, {'error': 'no_slot'})
            try:
                import trophydata
                return self._send(200, trophydata.read(slot_bytes(slot)))
            except Exception as e:
                return self._send(500, {'error': 'internal', 'detail': repr(e)[:300]})
        if path == '/api/items/catalog':               # every item the Wardrobe and gear section can add (static)
            try:
                return self._send(200, raw=item_catalog())
            except Exception as e:
                return self._send(500, {'error': 'internal', 'detail': repr(e)[:300]})
        if path == '/api/garments':                    # the clothing catalogue (static, no save needed, nothing written)
            try:
                return self._send(200, raw=garment_catalog())
            except Exception as e:
                return self._send(500, {'error': 'internal', 'detail': repr(e)[:300]})
        if path == '/api/garment-names':              # the garments' names in the page's language (static, display only)
            try:
                lang = (parse_qs(url.query).get('lang') or [''])[0]
                return self._send(200, raw=garment_names(lang if re.fullmatch(r'[a-zA-Z]{2}(?:-[A-Za-z]{2})?', lang) else 'en'))
            except Exception as e:
                return self._send(500, {'error': 'internal', 'detail': repr(e)[:300]})
        if path == '/api/models3d':                    # 3D: where the Save Garage 3D models are, under the grant (1.57.0)
            grant = ASSET_GRANTS.get(force=parse_qs(url.query).get('renew') == ['1']) if models3d.needs_grant(CFG) else None
            out = models3d.index(CFG, grant)
            if MAP_ART_DIR:                            # dev only: the map art served from this computer (see MAP_ART_DIR)
                out = dict(out, mapArt='/mapart/')
            return self._send(200, out)
        if path == '/api/outfit-art':                  # local user-supplied outfit screenshots (read only, never cached)
            try:
                return self._send(200, outfit_art_manifest())
            except Exception as e:
                return self._send(500, {'error': 'internal', 'detail': repr(e)[:300]})
        if path.startswith('/api/outfit-art/'):
            got = outfit_art_file(path[len('/api/outfit-art/'):])
            if not got:
                return self._send(404, {'error': 'not_found'})
            return self._send(200, raw=got[0], ctype=got[1], headers={'X-Content-Type-Options': 'nosniff'})
        if path == '/api/items':                       # what each character of this save has of the catalogue
            slot = slot_by_file((parse_qs(url.query).get('file') or [''])[0]) if STATE['session'] else None
            if not slot:
                return self._send(404, {'error': 'no_slot'})
            try:
                return self._send(200, slot_items(slot))
            except Exception as e:
                return self._send(500, {'error': 'internal', 'detail': repr(e)[:300]})
        if path == '/api/charlooks/presets':          # Character looks of the game's other people (charlooks.generated, 1.58.0): no save read
            try:
                import charlooks
                return self._send(200, charlooks.generated())
            except Exception as e:
                return self._send(500, {'error': 'internal', 'detail': repr(e)[:300]})
        if path == '/api/modded-looks':               # Saved outfits' Tryhard and modded looks (moddedlooks.py): no save read
            try:
                import moddedlooks
                return self._send(200, moddedlooks.read())
            except Exception as e:
                return self._send(500, {'error': 'internal', 'detail': repr(e)[:300]})
        if path in ('/api/outfit-editor', '/api/outfit-editor/export'):   # the outfit editor's data, or one slot as JSON
            q = parse_qs(url.query)
            slot = slot_by_file((q.get('file') or [''])[0]) if STATE['session'] else None
            if not slot:
                return self._send(404, {'error': 'no_slot'})
            try:
                import outfiteditor
                if path == '/api/outfit-editor':          # read once a save (the page asks again after each save and undo)
                    return self._send(200, cached(('outfitEditor', slot['file']), lambda: outfiteditor.read(slot_bytes(slot))))
                return self._send(200, outfiteditor.export(slot_bytes(slot), (q.get('who') or [''])[0], (q.get('slot') or [''])[0]))
            except Exception as e:
                code = str(e) if type(e).__name__ == 'FeatureError' else 'internal'
                return self._send(400 if code != 'internal' else 500, {'error': code, 'detail': repr(e)[:300]})
        if path == '/api/mymods/char':                # MY MODS: Character glitches, the kits and model now, with ?cat=1 what can be put on (mmchar.py)
            q = parse_qs(url.query)
            slot = slot_by_file((q.get('file') or [''])[0]) if STATE['session'] else None
            if not slot:
                return self._send(404, {'error': 'no_slot'})
            try:
                import mmchar
                out = mmchar.read(slot_bytes(slot))
                if (q.get('cat') or [''])[0]:
                    out['catalogue'] = mmchar.catalogue()
                return self._send(200, out)
            except Exception as e:
                code = str(e) if type(e).__name__ == 'FeatureError' else 'internal'
                return self._send(400 if code != 'internal' else 500, {'error': code, 'detail': repr(e)[:300]})
        if path == '/api/story-hair':                  # Lucia's story hairstyle now, and with ?style= what a swap would change (storyhair.py)
            q = parse_qs(url.query)
            slot = slot_by_file((q.get('file') or [''])[0]) if STATE['session'] else None
            if not slot:
                return self._send(404, {'error': 'no_slot'})
            try:
                import storyhair
                import featurelib as _fl
                out = storyhair.read(slot_bytes(slot))
                style = (q.get('style') or [''])[0]
                if style:                                 # nothing is written
                    try:
                        out['preview'] = storyhair.preview(slot_bytes(slot), {'lucia': {'style': style, 'colour': (q.get('colour') or ['keep'])[0]}})
                    except _fl.FeatureError as e:
                        out['refused'] = str(e)
                return self._send(200, out)
            except Exception as e:
                code = str(e) if type(e).__name__ == 'FeatureError' else 'internal'
                return self._send(400 if code != 'internal' else 500, {'error': code, 'detail': repr(e)[:300]})
        if path == '/api/equip':                       # look an item hash up for one character, and preview equipping it (equip.py)
            q = parse_qs(url.query)
            slot = slot_by_file((q.get('file') or [''])[0]) if STATE['session'] else None
            if not slot:
                return self._send(404, {'error': 'no_slot'})
            try:
                import equip
                import featurelib as _fl
                who, h = (q.get('who') or [''])[0], (q.get('hash') or [''])[0]
                out = {'item': cached(('equip', slot['file'], who, h), lambda: equip.inspect(slot_bytes(slot), who, h))}
                mode = (q.get('mode') or [''])[0]
                if mode in ('equip', 'unequip'):          # what applying it would do (nothing is written)
                    edit = {who: {mode: [h], 'addIfMissing': (q.get('add') or [''])[0] == '1',
                                  'acknowledgeUnverified': (q.get('ack') or [''])[0] == '1'}}
                    if mode == 'unequip' and (q.get('kept') or [''])[0] == '1':
                        edit[who]['takeOffKept'] = True      # the Outfit editor's "Take off" (an unequip only, equip.py)
                    try:
                        out['preview'] = equip.preview(slot_bytes(slot), edit)
                    except _fl.FeatureError as e:
                        out['refused'] = str(e)
                return self._send(200, out)
            except Exception as e:
                code = str(e) if type(e).__name__ == 'FeatureError' else 'internal'
                return self._send(400 if code != 'internal' else 500, {'error': code, 'detail': repr(e)[:300]})
        if path == '/api/item-code':                   # 1.57.0 Add by item code: what a code is and which way adds it (itemcode.py)
            try:                                       # static: no save read, nothing written
                import itemcode
                return self._send(200, itemcode.lookup((parse_qs(url.query).get('code') or [''])[0][:160]))
            except Exception as e:
                code = str(e) if type(e).__name__ == 'FeatureError' else 'internal'
                return self._send(400 if code != 'internal' else 500, {'error': code, 'detail': repr(e)[:300]})
        if path == '/api/garage/mods':                 # the Garage mod editor's slots and options for some models (static data)
            try:
                import garage
                models = [x for v in parse_qs(url.query).get('model') or [] for x in v.split(',') if x][:400]
                return self._send(200, garage.mod_catalogue(models))
            except Exception as e:
                return self._send(500, {'error': 'internal', 'detail': repr(e)[:300]})
        if path == '/api/garage/partswap':             # the Mod shop's parts from other cars for a model (static data;
            try:                                       # garage.py PARTS FROM OTHER CARS, EXPERIMENTAL)
                import garage
                q = parse_qs(url.query)
                model, donor = (q.get('model') or [''])[0], (q.get('donor') or [None])[0]
                return self._send(200, garage.partswap_catalogue(model, donor))
            except Exception as e:
                code = str(e) if type(e).__name__ == 'FeatureError' else 'internal'
                return self._send(400 if code != 'internal' else 500, {'error': code, 'detail': repr(e)[:300]})
        if path == '/api/wardrobe-check':              # an earlier clothing edit missing from this download (wardrobecheck.py)
            try:
                return self._send(200, wardrobe_check())
            except Fail as e:
                return self._send(404, {'error': e.code})
            except Exception as e:
                return self._send(500, {'error': 'internal', 'detail': repr(e)[:300]})
        if path == '/api/cloud-check':                 # Check my saves for cloud problems (cloudcheck.py): nothing is changed
            try:
                return self._send(200, cloud_check())
            except Fail as e:
                return self._send(404, {'error': e.code})
        if path == '/api/mymods/origwords':            # MY MODS: every car's part words in the save as downloaded (Start fresh)
            slot = slot_by_file((parse_qs(url.query).get('file') or [''])[0]) if STATE['session'] else None
            if not slot:
                return self._send(404, {'error': 'no_slot'})
            try:
                import garage as _g
                r = _g.read(slot_bytes(slot))
                return self._send(200, {'words': {v['key']: (v.get('mods') or {}).get('words') for v in r['vehicles'] if v.get('key')}, 'base': mm_base_words(slot)})
            except Exception as e:
                return self._send(500, {'error': 'internal', 'detail': repr(e)[:300]})
        if path == '/api/garage':                      # the Garage section: vehicles, spots, properties, the model catalogue
            slot = slot_by_file((parse_qs(url.query).get('file') or [''])[0]) if STATE['session'] else None
            if not slot:
                return self._send(404, {'error': 'no_slot'})
            try:
                return self._send(200, raw=slot_garage(slot))
            except Exception as e:
                return self._send(500, {'error': 'internal', 'detail': repr(e)[:300]})
        if path in ('/api/slot', '/api/stats'):       # detail data for the editor
            slot = slot_by_file((parse_qs(url.query).get('file') or [''])[0]) if STATE['session'] else None
            if not slot:
                return self._send(404, {'error': 'no_slot'})
            try:
                if path == '/api/slot':
                    return self._send(200, slot_detail(slot))
                return self._send(200, raw=slot_stats(slot))
            except Exception as e:
                return self._send(500, {'error': 'internal', 'detail': repr(e)[:300]})
        if MAP_ART_DIR and path.startswith('/mapart/'):   # dev only (MAP_ART_DIR): a staged map art folder, read only
            f = (MAP_ART_DIR / path[len('/mapart/'):]).resolve()
            if MAP_ART_DIR not in f.parents or not f.is_file() or f.suffix.lower() not in MAP_ART_TYPES:
                return self._send(404, {'error': 'not_found'})
            return self._send(200, raw=f.read_bytes(), ctype=MAP_ART_TYPES[f.suffix.lower()], headers={'X-Content-Type-Options': 'nosniff'})
        base, rel = UI, path.lstrip('/')
        f = (base / (rel or 'index.html')).resolve()
        if base.resolve() not in f.parents or not f.is_file():
            return self._send(404, {'error': 'not_found'})
        data = f.read_bytes()
        # version the script and stylesheet URLs so an update is never served from a stale browser cache. This covers a
        # page that loads; a page left open across Restart now reloads itself when /api/state reports another version
        # (ui/app.js, onState, issue #84), and reads the version it is from out of app.js's own ?v=.
        if f.name == 'index.html':
            data = re.sub(rb'(src|href)="([^"?]+\.(?:js|css))"',
                          rb'\1="\2?v=' + VERSION.encode() + rb'"', data)
        headers = {'X-Content-Type-Options': 'nosniff'}
        if f.suffix == '.html':                          # engine/models3d.py: the page's one policy (Teleport map, View in 3D)
            headers.update({'Content-Security-Policy': models3d.page_csp(data, CFG), 'Referrer-Policy': 'no-referrer'})
        ctype = STATIC_TYPES.get(f.suffix.lower()) or mimetypes.guess_type(str(f))[0] or 'application/octet-stream'
        self._send(200, raw=data, ctype=ctype + ('; charset=utf-8' if f.suffix in ('.html', '.js', '.mjs', '.css') else ''), headers=headers)

    def do_POST(self):
        if not self._local_only():
            return self._send(403, {'error': 'forbidden'})
        try:
            n = int(self.headers.get('Content-Length') or 0)
            if urlsplit(self.path).path.startswith('/api/xbox-cloud/'):
                if urlsplit(self.path).path == '/api/xbox-cloud/prepared':
                    raw = self._octets(n, limit=xboxsave.MAX_FILE)
                    container = parse_qs(urlsplit(self.path).query).get('container', [''])[0]
                    return self._send(200, xbox_cloud().dispatch('prepared', {'container': container, 'data': raw}))
                if not 0 <= n <= 131072:
                    raise Fail('bad_request')
                action = urlsplit(self.path).path[len('/api/xbox-cloud/'):]
                if not re.fullmatch(r'[a-z]{2,12}', action):
                    raise Fail('bad_request')
                return self._send(200, xbox_cloud().dispatch(action, self._json_body(n)))
            if urlsplit(self.path).path.startswith(('/api/xbox/', '/api/platform/')):
                return self._xbox('POST', urlsplit(self.path), n)
            if urlsplit(self.path).path.startswith('/api/local-enc/'):
                return self._enc('POST', urlsplit(self.path), n)
            if urlsplit(self.path).path == '/api/outfit-art':     # a screenshot the user picked, kept in <DATA>/outfit-art/
                if self.headers.get_content_type() != 'application/octet-stream' or not 0 < n <= OUTFIT_ART_MAX:
                    raise Fail('bad_request')
                data = self.rfile.read(n)
                if len(data) != n:
                    raise Fail('bad_request')
                key = parse_qs(urlsplit(self.path).query).get('key', [''])[0]
                return self._send(200, outfit_art_save(key, data))
            if urlsplit(self.path).path == '/api/local-open':
                if self.headers.get_content_type() != 'application/octet-stream' or not 0 < n <= MAX_RECOVERY:
                    raise Fail('invalid_recovery_file')
                data = self.rfile.read(n)
                if len(data) != n:
                    raise Fail('invalid_recovery_file')
                open_decrypted(parse_qs(urlsplit(self.path).query).get('name', [''])[0], data)
                return self._send(200, public_state())
            if urlsplit(self.path).path == '/api/recover-slot':
                if STATE.get('localEdit'):
                    raise Fail('selection_changed')
                if not G.key:
                    raise Fail('not_signed_in')
                if self.headers.get_content_type() != 'application/octet-stream' or not 0 < n <= MAX_RECOVERY:
                    raise Fail('invalid_recovery_file')
                query = parse_qs(urlsplit(self.path).query)
                name = query.get('file', [''])[0]
                selection = query.get('selectionId', [''])[0]
                if not selection or selection != STATE.get('selectionId'):
                    raise Fail('selection_changed')
                if not slot_by_file(name):
                    raise Fail('bad_slot')
                source_name = query.get('source', [''])[0]
                if not re.fullmatch(r'SARC[0-9]{4}|memory\.dat', source_name):
                    raise Fail('invalid_recovery_file')
                cross_type = (source_name == 'memory.dat') != (inner_name(name) == 'memory.dat')
                if cross_type and query.get('confirmTypeChange') != ['1']:
                    raise Fail('invalid_recovery_file')
                data = self.rfile.read(n)
                if len(data) != n:
                    raise Fail('invalid_recovery_file')
                return self._send(200, {'job': start_job('recover', lambda: job_recover(name, selection, data))})
            if urlsplit(self.path).path == '/api/drafts' and n > 2 * drafts.MAX_DRAFT:
                left = n if n <= 64 * drafts.MAX_DRAFT else 0      # read and dropped, so the answer reaches the page
                while left > 0:
                    got = self.rfile.read(min(left, 1 << 16))
                    if not got:
                        break
                    left -= len(got)
                raise Fail('draft_too_big')
            body = json.loads(self.rfile.read(n) or b'{}') if n else {}
            path = self.path.split('?')[0]
            if path == '/api/drafts':                  # one save's unsaved edits kept ({key, draft}), or dropped (draft null)
                if not isinstance(body, dict) or body.get('key') not in draft_keys():
                    raise Fail('bad_slot')       # only a save open now: a draft never lands on another save
                try:
                    if body.get('draft') is None:
                        draft_store().drop(body['key'])
                    else:
                        draft_store().put(body['key'], body.get('file'), body['draft'], body.get('count'), body.get('stunts'))
                except drafts.DraftError as e:
                    raise Fail('draft_too_big' if 'big' in str(e) else 'bad_request', str(e))
                except OSError as e:             # the data folder can't be written: the page keeps its own copy
                    raise Fail('draft_not_kept', repr(e))
                return self._send(200, {'ok': True})
            if path == '/api/slot-note':              # 1.58.0 (#306): {key, name, note}, a save's own name and note (slotnotes.py)
                return self._send(200, set_slot_note(body))
            if path == '/api/outfit-art/remove':
                if not isinstance(body, dict):
                    raise Fail('bad_request')
                return self._send(200, outfit_art_remove(body.get('key')))
            if path == '/api/open-backup-slot':
                backup = body.get('backup')
                session = _resolve_offline_session(backup)
                name = body.get('name')
                saves = backup_saves(session) if session is not None else {}
                if not isinstance(name, str) or name not in saves:
                    raise Fail('bad_slot')
                folder = 'sdimg_sce_sdmemory' if name == 'memory.dat' else 'sdimg_SAVEDATA' + name
                with (session / 'dec' / folder / name).open('rb') as source:
                    data = source.read(MAX_RECOVERY + 1)
                title = saves[name]['title']
                open_decrypted(name, data, title, platform_from_backup(session / 'dec' / folder, name, data, title),
                               saved_at=saves[name]['savedAt'], note_key=download_note_key(session, name))
                return self._send(200, public_state())
            if path == '/api/local-reopen':
                entry = next((e for e in local_edit_files() if e['id'] == body.get('id')), None)
                if not entry:
                    raise Fail('bad_slot')
                saved = DATA / 'decrypted-edits' / entry['id'] / 'edited' / entry['name']
                if not 0 < saved.stat().st_size <= MAX_RECOVERY:
                    raise Fail('invalid_recovery_file')
                kept = platform_reload(DATA / 'decrypted-edits' / entry['id'])
                enc = DATA / 'decrypted-edits' / entry['id'] / ENC_DIR       # opened from an encrypted image: still exportable
                open_decrypted(entry['name'], saved.read_bytes(), (kept or {}).get('info', {}).get('title') or enc_title(enc) or '',
                               kept, saved_at=entry['savedAt'], encrypted=enc if entry['encrypted'] else None,
                               note_key=file_note_key(DATA / 'decrypted-edits' / entry['id'], entry['name']))
                return self._send(200, public_state())
            if path == '/api/open-history':
                name = body.get('session')
                with LOCK:
                    if JOB['status'] == 'running' or STATE.get('localEdit'):
                        raise Fail('busy')
                    if not STATE.get('console'):
                        raise Fail('no_console')
                    if not isinstance(name, str) or not re.fullmatch(r'[0-9]{8}-[0-9]{6}(?:/[0-9a-f]{24})?', name):
                        raise Fail('bad_slot')
                    if not restore_session(selected_session=name):
                        raise Fail('incomplete_backup')
                    JOB.update(id=JOB['id'] + 1, kind=None, stage=None, status='idle', progress=None,
                               error=None, hint=None, log=[], needPower=False, accounts=None, wait=None)
                    CACHE.clear()
                return self._send(200, public_state())
            if path == '/api/local-close':
                close_decrypted(body.get('selectionId'))
                return self._send(200, public_state())
            if path == '/api/local-delete':
                delete_local_item(body.get('kind'), body.get('id'))
                return self._send(200, {'ok': True, 'state': public_state()})
            if path == '/api/local-open-folder':     # 1.57.0: Open the folder, where a download (or all of them) is kept
                with LOCK:
                    folder = kept_folder(body.get('id') if isinstance(body, dict) else None)
                open_folder(folder)
                return self._send(200, {'opened': True, 'path': str(folder)})
            if path == '/api/firewall/allow':          # Windows only, on the player's click: add the two rules elevated (UAC prompt)
                if not winfirewall.supported():
                    raise Fail('not_supported')
                body = body if isinstance(body, dict) else {}
                public = body.get('public') is True                # the rules for Public networks too: only when the player chose it
                return self._send(200, winfirewall.allow(DATA, FW_PROGRAM, public=public, private=not public or body.get('private') is not False))
            if path == '/api/firewall/disable':        # Windows only, on the player's click: turn off the block rules it was shown (UAC prompt)
                if not winfirewall.supported():
                    raise Fail('not_supported')
                ids = body.get('ids') if isinstance(body, dict) else None
                if not isinstance(ids, list) or not ids or len(ids) > 64 or not all(isinstance(i, str) and 0 < len(i) <= 1024 for i in ids):
                    raise Fail('bad_request')
                return self._send(200, winfirewall.disable_blocks(ids, FW_PROGRAM))
            if STATE.get('localEdit'):
                xbox_multi = STATE.get('xboxCloudSession') and path in ('/api/patch-many', '/api/copy-edits')
                if path not in ('/api/patch', '/api/preview', '/api/stunt-edits', '/api/cancel', '/api/quit', '/api/network',
                                '/api/restore', '/api/update/check', '/api/update/settings', '/api/update/restart', '/api/update/install',
                                '/api/outfit-editor/check', '/api/outfit-editor/import', '/api/garage/share',
                                '/api/garage/import', '/api/garage/remove-preview') and not xbox_multi:
                    raise Fail('selection_changed')
                if (xbox_multi or path in ('/api/patch', '/api/restore')) and body.get('selectionId') != STATE['selectionId']:
                    raise Fail('selection_changed')
                if path == '/api/restore':
                    with LOCK:
                        if JOB['status'] == 'running':
                            raise Fail('busy')
                        sl = slot_by_file(body.get('slot')) if STATE.get('xboxCloudSession') else STATE['slots'][0]
                        if sl is None:
                            raise Fail('bad_slot')
                        (Path(STATE['session']) / 'edited' / sl['inner']).unlink(missing_ok=True)
                        sl.update(modified=False, applied=None, changes=[])
                        enc_refresh()
                    xbox_sync()                 # an Xbox cloud save: the download gets back the save it opened with
                    return self._send(200, public_state())
            elif path in ('/api/patch', '/api/restore') and body.get('selectionId') and body['selectionId'] != STATE.get('selectionId'):
                raise Fail('selection_changed')         # a page that shows another download (a save's file names repeat)
            if path == '/api/discover':
                cons = discover()
                return self._send(200, {'consoles': cons})
            if path == '/api/console':
                c = probe_host(body['host'])
                if not c:
                    raise Fail('console_not_found')
                _select_console(c)
                return self._send(200, public_state())
            if path == '/api/console/last':            # the PS5 used last (last_console.json), for Send to PS5 (#87)
                try:
                    host = json.loads((DATA / 'last_console.json').read_text('utf-8')).get('host')
                except (OSError, ValueError, AttributeError):
                    host = None
                c = probe_host(host) if isinstance(host, str) and host else None
                if not c:
                    return self._send(200, {'found': False})
                _select_console(c)
                return self._send(200, {'found': True, 'state': public_state()})
            if path == '/api/network':
                ok = G.reachable()
                with LOCK:
                    STATE['network'] = {'ok': ok, 'proxy': bool(G.proxy)}
                return self._send(200, STATE['network'])
            if path == '/api/cancel':
                CANCEL.set(); kill_proc()
                return self._send(200, {'ok': True})
            if path == '/api/quit':
                if JOB['status'] == 'running' and JOB['stage'] in ('console_connected', 'transferring', 'waiting_receipts'):
                    raise Fail('busy')
                self._send(200, {'ok': True})
                threading.Thread(target=lambda: (time.sleep(0.3), kill_proc(), cleanup_session_pairings(), os._exit(0)), daemon=True).start()
                return
            if path == '/api/pair/settings':           # {"remember": false} keeps pairings for this session only
                set_remember_pairing(body.get('remember'))
                return self._send(200, public_state())
            if path == '/api/queue/settings':          # GitHub #253: {"minutes": 0 | 1-1440 | null}, how long to wait in GarlicSaves' queue
                return self._send(200, set_queue_wait(body))
            if path == '/api/line/settings':           # the Save Garage line: {"on": true | false} (off by default)
                return self._send(200, set_line(body))
            if path == '/api/line/skip':               # "Don't wait": leave the line, something else does the job
                LINE.skip.set()
                return self._send(200, {'ok': True})
            if path == '/api/backup/settings':         # {"on": false} keeps Save Garage's backup service from stepping in
                on = body.get('on')
                if not isinstance(on, bool):
                    raise ValueError('on must be true or false')
                if on:
                    save_config(remove=(BACKUP_SETTING,))      # on is the default: nothing to keep
                else:
                    save_config(**{BACKUP_SETTING: False})
                return self._send(200, backup_state())
            if path == '/api/worker/settings':         # the user's own jailbroken PS5 (GarlicTransfer helper), 1.56.0
                return self._send(200, set_worker(body))
            if path == '/api/worker/test':             # Test connection: its two ports, nothing asked of either
                return self._send(200, worker_test(body))
            if path == '/api/pool/settings':           # {"keys": bool, "crypt": bool}: the two pool consents, off by default
                keys, crypt = body.get('keys'), body.get('crypt')
                for v in (keys, crypt):
                    if v is not None and not isinstance(v, bool):
                        raise ValueError('keys and crypt must be true or false')
                cur = dict(_pool_cfg())
                if keys is not None:
                    cur['keys'] = keys
                if crypt is not None:
                    cur['crypt'] = crypt
                cur = {k: v for k, v in cur.items() if v is True}   # off is the default: keep only what is on
                if cur:
                    save_config(**{POOL_SETTING: cur})
                else:
                    save_config(remove=(POOL_SETTING,))
                return self._send(200, pool_state())
            if path == '/api/update/check':            # check GitHub for a new version now
                UPDATER.check_now()
                return self._send(200, update_state())
            if path == '/api/update/settings':         # {"auto": false} turns automatic updates off; {"skip": "x.y.z" | null}
                auto, skip = body.get('auto'), body.get('skip')
                if 'auto' not in body and 'skip' not in body:
                    raise ValueError('auto or skip must be given')
                if 'auto' in body and not isinstance(auto, bool):
                    raise ValueError('auto must be true or false')
                if 'skip' in body and skip is not None and not updater.parse_version(skip):
                    raise ValueError('skip must be a version or null')
                if 'auto' in body:
                    save_config(autoUpdate=auto)
                    UPDATER.set_auto(auto)
                if 'skip' in body:
                    if skip:
                        save_config(skipVersion=skip)
                    else:
                        save_config(remove=('skipVersion',))
                    UPDATER.set_skip(skip)
                return self._send(200, update_state())
            if path == '/api/update/install':          # the update prompt's Update and restart: get the latest version ready
                why = UPDATER.install_now()
                if why:
                    raise Fail(why)
                return self._send(200, update_state())
            if path == '/api/update/restart':          # start again, so the staged update installs
                with LOCK:
                    if JOB['status'] == 'running' or RESTART.is_set():
                        raise Fail('busy')
                    if not UPDATER.ready() or not SRV['s']:
                        raise Fail('no_update')
                    RESTART.set()
                self._send(200, {'ok': True})
                threading.Thread(target=lambda: (time.sleep(0.3), SRV['s'].shutdown()), daemon=True).start()
                return
            if path == '/api/signin':                  # sign in to GarlicSaves (or go on with the sign-in under way)
                signin_start()
                return self._send(200, garlic_state())
            if path == '/api/signin/cancel':
                signin_cancel()
                return self._send(200, garlic_state())
            if path == '/api/signout':                 # forget the GarlicSaves sign-in on this computer
                sign_out()
                return self._send(200, garlic_state())
            if not STATE.get('localEdit') and not STATE['console']:
                raise Fail('no_console')
            if path == '/api/pair/forget':
                forget_pairing()
                return self._send(200, public_state())
            if not STATE.get('localEdit') and path in NEEDS_SIGNIN and not G.key and not own_alone():
                raise Fail('not_signed_in')
            if path == '/api/pair':
                return self._send(200, {'job': start_job('pair', job_pair)})
            if path == '/api/download':
                return self._send(200, {'job': start_job('download', lambda: job_download(body.get('reuse') is True))})
            if path == '/api/retry-decrypt':
                return self._send(200, {'job': start_job('download', job_retry_decrypt)})
            if path == '/api/choose-account':
                choose_account(body.get('owner'), body.get('title'))
                return self._send(200, {'ok': True})
            if not STATE['session']:
                raise Fail('no_session')
            if path == '/api/decrypt-slot':            # a save of the download not decrypted yet, opened on the page (1.56.0)
                if body.get('selectionId') != STATE.get('selectionId'):
                    raise Fail('selection_changed')
                name = body.get('file')
                if not isinstance(name, str) or not any_slot(name):
                    raise Fail('bad_slot')
                request_decrypt(name, retry=body.get('retry') is True)
                return self._send(200, public_state())
            if path == '/api/stunt-edits':             # stat edits that mark whole stunt types (or single stunts) done
                slot = slot_by_file(body.get('file') or '') if STATE['session'] else None
                if not slot:
                    raise Fail('no_slot')
                ids = [i for i in (body.get('groups') or []) if i in {g[0] for g in savedit.STUNT_GROUPS}]
                # options (pull request #101): only the known keys with a boolean value; anything else is dropped
                opts = body.get('options') if isinstance(body.get('options'), dict) else {}
                opts = {k: v for k, v in opts.items() if k in savedit.STUNT_OPTIONS and isinstance(v, bool)}
                # stunts (1.58.0, GitHub #308): single stunts by key, as savedit.stunts lists them; a key that isn't a
                # stunt is bad_request (savedit.stunt_keys)
                picks = body.get('stunts') or None
                try:
                    savedit.stunt_keys(picks)
                except savedit.SaveError:
                    raise Fail('bad_request')
                return self._send(200, {'edits': savedit.stunt_edits(savedit.section(slot_bytes(slot), money.SEC_STAT), ids, opts, picks, body.get('records'))})
            if path == '/api/preview':                 # the 100% checklist after the edits picked so far (nothing is written)
                slot = slot_by_file(body.get('file') or '')
                if not slot:
                    raise Fail('no_slot')
                return self._send(200, completion_preview(slot, body))
            if path == '/api/garage/remove-preview':   # REMOVING A GARAGE (garage.py, #313): what removing would change, nothing written
                import garage
                slot = slot_by_file(body.get('file') or '') if STATE['session'] else None
                if not slot:
                    raise Fail('bad_slot')
                pids = body.get('properties')
                if not isinstance(pids, list) or not 1 <= len(pids) <= len(garage.PROPERTIES) or \
                        not all(isinstance(x, str) and len(x) <= 10 for x in pids):
                    raise Fail('bad_request')
                return self._send(200, garage.unown_preview(slot_bytes(slot), pids))
            if path in ('/api/garage/share', '/api/garage/import'):   # vehicle share codes and files (vehicleshare.py): nothing written
                import vehicleshare
                import featurelib as _fl
                slot = slot_by_file(body.get('file') or '') if STATE['session'] else None
                if not slot:
                    raise Fail('bad_slot')
                b = slot_bytes(slot)
                try:
                    if path == '/api/garage/share':        # parked cars of this save -> their codes (and a file for several)
                        keys = body.get('keys') if 'keys' in body else [body.get('key')]
                        if not isinstance(keys, list) or not 1 <= len(keys) <= vehicleshare.MAX_CARS:
                            raise _fl.FeatureError('bad_request')
                        cars = [vehicleshare.export(b, k) for k in keys]
                        out = {'cars': cars, 'experimental': True, 'tested': vehicleshare.TESTED,
                               'file': vehicleshare.build_file([dict(c['car'], label=c['label']) for c in cars]),
                               'fileExt': vehicleshare.FILE_EXT}
                        return self._send(200, out)
                    # a code, a file or one car -> each car held against this save; with "target" ({"spot"} or
                    # {"replace"}) and one car, a trial of the whole Garage edit (garage.apply, nothing kept)
                    if isinstance(body.get('car'), dict):
                        cars = [body['car']]
                    else:
                        # "file" names the save here, as everywhere: a vehicle file's text comes as "text"
                        cars = vehicleshare.read({'code': body['code']} if 'code' in body else {'file': body['text']} if 'text' in body else {})
                    target = body.get('target')
                    if target is not None and (not isinstance(target, dict) or len(cars) != 1):
                        raise _fl.FeatureError('bad_request')
                    return self._send(200, {'cars': [vehicleshare.preview(b, c, target, body.get('plate'), body.get('name'))
                                                     for c in cars], 'experimental': True, 'tested': vehicleshare.TESTED})
                except _fl.FeatureError as e:
                    return self._send(200, {'refused': str(e), 'detail': getattr(e, 'detail', None)})
            if path in ('/api/outfit-editor/check', '/api/outfit-editor/import'):   # nothing written
                import outfiteditor
                import featurelib as _fl
                if path == '/api/outfit-editor/import':
                    if 'code' in body or 'file' in body:      # a share code or an outfit file (outfitshare.py): read, nothing checked against a save yet
                        import outfitshare
                        try:
                            return self._send(200, outfitshare.read(body))
                        except _fl.FeatureError as e:
                            return self._send(200, {'refused': str(e), 'detail': getattr(e, 'detail', None)})
                    try:
                        who, sk, target = outfiteditor.from_export(body.get('data'))
                    except _fl.FeatureError as e:
                        return self._send(200, {'refused': str(e)})
                    return self._send(200, {'character': who, 'slot': sk, 'target': target})
                slot = slot_by_file(body.get('file') or '') if STATE['session'] else None
                if not slot:
                    raise Fail('bad_slot')
                b = slot_bytes(slot)
                try:
                    pieces = outfiteditor.check_pieces(b, body.get('edit'))
                except _fl.FeatureError:
                    pieces = None
                try:
                    problems = outfiteditor.check(b, body.get('edit'))
                    _, plog = outfiteditor.apply(b, {w: {**v, 'acknowledgeUnverified': True} for w, v in (body.get('edit') or {}).items()})
                    return self._send(200, {'problems': problems, 'preview': plog, 'pieces': pieces})
                except _fl.FeatureError as e:
                    return self._send(200, {'refused': str(e), 'detail': getattr(e, 'detail', None), 'field': getattr(e, 'field', None),
                                            'pieces': pieces})
            if path == '/api/patch':                   # every edit for one save in one request
                slot = body['slot']
                if not isinstance(slot, str) or not slot_by_file(slot):
                    raise Fail('bad_slot')        # said before a job starts, as /api/patch-many does
                edits = patch_edits(body)
                return self._send(200, {'job': start_job('patch', lambda: job_patch(slot, edits), slots=[slot])})
            if path == '/api/cloud-fix':               # re-pack the saves the cloud check flags: {"files": [...], "selectionId"}
                files = body.get('files') if isinstance(body, dict) else None
                if not isinstance(files, list) or not files or len(files) > 32 or not all(isinstance(f, str) for f in files) \
                        or len(set(files)) != len(files):
                    raise Fail('bad_request')
                if body.get('selectionId') != STATE.get('selectionId'):
                    raise Fail('selection_changed')
                rows = {r['file']: r for r in cloud_check()['slots']}
                if any(f not in rows or not rows[f]['fixable'] for f in files):
                    raise Fail('cloud_not_fixable')
                sel = body['selectionId']
                return self._send(200, {'job': start_job('repack', lambda: job_repack(files, sel))})
            if path == '/api/patch-many':              # several saves in one job (issue #27): {"items": [{"slot": ..., edits}, ...]}
                items = body.get('items') if isinstance(body, dict) else None
                if not isinstance(items, list) or not items or len(items) > 32 or not all(isinstance(i, dict) and i.get('slot') for i in items):
                    raise Fail('bad_request')
                if any(not slot_by_file(i['slot']) for i in items) or len({i['slot'] for i in items}) != len(items):
                    raise Fail('bad_slot')
                todo = [(i['slot'], patch_edits(i)) for i in items]
                return self._send(200, {'job': start_job('patch', lambda: job_patch_many(todo), slots=[f for f, _ in todo])})
            if path == '/api/copy-edits':              # one save's edits matched to other saves (issue #27), nothing written
                src = slot_by_file(body.get('from') or '') if STATE['session'] else None
                to = body.get('to')
                if not src or not isinstance(to, list) or not to or not all(isinstance(t, str) for t in to):
                    raise Fail('bad_request')
                if any(not slot_by_file(t) or t == src['file'] for t in to):
                    raise Fail('bad_slot')
                import copyedits
                edits = patch_edits(body.get('edits') or {})
                sb = slot_bytes(src)
                results = {}
                for t in to:
                    try:
                        out, skipped = copyedits.translate(sb, slot_bytes(slot_by_file(t)), edits,
                                                           limit=savedit.AUTOSAVE_MAX if t == savedit.AUTOSAVE_FILE else None)
                        results[t] = {'edits': out, 'count': copyedits.count(out), 'skipped': skipped}
                    except money.SaveError as e:
                        results[t] = {'error': str(e) or 'copy_failed'}
                return self._send(200, {'results': results})
            if path == '/api/restore':                 # every save's original, or with {"slot": ...} that save's only
                slot_file = body.get('slot')
                if slot_file is not None and not (isinstance(slot_file, str) and slot_by_file(slot_file)):
                    raise Fail('bad_slot')
                return self._send(200, {'job': start_job('restore', lambda: job_restore(slot_file), slots=[slot_file] if slot_file else None)})
            if path == '/api/upload/ipv4':             # 1.57.0: {"on": false} forgets this PS5's remembered IPv4 send-back
                on = body.get('on') if isinstance(body, dict) else None
                if not isinstance(on, bool) or not STATE.get('console'):
                    raise Fail('bad_request')
                if on:
                    remember_ipv4(STATE['console'])
                else:
                    forget_ipv4(STATE['console'])
                return self._send(200, public_state())
            if path in ('/api/upload', '/api/send-prep'):
                to = body.get('to') if isinstance(body, dict) else None
                if to is not None:              # another account on this PS5: the copy itself is the change
                    if not isinstance(to, str) or not re.fullmatch(r'[0-9a-fA-F]{8}', to) or \
                            to.lower() not in [u['id'] for u in STATE.get('users') or []]:
                        raise Fail('bad_request')
                    if not STATE['session'] or to.lower() == str((STATE['user'] or {}).get('id', '')).lower():
                        to = None
                if not to and not STATE['readyToUpload']:
                    raise Fail('nothing_to_upload')
                if path == '/api/send-prep':    # 1.57.0 (encfirst-157): ready to send before the delete step
                    if not STATE.get('session') or STATE.get('localEdit'):
                        raise Fail('no_session')
                    return self._send(200, {'job': start_job('send-prep', lambda: job_send_prep(to))})
                ipv4 = isinstance(body, dict) and body.get('ipv4') is True     # IPv4 send-back (issue #48)
                global_ipv6 = isinstance(body, dict) and body.get('globalIpv6') is True  # global IPv6 send-back (issue #56)
                overwrite = isinstance(body, dict) and body.get('overwrite') is True     # experimental overwrite-without-deleting test
                return self._send(200, {'job': start_job('upload', lambda: job_upload(to, ipv4, global_ipv6, overwrite))})
            self._send(404, {'error': 'not_found'})
        except Fail as e:
            self._send_fail(e)
        except (KeyError, ValueError) as e:
            self._send(400, {'error': 'bad_request', 'detail': repr(e)})
        except Exception as e:
            coded = os_fail(e)                  # a full drive, the data folder refused (1.57.0)
            if coded is not None:
                self._send_fail(coded)
            else:
                self._send(500, {'error': 'internal', 'detail': repr(e)})


# ---------------- slow answers (1.57.0) ----------------
# GET /api/state and the page's own files answer in milliseconds. One that takes SLOW_REQUEST seconds prints where it is
# waiting, and the stack of the thread that holds LOCK when another one does, once per request, to the engine's output
# (engine.log in the desktop apps; never the page's job log). The Windows app waited four minutes for an engine that
# never answered, with nothing in its log to say why (Discord, 10 Dec 2026).
SLOW_REQUEST = 10                               # seconds
_SLOW = {}                                      # thread id -> [what, started (monotonic), reported]
_SLOW_GATE = threading.Lock()
_SLOW_WATCH = {'thread': None}


def lock_owner(lock=None):
    """The id of the thread holding an RLock (CPython's repr says owner=<id>; 0 when free), or None."""
    m = re.search(r'\bowner=(\d+)', repr(LOCK if lock is None else lock))
    return (int(m.group(1)) or None) if m else None


def _thread_name(tid):
    t = next((t for t in threading.enumerate() if t.ident == tid), None)
    return '%s (%d)' % (t.name, tid) if t is not None else 'thread %d' % tid


def _stack(frame, depth=14):
    return ['    ' + line for entry in traceback.format_stack(frame)[-depth:] for line in entry.rstrip().splitlines()]


def slow_report(now=None, limit=None):
    """The lines for every watched request that has run `limit` seconds and wasn't reported yet: where it is, and who
    holds LOCK when another thread does. Each request is reported once."""
    now = time.monotonic() if now is None else now
    limit = SLOW_REQUEST if limit is None else limit
    with _SLOW_GATE:
        late = [(tid, e[0], e[1]) for tid, e in _SLOW.items() if not e[2] and now - e[1] >= limit]
        for tid, _, _ in late:
            _SLOW[tid][2] = True
    if not late:
        return []
    frames, owner, out = sys._current_frames(), lock_owner(), []
    for tid, what, started in late:
        out.append('slow answer: %s has taken %d s so far. Where it is:' % (what, now - started))
        if tid in frames:
            out += _stack(frames[tid])
        if owner is not None and owner != tid and owner in frames:
            out.append('  it waits for LOCK, held by %s:' % _thread_name(owner))
            out += _stack(frames[owner])
    return out


def _slow_watch():
    while True:
        time.sleep(2)
        for line in slow_report():
            print(line, flush=True)


class watch_slow:
    """with watch_slow('GET /api/state'): the request's thread is watched until it answers (slow_report)."""

    def __init__(self, what):
        self.what = what

    def __enter__(self):
        with _SLOW_GATE:
            _SLOW[threading.get_ident()] = [self.what, time.monotonic(), False]
            if _SLOW_WATCH['thread'] is None:
                _SLOW_WATCH['thread'] = threading.Thread(target=_slow_watch, name='slow-answers', daemon=True)
                _SLOW_WATCH['thread'].start()
        return self

    def __exit__(self, *exc):
        with _SLOW_GATE:
            _SLOW.pop(threading.get_ident(), None)
        return False


def already_running():
    import urllib.request
    try:
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        req = urllib.request.Request('http://127.0.0.1:%d/api/state' % PORT, headers={'X-SaveGarage-Token': TOKEN} if TOKEN else {})
        with op.open(req, timeout=2) as r:
            return 'titles' in json.loads(r.read().decode('utf-8'))
    except Exception:
        return False


def lifeline_watch():
    """Exit when the desktop app that started this service has gone. With SAVEGARAGE_LIFELINE=stdin the app gives the
    service the read end of a pipe as its standard input and keeps the other end, which closes however the app ends, a
    crash or a force-quit included (the macOS app; the Windows app puts the service in a job object instead). The app
    never writes to it. An update's first start inherits the same standard input, so it ends with the app too."""
    try:
        while os.read(0, 4096):
            pass
    except OSError:
        pass
    kill_proc()
    cleanup_session_pairings()
    os._exit(0)


def idle_watch():
    """Exit when the page has been closed for 10 minutes and no job is running, so nothing lingers in the background."""
    while True:
        time.sleep(30)
        if JOB['status'] != 'running' and time.time() - LAST_SEEN['t'] > 600:
            kill_proc(); cleanup_session_pairings(); os._exit(0)


def open_browser(url):
    """Open the page in the default browser. On Linux the packaged app (PyInstaller) runs with LD_LIBRARY_PATH pointing
    at its own bundled libraries, and the desktop's opener (xdg-open, kde-open) inherited it and loaded the bundled
    libssl instead of the system's, so the browser never opened (Discord, gumpton, Steam Deck, 1.51.0: "kde-open:
    .../SaveGarage/_internal/libssl.so.3: version `OPENSSL_3.2.0' not found"). The opener gets the library path the
    app was started with (PyInstaller keeps it in LD_LIBRARY_PATH_ORIG), or none."""
    import webbrowser
    if not (sys.platform.startswith('linux') and getattr(sys, 'frozen', False)):
        return webbrowser.open(url)
    with BROWSER_ENV:
        before = os.environ.get('LD_LIBRARY_PATH')
        orig = os.environ.get('LD_LIBRARY_PATH_ORIG')
        if orig:
            os.environ['LD_LIBRARY_PATH'] = orig
        else:
            os.environ.pop('LD_LIBRARY_PATH', None)
        try:
            return webbrowser.open(url)
        finally:
            if before is None:
                os.environ.pop('LD_LIBRARY_PATH', None)
            else:
                os.environ['LD_LIBRARY_PATH'] = before


BROWSER_ENV = threading.Lock()


def main():
    url = 'http://%s:%d' % (BIND if BIND not in ('', '0.0.0.0') else '127.0.0.1', PORT)
    open_ui = (DESKTOP or '--open' in sys.argv) and not os.environ.get('SAVEGARAGE_NO_BROWSER')
    if already_running():                       # already running: just open the page again
        if open_ui:
            open_browser(url)
        return
    DATA.mkdir(parents=True, exist_ok=True)
    load_signin()                               # and a config.json holding a sign-in that others could read is made private
    settle_all_swaps()                          # saves whose edits were being saved when Save Garage was closed (1.57.0)
    keep_limits()                               # GarlicSaves' rate limit and pauses from before a restart (1.56.0)
    srv = ThreadingHTTPServer((BIND, PORT), H)
    SRV['s'] = srv
    try:
        import faulthandler                     # main.py's start-up stack dump: the address is open, it isn't needed
        faulthandler.cancel_dump_traceback_later()
    except Exception:
        pass
    print('Save Garage running: ' + url, flush=True)
    if DEV_KEY:
        print('Using the worker key in %s (development and tests only).' % garlic.DEV_KEY_ENV, flush=True)
    if os.environ.get('SAVEGARAGE_LIFELINE') == 'stdin':   # a desktop app owns this service: it ends with the app
        threading.Thread(target=lifeline_watch, daemon=True).start()
    elif DESKTOP and (MAC or os.name == 'nt'):     # desktop builds: quit when the page has been gone a while
        threading.Thread(target=idle_watch, daemon=True).start()
    if open_ui:
        open_browser(url)
    UPDATER.start()
    srv.serve_forever()
    if RESTART.is_set():                           # Restart now: free the port, then start again (installs the update)
        srv.server_close()
        kill_proc()
        cleanup_session_pairings()
        print('Save Garage is restarting to install %s' % (UPDATER.public().get('latest') or 'the update'), flush=True)
        updater.restart_process(chosen=UPDATER.chosen)


if __name__ == '__main__':
    main()
