from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import save_archive
import upload_list_preview as preview


class SaveArchiveTests(unittest.TestCase):
    def setUp(self):
        temporary=TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path=Path(temporary.name)
        self.source=path/"SARC0013"
        self.source.write_bytes(b"JSAV data")
        self.root=path/"library"

    def add(self):
        with patch.object(preview,"save_details",return_value=preview.SaveDetails("Coffee Break","2026-12-22T13:00:00Z")):
            return save_archive.add_save(self.source,owner="WhiteShark",slot="Manual 14",
                                         session="20261222-143000",root=self.root)

    def test_keeps_one_copy_and_keeps_metadata_after_source_disappears(self):
        entry,added=self.add()
        self.assertTrue(added)
        self.assertNotEqual(entry.file,self.source)
        self.assertEqual(self.source.read_bytes(),b"JSAV data")
        self.assertEqual(save_archive.add_save(self.source,owner="Other",root=self.root),(entry,False))
        self.source.unlink()
        entries=save_archive.list_saves(self.root)
        self.assertEqual(entries,[entry])
        self.assertEqual(save_archive.checked_file(entry).read_bytes(),b"JSAV data")
        self.assertEqual(list(save_archive.search_saves(entries,"coffee whiteshark manual 14")),[entry])
        self.assertEqual(list(save_archive.search_saves(entries,"unrelated")),[])

    def test_identical_slot_filename_for_different_bytes_is_a_new_entry(self):
        self.add()
        self.source.write_bytes(b"JSAV later revision")
        self.assertTrue(self.add()[1])
        self.assertEqual(len(save_archive.list_saves(self.root)),2)

    def test_checked_file_rejects_modified_library_copy(self):
        entry,_=self.add()
        entry.file.write_bytes(b"JSAV changed")
        with self.assertRaisesRegex(preview.PreviewError,"changed"):
            save_archive.checked_file(entry)

    def test_non_jsav_file_is_not_copied(self):
        self.source.write_bytes(b"not an opened save")
        with self.assertRaisesRegex(preview.PreviewError,"opened local JSAV"):
            self.add()
        self.assertEqual(save_archive.list_saves(self.root),[])

    def test_library_metadata_is_carried_to_preview_row(self):
        entry,_=self.add()
        with patch.object(preview,"_standalone_details",return_value=preview.SaveDetails()):
            row=preview.draft_row(1,save_archive.checked_file(entry),"Donor",fixture_item=entry.fixture_item)
        self.assertEqual((row.mission,row.saved_at),(entry.mission,entry.saved_at))

    def test_library_preferences_are_persistent_and_searchable(self):
        import json

        entry,_=self.add()
        metadata=entry.file.parent/"entry.json"
        payload=json.loads(metadata.read_text(encoding="utf-8"))
        payload["source"]="Colonies"
        metadata.write_text(json.dumps(payload),encoding="utf-8")
        favorite=save_archive.update_preferences(entry,label="  Moses   checkpoint ",favorite=True)
        entries=save_archive.list_saves(self.root)
        self.assertEqual(entries,[favorite])
        self.assertEqual(favorite.label,"Moses checkpoint")
        self.assertEqual(favorite.source_name,"Colonies")
        self.assertEqual(list(save_archive.search_saves(entries,"moses",source="Colonies",favorites_only=True)),
                         [favorite])
        self.assertEqual(list(save_archive.search_saves(entries,"moses",source="Downloads")),[])
        updated=save_archive.update_preferences(favorite,favorite=False)
        self.assertEqual(updated.label,"Moses checkpoint")
        self.assertEqual(updated.file.read_bytes(),b"JSAV data")
        self.assertEqual(list(save_archive.search_saves([updated],"",favorites_only=True)),[])
