"""Local history and file comparisons with no service calls."""
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import profile_backups
import quick
import save_history


CONSOLE="0123456789AB"
OTHER="ABCDEF012345"
SLOT="sdimg_SAVEDATASARC0013"
CHANGED="sdimg_SAVEDATASARC0002"
NEW="sdimg_SAVEDATASARC0004"
UNAVAILABLE="sdimg_SAVEDATASARC0005"


class SaveHistoryTests(unittest.TestCase):
    def test_export_survives_session_removal(self):
        target=self.root/"My save"
        target.write_bytes(b"old")
        with TemporaryDirectory(dir=self.root) as session:
            source=Path(session)/"SARC0013"
            source.write_bytes(b"save data")
            with self.assertRaises(ValueError):
                save_history.export_copy(source,source,Path(session))
            save_history.export_copy(source,target,Path(session))
            self.assertEqual(source.read_bytes(),b"save data")
        self.assertEqual(target.read_bytes(),b"save data")

    def setUp(self):
        temporary=TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name)
        self.cancel=threading.Event()
        for owner,name,options in (
            (quick.sh,"data_dir",{"return_value":self.root}),
            (quick.sh,"api",{"side_effect":AssertionError("History must be local.")}),
            (quick.sh,"_forbidden",{"return_value":set()}),
        ):
            change=patch.object(owner,name,**options)
            change.start()
            self.addCleanup(change.stop)

    def make_session(self,stamp,slots,*,account=11,console=CONSOLE,title=quick.b.GAME):
        folder=self.root/"consoles"/console/"sessions"/stamp
        meta=folder/"lib"/"Transfer-Metadata"
        orig=folder/"orig"
        meta.mkdir(parents=True)
        orig.mkdir()
        if account is not None:
            database=sqlite3.connect(meta/"metadata.db")
            try:
                database.execute("create table dir_entry_info_tbl (id integer,path text)")
                database.execute("create table user_info_tbl (user_id integer,account_id integer,online_id text)")
                database.execute("insert into dir_entry_info_tbl values (?,?)",(7,f"/user/savedata/00000001/{title}"))
                database.execute("insert into user_info_tbl values (?,?,?)",(1,account,f"Owner {account}"))
                database.commit()
            finally:
                database.close()
            (folder/"download-entry.txt").write_text("7",encoding="utf-8")
        for name,value in slots.items():
            (orig/name).write_bytes(b"original")
            if value is not None:
                dec=folder/"dec"/name
                dec.mkdir(parents=True)
                (dec/name.removeprefix(quick.b.PREFIX)).write_bytes(value)
        return folder

    def test_comparison_uses_immediate_previous_matching_profile_and_console(self):
        first=self.make_session("20261222-100000",{SLOT:b"same",CHANGED:b"old"})
        self.make_session("20261222-101000",{SLOT:b"friend"},account=22)
        self.make_session("20261222-102000",{SLOT:b"other console"},console=OTHER)
        self.make_session("20261222-103000",{SLOT:b"same",CHANGED:b"new",NEW:b"new slot",UNAVAILABLE:None})
        rows=save_history.read_history(self.cancel)
        self.assertEqual(len(rows),4)
        current=rows[0]
        self.assertEqual(current.owner,"Owner 11")
        self.assertEqual(current.previous.folder,first)
        results={row[0].split(" · ")[1]:row[2:] for row in save_history.compare_slots(current,self.cancel)}
        self.assertEqual(results,{"SARC0013":("Ready","Identical"),"SARC0002":("Ready","Changed"),
                                  "SARC0004":("Ready","New"),"SARC0005":("Unavailable","Unknown")})

    def test_unknown_older_download_prevents_comparison_with_wrong_baseline(self):
        self.make_session("20261222-100000",{SLOT:b"same"})
        self.make_session("20261222-101000",{SLOT:b"unknown"},account=None)
        self.make_session("20261222-102000",{SLOT:b"same"})
        current,unreadable,oldest=save_history.read_history(self.cancel)
        self.assertEqual(unreadable.owner,"Owner unavailable")
        self.assertIsNone(oldest.previous)
        self.assertIsNone(current.previous)
        self.assertEqual(save_history.compare_slots(current,self.cancel)[0][-1],"Unknown")

    def test_previous_unavailable_file_is_unknown_not_new(self):
        self.make_session("20261222-100000",{SLOT:None})
        self.make_session("20261222-102000",{SLOT:b"opened"})
        current,_=save_history.read_history(self.cancel)
        self.assertEqual(save_history.compare_slots(current,self.cancel)[0][-2:],("Ready","Unknown"))

    def make_verified_session(self,stamp,slots,**profile):
        folder=self.make_session(stamp,dict.fromkeys(slots),**profile)
        originals=folder/"orig"
        digests={slot:hashlib.sha256(data).hexdigest() for slot,data in slots.items()}
        sizes={slot:len(data) for slot,data in slots.items()}
        for slot,data in slots.items():
            (originals/slot).write_bytes(data)
        (originals/"hashes.json").write_text(json.dumps(digests),encoding="utf-8")
        (originals/"sizes.json").write_text(json.dumps(sizes),encoding="utf-8")
        manifest={"7":{"files":[{"file":slot,"size":sizes[slot],"sha256":digests[slot]} for slot in slots]}}
        (folder/"lib"/"Transfer-Metadata"/"manifest.json").write_text(json.dumps(manifest),encoding="utf-8")
        return folder

    def test_profile_backups_preserve_first_original_per_account_after_history_deletion(self):
        initial=self.make_verified_session("20261222-100000",{SLOT:b"first",CHANGED:b"lowest slot"})
        self.make_verified_session("20261222-110000",{SLOT:b"later"},console=OTHER)
        self.make_verified_session("20261222-120000",{SLOT:b"friend"},account=22)
        root=self.root/"profile-backups"
        records=save_history.read_history(self.cancel)
        self.assertFalse(profile_backups.seed_backups(records,self.cancel,root=root))
        self.assertEqual((initial/"orig"/CHANGED).read_bytes(),b"lowest slot")
        archive=root/f"{records[-1].account}.zip"
        with ZipFile(archive) as original:
            self.assertEqual(original.read(CHANGED),b"lowest slot")
        shutil.rmtree(self.root/"consoles")
        self.assertEqual(save_history.read_history(self.cancel),[])
        entries,unreadable=profile_backups.list_backups(root=root)
        self.assertEqual([(entry.owner,entry.label) for entry in entries],[("Owner 11","Manual 3"),
                                                                          ("Owner 22","Manual 14")])
        self.assertEqual(unreadable,0)

    def test_explicit_replacement_preserves_old_copy_if_original_fails_verification(self):
        self.make_verified_session("20261222-100000",{SLOT:b"first"})
        folder=self.make_verified_session("20261222-120000",{SLOT:b"later"})
        later,first=save_history.read_history(self.cancel)
        root=self.root/"profile-backups"
        self.assertTrue(profile_backups.keep_backup(first,SLOT,root=root))
        self.assertFalse(profile_backups.keep_backup(later,SLOT,root=root))
        destination=root/f"{first.account}.zip"
        before=destination.read_bytes()
        (folder/"orig"/SLOT).write_bytes(b"wrong")
        with self.assertRaises(profile_backups.BackupError):
            profile_backups.keep_backup(later,SLOT,root=root,replace=True)
        self.assertEqual(destination.read_bytes(),before)
        self.assertEqual(list(root.iterdir()),[destination])
        (folder/"orig"/SLOT).write_bytes(b"later")
        self.assertTrue(profile_backups.keep_backup(later,SLOT,root=root,replace=True))
        with ZipFile(destination) as replacement:
            self.assertEqual(replacement.read(SLOT),b"later")
        entries,_=profile_backups.list_backups(root=root)
        self.assertEqual(entries[0].date,later.date)

    def test_autosaves_and_unverified_history_are_never_backed_up(self):
        self.make_verified_session("20261222-100000",{"sdimg_sce_sdmemory":b"auto"})
        self.make_verified_session("20261222-110000",{SLOT:b"unknown"},account=None)
        self.make_session("20261222-120000",{SLOT:b"unverified"})
        root=self.root/"profile-backups"
        records=save_history.read_history(self.cancel)
        self.assertTrue(profile_backups.seed_backups(records,self.cancel,root=root))
        self.assertEqual(profile_backups.list_backups(root=root),([],0))

    def test_completed_download_creates_backup_without_opening_a_slot(self):
        stamp="20261222-100000"
        folder=self.make_verified_session(stamp,{SLOT:b"original slot"})
        state={"user":{"id":"00000001"},"title":quick.b.GAME,"backupReady":True,
               "snapshot":{"date":stamp},"console":{"hostId":CONSOLE},"selectionId":"ready",
               "slots":[{"file":SLOT}]}
        root=self.root/"profile-backups"
        with (patch.object(quick.sh,"sessions_root",return_value=folder.parent),
              patch.object(quick.b,"CONSOLE",CONSOLE),patch.object(quick.sh.C,"CONSOLE_ID",CONSOLE),
              patch.object(quick,"ROOT",self.root),patch.object(profile_backups,"ROOT",root)):
            message=quick._finish_download(state,stamp,"00000001",lambda _:None)
        self.assertEqual(message,"Downloaded 1 slots · Choose which to open.")
        self.assertFalse((folder/"dec").exists())
        entries,_=profile_backups.list_backups(root=root)
        self.assertEqual([(entry.owner,entry.label) for entry in entries],[("Owner 11","Manual 14")])
