# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Windows' path length limit (MAX_PATH, 260 characters with the closing NUL) and the paths Save Garage builds past it.

1.57.0 (wilmer789., Discord, Windows in Portuguese): decrypting ended with "Error code: internal" and
FileNotFoundError(2, 'O sistema não pode encontrar o caminho especificado'), Windows' "The system cannot find the path
specified" (ERROR_PATH_NOT_FOUND, 3, which Python gives as errno 2). That is what Windows answers for a path over the
limit when long paths aren't turned on (LongPathsEnabled, off unless someone turned it on), as well as for a folder that
isn't there. The slot cache (slotreuse) builds paths 220 characters long inside the data folder, which is
C:\\Users\\<user>\\AppData\\Local\\SaveGarage (35 characters and the user name): past the limit for any user name of five
characters or more. The re-signed copies' cache goes further, over 330.

long_path() gives such a path in Windows' extended form (\\\\?\\C:\\..., \\\\?\\UNC\\server\\share\\...), which the
limit doesn't apply to, for the code that reads and writes those folders. Anywhere else it changes nothing. A path in
that form never goes to another program (curl, a PS5 tool) or to the page: strip() gives the usual form back."""
import ntpath
import os
from pathlib import PurePath

WINDOWS = os.name == 'nt'
MAX_PATH = 260                                  # with the closing NUL: 259 characters at most
LONG_AT = 240                                   # a path this long (or a folder for files under it) is near the limit
PREFIX = '\\\\?\\'
UNC_PREFIX = PREFIX + 'UNC\\'


def extended(s):
    """A Windows path in its extended form: absolute, backslashes, no . or .. parts, with \\\\?\\ in front (\\\\?\\UNC\\
    for a network share). A path in that form already, or a device path (\\\\.\\), comes back as it is."""
    if s.startswith(PREFIX) or s.startswith('\\\\.\\'):
        return s
    s = ntpath.abspath(s)
    if s.startswith('\\\\'):
        return UNC_PREFIX + s[2:]
    return PREFIX + s


def strip(s):
    """A path without the extended form's \\\\?\\ (for the page, a log line, another program)."""
    s = os.fspath(s) if s is not None else ''
    if isinstance(s, bytes):
        s = os.fsdecode(s)
    if s.startswith(UNC_PREFIX):
        return '\\\\' + s[len(UNC_PREFIX):]
    if s.startswith(PREFIX):
        return s[len(PREFIX):]
    return s


def long_path(p):
    """p (a str or a Path) in the extended form on Windows, so a file under it can be read and written however long its
    path gets. Elsewhere, and for None or '', p as it is."""
    if not WINDOWS or p is None:
        return p
    s = os.fspath(p)
    if not s:
        return p
    out = extended(s)
    return type(p)(out) if isinstance(p, PurePath) else out


def too_long(path):
    """Whether a path (in its usual form) is at or near Windows' limit: LONG_AT characters or more."""
    return len(strip(path)) >= LONG_AT


def usual(p):
    """p in its usual form when that is short enough for Windows to open (under MAX_PATH), else as it is: for a path that
    goes to another program or into the transfer."""
    s = strip(p)
    if s == os.fspath(p) or len(s) >= MAX_PATH - 1:
        return p
    return type(p)(s) if isinstance(p, PurePath) else s
