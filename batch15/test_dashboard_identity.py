"""Offline account-display regressions. Never read a real credential or contact Garlic."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import priority_status as pr


class DashboardIdentity(unittest.TestCase):
    session = ("synthetic-secret-1234", "test-install", "Example")
    response = {"username": "Example", "supporter": True, "supporter_until": "2099-01-31"}

    def check_result(self, session, response, current):
        with patch.object(pr, "_credentials", side_effect=[session, current]), \
             patch.object(pr, "_account", return_value=response), \
             patch.object(pr.b.credentials, "remember_garlic_username") as write:
            result = pr.dashboard_probe()
            write.assert_not_called()
            return result

    def test_expiry_and_verified_name(self):
        self.assertEqual(self.check_result(self.session, (200, self.response), self.session),
                         ("active", "Priority active until 31/01/2099", "Example"))

    def test_first_check_without_stored_name(self):
        session = (*self.session[:2], "")
        self.assertEqual(self.check_result(session, (200, dict(username="Example", supporter=False)), session),
                         (*pr.INACTIVE, "Example"))

    def test_suppress_old_account(self):
        for changed in [None, ("other", "other", "Example"), (*self.session[:2], "Other")]:
            with self.subTest(current=changed):
                self.assertEqual(self.check_result(self.session, (200, self.response), changed),
                                 (*pr.UNAVAILABLE, ""))

    def test_suppress_failed_or_ambiguous_checks(self):
        for reply in [(403, {}), (503, {}), (200, {"user": self.response, "account": self.response}),
                      (200, dict(self.response, username="Someone else")), (None, None)]:
            self.assertEqual(self.check_result(self.session, reply, self.session), (*pr.UNAVAILABLE, ""))

    def test_private_request_and_cleanup(self):
        def fake(cmd, **kwargs):
            self.assertNotIn(self.session[0], str(cmd))
            self.assertIn(self.session[0].encode(), kwargs["input"])
            self.assertNotIn("-o", cmd)
            self.assertNotIn("-D", cmd)
            return SimpleNamespace(returncode=0, stdout=b"{}\n200")
        with patch.object(pr, "_curl", return_value="offline"), patch.object(pr.subprocess, "run", fake):
            self.assertEqual(pr._account(*self.session[:2]), (200, {}))

    def test_isolated_runtime(self):
        self.assertEqual(pr.b.SHUTTLE.resolve(), (pr.b.HERE.parent / "shuttle").resolve())
        self.assertEqual(pr.b.credentials.TARGET_NAME, "WhitesharkSaveManager/Garlic")

    def test_priority_rejects_foreign_or_developer_source(self):
        for source, developer in [("other-app", False), ("whiteshark-manager", True)]:
            state = dict(signedIn=True, stored=True, devKey=developer, credentialSource=source)
            with patch.object(pr.sh, "engine_listening", return_value=True), \
                 patch.object(pr.sh, "api", return_value={"garlic":state}), \
                 patch.object(pr.b.credentials, "load_garlic_credentials") as load:
                self.assertIsNone(pr._credentials())
                load.assert_not_called()

    def test_account_badge_checks_current_windows_identity(self):
        stored = dict(zip(("worker_key","install_id","username"), self.session))
        for current, expected in [(stored,True), (None,False), (dict(stored, username="Different"),False)]:
            with patch.object(pr.b.credentials,"load_garlic_credentials",side_effect=[stored,current]), patch.object(pr,"_account",return_value=(200,self.response)):
                name, verified, priority = pr.account_display_only()
                self.assertEqual(verified,expected)
                self.assertEqual(name,"Example" if expected else "")

    def test_no_windows_user_does_not_query_service(self):
        with patch.object(pr.b.credentials,"load_garlic_credentials",return_value={}), patch.object(pr,"_account") as request:
            self.assertEqual(pr.account_display_only(),("",False,pr.UNAVAILABLE))
            request.assert_not_called()
