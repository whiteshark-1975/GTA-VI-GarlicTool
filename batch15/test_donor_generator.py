"""Offline checks for selected-target donor generation."""
from pathlib import Path
import hashlib
import json
import shutil
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import batch as b
import donor_generator as donors


DONOR = Path(__file__).resolve().parent / "private" / "test-fixtures" / "manual-save"


class DonorGeneratorTests(unittest.TestCase):
    def test_cleanup_rejects_unexpected_nested_entries_before_deleting_anything(self):
        for relative in ("notes.txt", "sce_sys/notes.txt", "sce_sys/subfolder/file", "extra/file"):
            with self.subTest(relative=relative), TemporaryDirectory() as scratch:
                output = Path(scratch) / "output"
                folder = output / "dec" / "sdimg_SAVEDATASARC0001"
                (folder / "sce_sys").mkdir(parents=True)
                for name in (*donors.REQUIRED, "SARC0001", "sce_sys/icon0.png"):
                    (folder / name).write_bytes(b"fixture")
                keep = folder / relative
                keep.parent.mkdir(parents=True, exist_ok=True)
                keep.write_bytes(b"personal")
                with patch.object(donors, "read_template", return_value="SARC0001"):
                    with self.assertRaises(b.Blocked):
                        donors._clear_owned(output, "donors")
                self.assertEqual(keep.read_bytes(), b"personal")
                self.assertEqual((folder / "SARC0001").read_bytes(), b"fixture")

    def test_slot_keys_follow_manual_numbers(self):
        self.assertEqual(donors.slot_key(1), "SARC0000")
        self.assertEqual(donors.slot_key(2), "SARC0001")
        self.assertEqual(donors.slot_key(15), "SARC0014")

    def test_selected_target_is_the_requested_download_user(self):
        with TemporaryDirectory() as scratch:
            session = Path(scratch) / "session"
            meta = session / "lib" / "Transfer-Metadata"
            meta.mkdir(parents=True)
            database = sqlite3.connect(meta / "metadata.db")
            try:
                database.execute("create table user_info_tbl (user_id integer, account_id integer, online_id text)")
                database.execute("insert into user_info_tbl values (1, 17, 'First')")
                database.execute("insert into user_info_tbl values (2, 34, 'Second')")
                database.commit()
            finally:
                database.close()
            first = donors.selected_target(session, "00000001")
            second = donors.selected_target(session, "00000002")
            self.assertEqual(first["name"], "First")
            self.assertEqual(second["name"], "Second")
            self.assertNotEqual(first["account"], second["account"])
            with self.assertRaises(b.Blocked):
                donors.selected_target(session, "00000003")

    def test_backup_must_belong_to_the_selected_target(self):
        with TemporaryDirectory() as scratch:
            root = Path(scratch)
            payload = b"original-slot"
            data = {
                "owner": "00000001",
                "downloaded": "2026-12-22T10:00:00",
                "slot": "sdimg_SAVEDATASARC0013",
                "sha256": hashlib.sha256(payload).hexdigest(),
                "size": len(payload),
            }
            account = (17).to_bytes(8, "little").hex()
            with ZipFile(root / f"{account}.zip", "w") as archive:
                archive.writestr("sdimg_SAVEDATASARC0013", payload)
                archive.writestr("entry.json", json.dumps(data))
            backup, image = donors.target_backup({"id": "00000001", "account": account, "name": "First"}, root=root)
            self.assertEqual(image, payload)
            self.assertEqual(backup.owner, "00000001")
            with self.assertRaises(b.Blocked):
                donors.target_backup({"id": "00000002", "account": account, "name": "Second"}, root=root)

    @unittest.skipUnless(DONOR.is_dir(), "Decrypted donor template is not installed.")
    def test_one_donor_generates_requested_slots(self):
        with TemporaryDirectory() as scratch:
            source = Path(scratch) / "source"
            shutil.copytree(DONOR, source)
            original = (source / "SARC0013").read_bytes()
            out = Path(scratch) / "donors"
            generated = donors.generate_donors(source, [1, 2, 5], out)
            self.assertEqual([path.name for path in generated],
                             ["sdimg_SAVEDATASARC0000", "sdimg_SAVEDATASARC0001", "sdimg_SAVEDATASARC0004"])
            self.assertEqual((source / "SARC0013").read_bytes(), original)
            self.assertEqual(donors.read_template(source), "SARC0013")
            for key in ("SARC0000", "SARC0001", "SARC0004"):
                folder = out / "dec" / (b.PREFIX + key)
                self.assertEqual(donors.read_template(folder), key)
                self.assertTrue((folder / key).is_file())
                self.assertFalse((folder / "SARC0013").exists())
                header = b._header((folder / "chives.dat").read_bytes())[2]
                self.assertEqual(header.slot, key)
                self.assertEqual(header.index, int(key[4:]))
                layout = json.loads((folder / "chives.json").read_text(encoding="utf-8"))
                self.assertEqual(layout["encrypted_name"], b.PREFIX + key)
                self.assertIn({"path": key, "uid": 0, "gid": 0, "mode": 511}, layout["ownership"])

    @unittest.skipUnless(DONOR.is_dir(), "Decrypted donor template is not installed.")
    def test_existing_output_with_unrelated_files_is_kept(self):
        with TemporaryDirectory() as scratch:
            source = Path(scratch) / "source"
            shutil.copytree(DONOR, source)
            out = Path(scratch) / "donors"
            out.mkdir()
            keep = out / "notes.txt"
            keep.write_text("keep me", encoding="utf-8")
            with self.assertRaises(b.Blocked):
                donors.generate_donors(source, [1], out)
            self.assertEqual(keep.read_text(encoding="utf-8"), "keep me")
            donors.generate_donors(source, [1], Path(scratch) / "fresh")
            donors.generate_donors(source, [2], Path(scratch) / "fresh")
            self.assertEqual(donors.read_template(Path(scratch) / "fresh" / "dec" / "sdimg_SAVEDATASARC0001"),
                             "SARC0001")


if __name__ == "__main__":
    unittest.main()
