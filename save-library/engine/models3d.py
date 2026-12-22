# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""3D models (Save Garage feature module; GET /api/models3d). READ ONLY as far as saves go: nothing here reads or writes
a save, and nothing here fetches anything.

ONE SOURCE: Save Garage's own 3D models, exported from the game's files (the web3d export, manifest format
"save-garage-web3d/1": characters, garments, whole story looks, vehicles), hosted as static files with a manifest.json at
https://savegarage.dev/assets3d/ (DEFAULT_ASSETS). The Wardrobe's 3D outfit editor, View in 3D and the Garage's 3D
editor all read them. The page reads those files itself (CORS *), so the page's Content-Security-Policy (page_csp) lets
it connect to that one origin and no other. Nothing about the player or the save goes with a request.

There is no setting in the page. For testing, config.json "models3d" {"assetsBase": "<URL>/"} points at another copy
(an https:// address, or http:// on this computer, such as tools/serve_assets3d.py), and "" turns 3D off.

1.57.0: the models at savegarage.dev are for official Save Garage releases. An official release gets a grant from
savegarage.dev's relay (engine/assetgrant.py, the one thing here that asks the network, and only for the default
address), and index() gives the page the address under it, https://savegarage.dev/assets3d/g/<grant>/: the same origin,
so the page's CSP doesn't change, and every file the page reads under that address carries the grant without the page
doing anything. With no grant (a build from source, or the ask failed) the page gets the plain address and 'gate' says
why, so the page can say it if savegarage.dev refuses the files.

check_glb is the rule the page's viewer (ui/viewer3d.js checkGlb) applies to every file before it parses it, kept here
for the tests and tools: a glTF 2.0 binary whose buffers and images are all inside the file (no URI, so nothing else is
loaded from anywhere), with no extension that needs a decoder (Draco, meshopt, Basis), except EXT_meshopt_compression,
which the Save Garage assets use: the page bundles meshoptimizer's plain-JavaScript reference decoder
(ui/vendor/meshoptimizer, MIT; no WebAssembly, so the CSP needs no 'wasm-unsafe-eval').
"""
import json
import re
import struct
from urllib.parse import urlsplit

FEATURE = 'models3d'
SETTING = 'models3d'                            # its entry in config.json, for testing only: {"assetsBase": str}
DEFAULT_ASSETS = 'https://savegarage.dev/assets3d/'
ASSETS_BASE = re.compile(r'^(?:https://[a-z0-9.-]{1,253}(?::[0-9]{1,5})?|http://(?:127\.0\.0\.1|localhost):[0-9]{2,5})'
                         r'/(?:[A-Za-z0-9._~-]+/){0,8}$')

# extensions a model may use: three.js's GLTFLoader reads these without a decoder
OK_EXTENSIONS = frozenset({
    'EXT_texture_webp', 'KHR_mesh_quantization', 'KHR_texture_transform', 'KHR_materials_emissive_strength',
    'KHR_materials_specular', 'KHR_materials_ior', 'KHR_materials_unlit', 'KHR_materials_clearcoat',
    'KHR_materials_sheen', 'KHR_materials_transmission', 'KHR_materials_volume', 'KHR_materials_iridescence',
    'KHR_materials_anisotropy', 'KHR_materials_dispersion', 'KHR_materials_diffuse_transmission',
    'KHR_materials_variants'})
NEEDS_DECODER = frozenset({'KHR_draco_mesh_compression', 'EXT_meshopt_compression', 'KHR_meshopt_compression',
                           'KHR_texture_basisu', 'EXT_texture_avif'})
DECODED = frozenset({'EXT_meshopt_compression'})   # the one decoder the page bundles


class Bad(ValueError):
    """A model file Save Garage doesn't show."""


def settings(cfg):
    """{"assetsBase": the assets address}: DEFAULT_ASSETS unless config.json names another valid one; '' (off) when it
    is "" or not a valid address."""
    m = cfg.get(SETTING) if isinstance(cfg, dict) else None
    m = m if isinstance(m, dict) else {}
    base = m.get('assetsBase', DEFAULT_ASSETS)
    return {'assetsBase': base if isinstance(base, str) and ASSETS_BASE.match(base) else ''}


def clean_base(value):
    """An assets address as typed: '' (off) or an https:// address (http:// only for this computer, for testing) ending
    in '/', with no query, fragment or user name. ValueError otherwise."""
    if value is None or value == '':
        return ''
    if not isinstance(value, str) or len(value) > 300:
        raise ValueError('assetsBase must be an address')
    v = value.strip()
    if not v.endswith('/'):
        v += '/'
    if not ASSETS_BASE.match(v):
        raise ValueError('assetsBase must be an https:// address ending in a folder, with no query')
    return v


def origin_of(base):
    """'https://host[:port]' of a valid assets address, for the page's Content-Security-Policy; '' when off."""
    if not base or not ASSETS_BASE.match(base):
        return ''
    u = urlsplit(base)
    return '%s://%s' % (u.scheme, u.netloc)


# 1.57 (the new Wardrobe, ui/wardrobe/data.js): each character's wardrobe manifest (tools/split_wardrobe_manifest.py,
# format save-garage-wardrobe/1), a small file beside manifest.json, by its path under the assets address. A hint
# only: the page reads the file itself and falls back to manifest.json when it isn't there (an older copy of the
# assets), and the engine never fetches it.
WARDROBE = {'lucia': 'wardrobe/lucia.json', 'jason': 'wardrobe/jason.json'}


def needs_grant(cfg):
    """Whether the page reads the models from savegarage.dev (the default address), which wants a grant (1.57.0)."""
    return settings(cfg)['assetsBase'] == DEFAULT_ASSETS


GRANT_RE = re.compile(r'[0-9]{10}\.[A-Za-z0-9_-]{22}\Z')


def index(cfg, grant=None):
    """GET /api/models3d: where the Save Garage 3D models are ('' when off), and (when on) where each character's
    wardrobe manifest is under that address. grant (assetgrant.Grants.get, for the default address only): with one,
    the address is under it and 'gate' is {'state': 'ok', 'expires', 'renewAt'} (the page asks again after renewAt);
    without, the plain address and 'gate' {'state': why}. None: no grant asked (another address, or the grant off)."""
    base = settings(cfg)['assetsBase']
    assets = {'base': base, 'default': DEFAULT_ASSETS}
    if base == DEFAULT_ASSETS and isinstance(grant, dict):
        g = grant.get('grant')
        if isinstance(g, str) and GRANT_RE.match(g):
            assets['base'] = base = '%sg/%s/' % (DEFAULT_ASSETS, g)
            assets['gate'] = {'state': 'ok', 'expires': int(grant.get('expires') or 0),
                              'renewAt': int(grant.get('renewAt') or 0)}
        else:
            assets['gate'] = {'state': str(grant.get('state') or 'unavailable')[:20]}
    if base:
        assets['wardrobe'] = dict(WARDROBE)
    return {'feature': FEATURE, 'assets': assets,
            'source': 'Save Garage 3D models, exported from the game files, hosted at savegarage.dev'}


def check_glb(data, meshopt=True):
    """Whether bytes are a self-contained glTF 2.0 binary the page may show (meshopt: a Save Garage assets file, whose
    EXT_meshopt_compression the page decodes); Bad if not."""
    def bad(why):
        raise Bad(why)
    if len(data) < 28 or data[:4] != b'glTF':
        bad('not a glTF binary')
    version, length = struct.unpack_from('<II', data, 4)
    if version != 2 or length != len(data):
        bad('glTF version or length')
    clen, ctype = struct.unpack_from('<II', data, 12)
    if ctype != 0x4E4F534A or 20 + clen > len(data):
        bad('no JSON chunk')
    try:
        j = json.loads(data[20:20 + clen].decode('utf-8'))
    except (UnicodeDecodeError, ValueError):
        bad('JSON chunk')
    if not isinstance(j, dict) or not str((j.get('asset') or {}).get('version', '')).startswith('2.'):
        bad('asset version')
    ok = DECODED if meshopt else frozenset()
    used = set(j.get('extensionsUsed') or []) | set(j.get('extensionsRequired') or [])
    if (used & NEEDS_DECODER) - ok:
        bad('needs a decoder: %s' % ', '.join(sorted((used & NEEDS_DECODER) - ok)))
    if set(j.get('extensionsRequired') or []) - OK_EXTENSIONS - ok:
        bad('required extension')
    for kind in ('buffers', 'images'):
        for x in j.get(kind) or []:
            if not isinstance(x, dict) or 'uri' in x:
                bad('%s with a URI' % kind)
    for x in j.get('images') or []:
        if 'bufferView' not in x:
            bad('image outside the file')
    return True


IMPORTMAP = re.compile(rb'<script type="importmap">(.*?)</script>', re.S)


def page_csp(html, cfg):
    """The page's one Content-Security-Policy (app.py sends it with every .html; the 3D views and the Teleport tab's map
    all live under it). Scripts: the page's own files, three.js under ui/vendor/three and the meshopt decoder, and the
    page's import map by its hash; no other inline script, no eval, no WebAssembly. Connections: this server and blob:
    (the viewer reads a model's own pictures as blobs), discord.com (discord-invite.js checks whether the Discord vanity
    invite is alive, so the Join Discord links can fail over to the older invite; nothing about the player or their save
    is sent), plus the Save Garage assets origin while 3D is on. Styles allow inline style attributes (the page sets a
    few); pictures may be data: or blob: URLs, or the assets origin's (the 3D editor's garment pictures). No workers,
    plugins, frames or other base."""
    import base64
    import hashlib
    hashes = ["'sha256-%s'" % base64.b64encode(hashlib.sha256(m.group(1)).digest()).decode()
              for m in IMPORTMAP.finditer(html)]
    connect, img = ["'self'", 'blob:', 'https://discord.com'], ["'self'", 'data:', 'blob:']
    o = origin_of(settings(cfg)['assetsBase'])
    if o:
        connect.append(o)
        img.append(o)                           # the catalogue's garment pictures, hosted with the models
    return '; '.join([
        "default-src 'self'", 'script-src ' + ' '.join(["'self'"] + hashes),
        "style-src 'self' 'unsafe-inline'", 'img-src ' + ' '.join(img), "font-src 'self'",
        'connect-src ' + ' '.join(connect), "media-src 'self'", "worker-src 'none'", "object-src 'none'", "base-uri 'none'",
        "form-action 'self'", "frame-ancestors 'none'"])
