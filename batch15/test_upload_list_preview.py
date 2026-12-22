"""Offline tests for local Upload list previews."""
import hashlib
import json
import os
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import upload_list_preview as preview


class UploadListPreviewTests(unittest.TestCase):
    def setUp(self):
        temporary=TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder=Path(temporary.name)
        self.manifest=self.folder/"preview.json"
        self.first=self.folder/"01 - First save"/"SARC0013"
        self.second=self.folder/"02 - Second save"/"SARC0013"
        for path in (self.first,self.second):
            path.parent.mkdir()
            path.write_bytes(b"JSAVfixture")

    def write_example(self,items):
        self.manifest.write_text(json.dumps({
            "owner":"Example profile","donor":"Manual 14 · Example donor","items":items,
        }),encoding="utf-8-sig")

    def test_examples_keep_presented_titles_and_distinguish_same_filenames(self):
        self.write_example([
            {"slot":6,"file":"02 - Second save/SARC0013","basis":"Donor","title":"Second save"},
            {"slot":2,"file":"01 - First save/SARC0013","basis":"Existing","title":"First save"},
        ])
        owner,donor,rows=preview.load_example(self.manifest)
        self.assertEqual((owner,donor),("Example profile","Manual 14 · Example donor"))
        ordered=preview.ordered_rows(rows)
        self.assertEqual([row.slot for _,row,_ in ordered],[2,6])
        self.assertEqual(ordered[0][1].reference,"Existing · Manual 14")
        self.assertEqual(ordered[1][1].title,"Second save")
        self.assertEqual(ordered[0][1].file_label,ordered[1][1].file_label)
        self.assertNotEqual(ordered[0][1].title,ordered[1][1].title)

    def test_primary_parser_matches_signed_mission_hash(self):
        stats=Mock()
        stats.row.return_value={"value":-1}
        engine=SimpleNamespace(Save=Mock(),Stats=Mock(return_value=stats),STATS=100,STORY="story",
                               h=lambda value:value)
        time=SimpleNamespace(iso=Mock(return_value="2026-01-01T00:00:00Z"))
        with patch.object(preview,"_mission_engine",return_value=(engine,{0xFFFFFFFF:"Verified mission"},Mock(),time)):
            self.assertEqual(preview.save_details(self.first),
                             preview.SaveDetails("Verified mission","2026-01-01T00:00:00Z"))
        stats.row.assert_called_once_with("lastmissionname",0,"story")

    def test_adjacent_subtitle_is_used_when_no_mission_stat_is_known(self):
        sfo=self.first.parent/"sce_sys"/"param.sfo"
        sfo.parent.mkdir()
        keys=b"SUBTITLE\0PARAMS\0"
        subtitle=b"Adjacent mission\0"
        params=bytearray(1024)
        struct.pack_into("<Q",params,0x68,1767225600)
        header=struct.pack("<4sIIII",b"\x00PSF",0,52,52+len(keys),2)
        title_entry=struct.pack("<HHIII",0,0x0204,len(subtitle),len(subtitle),0)
        params_entry=struct.pack("<HHIII",9,0x0004,len(params),len(params),len(subtitle))
        sfo.write_bytes(header+title_entry+params_entry+keys+subtitle+params)
        with patch.object(preview,"_standalone_details",return_value=preview.SaveDetails()):
            self.assertEqual(preview.save_details(self.first),preview.SaveDetails("Adjacent mission","2026-01-01T00:00:00Z"))
            self.assertEqual(preview.mission_for_file(self.second),"")

    def test_fixture_timestamp_takes_precedence_only_for_the_exact_file(self):
        known=dict(mission="Verified example",savedAt="2026-01-02T00:00:00Z",
                   sha256=hashlib.sha256(self.first.read_bytes()).hexdigest())
        standalone=preview.SaveDetails(saved_at="2026-01-01T00:00:00Z")
        with patch.object(preview,"_standalone_details",return_value=standalone):
            self.assertEqual(preview.save_details(self.first,fixture_item=known),
                             preview.SaveDetails("Verified example","2026-01-02T00:00:00Z"))
            self.first.write_bytes(b"JSAVdifferent")
            self.assertEqual(preview.save_details(self.first,fixture_item=known),standalone)

    def test_filesystem_date_is_never_used_as_save_date(self):
        os.utime(self.first,(1767225600,1767225600))
        with patch.object(preview,"_standalone_details",return_value=preview.SaveDetails()):
            self.assertEqual(preview.save_details(self.first).saved_at,"")

    def test_unknown_or_oversized_files_do_not_use_the_filename_as_a_mission(self):
        unknown=self.folder/"Mission Name.sarc"
        unknown.write_bytes(b"not a save")
        parser=Mock()
        with patch.object(preview,"_standalone_details",parser):
            self.assertEqual(preview.mission_for_file(unknown),"")
            with patch.object(preview,"MAX_SAVE_BYTES",5):
                self.assertEqual(preview.mission_for_file(self.first),"")
        parser.assert_not_called()

    def test_unsafe_fixture_paths_are_rejected(self):
        for path in ("../SARC0013",r"C:\SARC0013",r"\servershareSARC0013","SARC0013:stream"):
            with self.subTest(path=path):
                self.write_example([{"slot":1,"file":path,"basis":"Donor"}])
                with self.assertRaisesRegex(preview.PreviewError,"paths must stay inside"):
                    preview.load_example(self.manifest)

    def test_missing_example_and_invalid_draft_are_explained(self):
        with self.assertRaisesRegex(preview.PreviewError,"No local example"):
            preview.load_example(self.manifest)
        with self.assertRaisesRegex(preview.PreviewError,"slot from 1 to 15"):
            preview.draft_row(16,self.first,"Donor")
        with self.assertRaisesRegex(preview.PreviewError,"Browse"):
            preview.draft_row(1,None,"Donor")

    def test_duplicate_slots_and_reused_files_are_separate(self):
        rows=[
            preview.draft_row(3,self.first,"Existing"),
            preview.draft_row(2,self.first,"Donor"),
            preview.draft_row(3,self.second,"Donor"),
        ]
        ordered=preview.ordered_rows(rows)
        self.assertEqual([index for index,_,_ in ordered],[1,0,2])
        self.assertEqual([status for _,_,status in ordered],["File reused","Duplicate slot","Duplicate slot"])

    def test_prepare_copies_in_number_order_with_progress(self):
        self.second.write_bytes(b"JSAVdifferent")
        history=[]
        with patch.object(preview,"save_details",return_value=preview.SaveDetails("The Mission","2026-01-02T00:00:00Z")):
            first=preview.draft_row(3,self.first,"Donor","Checkpoint / B")
            second=preview.draft_row(2,self.second,"Existing","Checkpoint A")
        root=self.folder/"sets"
        result=preview.prepare_save_set([first,second],root=root,progress=history.append)
        self.assertEqual(history,[1,0])
        self.assertEqual((result/"03"/self.first.name).read_bytes(),self.first.read_bytes())
        self.assertEqual((result/"02"/self.second.name).read_bytes(),self.second.read_bytes())
        self.assertEqual(result,(root/"Save set").resolve())
        self.assertEqual(sorted(x.name for x in result.iterdir()),["02","03"])
        self.assertEqual(preview.prepare_save_set([second],root=root),result)
        self.assertEqual(list(result.iterdir()),[result/"02"])
        self.assertFalse((root/"previous-sets").exists())

    def test_prepare_refuses_duplicate_slots_and_identical_files(self):
        first=preview.draft_row(3,self.first,"Donor")
        root=self.folder/"sets"
        duplicate_number=preview.draft_row(3,self.second,"Existing")
        duplicate_content=preview.draft_row(2,self.second,"Existing")
        with self.assertRaisesRegex(preview.PreviewError,"used more than once"):
            preview.prepare_save_set([first,duplicate_number],root=root)
        with self.assertRaisesRegex(preview.PreviewError,"repeats an identical save"):
            preview.prepare_save_set([first,duplicate_content],root=root)
        self.assertFalse(root.exists())

    def test_prepare_preserves_root_when_windows_denies_top_level_rename(self):
        self.second.write_bytes(b"JSAVnew")
        first=preview.draft_row(1,self.first,"Donor")
        second=preview.draft_row(1,self.second,"Donor")
        root=self.folder/"sets"
        result=preview.prepare_save_set([first],root=root)
        history=root/"previous-sets"/"1"
        history.mkdir(parents=True)
        (history/"keep.txt").write_text("unchanged",encoding="utf-8")
        (result/"notes.txt").write_text("keep",encoding="utf-8")
        native_rename=Path.rename

        def guarded_rename(path,target):
            if path==result or Path(target)==result:
                raise PermissionError("open in Explorer")
            return native_rename(path,target)

        with patch.object(Path,"rename",guarded_rename):
            self.assertEqual(preview.prepare_save_set([second],root=root),result)
        self.assertEqual((result/"01"/self.second.name).read_bytes(),b"JSAVnew")
        self.assertEqual((history/"keep.txt").read_text(encoding="utf-8"),"unchanged")
        self.assertEqual((result/"notes.txt").read_text(encoding="utf-8"),"keep")
        self.assertEqual(list(history.parent.iterdir()),[history])

    def test_prepare_restores_prior_children_if_publishing_fails(self):
        self.second.write_bytes(b"JSAVnew")
        first=preview.draft_row(1,self.first,"Donor")
        second=preview.draft_row(2,self.second,"Donor")
        root=self.folder/"sets"
        result=preview.prepare_save_set([first],root=root)
        native_move=preview._move_archive_child

        def fail_second_child(source,target):
            if source.parent.name=="new" and source.name=="02":
                raise PermissionError("sharing violation")
            return native_move(source,target)

        with patch.object(preview,"_move_archive_child",fail_second_child):
            with self.assertRaisesRegex(preview.PreviewError,"Close any open save files or folders"):
                preview.prepare_save_set([first,second],root=root)
        self.assertEqual((result/"01"/self.first.name).read_bytes(),b"JSAVfixture")
        self.assertEqual(list(result.iterdir()),[result/"01"])
        self.assertFalse((root/"previous-sets").exists())
        self.assertFalse((root/".save-set-build").exists())

    def test_prepare_preserves_unrelated_contents_when_number_conflicts(self):
        first=preview.draft_row(1,self.first,"Donor")
        root=self.folder/"sets"
        result=preview.prepare_save_set([first],root=root)
        unrelated=result/"01"/"notes.txt"
        unrelated.write_text("keep",encoding="utf-8")
        with self.assertRaisesRegex(preview.PreviewError,"Folder 01 contains other files"):
            preview.prepare_save_set([first],root=root)
        self.assertEqual(unrelated.read_text(encoding="utf-8"),"keep")
        self.assertEqual((result/"01"/self.first.name).read_bytes(),b"JSAVfixture")
        self.assertFalse((root/".save-set-build").exists())

    def test_prepare_aborts_without_leaving_partial_set_if_save_changes(self):
        self.second.write_bytes(b"JSAVdifferent")
        first=preview.draft_row(1,self.first,"Existing")
        second=preview.draft_row(2,self.second,"Donor")
        root=self.folder/"sets"
        self.second.write_bytes(b"JSAVchanged")
        with self.assertRaisesRegex(preview.PreviewError,"Row 02.*source changed"):
            preview.prepare_save_set([first,second],root=root)
        self.assertEqual(list(root.iterdir()),[])

    def test_named_list_reloads_from_verified_local_copies(self):
        root=self.folder/"lists"
        with patch.object(preview,"save_details",return_value=preview.SaveDetails("Mission Name","2026-01-02T00:00:00Z")):
            row=preview.draft_row(7,self.first,"Existing","My checkpoint")
        preview.save_named_list("Story   route",[row],root=root)
        with self.assertRaises(FileExistsError):
            preview.save_named_list("story route",[row],root=root)
        self.first.unlink()
        self.assertEqual(preview.saved_list_names(root),["Story route"])
        loaded,=preview.load_named_list("STORY ROUTE",root=root)
        self.assertEqual((loaded.slot,loaded.basis,loaded.title,loaded.mission,loaded.saved_at,loaded.digest),
                         (row.slot,row.basis,row.title,row.mission,row.saved_at,row.digest))
        loaded.file.unlink()
        with patch("save_archive.list_saves",return_value=[]):
            with self.assertRaisesRegex(preview.PreviewError,"Unavailable saves in rows 07"):
                preview.load_named_list("Story route",root=root)

    def test_prepared_list_recalls_metadata_and_supports_legacy_numbered_folders(self):
        root=self.folder/"sets"
        with patch.object(preview,"save_details",return_value=preview.SaveDetails("Mission Name","2026-01-02T00:00:00Z")):
            row=preview.draft_row(9,self.first,"Existing","My checkpoint")
        final=preview.prepare_save_set([row],root=root)
        self.assertEqual(list(final.iterdir()),[final/"09"])
        with patch("save_archive.list_saves",return_value=[]):
            loaded,=preview.load_prepared_save_set(root=root)
            self.assertEqual((loaded.basis,loaded.title,loaded.mission,loaded.saved_at),
                             (row.basis,row.title,row.mission,row.saved_at))
            (root/preview.PREPARED_SNAPSHOT).unlink()
            legacy,=preview.load_prepared_save_set(root=root)
            self.assertEqual((legacy.slot,legacy.file.name,legacy.digest),(9,self.first.name,row.digest))
