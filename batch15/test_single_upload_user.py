import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import batch as b


class ConfirmDestinationUserTests(unittest.TestCase):
    def setUp(self):
        self.owner = "aaaaaaaa"
        self.other = "bbbbbbbb"
        self.state = {
            "paired": True,
            "console": {"hostId": b.CONSOLE},
            "hasSession": True,
            "snapshot": {"date": "session", "sent": False},
            "entryId": 1,
            "title": b.GAME,
            "user": {"id": self.owner},
            "users": [{"id": self.owner}, {"id": self.other}],
            "readyToUpload": True,
            "localEdit": False,
            "job": {"status": "idle"},
            "slots": [{"file": "sdimg_SAVEDATASARC0013", "modified": True}],
        }
        self.done = {"sdimg_SAVEDATASARC0013"}
        self.tmp = tempfile.TemporaryDirectory()
        self.dest = Path(self.tmp.name)
        (self.dest / "download-entry.txt").write_text("1", encoding="utf-8")
        self.state["snapshot"]["date"] = self.dest.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_same_user_keeps_owner_destination(self):
        self.assertEqual(b.confirm_destination(self.state, self.dest, self.owner, self.done), {"to": self.owner})
        self.assertEqual(
            b.confirm_destination(self.state, self.dest, self.owner, self.done, to=self.owner),
            {"to": self.owner},
        )

    def test_other_user_requests_resign_destination(self):
        self.assertEqual(
            b.confirm_destination(self.state, self.dest, self.owner, self.done, to=self.other),
            {"to": self.other},
        )


class SourceSessionProfileTests(unittest.TestCase):
    def test_single_download_uses_source_session_not_locked_donor(self):
        source = {"id": "aaaaaaaa"}
        with patch.object(b, "_trusted_account", side_effect=b.Blocked("Locked donor profile metadata is missing or changed.")), \
             patch.object(b, "source_session_profile", return_value=(source["id"], "account", Path("lib"))) as source_profile, \
             patch.object(b, "profile", side_effect=AssertionError("locked donor profile used")):
            self.assertEqual(
                b.upload_profile(Path("download"), single=True, source_name="20261222-110830")[0],
                source["id"],
            )
            source_profile.assert_called_once()

    def test_batch_and_locked_base_still_use_donor_profile(self):
        with patch.object(b, "profile", return_value=("aaaaaaaa", "account", Path("lib"))) as locked, \
             patch.object(b, "source_session_profile", side_effect=AssertionError("source profile used")):
            self.assertEqual(b.upload_profile(Path("batch"), single=False, source_name="20261222-110830")[0], "aaaaaaaa")
            self.assertEqual(b.upload_profile(Path("base"), single=True, source_name=b.BASE.name)[0], "aaaaaaaa")
            self.assertEqual(locked.call_count, 2)


if __name__ == "__main__":
    unittest.main()
