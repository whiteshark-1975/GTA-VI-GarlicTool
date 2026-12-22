"""Offline tests for PS5 download profile preferences and confirmation."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import quick


CONSOLE="0123456789AB"
OTHER_CONSOLE="ABCDEF012345"
ALPHA={"id":"00000001","title":quick.b.GAME,"name":"Alpha"}
BETA={"id":"00000002","title":quick.b.GAME,"name":"Beta"}


class DownloadProfileTests(unittest.TestCase):
    def setUp(self):
        temporary=TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path=Path(temporary.name)
        for owner,name,value in (
            (quick,"DOWNLOAD_PROFILE",path/"user-config"/"download-profile.json"),
            (quick,"CHOICE",path/"download-choice.json"),
            (quick,"ROOT",path),
            (quick.b,"CONSOLE",CONSOLE),
        ):
            change=patch.object(owner,name,value)
            change.start()
            self.addCleanup(change.stop)

    def test_first_selection_ignores_legacy_choice_and_auto_selects_one(self):
        quick.CHOICE.write_text('{"owner":"00000001","name":"Alpha"}',encoding="utf-8")
        notice=Mock()
        self.assertIsNone(quick.preferred_download())
        self.assertEqual(quick.choose_download_profile([BETA],CONSOLE,True,7,notice),BETA)
        notice.assert_not_called()

    def test_persistence_matches_console_profile_and_game(self):
        quick.remember_download_profile(CONSOLE,ALPHA)
        preference=quick.preferred_download()
        self.assertEqual(preference,dict(console=CONSOLE,owner=ALPHA["id"],title=ALPHA["title"],name=ALPHA["name"]))
        notice=Mock()
        self.assertEqual(quick.choose_download_profile([BETA,ALPHA],CONSOLE,False,7,notice),ALPHA)
        notice.assert_not_called()
        self.assertEqual(quick.download_identity()[2],(CONSOLE,ALPHA["id"],ALPHA["title"]))

    @staticmethod
    def live_list(accounts,job_id=7):
        return {"job":{"kind":"download","id":job_id,"status":"running","stage":"choose_account","accounts":accounts}}

    def confirm_profile(self,expected,missing):
        def display(payload):
            event,accounts,picker,preferred_missing=payload
            self.assertEqual(event,"download_accounts")
            self.assertIn(expected,accounts)
            self.assertEqual(preferred_missing,missing)
            # Confirmation can arrive before the worker gets to its wait loop.
            self.assertTrue(picker.confirm(expected))
        return display

    def test_switch_and_first_use_with_multiple_profiles_require_confirmation(self):
        for existing in (False,True):
            if existing:
                quick.remember_download_profile(CONSOLE,ALPHA)
            with patch.object(quick,"_state",return_value=self.live_list([ALPHA,BETA])):
                picked=quick.choose_download_profile([ALPHA,BETA],CONSOLE,True,7,self.confirm_profile(BETA,False))
            self.assertEqual(picked,BETA)
            # Choosing a profile locally alone does not write the preference.
            self.assertEqual(quick.preferred_download()["owner"] if existing else quick.preferred_download(),
                             ALPHA["id"] if existing else None)

    def test_missing_preference_requires_explicit_choice_even_with_one_profile(self):
        quick.remember_download_profile(CONSOLE,ALPHA)
        for console,accounts,choice in ((CONSOLE,[BETA],BETA),(OTHER_CONSOLE,[ALPHA],ALPHA)):
            with patch.object(quick,"_state",return_value=self.live_list(accounts)):
                self.assertEqual(quick.choose_download_profile(accounts,console,False,7,self.confirm_profile(choice,True)),choice)

    def test_expired_list_cannot_accept_even_an_early_confirmation(self):
        quick.remember_download_profile(CONSOLE,ALPHA)
        with patch.object(quick,"_state",return_value=self.live_list([BETA],job_id=8)):
            with self.assertRaisesRegex(quick.b.Blocked,"Shuttle job changed"):
                quick.choose_download_profile([BETA],CONSOLE,True,7,self.confirm_profile(BETA,True))
        self.assertEqual(quick.preferred_download()["owner"],ALPHA["id"])

    def test_finishing_a_different_inbox_session_cannot_change_preference(self):
        quick.remember_download_profile(CONSOLE,ALPHA)
        state={"user":{"id":BETA["id"],"name":BETA["name"]},"title":BETA["title"],"backupReady":True}
        with (
            patch.object(quick.sh,"sessions_root",return_value=quick.ROOT),
            patch.object(quick,"_download_identity",return_value=(BETA["id"],"unused",quick.ROOT)),
            patch.object(quick,"_session_slots",return_value=["slot"]),
        ):
            quick._finish_download(state,"20261222-123456",BETA["id"],Mock())
        self.assertEqual(quick.preferred_download()["owner"],ALPHA["id"])
        self.assertFalse(quick.CHOICE.exists())

    def test_returned_profile_must_match_the_confirmed_profile(self):
        quick.remember_download_profile(CONSOLE,ALPHA)
        choosing=self.live_list([ALPHA,BETA])
        choosing["console"]={"hostId":CONSOLE}
        done={"job":{"kind":"download","id":7,"status":"done"},"user":{"id":ALPHA["id"]},"title":ALPHA["title"]}
        events=[]
        def display(payload):
            events.append(payload)
            if isinstance(payload,tuple) and payload[0]=="download_accounts":
                self.confirm_profile(BETA,False)(payload)
        with (
            patch.object(quick,"_state",side_effect=[choosing,choosing,choosing,done]),
            patch.object(quick.sh,"api",side_effect=[{"job":7},{}]) as api,
            patch.object(quick.b,"transfer_receipt",return_value=False),
            patch.object(quick.time,"sleep"),
        ):
            with self.assertRaisesRegex(quick.b.Blocked,"returned PS5 profile differs"):
                quick._wait("download",{},None,display,pick_user=True,switch_user=True)
        self.assertEqual(api.call_args_list[-1].args,
                         ("POST","/api/choose-account",{"owner":BETA["id"],"title":BETA["title"]}))
        self.assertIn(("download_selected",BETA,True),events)
        self.assertEqual(quick.preferred_download()["owner"],BETA["id"])
