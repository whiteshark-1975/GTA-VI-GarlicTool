"""Offline checks for Upload list encrypt pack layout."""
from pathlib import Path
from types import SimpleNamespace
import unittest

import upload_list_transfer as transfer


class UploadListTransferTests(unittest.TestCase):
    def test_slot_keys_follow_manual_numbers(self):
        self.assertEqual(transfer.slot_key(1), "SARC0000")
        self.assertEqual(transfer.slot_key(5), "SARC0004")
        self.assertEqual(transfer.slot_key(15), "SARC0014")

    def test_preview_titles_prefer_label_then_mission(self):
        rows = [
            SimpleNamespace(slot=1, title="Coffee", mission="Coffee Break", file=Path("SARC0013")),
            SimpleNamespace(slot=2, title="", mission="Recalibration", file=Path("SARC0013")),
        ]
        self.assertEqual(transfer.preview_titles(rows), {1: "Coffee", 2: "Recalibration"})


if __name__ == "__main__":
    unittest.main()
