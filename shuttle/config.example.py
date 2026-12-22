# Copy to config.py on first run. Do not put personal keys or console IDs in this example.

from pathlib import Path as _Path

_ROOT = _Path(__file__).resolve().parent

DATA_DIR = str(_ROOT / "data")
RUNTIME_DIR = str(_ROOT / "runtime")
ENGINE_DIR = str(_ROOT / "runtime" / "engine")
ENGINE_PYTHON = str(_ROOT / "runtime" / "python" / "python.exe")
SAVE_DIR = str(_ROOT / "save")

SG_DATA = DATA_DIR
SG_APP = RUNTIME_DIR
SG_PYTHON = ENGINE_PYTHON

GARLIC_KEY = ""
INSTALL_ID = ""
DONOR_KEY = ""

PS5_HOST = ""
CONSOLE_ID = ""

EDIT_DIR = ""
EDIT_NAME = "SARC0014"
PREFER_INNER = "SARC0014"
FORBIDDEN_OWNERS = ()

ACCOUNTS = ()
ACCOUNT_BY_ID = {a["id"]: a for a in ACCOUNTS}
DEFAULT_OWNER = ""
SOURCE_OWNER = DEFAULT_OWNER
DEST_OWNER = DEFAULT_OWNER
PREFER_OWNER = SOURCE_OWNER

ENGINE_PORT = 17283
ENGINE_TOKEN = ""
HOST_NAME = "Whiteshark"
