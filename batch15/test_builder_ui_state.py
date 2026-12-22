from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import builder_ui_state as state
import upload_list_preview as preview


class BuilderUiStateTests(unittest.TestCase):
    download=state.DownloadEvidence("20261222-121500","00000001","WhiteShark")

    def test_destination_requires_verified_download_and_selected_target(self):
        self.assertIn("verified",state.destination_problem(None,"00000001"))
        self.assertIn("unavailable",state.destination_problem(self.download,None))
        self.assertEqual(state.destination_problem(self.download,"00000002"),"")
        self.assertEqual(state.destination_problem(self.download,"00000001"),"")

    def test_confirmation_displays_owner_download_and_sorted_slots(self):
        message=state.send_confirmation(self.download,[SimpleNamespace(slot=8),SimpleNamespace(slot=2)],"Example Player")
        self.assertIn("Destination  Example Player",message)
        self.assertNotIn("WhiteShark",message)
        self.assertIn("20261222-121500",message)
        self.assertIn("02, 08",message)
        self.assertIn("full session",message)
        self.assertNotIn("delete",message.casefold())

    def test_errors_omit_raw_path_and_preserve_useful_reason(self):
        self.assertIn("missing",state.operation_error(FileNotFoundError("private source path")))
        self.assertNotIn("private source",state.operation_error(FileNotFoundError("private source path")))
        self.assertIn("timed out",state.operation_error(SystemExit("job timed out")))

    def test_working_list_round_trip_keeps_only_editable_rows(self):
        with TemporaryDirectory() as directory:
            path=Path(directory)/"draft.json"
            save=Path(directory)/"SARC0013"
            save.write_bytes(b"JSAV example")
            row=preview.draft_row(9,save,"Donor","Checkpoint")
            with patch("local_paths.app_root",return_value=Path(directory).resolve()):
                state.save_working_list([row],name="Run",dirty=True,path=path)
                rows,name,dirty=state.load_working_list(path=path)
                self.assertEqual((name,dirty),("Run",True))
                self.assertEqual((rows[0].slot,rows[0].title,rows[0].digest),(9,"Checkpoint",row.digest))
                self.assertNotIn("job",path.read_text(encoding="utf-8"))
                save.write_bytes(b"JSAV source changed")
                with patch("save_archive.list_saves",return_value=[]):
                    with self.assertRaisesRegex(preview.PreviewError,"draft row 09"):
                        state.load_working_list(path=path)
                self.assertTrue(path.exists())
                state.save_working_list([],path=path)
                self.assertFalse(path.exists())
