"""Account status checks with a simulated local service."""
import unittest
from unittest.mock import patch

import connection


class AccountRefreshTests(unittest.TestCase):
    def setUp(self):
        listening = patch.object(connection.sh, "engine_listening", return_value=True)
        listening.start()
        self.addCleanup(listening.stop)
        api = patch.object(connection.sh, "api")
        self.api = api.start()
        self.addCleanup(api.stop)

    def test_incomplete_status_never_starts_authorization(self):
        for state in (None, {}, {"garlic": {}}, {"garlic": {"signedIn": False, "error": "timeout"}}):
            with self.subTest(state=state):
                self.api.reset_mock()
                self.api.return_value = state
                with self.assertRaises(connection.b.Blocked):
                    connection.ensure_garlic(lambda _: None)
                self.api.assert_called_once_with("GET", "/api/state")

    def test_existing_approval_is_reused(self):
        for status in ("starting", "waiting", "cooling"):
            with self.subTest(status=status):
                self.api.reset_mock()
                ready = {"garlic": {"signedIn": True}}
                self.api.side_effect = [
                    {"garlic": {"signedIn": False, "signin": {"status": status}}}, ready
                ]
                self.assertEqual(connection.ensure_garlic(lambda _: None), ready)
                self.assertEqual([c.args[0] for c in self.api.call_args_list], ["GET", "GET"])

    def test_failed_authorization_only_restarts_on_manual_request_after_cooldown(self):
        state={"garlic":{"signedIn":False,"stored":False,"signin":{"status":"error","retryIn":None}}}
        self.api.return_value=state
        with self.assertRaises(connection.b.Blocked):
            connection.ensure_garlic(lambda _: None)
        self.api.assert_called_once_with("GET","/api/state")

        self.api.reset_mock()
        state["garlic"]["signin"]["retryIn"]=10
        with self.assertRaises(connection.b.Blocked):
            connection.ensure_garlic(lambda _: None,retry=True)
        self.api.assert_called_once_with("GET","/api/state")

        self.api.reset_mock()
        state["garlic"]["signin"]["retryIn"]=None
        ready={"garlic":{"signedIn":True}}
        self.api.side_effect=[state,{},ready]
        self.assertEqual(connection.ensure_garlic(lambda _: None,retry=True),ready)
        self.assertEqual([c.args[0] for c in self.api.call_args_list],["GET","POST","GET"])
