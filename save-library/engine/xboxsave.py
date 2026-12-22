# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
#
# The ASAV container code here (the header and its checksum, the integrity trailer, the LZ4 block decoder, the
# PS5/Xbox conversion and the Xbox "Save Game Header") is ported from gta6-ps5-to-victory by Noamb15
# (https://github.com/Noamb15/gta6-ps5-to-victory, src/asav.rs and src/victory.rs at commit a930de4), under the MIT
# License, whose notice follows. The rest is Save Garage's own. See CREDITS.md.
#
#   Copyright (c) 2026 Noamb15
#
#   Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
#   documentation files (the "Software"), to deal in the Software without restriction, including without limitation
#   the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and
#   to permit persons to whom the Software is furnished to do so, subject to the following conditions:
#
#   The above copyright notice and this permission notice shall be included in all copies or substantial portions of
#   the Software.
#
#   THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO
#   THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
#   AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF
#   CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS
#   IN THE SOFTWARE.
"""Xbox Series X|S story saves: the game's own ASAV container. EXPERIMENTAL: NOT TESTED ON AN XBOX YET.

GTA VI writes every story save in an ASAV container, on PS5 and on Xbox alike. GarlicSaves takes it apart for Save
Garage on PS5 (the JSAV it hands back is the container's content, and the container itself comes back inside
chives.dat); this module reads and writes the container itself, so an Xbox-format save can be edited like a PS5 one.

The ASAV container (little-endian; checked on 21 PS5 files the game wrote, see tests/test_xboxsave.py):

  0x000  "ASAV"
  0x004  u32 version: 1 on PS5, 2 on Xbox Series. Nothing else in the container depends on the platform.
  0x008  u32 kind: 1 a story save (SARC0000...), 2 SettingsProfileSettings, 3 Player
  0x00C  u32 3 on a story save, 1 on the plain Player and settings files
  0x010  u32 flags: 0x80 encrypted, 0x100 integrity trailer; a story save has both (0x180)
  0x014  u32 header size, 0x170
  0x018  u32 0x170 + the LZ4 block's length (before padding)
  0x01C  u32 0x170 + the JSAV's length
  0x020  u64 when the game saved, Unix seconds (UTC)
  0x028  the title the load menu shows, UTF-16LE, 128 units, NUL-terminated ("(Autosave) Day Release")
  0x128  the slot's name, ASCII, up to 0x150 ("SARC0000"; SARC0015 is the Autosave)
  0x150  u32 0x10000 on the Autosave, 0 on a manual save
  0x154  u32 the PS5's SAVEDATA_LIST_PARAM (param.sfo; the PS5 load menu's percentage comes from it)
  0x158  f32 completion percentage
  0x15C  u32 the slot's number (0-14 manual saves, 15 the Autosave)
  0x160  u32 checksum: Jenkins one-at-a-time over SIGNED bytes, seeded 0x4BF672ED, of the 0x170 bytes with this
         field zeroed
  0x164  u32 0
  0x168  u32 the container's logical end: 0x170 + ciphertext + 32. A PS5 Autosave file (memory.dat) is a fixed
         2 MiB with old bytes after the end; an Xbox blob ends there.
  0x16C  u32 0
  0x170  AES-256-CTR (a 128-bit big-endian counter from a fixed start, under a fixed key) of the PKCS#7-padded raw
         LZ4 block of the JSAV
  end-32 the integrity trailer: SHA-256(outer, SHA-256(inner, header + ciphertext)), where inner and outer are the
         SHA-256 states after one 64-byte block (an HMAC-SHA256 with its key's pad blocks already absorbed)

So a PS5 save and an Xbox save of the same progress have the same ciphertext: converting one into the other changes
the version, the checksum and the trailer, and nothing else (convert()). That is what "1 to 1" means here.

On Xbox the game keeps each slot in a connected-storage container named after the slot ("SARC0000"), with two blobs:
"Save Game Data", the ASAV above with version 2, and "Save Game Header", 296 bytes made from it (save_game_header()).
How a real console stores and syncs these is the console's business: there is no public way to copy them to or from
a retail Xbox Series console (docs/API.md, "Xbox saves"). Nothing here depends on any particular PC program.

The key, the counter start and the two trailer states are not part of Save Garage: they are read from a file the user
gives (parse_keys) and must match KEYS_FINGERPRINT, a SHA-256 of them that reveals nothing about them. Everything
that doesn't need them (detect, the header, the checksum, the Save Game Header) works without them.
"""
import hashlib
import json
import math
import re
import struct
from collections import namedtuple

HDR = 0x170
TAG = 32
SEED = 0x4BF672ED
ENCRYPTED, INTEGRITY = 0x80, 0x100
STORY_FLAGS = ENCRYPTED | INTEGRITY
STORY_KIND, STORY_MODE = 1, 3
PS5, XBOX = 1, 2
PLATFORMS = {PS5: 'ps5', XBOX: 'xbox'}
OFF_CLEAR, OFF_DECODED, OFF_TIME, OFF_TITLE, OFF_SLOT = 0x18, 0x1C, 0x20, 0x28, 0x128
OFF_AUTOSAVE, OFF_LIST, OFF_PERCENT, OFF_INDEX, OFF_CHECKSUM, OFF_END = 0x150, 0x154, 0x158, 0x15C, 0x160, 0x168
AUTOSAVE_SLOT = 'SARC0015'                    # on PS5 it is sdimg_sce_sdmemory/memory.dat, a fixed 2 MiB file
PS5_AUTOSAVE_SIZE = 2 * 1024 * 1024
SLOT_RE = re.compile(r'SARC[0-9]{4}')
MAX_FILE = 32 * 1024 * 1024                   # the most an upload may hold (as for local files, docs/API.md)
MAX_JSAV = 64 * 1024 * 1024                   # a header may not ask for more than this when unpacked
BODY_MAGIC = b'{"CodeSaveBlocks":['
SGH_SIZE, SGH_VERSION = 0x128, 6              # the Xbox "Save Game Header" blob
BLOB_DATA, BLOB_HEADER = 'Save Game Data', 'Save Game Header'
M32 = 0xffffffff


class XboxSaveError(Exception):
    """code: what went wrong, for the page to translate (docs/API.md lists them); detail: more, in English."""

    def __init__(self, code, detail=''):
        super().__init__('%s%s' % (code, ': ' + detail if detail else ''))
        self.code, self.detail = code, detail


# ---------------------------------------------------------------- checksums
def joaat_signed(data, seed=SEED):
    """Jenkins one-at-a-time over signed bytes (each byte above 127 counts as itself less 256), as the game hashes."""
    x = seed
    for c in data:
        x = (x + (c - 256 if c > 127 else c)) & M32
        x = (x + (x << 10)) & M32
        x ^= x >> 6
    x = (x + (x << 3)) & M32
    x ^= x >> 11
    return (x + (x << 15)) & M32


def header_checksum(raw):
    """The checksum at 0x160: joaat_signed over the 0x170-byte header with that field zeroed."""
    h = bytearray(raw[:HDR])
    h[OFF_CHECKSUM:OFF_CHECKSUM + 4] = bytes(4)
    return joaat_signed(h)


# ---------------------------------------------------------------- the header
Header = namedtuple('Header', 'version kind mode flags clear decoded time title slot autosave list_param percent '
                              'index checksum end checksum_ok')


def parse_header(raw):
    """The ASAV header of raw, or XboxSaveError('xbox_not_a_save') when raw doesn't start with one."""
    if len(raw) < HDR or raw[:4] != b'ASAV':
        raise XboxSaveError('xbox_not_a_save', 'no ASAV header')
    version, kind, mode, flags, size, clear, decoded = struct.unpack_from('<7I', raw, 4)
    if size != HDR:
        raise XboxSaveError('xbox_bad_header', 'header size 0x%x' % size)
    title = raw[OFF_TITLE:OFF_SLOT].decode('utf-16-le', 'replace').split('\0', 1)[0]
    slot = raw[OFF_SLOT:OFF_AUTOSAVE].split(b'\0', 1)[0].decode('ascii', 'replace')
    autosave, list_param = struct.unpack_from('<II', raw, OFF_AUTOSAVE)
    percent = struct.unpack_from('<f', raw, OFF_PERCENT)[0]
    index, checksum = struct.unpack_from('<II', raw, OFF_INDEX)
    end = struct.unpack_from('<I', raw, OFF_END)[0]
    return Header(version, kind, mode, flags, clear, decoded, struct.unpack_from('<Q', raw, OFF_TIME)[0], title, slot,
                  autosave, list_param, percent, index, checksum, end, checksum == header_checksum(raw))


def is_story(h):
    return h.kind == STORY_KIND and SLOT_RE.fullmatch(h.slot) is not None


def check_story_header(h, raw_len=None, sizes=True):
    """Refuse anything but a story save laid out the way the game writes one, with a code saying why. sizes=False
    checks only what a header says the save is (for a template, whose sizes are written anew)."""
    if h.version not in PLATFORMS:
        raise XboxSaveError('xbox_unknown_version', 'ASAV version %d' % h.version)
    if not is_story(h):
        raise XboxSaveError('xbox_not_story', 'kind %d, slot %r: only story saves (SARC0000...) are read' % (h.kind, h.slot))
    if h.flags != STORY_FLAGS or h.mode != STORY_MODE:
        raise XboxSaveError('xbox_unknown_flags', 'flags 0x%x, mode %d: a story save the game writes has 0x180 and 3'
                            % (h.flags, h.mode))
    if not h.checksum_ok:
        raise XboxSaveError('xbox_bad_checksum', 'the header checksum does not match')
    if not sizes:
        return
    if h.end < HDR + 16 + TAG or (h.end - HDR - TAG) % 16:
        raise XboxSaveError('xbox_bad_header', 'end 0x%x' % h.end)
    if raw_len is not None and h.end > raw_len:
        raise XboxSaveError('xbox_truncated', 'the header says %d bytes, the file has %d' % (h.end, raw_len))
    if not HDR < h.clear <= h.end - TAG or not HDR < h.decoded <= HDR + MAX_JSAV:
        raise XboxSaveError('xbox_bad_header', 'sizes 0x%x / 0x%x' % (h.clear, h.decoded))


def name_for(slot):
    """The file name Save Garage gives a slot's JSAV elsewhere: SARCnnnn for a manual save, memory.dat for the
    Autosave (docs/API.md, the local files of pull request #34)."""
    return 'memory.dat' if slot == AUTOSAVE_SLOT else slot


# ---------------------------------------------------------------- the key material (never part of Save Garage)
Keys = namedtuple('Keys', 'key counter inner outer')
# SHA-256 of b'save-garage xbox keys v1\0' + key + counter + inner and outer as big-endian words: what the values
# that decrypt the game's saves must give. It can't be turned back into them.
KEYS_FINGERPRINT = 'b988fa760a79070220eefecbf274a5fc549f49d4d983a1d54cb6ac878ec09ebb'
# Where the values are published: gta6_save_tool.py of alfizari's GTA-6-Save-decrypt at one commit, the file
# gta6-ps5-to-victory reads them from (src/params.rs). It has no licence, so Save Garage never ships it or any part
# of it; parse_keys only reads four values out of a copy the user gives, and never runs it.
KEYS_SOURCE_URL = ('https://raw.githubusercontent.com/alfizari/GTA-6-Save-decrypt/'
                   'ea3b8f4b83cd50c49c253016258994c5e912d7a9/gta6_save_tool.py')
KEYS_SOURCE_SHA256 = 'c3d68ab1112b276d2bb91ceab80ad757e29e5216860b111b9e23ed3574605be4'
MAX_KEY_FILE = 256 * 1024


def keys_fingerprint(keys):
    return hashlib.sha256(b'save-garage xbox keys v1\0' + keys.key + keys.counter + struct.pack('>8I', *keys.inner) +
                          struct.pack('>8I', *keys.outer)).hexdigest()


def _checked(keys, verify=True):
    if len(keys.key) != 32 or len(keys.counter) != 16 or len(keys.inner) != 8 or len(keys.outer) != 8 or \
            not all(isinstance(w, int) and 0 <= w <= M32 for w in keys.inner + keys.outer):
        raise XboxSaveError('xbox_keys_unknown', 'wrong sizes')
    if verify and keys_fingerprint(keys) != KEYS_FINGERPRINT:
        raise XboxSaveError('xbox_keys_unknown', 'these are not the values the game uses')
    return keys


def parse_keys(data, verify=True):
    """Keys from a file the user gives: gta6_save_tool.py as published (its SAVE_KEY, INITIAL_COUNTER, INNER_STATE and
    OUTER_STATE lines are read as text, nothing in it runs), or the JSON keys_json() writes. With verify, the values
    must match KEYS_FINGERPRINT."""
    if isinstance(data, bytes):
        if len(data) > MAX_KEY_FILE:
            raise XboxSaveError('xbox_keys_unknown', 'file too big')
        data = data.decode('utf-8', 'replace')
    try:
        doc = json.loads(data)
    except ValueError:
        doc = None
    try:
        if isinstance(doc, dict):
            keys = Keys(bytes.fromhex(doc['key']), bytes.fromhex(doc['counter']),
                        tuple(int(w, 16) for w in doc['inner']), tuple(int(w, 16) for w in doc['outer']))
        else:
            def hexval(name):
                m = re.search(r'^%s\s*=\s*bytes\.fromhex\(\s*"([0-9a-fA-F]+)"\s*\)' % name, data, re.M)
                return bytes.fromhex(m.group(1))

            def words(name):
                m = re.search(r'^%s\s*=\s*\(([^)]*)\)' % name, data, re.M)
                return tuple(int(w, 16) for w in re.findall(r'0[xX][0-9a-fA-F]{1,8}\b', m.group(1)))
            keys = Keys(hexval('SAVE_KEY'), hexval('INITIAL_COUNTER'), words('INNER_STATE'), words('OUTER_STATE'))
    except (AttributeError, KeyError, TypeError, ValueError):
        raise XboxSaveError('xbox_keys_unknown', 'no key values found in the file')
    return _checked(keys, verify)


def keys_json(keys):
    """The values as Save Garage keeps them in its data folder (written only by the user's own action)."""
    return json.dumps({'key': keys.key.hex(), 'counter': keys.counter.hex(), 'inner': ['%08x' % w for w in keys.inner],
                       'outer': ['%08x' % w for w in keys.outer], 'fingerprint': keys_fingerprint(keys)}, indent=1)


def _need(keys):
    if keys is None:
        raise XboxSaveError('xbox_keys_missing', 'the save is encrypted and no key file was given')
    return keys


# ---------------------------------------------------------------- AES-256-CTR, the padding and the trailer
def ctr_crypt(keys, data):
    """AES-256-CTR with the game's key and counter start (the same call both ways)."""
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    c = Cipher(algorithms.AES(keys.key), modes.CTR(keys.counter)).encryptor()
    return c.update(bytes(data)) + c.finalize()


def pkcs7_pad(data):
    n = 16 - len(data) % 16
    return bytes(data) + bytes([n]) * n


def pkcs7_unpad(data):
    if not data or len(data) % 16:
        return None
    n = data[-1]
    if not 1 <= n <= 16 or data[-n:] != bytes([n]) * n:
        return None
    return data[:-n]


_K256 = (
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
)
_UNPACK16 = struct.Struct('>16I').unpack_from


def _sha256_blocks(state, data):
    """SHA-256's compression function over every 64-byte block of data, from state (8 words). hashlib can't start
    from a given state, so this is FIPS 180-4 in plain Python: about a second for a typical story save."""
    # Sums are masked once, where a word is kept: bits above 32 never reach the low 32 of a sum. Ch is g ^ (e & (f ^ g))
    # and Maj (a & b) | (c & (a | b)), the usual shorter forms.
    a0, b0, c0, d0, e0, f0, g0, h0 = state
    KW = tuple(zip(_K256, range(64)))
    m = M32
    for off in range(0, len(data), 64):
        w = list(_UNPACK16(data, off))
        for i in range(16, 64):
            x, y = w[i - 15], w[i - 2]
            w.append((w[i - 16] + w[i - 7] + ((x >> 7 | x << 25) ^ (x >> 18 | x << 14) ^ (x >> 3))
                      + ((y >> 17 | y << 15) ^ (y >> 19 | y << 13) ^ (y >> 10))) & m)
        a, b, c, d, e, f, g, h = a0, b0, c0, d0, e0, f0, g0, h0
        for k, i in KW:
            t1 = h + ((e >> 6 | e << 26) ^ (e >> 11 | e << 21) ^ (e >> 25 | e << 7)) + (g ^ (e & (f ^ g))) + k + w[i]
            h, g, f, e, d, c, b, a = g, f, e, (d + t1) & m, c, b, a, \
                (t1 + ((a >> 2 | a << 30) ^ (a >> 13 | a << 19) ^ (a >> 22 | a << 10)) + ((a & b) | (c & (a | b)))) & m
        a0, b0, c0, d0 = (a0 + a) & m, (b0 + b) & m, (c0 + c) & m, (d0 + d) & m
        e0, f0, g0, h0 = (e0 + e) & m, (f0 + f) & m, (g0 + g) & m, (h0 + h) & m
    return a0, b0, c0, d0, e0, f0, g0, h0


def sha256_resume(state, message):
    """SHA-256 of a message whose first 64-byte block (not given) left the hash in state."""
    total = 64 + len(message)
    padded = bytes(message) + b'\x80' + bytes((55 - total) % 64) + struct.pack('>Q', (total * 8) & 0xFFFFFFFFFFFFFFFF)
    return struct.pack('>8I', *_sha256_blocks(state, padded))


def save_tag(keys, covered):
    """The 32-byte integrity trailer over the header and the ciphertext."""
    return sha256_resume(keys.outer, sha256_resume(keys.inner, covered))


# ---------------------------------------------------------------- the LZ4 block
def lz4_decompress(src, limit=MAX_JSAV):
    """A raw LZ4 block (no frame), checked: any offset, length or end that doesn't add up is refused, and the output
    may not pass limit (so a damaged or hostile header can't make it fill memory)."""
    out = bytearray()
    i, n = 0, len(src)
    try:
        while i < n:
            t = src[i]
            i += 1
            lit = t >> 4
            if lit == 15:
                while True:
                    b = src[i]
                    i += 1
                    lit += b
                    if b != 255:
                        break
            if i + lit > n:
                raise XboxSaveError('xbox_bad_lz4', 'literals run past the end')
            if len(out) + lit > limit:
                raise XboxSaveError('xbox_bad_lz4', 'unpacks to more than %d bytes' % limit)
            out += src[i:i + lit]
            i += lit
            if i == n:
                break
            off = src[i] | (src[i + 1] << 8)
            i += 2
            m = t & 15
            if m == 15:
                while True:
                    b = src[i]
                    i += 1
                    m += b
                    if b != 255:
                        break
            m += 4
            if off == 0 or off > len(out):
                raise XboxSaveError('xbox_bad_lz4', 'bad offset %d at input 0x%x' % (off, i))
            if len(out) + m > limit:
                raise XboxSaveError('xbox_bad_lz4', 'unpacks to more than %d bytes' % limit)
            start = len(out) - off
            if off >= m:
                out += out[start:start + m]
            else:                                    # the match runs into itself: the last off bytes repeat
                piece = bytes(out[start:])
                q, r = divmod(m, off)
                out += piece * q + piece[:r]
            if len(out) > limit:
                raise XboxSaveError('xbox_bad_lz4', 'unpacks to more than %d bytes' % limit)
    except IndexError:
        raise XboxSaveError('xbox_bad_lz4', 'the block ends in the middle of a sequence')
    if len(out) > limit:
        raise XboxSaveError('xbox_bad_lz4', 'unpacks to more than %d bytes' % limit)
    return bytes(out)


def _lz4_len(out, v):
    while v >= 255:
        out.append(255)
        v -= 255
    out.append(v)


def lz4_compress(src):
    """A raw LZ4 block of src: greedy, one candidate per 4-byte key, within the format's rules (a match ends at least
    5 bytes before the end and starts at least 12 before it, offsets up to 65,535). The game's own packing is tighter;
    any valid block loads, as GarlicSaves' uncompressed re-packs do on PS5."""
    src = bytes(src)
    n = len(src)
    out = bytearray()
    anchor = p = 0
    last_match, end_match = n - 12, n - 5
    table = {}
    while p < last_match:
        key = src[p:p + 4]
        c = table.get(key)
        table[key] = p
        if c is None or p - c > 65535:
            p += 1
            continue
        ml = 4
        cap = end_match - p
        while ml + 32 <= cap and src[c + ml:c + ml + 32] == src[p + ml:p + ml + 32]:
            ml += 32
        while ml < cap and src[c + ml] == src[p + ml]:
            ml += 1
        lit = p - anchor
        out.append((min(lit, 15) << 4) | min(ml - 4, 15))
        if lit >= 15:
            _lz4_len(out, lit - 15)
        out += src[anchor:p]
        out += struct.pack('<H', p - c)
        if ml - 4 >= 15:
            _lz4_len(out, ml - 19)
        p += ml
        anchor = p
        if p - 2 < last_match:                      # so the next match can start right after this one
            table[src[p - 2:p + 2]] = p - 2
    lit = n - anchor
    out.append(min(lit, 15) << 4)
    if lit >= 15:
        _lz4_len(out, lit - 15)
    out += src[anchor:]
    return bytes(out)


# ---------------------------------------------------------------- the JSAV inside
def check_jsav(b):
    """Refuse a JSAV Save Garage couldn't read the way the game wrote it: version 3, an index whose every entry points
    at a JSON section of its own hash, and the body around them valid JSON with as many blocks as the index says.
    Returns (code blocks, script blocks)."""
    if len(b) < 16 or b[:4] != b'JSAV':
        raise XboxSaveError('xbox_not_jsav', 'the content is not JSAV')
    version, n_code, n_script = struct.unpack_from('<III', b, 4)
    if version != 3:
        raise XboxSaveError('xbox_bad_jsav', 'JSAV version %d' % version)
    n = n_code + n_script
    if not 0 < n <= 4096 or 16 + 20 * n > len(b):
        raise XboxSaveError('xbox_bad_jsav', '%d index entries' % n)
    for k in range(n):
        h, _, _, off, size = struct.unpack_from('<5I', b, 16 + 20 * k)
        if off < 16 + 20 * n or off + size > len(b):
            raise XboxSaveError('xbox_bad_jsav', 'entry %d points outside the file' % k)
        try:
            block = json.loads(b[off:off + size])
            inner = next(iter(block.values()))
            first = next(iter(inner)) if isinstance(inner, dict) else None
        except (ValueError, StopIteration, AttributeError, TypeError):
            first = None
        if first != '$0x%08x' % h:
            raise XboxSaveError('xbox_bad_jsav', 'section %08x does not hold its own block' % h)
    at = b.find(BODY_MAGIC)
    if at < 0:
        raise XboxSaveError('xbox_bad_jsav', 'no JSON body')
    try:
        doc = json.loads(b[at:].rstrip(b'\0'))
    except ValueError as e:
        raise XboxSaveError('xbox_bad_jsav', 'the JSON body does not parse (%s)' % str(e)[:80])
    if not isinstance(doc, dict) or len(doc.get('CodeSaveBlocks') or []) != n_code or \
            len(doc.get('ScriptSaveBlocks') or []) != n_script:
        raise XboxSaveError('xbox_bad_jsav', 'the body and the index disagree')
    return n_code, n_script


# ---------------------------------------------------------------- reading and writing the container
def decode(raw, keys, check_tag=True):
    """The JSAV inside a story save's ASAV container (PS5 or Xbox), with every check the game's format allows: the
    header checksum, the integrity trailer, the padding, the LZ4 block, both sizes and the JSAV itself. Returns
    (jsav, Header). Anything that doesn't add up raises XboxSaveError. check_tag=False is only for a container this
    module has just sealed (its trailer was computed over the same bytes)."""
    if len(raw) > MAX_FILE:
        raise XboxSaveError('xbox_too_big', '%d bytes' % len(raw))
    h = parse_header(raw)
    check_story_header(h, len(raw))
    keys = _need(keys)
    if check_tag and save_tag(keys, raw[:h.end - TAG]) != raw[h.end - TAG:h.end]:
        raise XboxSaveError('xbox_bad_tag', 'the integrity trailer does not match: damaged, or not written by the game')
    comp = pkcs7_unpad(ctr_crypt(keys, raw[HDR:h.end - TAG]))
    if comp is None:
        raise XboxSaveError('xbox_bad_padding', 'the decrypted data has no valid padding')
    if HDR + len(comp) != h.clear:
        raise XboxSaveError('xbox_size_mismatch', 'packed size %d, the header says %d' % (len(comp), h.clear - HDR))
    jsav = lz4_decompress(comp, limit=h.decoded - HDR)
    if HDR + len(jsav) != h.decoded:
        raise XboxSaveError('xbox_size_mismatch', 'unpacked size %d, the header says %d' % (len(jsav), h.decoded - HDR))
    check_jsav(jsav)
    return jsav, h


def _seal(head, ct, keys):
    """A container from its header (fields set, checksum not yet) and ciphertext: the checksum, then the trailer."""
    head = bytearray(head)
    struct.pack_into('<I', head, OFF_END, HDR + len(ct) + TAG)
    struct.pack_into('<I', head, OFF_CHECKSUM, header_checksum(head))
    covered = bytes(head) + bytes(ct)
    return covered + save_tag(keys, covered)


def encode(jsav, template, keys, version=None):
    """A story save's ASAV container holding jsav. template is the container the save came from (or the PS5 one in
    chives.dat, or just its 0x170-byte header): its title, slot, time, Autosave mark, list value, percentage and slot
    number are kept as they are, as GarlicSaves keeps them on PS5. version: 1 (PS5) or 2 (Xbox), else the template's.
    The result is decoded again and must give back jsav exactly."""
    th = parse_header(template)
    check_story_header(th, sizes=False)
    version = th.version if version is None else version
    if version not in PLATFORMS:
        raise XboxSaveError('xbox_unknown_version', 'ASAV version %r' % (version,))
    check_jsav(jsav)
    if len(jsav) > MAX_JSAV:
        raise XboxSaveError('xbox_too_big', '%d bytes' % len(jsav))
    keys = _need(keys)
    comp = lz4_compress(jsav)
    head = bytearray(template[:HDR])
    struct.pack_into('<I', head, 4, version)
    struct.pack_into('<II', head, OFF_CLEAR, HDR + len(comp), HDR + len(jsav))
    out = _seal(head, ctr_crypt(keys, pkcs7_pad(comp)), keys)
    back, bh = decode(out, keys, check_tag=False)
    if back != jsav or bh.version != version:
        raise XboxSaveError('xbox_verify_failed', 'the new container does not give the save back')
    return out


def convert(raw, keys, version, expect=None):
    """The same story save for the other platform, 1 to 1: the ciphertext stays exactly as the game wrote it, and only
    the version, the checksum and the integrity trailer change. raw may be a PS5 Autosave's full 2 MiB file: the
    result ends at the container's end, as an Xbox blob does (pad it back with to_ps5_autosave_file for a PS5 file).
    Both sides are decoded and must give the same JSAV; with expect (the JSAV the container should hold, such as the
    copy GarlicSaves decrypted next to chives.dat), that one too."""
    h = parse_header(raw)
    check_story_header(h, len(raw))
    if version not in PLATFORMS:
        raise XboxSaveError('xbox_unknown_version', 'ASAV version %r' % (version,))
    keys = _need(keys)
    before, _ = decode(raw, keys)
    if expect is not None and before != expect:
        raise XboxSaveError('xbox_container_mismatch', 'the container does not hold this save')
    head = bytearray(raw[:HDR])
    struct.pack_into('<I', head, 4, version)
    out = _seal(head, raw[HDR:h.end - TAG], keys)
    after, ah = decode(out, keys, check_tag=False)
    if after != before or ah.version != version:
        raise XboxSaveError('xbox_verify_failed', 'the converted container does not give the same save')
    return out


def to_ps5_autosave_file(asav, old=None):
    """A PS5 Autosave (memory.dat) is a fixed 2 MiB file: the container, then what the old file held past it (as the
    game leaves it), or zeros."""
    if len(asav) > PS5_AUTOSAVE_SIZE:
        raise XboxSaveError('xbox_too_big', 'the Autosave is %d bytes, a PS5 Autosave holds %d' % (len(asav), PS5_AUTOSAVE_SIZE))
    rest = bytes(old[len(asav):PS5_AUTOSAVE_SIZE]) if old and len(old) >= PS5_AUTOSAVE_SIZE else b''
    return bytes(asav) + rest + bytes(PS5_AUTOSAVE_SIZE - len(asav) - len(rest))


# ---------------------------------------------------------------- the Xbox "Save Game Header" blob
def save_game_header(data):
    """The 296-byte "Save Game Header" blob the Xbox game keeps next to "Save Game Data" (data, an ASAV container):
    a version (6), the data blob's size and joaat, the container's time, list value, both sizes and title, and a joaat
    chained over those fields. It is made from data alone."""
    h = parse_header(data)
    check_story_header(h, len(data))
    if h.version != XBOX or len(data) != h.end:
        raise XboxSaveError('xbox_bad_header', 'a Save Game Header goes with an Xbox container that ends where its '
                                               'header says (version %d, %d of %d bytes)' % (h.version, len(data), h.end))
    b = bytearray(SGH_SIZE)
    struct.pack_into('<III', b, 0, SGH_VERSION, len(data), joaat_signed(data, 0))
    b[0x10:0x18] = data[OFF_TIME:OFF_TIME + 8]
    b[0x18:0x1C] = data[OFF_LIST:OFF_LIST + 4]
    b[0x1C:0x24] = data[OFF_CLEAR:OFF_CLEAR + 8]
    b[0x24:0x124] = data[OFF_TITLE:OFF_SLOT]
    struct.pack_into('<I', b, 0x0C, _sgh_chain(b))
    return bytes(b)


def _sgh_chain(b):
    x = 0
    for lo, hi in ((0x10, 0x18), (0x24, 0x124), (0x18, 0x1C), (0x1C, 0x20), (0x20, 0x24), (0x08, 0x0C)):
        x = joaat_signed(b[lo:hi], x)
    return x


def read_save_game_header(b):
    """The fields of a "Save Game Header" blob, and whether its own chained joaat holds."""
    if len(b) != SGH_SIZE:
        raise XboxSaveError('xbox_bad_header_blob', '%d bytes, not %d' % (len(b), SGH_SIZE))
    version, size, data_hash, chain = struct.unpack_from('<4I', b, 0)
    list_param, clear, decoded = struct.unpack_from('<3I', b, 0x18)
    return {'version': version, 'dataSize': size, 'dataHash': data_hash, 'time': struct.unpack_from('<Q', b, 0x10)[0],
            'listParam': list_param, 'clear': clear, 'decoded': decoded,
            'title': b[0x24:0x124].decode('utf-16-le', 'replace').split('\0', 1)[0], 'chainOk': chain == _sgh_chain(b)}


def check_save_game_header(blob, data):
    """Whether blob is exactly the "Save Game Header" of the data blob."""
    return bytes(blob) == save_game_header(data)


# ---------------------------------------------------------------- what a file is
def unwrap_slayer(b):
    """The container inside a GarlicSaves chives.dat ("SLAYER1\\0", u32 version, then (u32 name length, name, u64 size,
    data) entries), or None. On PS5 that is the save file as the game wrote it."""
    if not b.startswith(b'SLAYER1\0'):
        return None
    at = 12
    while at + 4 <= len(b):
        nlen = struct.unpack_from('<I', b, at)[0]
        at += 4 + nlen
        if at + 8 > len(b):
            return None
        size = struct.unpack_from('<Q', b, at)[0]
        at += 8
        if at + size > len(b):
            return None
        if b[at:at + 4] == b'ASAV':
            return b[at:at + size]
        at += size
    return None


# What a file that holds no save is (1.57.1, threads 1580759420177227867 and 1580725620189565128: community saves taken
# from Discord in a browser came as SARC0000.download, "SARC0000 1" or SARC0000_1_1, and some were the page or a link,
# not the file). The contents say it; a name only adds that a browser was still downloading it.
PFS_MAGIC = struct.pack('<I', 20130315)          # 0x01332A0B at 0x08 of an encrypted PS5 save image (encsave.is_image)
PFS_BLOCK = 0x10000
# what a browser or a copy adds to a file's name: "SARC0001 (1)", "SARC0001 1", "SARC0001_1_1", "SARC0001-2"
COPY_SUFFIX = r'(?:[ _-]?\([0-9]{1,3}\)|[ _-][0-9]{1,3})*'
# the name a browser gives a download it hasn't finished (Chrome and Edge, Firefox, Opera, Safari, others)
PARTIAL_NAME_RE = re.compile(r'.*\.(crdownload|part|partial|opdownload|download|tmp)', re.I | re.S)
# the start of a file of each kind a save is not; a zip (PK) Save Garage opens itself
ARCHIVE_MAGIC = (b'Rar!\x1a\x07', b"7z\xbc\xaf'\x1c", b'\x1f\x8b', b'\xfd7zXZ\x00', b'\x28\xb5\x2f\xfd', b'MSCF')
SAVE_MAGIC = (b'ASAV', b'JSAV', b'SLAYER1\0', b'PK\x03\x04')
WEB_START = ('<!doctype', '<html', '<head', '<body', '<?xml', '<!--', '<meta', '<script', '<title', '<div', '<a ',
             '[internetshortcut]', 'mime-version:')


def _as_text(sample):
    """sample (the start of a file) as text, when it is text: UTF-8 (a BOM or not) or UTF-16 with its BOM, with no
    control characters but tabs and line ends. None for anything else."""
    if sample[:2] in (b'\xff\xfe', b'\xfe\xff'):
        try:
            t = sample[2:len(sample) & ~1].decode('utf-16-le' if sample[:2] == b'\xff\xfe' else 'utf-16-be')
        except UnicodeDecodeError:
            return None
    else:
        s = sample[3:] if sample[:3] == b'\xef\xbb\xbf' else sample
        try:
            t = s.decode('utf-8')
        except UnicodeDecodeError as e:
            if e.start < len(s) - 3:                 # only a character cut at the end of the sample is let through
                return None
            t = s[:e.start].decode('utf-8')
    if any(ord(c) < 32 and c not in '\t\r\n\f' for c in t):
        return None
    return t


def not_a_save(b, name=''):
    """Why b can't be opened as a save, when it holds none Save Garage knows, as a code the page explains: file_empty
    (0 bytes), file_partial (it starts as a save, a zip or a PS5 save image does and ends early, or it is a browser's
    unfinished download), file_web_page (a web page, a link or other text, not the file), platform_json_only (save data
    as text), file_archive (RAR, 7z, gzip, xz, zstd, cab, bzip2 or tar: not opened here), file_ps5_image (an encrypted
    PS5 save image, for Open an encrypted save), or xbox_not_a_save. Never raises."""
    size, b = len(b), bytes(b[:4096])
    if not size:
        return 'file_empty'
    if any(size < len(m) and m.startswith(b) for m in SAVE_MAGIC) or (b[:4] == b'ASAV' and size < HDR) \
            or (b[:4] == b'JSAV' and size < 16):
        return 'file_partial'
    if b[8:12] == PFS_MAGIC:
        return 'file_partial' if image_cut_short(size) else 'file_ps5_image'
    if any(b.startswith(m) for m in ARCHIVE_MAGIC) or b[257:262] == b'ustar' or (b[:3] == b'BZh' and b[3:4].isdigit()):
        return 'file_archive'
    if b.lstrip(b'\xef\xbb\xbf \t\r\n').lower().startswith(tuple(w.encode() for w in WEB_START)):
        return 'file_web_page'
    t = _as_text(b)
    if t is not None and t.strip():
        return 'platform_json_only' if t.lstrip().startswith('{') else 'file_web_page'
    if PARTIAL_NAME_RE.fullmatch(str(name or '').replace('\\', '/').rsplit('/', 1)[-1]):
        return 'file_partial'
    return 'xbox_not_a_save'


def jsav_cut_short(b):
    """Whether a JSAV ends before its own index says it does (a download that didn't finish), from the index alone."""
    if len(b) < 16:
        return True
    n = struct.unpack_from('<I', b, 8)[0] + struct.unpack_from('<I', b, 12)[0]
    if not 0 < n <= 4096:
        return False
    if 16 + 20 * n > len(b):
        return True
    return any(sum(struct.unpack_from('<II', b, 16 + 20 * k + 12)) > len(b) for k in range(n))


def image_cut_short(size):
    """Whether an encrypted PS5 save image of size bytes ends early: an image is a whole number of 64 KiB blocks."""
    return size < PFS_BLOCK or size % PFS_BLOCK != 0


def describe(h, raw_len=None):
    """A header as the page shows it (docs/API.md)."""
    out = {'platform': PLATFORMS.get(h.version), 'version': h.version, 'kind': h.kind, 'slot': h.slot,
           'name': name_for(h.slot) if is_story(h) else None, 'title': h.title, 'time': h.time,
           'autosave': h.slot == AUTOSAVE_SLOT, 'percent': round(h.percent, 4) if math.isfinite(h.percent) else None,
           'listParam': struct.pack('<I', h.list_param).hex(), 'encrypted': bool(h.flags & ENCRYPTED),
           'checksumOk': h.checksum_ok, 'story': is_story(h), 'packedSize': h.clear - HDR if h.clear > HDR else None,
           'size': h.decoded - HDR if h.decoded > HDR else None}
    try:
        check_story_header(h, raw_len)
        out['supported'], out['why'] = True, None
    except XboxSaveError as e:
        out['supported'], out['why'] = False, e.code
    return out


def detect(b):
    """What a file is, without the key: {'format': 'asav' | 'slayer' | 'jsav' | 'save-game-header' | 'unknown', ...}.
    'asav' (and 'slayer', a GarlicSaves chives.dat holding one) carry describe()'s fields; never raises."""
    b = bytes(b[:MAX_FILE + PS5_AUTOSAVE_SIZE + 1])
    try:
        if b[:4] == b'ASAV' and len(b) < HDR:
            return {'format': 'unknown', 'supported': False, 'why': 'file_partial'}
        if b[:4] == b'ASAV':
            return dict(describe(parse_header(b), len(b)), format='asav', fileSize=len(b))
        if b.startswith(b'SLAYER1\0'):
            inner = unwrap_slayer(b)
            if inner is None:
                return {'format': 'slayer', 'supported': False, 'why': 'xbox_not_a_save'}
            return dict(describe(parse_header(inner), len(inner)), format='slayer', fileSize=len(b))
    except XboxSaveError as e:
        return {'format': 'unknown', 'supported': False, 'why': e.code}
    if b[:4] == b'JSAV' and jsav_cut_short(b):
        return {'format': 'unknown', 'supported': False, 'why': 'file_partial'}
    if b[:4] == b'JSAV':
        return {'format': 'jsav', 'platform': None, 'supported': True, 'why': None, 'fileSize': len(b)}
    if len(b) == SGH_SIZE and struct.unpack_from('<I', b, 0)[0] == SGH_VERSION:
        return dict(read_save_game_header(b), format='save-game-header', supported=False, why='xbox_header_blob_only')
    return {'format': 'unknown', 'supported': False, 'why': not_a_save(b)}


def ps5_menu_fields(h):
    """What a PS5 slot's param.sfo shows in the load menu for this save: SUBTITLE (the title) and SAVEDATA_LIST_PARAM
    (the 4 bytes at 0x154, as param.sfo stores them). For a save that goes to a PS5 slot."""
    return {'SUBTITLE': h.title, 'SAVEDATA_LIST_PARAM': struct.pack('<I', h.list_param)}
