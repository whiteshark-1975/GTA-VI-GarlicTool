"""Offline tests for local identity, Shuttle config, and stored sign-in isolation."""
import json
import os
import runpy
import shutil
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import batch
from backend import config, credentials, paths


ROOT = Path(__file__).resolve().parents[1]
SAVED_LOGIN = {"worker_key": "test-key", "install_id": "test-install", "username": "Test"}
BLANK_LOGIN = {key: "" for key in SAVED_LOGIN}


class FirstLaunchTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    @contextmanager
    def installation(self, name):
        root = self.root / name
        shuttle = root / "shuttle"
        shuttle.mkdir(parents=True, exist_ok=True)
        for relative in ("config.example.json", "shuttle/config.example.py"):
            shutil.copyfile(ROOT / relative, root / relative)
        with patch.object(paths, "app_root", return_value=root), \
             patch.object(config, "app_root", return_value=root), \
             patch.object(batch, "SHUTTLE", shuttle):
            yield root

    def test_two_fresh_installations_have_unique_ids_and_tokens(self):
        installations = []
        for name in ("first", "second"):
            with self.installation(name) as root:
                template = root / "shuttle/config.example.py"
                template_before = template.read_bytes()
                batch.initialize_local_configs()

                cfg = json.loads((root / "config.json").read_text(encoding="utf-8"))
                shuttle = runpy.run_path(str(root / "shuttle/config.py"))
                host_id = cfg["display"]["host_id"]
                token = shuttle["ENGINE_TOKEN"]
                self.assertRegex(host_id, r"^[0-9a-f]{12}$")
                self.assertRegex(token, r"^[0-9a-f]{48}$")
                self.assertEqual(cfg["garlic"], {"server": "https://garlicsaves.com"})
                self.assertTrue(all(value is None for value in cfg["active"].values()))
                for field in ("GARLIC_KEY", "INSTALL_ID", "DONOR_KEY", "PS5_HOST", "CONSOLE_ID"):
                    self.assertEqual(shuttle[field], "")
                self.assertEqual(shuttle["ACCOUNTS"], ())
                self.assertEqual(template.read_bytes(), template_before)
                self.assertFalse((root / "data").exists())
                installations.append((host_id, token))
        for first, second in zip(*installations):
            self.assertNotEqual(first, second)

    def test_restart_after_template_replacement_preserves_active_configs(self):
        with self.installation("existing") as root:
            batch.initialize_local_configs()
            config.update_config({"display": {"host_name": "Personal name"}, "remember_pairing": False})
            shuttle = root / "shuttle/config.py"
            with shuttle.open("a", encoding="utf-8") as handle:
                handle.write('\nCONSOLE_ID = "0123456789AB"\n')
            local = (root / "config.json", shuttle)
            before = [path.read_bytes() for path in local]
        with self.installation("existing"):
            batch.initialize_local_configs()
            self.assertEqual([path.read_bytes() for path in local], before)

    def test_fresh_installations_do_not_inherit_credentials(self):
        store = {credentials.TARGET_NAME: {"CredentialBlob": json.dumps(SAVED_LOGIN)}}
        win32cred = SimpleNamespace(
            CRED_TYPE_GENERIC=1,
            CRED_PERSIST_LOCAL_MACHINE=2,
            CredWrite=lambda entry, flags: store.update({entry["TargetName"]: entry}),
            CredRead=lambda target, kind, flags: store[target],
            CredDelete=lambda target, kind, flags: store.pop(target),
        )
        with patch.dict(sys.modules, {"win32cred": win32cred}), \
             patch.dict(os.environ, {"WHITESHARK_GARLIC_WORKER_KEY": "env-key",
                                     "WHITESHARK_GARLIC_INSTALL_ID": "env-id"}), \
             patch.object(credentials, "os", SimpleNamespace(name="nt", environ=os.environ)), \
             patch.object(credentials, "_win_cred_load_ctypes", return_value=None), \
             patch.object(credentials, "_dpapi_protect", side_effect=lambda payload: b"mock:" + payload), \
             patch.object(credentials, "_dpapi_unprotect", side_effect=lambda blob: blob.removeprefix(b"mock:")):
            with self.installation("first"):
                batch.initialize_local_configs()
                credentials.save_garlic_credentials(**SAVED_LOGIN)
                target = credentials._credential_target()
                self.assertNotEqual(target, credentials.TARGET_NAME)
                self.assertIn(target, store)
            with self.installation("second"):
                batch.initialize_local_configs()
                self.assertEqual(credentials.load_garlic_credentials(), BLANK_LOGIN)
            with self.installation("first"):
                self.assertEqual(credentials.load_garlic_credentials(), SAVED_LOGIN)
                # Legacy releases left an installation-local DPAPI copy.
                del store[target]
                self.assertEqual(credentials.load_garlic_credentials(), SAVED_LOGIN)
                credentials.clear_garlic_credentials()
                self.assertEqual(credentials.load_garlic_credentials(), BLANK_LOGIN)
                self.assertIn(credentials.TARGET_NAME, store)
