import json
import os
from pathlib import Path
import runpy
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import builder_ui_state
import local_paths
import upload_list_preview as preview


class LocalPathsTests(unittest.TestCase):
    def test_startup_creates_storage_without_touching_existing_contents(self):
        with TemporaryDirectory() as scratch:
            root=Path(scratch).resolve()
            note=root/"batch15"/"private"/"saved-lists"/"keep.txt"
            note.parent.mkdir(parents=True)
            note.write_text("unchanged",encoding="utf-8")
            with patch.object(local_paths,"app_root",return_value=root):
                self.assertEqual(local_paths.startup_storage_issues("data"),())
                self.assertTrue(local_paths.gui_preferences_root().is_dir())
                self.assertTrue((root/"shuttle"/"data"/"consoles").is_dir())
                self.assertFalse((local_paths.private_root()/"Save set").exists())
                self.assertFalse(list(root.rglob(".whiteshark-write-*")))
            self.assertEqual(note.read_text(encoding="utf-8"),"unchanged")

    def test_startup_reports_collision_and_probe_failure(self):
        with TemporaryDirectory() as scratch:
            root=Path(scratch).resolve()
            private=root/"batch15"/"private"
            history=root/"shuttle"/"data"/"consoles"
            original_check=local_paths._check_writable_directory
            private.parent.mkdir()
            private.write_text("leave intact",encoding="utf-8")

            def deny_history(folder):
                if folder==history:
                    raise PermissionError("test denial")
                return original_check(folder)

            with (patch.object(local_paths,"app_root",return_value=root),
                  patch.object(local_paths,"_check_writable_directory",deny_history)):
                self.assertEqual(dict(local_paths.startup_storage_issues("data")),{
                    private:"A file occupies the folder path.",
                    history:"Windows denied write access.",
                })
            self.assertEqual(private.read_text(encoding="utf-8"),"leave intact")

    def test_startup_does_not_probe_outside_installation_or_through_links(self):
        with TemporaryDirectory() as scratch:
            base=Path(scratch).resolve()
            root=base/"app"
            external=base/"other history"
            linked=root/"shuttle"/"data"
            native_symlink=Path.is_symlink

            def reported_symlink(path):
                return path==linked or native_symlink(path)

            with patch.object(local_paths,"app_root",return_value=root):
                issues=dict(local_paths.startup_storage_issues(external))
                self.assertIn("outside",issues[external/"consoles"])
                self.assertFalse(external.exists())
                with patch.object(Path,"is_symlink",reported_symlink):
                    issues=dict(local_paths.startup_storage_issues("data"))
                    self.assertIn("linked folder",issues[linked/"consoles"])
                    self.assertFalse(linked.exists())

    def test_animal_workspace_pointer_is_relative_with_legacy_relocation(self):
        with TemporaryDirectory() as scratch:
            root=Path(scratch).resolve()
            private=root/"batch15"/"private"
            pointer=private/"animals15.txt"
            workspace=private/"animal-workspace"/"test-animals15"
            workspace.mkdir(parents=True)
            with patch.object(local_paths,"app_root",return_value=root):
                local_paths.store_animal_workspace_pointer(workspace)
                self.assertEqual(pointer.read_text(encoding="utf-8"),"animal-workspace/test-animals15\n")
                self.assertEqual(local_paths.read_animal_workspace_pointer(),workspace)
                older=root/"moved"/"batch15"/"private"/"animal-workspace"/workspace.name
                pointer.write_text(str(older),encoding="utf-8")
                self.assertEqual(local_paths.read_animal_workspace_pointer(),workspace)
                pointer.write_text("animal-workspace/..",encoding="utf-8")
                with self.assertRaises(ValueError):
                    local_paths.read_animal_workspace_pointer()

    def test_source_paths_do_not_use_current_directory_or_appdata(self):
        source=Path(__file__).resolve().parent
        previous=Path.cwd()
        with TemporaryDirectory() as unrelated:
            try:
                os.chdir(unrelated)
                with patch.dict(os.environ,{"LOCALAPPDATA":unrelated}):
                    self.assertEqual(local_paths.batch_root(),source)
                    self.assertEqual(local_paths.gui_preferences_root(),source/"private"/"preferences")
                    self.assertEqual(local_paths.history_data_root("data"),source.parent/"shuttle"/"data")
            finally:
                os.chdir(previous)

    def test_frozen_modules_resolve_persistent_paths_beside_executable(self):
        modules=Path(__file__).resolve().parent
        with TemporaryDirectory() as scratch:
            root=Path(scratch).resolve()
            app=root/"extracted"/"Tool"
            internals=root/"temporary_pyinstaller"
            application_private=app/"batch15"/"private"
            with (patch.object(sys,"frozen",True,create=True),
                  patch.object(sys,"executable",str(app/"Whiteshark.exe")),
                  patch.object(sys,"_MEIPASS",str(internals),create=True)):
                self.assertEqual(local_paths.app_root(),app)
                self.assertEqual(local_paths.gui_preferences_root(),application_private/"preferences")
                self.assertEqual(runpy.run_path(str(modules/"save_archive.py"))["ROOT"],
                                 application_private/"save-archive")
                builder=runpy.run_path(str(modules/"builder_ui_state.py"))
                self.assertEqual(builder["WORKING_LIST"],application_private/"builder-draft.json")
                paths=runpy.run_path(str(modules/"upload_list_preview.py"))
                self.assertEqual(paths["SAVE_SETS"],application_private)
                self.assertEqual(paths["SAVED_LISTS"],application_private/"saved-lists")
                self.assertEqual(paths["EXAMPLE"],application_private/"upload-list-preview"/"preview.json")
                self.assertEqual(local_paths.history_data_root("data"),app/"shuttle"/"data")

    def test_moved_install_keeps_external_browse_draft_and_legacy_paths(self):
        with TemporaryDirectory() as scratch:
            base=Path(scratch).resolve()
            old=base/"Old install"
            moved=base/"Moved install"
            private=Path("batch15")/"private"
            draft=private/"builder-draft.json"
            library=private/"save-archive"
            external=base/"downloaded-save"
            external.write_bytes(b"JSAV example")
            row=preview.draft_row(5,external,"Existing","My chapter")
            with (patch.object(local_paths,"app_root",return_value=old),
                  patch("save_archive.ROOT",old/library)):
                builder_ui_state.save_working_list([row],path=old/draft)
                item=json.loads((old/draft).read_text(encoding="utf-8"))["items"][0]
                self.assertEqual(item["fileBase"],"application")
                self.assertFalse(Path(item["file"]).is_absolute())
                self.assertEqual(local_paths.restore_file_location({"file":str(external)}),external)
                with self.assertRaises(ValueError):
                    local_paths.restore_file_location({"file":"../downloaded-save","fileBase":"application"})
            shutil.move(old,moved)
            external.unlink()
            with (patch.object(local_paths,"app_root",return_value=moved),
                  patch("save_archive.ROOT",moved/library)):
                rows,_,_=builder_ui_state.load_working_list(path=moved/draft)
                self.assertTrue(rows[0].file.is_relative_to(moved/library))
                self.assertEqual(rows[0].file.read_bytes(),b"JSAV example")
                self.assertEqual(rows[0].title,"My chapter")
