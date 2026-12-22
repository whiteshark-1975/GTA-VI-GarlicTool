"""Verify local slot preferences use the actual inbox owner."""
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import quick


CONSOLE="0123456789AB"
STAMP="20261222-123456"
SLOT="sdimg_SAVEDATASARC0013"


class InboxPreferenceTests(unittest.TestCase):
    def setUp(self):
        temporary=TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name)
        self.sessions=self.root/"sessions"
        self.sessions.mkdir()
        self.pointer=self.root/"last-download.txt"
        for owner,name,value in (
            (quick,"ROOT",self.root),
            (quick,"CHOICE",self.root/"download-choice.json"),
            (quick,"DOWNLOAD_PROFILE",self.root/"user-config"/"download-profile.json"),
            (quick,"SLOT_PREFERENCES",self.root/"user-config"/"slot-preferences"),
            (quick.b,"CONSOLE",CONSOLE),
            (quick.sh.C,"CONSOLE_ID",CONSOLE),
        ):
            change=patch.object(owner,name,value)
            change.start()
            self.addCleanup(change.stop)
        for owner,name,options in (
            (quick.sh,"sessions_root",{"return_value":self.sessions}),
            (quick.sh,"_forbidden",{"return_value":set()}),
            (quick.sh,"engine_listening",{"return_value":True}),
            (quick,"pending_session",{"return_value":None}),
            (quick,"_batch",{"side_effect":OSError}),
        ):
            change=patch.object(owner,name,**options)
            change.start()
            self.addCleanup(change.stop)

    def make_inbox(self, user_id, online_name, account=12, stamp=STAMP):
        folder=self.sessions/stamp
        meta=folder/"lib"/"Transfer-Metadata"
        meta.mkdir(parents=True)
        database=sqlite3.connect(meta/"metadata.db")
        try:
            database.execute("create table dir_entry_info_tbl (id integer,path text)")
            database.execute("create table user_info_tbl (user_id integer,account_id integer,online_id text)")
            database.execute("insert into dir_entry_info_tbl values (?,?)",(7,f"/user/savedata/{user_id:08x}/{quick.b.GAME}"))
            database.execute("insert into user_info_tbl values (?,?,?)",(user_id,account,online_name))
            database.commit()
        finally:
            database.close()
        (folder/"download-entry.txt").write_text("7",encoding="utf-8")
        self.pointer.write_text(stamp,encoding="utf-8")
        return folder

    @staticmethod
    def state(owner="00000001",stamp=STAMP):
        return dict(snapshot={"date":stamp},console={"hostId":CONSOLE},user={"id":owner},
                    title=quick.b.GAME,backupReady=True,selectionId="selection",
                    slots=[{"file":SLOT,"subtitle":"Coffee Break"}])

    def test_summary_separates_actual_owner_and_default_next_download(self):
        self.make_inbox(1,"Actual owner")
        quick.remember_download_profile(CONSOLE,{"id":"00000002","title":quick.b.GAME,"name":"Next profile"})
        quick.CHOICE.write_text('{"slots":["'+SLOT+'"]}',encoding="utf-8")
        with patch.object(quick,"_state",return_value=self.state()):
            info=quick.summary()
        self.assertEqual(info["session_owner"],"Actual owner")
        self.assertEqual(info["preferred_download"]["name"],"Next profile")
        self.assertEqual(info["remembered_slots"],[])
        self.assertEqual(info["slot_titles"][SLOT],"Coffee Break")

    def test_persistence_is_per_profile_and_rejects_stale_inbox(self):
        first=self.make_inbox(1,"First")
        first_scope,_,_=quick._inbox_profile(first)
        quick.remember_slots([SLOT],expected_stamp=STAMP,expected_scope=first_scope)
        second_stamp="20261222-130000"
        second=self.make_inbox(2,"Second",account=17,stamp=second_stamp)
        second_scope,_,_=quick._inbox_profile(second)
        self.assertEqual(quick.remembered_slots(second_scope),[])
        with self.assertRaises(quick.b.Blocked):
            quick.remember_slots([],expected_stamp=STAMP,expected_scope=first_scope)
        with self.assertRaises(quick.b.Blocked):
            quick.remember_slots([],expected_stamp=second_stamp,expected_scope=first_scope)
        self.assertEqual(quick.remembered_slots(first_scope),[SLOT])

    def test_empty_corrupt_and_mismatched_downloads_are_distinct(self):
        self.assertEqual(quick.summary()["download"],"No download in this inbox")
        self.pointer.write_text("invalid",encoding="utf-8")
        self.assertEqual(quick.summary()["download"],quick.INBOX_UNREADABLE)
        self.make_inbox(1,"Actual owner")
        with patch.object(quick,"_state",return_value=self.state(owner="00000002")):
            info=quick.summary()
        self.assertEqual(info["download"],quick.INBOX_MISMATCH)
        self.assertNotIn("available_slots",info)
