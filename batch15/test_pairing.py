"""Offline pairing-logic regressions. Never contact a PS5 or start a transfer."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import connection
import batch as b


def status(paired=False, saved=False, issue=""):
    return connection.Status("FFFFFFFF", paired, saved, issue)


class ConsoleObservationTests(unittest.TestCase):
    console_id="ABCDEF012345"
    host="10.0.0.2"
    firmware="FFFFFFFF"

    def selected(self,**changes):
        return {"console":{"hostId":self.console_id,"firmware":self.firmware,"host":self.host,**changes},
                "paired":True}

    def test_recorded_pairing_rejects_stale_console_firmware_and_address(self):
        with patch.object(b,"CONSOLE",self.console_id):
            for change in ({"hostId":"000000000001"},{"firmware":"AAAAAAAA"},{"host":"10.0.0.3"}):
                with self.subTest(change=change), patch.object(connection.sh,"api",return_value=self.selected(**change)):
                    result=connection.recorded_pairing(self.firmware,lambda *args:status(paired=True),host=self.host)
                    self.assertIsNone(result)
            with patch.object(connection.sh,"api",return_value=self.selected()):
                self.assertTrue(connection.recorded_pairing(self.firmware,lambda *args:status(paired=True),host=self.host))

    def test_passive_observation_reports_firmware_change_without_side_effects(self):
        with patch.object(connection,"discover_console",return_value=(self.console_id,self.firmware,self.host)), \
             patch.object(connection,"saved_pairings",return_value={"AAAAAAAA"}), \
             patch.object(b,"remember_console") as remember, patch.object(connection.sh,"api") as api:
            result=connection.observe_console(self.selected(firmware="AAAAAAAA"))
            self.assertEqual(result.state,"needs_pairing")
            self.assertIn("firmware changed",result.note)
            api.assert_not_called()
            remember.assert_not_called()

    def test_passive_discovery_does_not_save_console(self):
        routes=[self.selected()["console"]]
        with patch.object(connection.sh.C,"CONSOLE_ID",self.console_id), \
             patch.object(connection,"discover_routes",return_value=routes), \
             patch.object(b,"remember_console") as remember:
            self.assertEqual(connection.discover_console(),(self.console_id,self.firmware,self.host))
            remember.assert_not_called()

    def test_offline_saved_and_live_paired_are_distinct(self):
        with patch.object(connection,"discover_console",side_effect=connection.ConsoleOffline("Wake the PS5.")), \
             patch.object(connection,"saved_pairings",return_value={self.firmware}):
            offline=connection.observe_console(self.selected())
        self.assertEqual(offline,connection.ConsoleObservation("offline","Wake the PS5.",True))
        with patch.object(connection,"discover_console",return_value=(self.console_id,self.firmware,self.host)), \
             patch.object(connection,"saved_pairings",return_value={self.firmware}):
            self.assertEqual(connection.observe_console(self.selected()).state,"paired")
            self.assertEqual(connection.observe_console({}).state,"saved")

    def test_discovered_console_without_shuttle_state_is_not_confirmed(self):
        with patch.object(connection,"discover_console",return_value=(self.console_id,self.firmware,self.host)), \
             patch.object(connection,"saved_pairings",return_value=set()):
            for state in (None,{"garlic":{"signedIn":True}},self.selected(host="10.0.0.3")):
                self.assertEqual(connection.observe_console(state).state,"online_unknown")
            state=self.selected()
            state["paired"]=False
            self.assertEqual(connection.observe_console(state).state,"needs_pairing")


class PairingLogicTests(unittest.TestCase):
    def setUp(self):
        self.progress = []
        recorded = patch.object(connection, "recorded_pairing", return_value=None)
        recorded.start()
        self.addCleanup(recorded.stop)

    def note(self, message):
        self.progress.append(message)

    def test_check_does_not_start_pairing(self):
        with patch.object(connection, "ensure_garlic"), \
             patch.object(connection, "live", return_value=("FFFFFFFF", "10.0.0.2")), \
             patch.object(connection, "select", return_value={"paired": False}), \
             patch.object(connection, "status", return_value=status()), \
             patch.object(connection.sh, "api") as api:
            result = connection.check("session", self.note)
        self.assertFalse(result.paired)
        api.assert_not_called()

    def test_download_reuses_saved_pairing_before_pairing_again(self):
        states = [status(saved=True), status(paired=True)]
        with patch.object(connection, "ensure_garlic"), \
             patch.object(connection, "live", return_value=("FFFFFFFF", "10.0.0.2")), \
             patch.object(connection, "select", side_effect=[{"readyToUpload": False}, {"paired": True}]) as select, \
             patch.object(connection, "download_status", side_effect=states), \
             patch.object(connection.sh, "api") as api:
            result = connection.require_download_ready(self.note)
        self.assertTrue(result.paired)
        select.assert_any_call("FFFFFFFF", "10.0.0.2", True)
        api.assert_not_called()

    def test_startup_inspect_does_not_start_pairing(self):
        with patch.object(connection, "ensure_garlic"), \
             patch.object(connection, "live", return_value=("FFFFFFFF", "10.0.0.2")), \
             patch.object(connection, "select", return_value={"paired": True}), \
             patch.object(connection, "download_status", return_value=status(paired=True)), \
             patch.object(connection.sh, "api") as api:
            result = connection.inspect_pairing(self.note)
        self.assertTrue(result.paired)
        api.assert_not_called()

    def test_download_starts_pairing_when_this_install_has_none(self):
        jobs = [
            {"job": {"id": 7}},
            {"job": {"kind": "pair", "id": 7, "status": "running", "stage": "pair_waiting_console"}},
            {"job": {"kind": "pair", "id": 7, "status": "done"}},
        ]
        with patch.object(connection, "ensure_garlic"), \
             patch.object(connection, "live", return_value=("FFFFFFFF", "10.0.0.2")), \
             patch.object(connection, "select", return_value={"paired": False, "readyToUpload": False}), \
             patch.object(connection, "download_status", side_effect=[status(), status(), status(paired=True), status(paired=True)]), \
             patch.object(connection, "recorded_pairing", side_effect=[None, None, status(paired=True)]), \
             patch.object(connection.sh, "api", side_effect=jobs) as api, \
             patch.object(connection.time, "sleep"), \
             patch.object(connection.time, "monotonic", side_effect=[0, 1, 2, 3]):
            result = connection.require_download_ready(self.note)
        self.assertTrue(result.paired)
        self.assertEqual(api.call_args_list[0].args, ("POST", "/api/pair", {}))
        self.assertTrue(any("Data Transfer" in message for message in self.progress))

    def test_download_does_not_pair_when_the_transfer_service_is_down(self):
        with patch.object(connection, "ensure_garlic"), \
             patch.object(connection, "live", return_value=("FFFFFFFF", "10.0.0.2")), \
             patch.object(connection, "select", return_value={"paired": False}), \
             patch.object(connection, "download_status", return_value=status(issue="Transfer service unavailable. Check again later.")), \
             patch.object(connection.sh, "api") as api:
            with self.assertRaises(b.Blocked) as raised:
                connection.require_download_ready(self.note)
        self.assertIn("Transfer service unavailable", str(raised.exception))
        api.assert_not_called()

    def test_send_ready_pairs_the_detected_console_when_needed(self):
        jobs = [
            {"job": {"id": 3}},
            {"job": {"kind": "pair", "id": 3, "status": "done"}},
        ]
        with patch.object(connection, "ensure_garlic"), \
             patch.object(connection, "live", return_value=("FFFFFFFF", "10.0.0.2")), \
             patch.object(connection, "select", return_value={"paired": False}), \
             patch.object(connection, "status", side_effect=[status(), status(paired=True)]), \
             patch.object(connection, "recorded_pairing", side_effect=[None, status(paired=True)]), \
             patch.object(connection.sh, "api", side_effect=jobs) as api, \
             patch.object(connection.time, "monotonic", side_effect=[0, 1]):
            result = connection.require_ready(Path("session"), self.note)
        self.assertTrue(result.ready)
        self.assertEqual(api.call_args_list[0].args[:2], ("POST", "/api/pair"))

    def test_failed_saved_pairing_is_kept_without_starting_a_new_pairing(self):
        with patch.object(connection, "ensure_garlic"), \
             patch.object(connection, "live", return_value=("FFFFFFFF", "10.0.0.2")), \
             patch.object(connection, "select", return_value={"paired": False, "readyToUpload": False}), \
             patch.object(connection, "download_status", side_effect=[status(saved=True), status()]), \
             patch.object(connection.sh, "api") as api:
            result = connection.prepare_pairing(self.note)
        self.assertFalse(result.paired)
        self.assertTrue(result.saved)
        self.assertEqual(result.issue,connection.SAVED_PAIRING_UNAVAILABLE)
        self.assertNotIn(connection.PAIR_WAIT,self.progress)
        api.assert_not_called()

    def test_saved_pairing_load_exception_leaves_saved_state(self):
        state={"paired": False, "readyToUpload": False}
        with patch.object(connection,"select",side_effect=[state,b.Blocked("Console changed.")]), \
             patch.object(connection,"wait_pair") as wait:
            result=connection.ensure_pairing("FFFFFFFF","10.0.0.2",self.note,lambda *_:status(saved=True))
        self.assertTrue(result.saved)
        self.assertFalse(result.ready)
        wait.assert_not_called()

    def test_completed_pairing_is_kept_when_shuttle_job_changes(self):
        jobs = [
            {"job": {"id": 9}},
            {"paired": False, "job": {"kind": "pair", "id": 9, "status": "running", "stage": "pair_waiting_console"}},
            {"paired": True, "job": {"kind": "download", "id": 10, "status": "running", "stage": "need_power"}},
        ]
        with patch.object(connection, "recorded_pairing", side_effect=[None, status(paired=True)]), \
             patch.object(connection.sh, "api", side_effect=jobs), \
             patch.object(connection, "download_status", side_effect=[status(), status(), status(paired=True)]), \
             patch.object(connection.time, "sleep"), \
             patch.object(connection.time, "monotonic", side_effect=[0, 1, 2, 3]):
            result = connection.wait_pair("FFFFFFFF", "10.0.0.2", self.note, connection.download_status)
        self.assertTrue(result.paired)


if __name__ == "__main__":
    unittest.main()
