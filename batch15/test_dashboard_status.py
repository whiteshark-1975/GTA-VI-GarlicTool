import importlib.machinery
import importlib.util
from pathlib import Path
import queue
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


def load_dashboard():
    path = Path(__file__).with_name("Batch15.pyw")
    loader = importlib.machinery.SourceFileLoader("dashboard_under_test", str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    # Leave all service and processing code unloaded.
    dependencies = {
        name: Mock() for name in (
            "batch", "connection", "handshake", "priority_status",
            "shuttle_control", "transfer_queue", "workflow",
        )
    }
    with patch.dict(sys.modules, dependencies):
        loader.exec_module(module)
    return module


dashboard = load_dashboard()


class DashboardStatusTests(unittest.TestCase):
    def setUp(self):
        self.window = dashboard.Window.__new__(dashboard.Window)
        self.window.root = Mock()
        self.window.garlic_login = Mock()
        self.window.transfer_priority = Mock()
        self.window.account_evidence = None
        self.window.account_check_current = False
        self.window.account_epoch = 0
        self.window.verified_username = ""
        self.window.priority_read_running = True
        self.window.priority_read_again = False
        self.window.priority_fail_count = 0
        self.window.setup_window = None
        self.window.console_observation = None
        self.window.pending_slot_picker = None

    def test_local_failure_is_not_a_sign_out(self):
        for state, available in [({}, False), ({"signedIn": False}, False),
                ({"signedIn": False, "error": "timeout"}, True),
                ({"signedIn": False, "stored": True}, True),
                ({"signedIn": False, "refused": True}, True),
                ({"signedIn": False, "signin": {"status":"waiting"}}, True)]:
            self.assertFalse(dashboard.confirmed_signed_out(state, available))

    def test_setup_retry_requires_verified_non_pending_sign_in_state(self):
        account={"signedIn":False,"stored":False,"refused":False}
        idle=dict(account,signin={"status":"idle"})
        failed=dict(account,signin={"status":"error","retryIn":None})
        self.assertTrue(dashboard.confirmed_signed_out(idle,True))
        self.assertFalse(dashboard.confirmed_signed_out(failed,True))
        self.assertTrue(dashboard.sign_in_allowed(failed,True,manual=True))
        for state in (dict(account,signin={"status":"error","retryIn":20}),
                      dict(account,signin={"status":"waiting"}),
                      dict(account,signin={"status":"cooling"}),
                      dict(failed,stored=True),dict(failed,error="timeout")):
            self.assertFalse(dashboard.sign_in_allowed(state,True,manual=True))

    def test_poll_does_not_restart_failed_automatic_sign_in(self):
        w=self.window
        w.events=queue.Queue()
        w.garlic_auto_sign_in_failed=True
        w.show_account_detail=Mock()
        w.start_garlic_login=Mock()
        w.start_home_pairing=Mock()
        w.dispatch_queue=Mock()
        for phase in ("error","idle"):
            account={"signedIn":False,"stored":False,"refused":False,"signin":{"status":phase}}
            w.events.put(("garlic_login_state",(account,True)))
            w.poll()
            self.assertTrue(w.setup_can_sign_in)
        w.start_garlic_login.assert_not_called()
        w.start_home_pairing.assert_not_called()

    def test_missing_runtime_explained(self):
        with patch.object(dashboard.connection.sh.C, "ENGINE_PYTHON", "absent-test-runtime.exe"):
            self.assertIn("runtime missing", dashboard.account_check_error())

    def test_poll_failure_is_passive(self):
        self.window.garlic_login_running=False
        self.window.events=queue.Queue()
        with patch.object(dashboard.connection.sh,"engine_listening",return_value=False), \
             patch.object(dashboard.threading,"Thread",side_effect=lambda target,daemon: SimpleNamespace(start=target)):
            self.window.read_garlic_login()
        kind,(state,available)=self.window.events.get_nowait()
        self.assertEqual(kind,"garlic_login_state")
        self.assertFalse(available)
        self.assertNotIn("signedIn",state)
        self.assertFalse(dashboard.confirmed_signed_out(state,available))

    def test_setup_refresh_deduplicates_an_account_check(self):
        w=self.window
        w.setup_idle=Mock(return_value=True)
        w.health_probe_running=w.garlic_login_running=w.garlic_login_reading=w.runtime_missing=False
        w.garlic_login_timer="scheduled"
        w.probe_garlic=Mock()
        w.schedule_transfer_status=Mock()
        def begin_read(*,passive):
            self.assertTrue(passive)
            w.garlic_login_reading=True
        w.read_garlic_login=Mock(side_effect=begin_read)
        w.refresh_setup_connection()
        w.refresh_setup_connection()
        w.root.after_cancel.assert_called_once_with("scheduled")
        w.probe_garlic.assert_called_once_with()
        w.read_garlic_login.assert_called_once_with(passive=True)

    def test_setup_actions_require_current_evidence(self):
        w=self.window
        w.setup_idle=Mock(return_value=True)
        w.setup_account_idle=Mock(return_value=True)
        w.start_garlic_login=Mock()
        w.start_home_pairing=Mock()
        w.setup_can_sign_in=False
        w.transfer_queue=SimpleNamespace(state="online")
        w.link=None
        w.setup_sign_in()
        w.setup_pair()
        w.start_garlic_login.assert_not_called()
        w.start_home_pairing.assert_not_called()
        w.setup_can_sign_in=True
        w.setup_sign_in()
        w.start_garlic_login.assert_called_once_with(manual=True)
        w.show_garlic_login({"signedIn":True,"username":"user","stored":True})
        for state in ("unknown","offline","saved","paired","online_unknown"):
            w.console_observation=SimpleNamespace(state=state)
            w.setup_pair()
        w.start_home_pairing.assert_not_called()
        w.console_observation=SimpleNamespace(state="needs_pairing")
        w.transfer_queue.state="offline"
        w.setup_pair()
        w.start_home_pairing.assert_not_called()
        w.transfer_queue.state="online"
        w.setup_pair()
        w.start_home_pairing.assert_called_once_with(retry=True)

    def test_saved_pairing_is_distinct_from_an_offline_console(self):
        state=SimpleNamespace(state="offline",saved=True)
        label,color=self.window.console_observation_label(state)
        self.assertEqual(label,"PS5 offline · Pairing saved")
        self.assertEqual(color,dashboard.STATUS_WARN)

    def test_saved_pairing_load_error_remains_saved_on_download(self):
        w=self.window
        w.source="console"
        message="Saved PS5 pairing could not be loaded. Wake your PS5, then retry."
        with patch.object(dashboard.connection,"ConsoleObservation",side_effect=lambda state,note,saved:
                          SimpleNamespace(state=state,note=note,saved=saved)):
            self.assertEqual(w.describe_download_result("error",message),message)
        self.assertIsNone(w.missing_pairing_source)
        self.assertTrue(w.console_observation.saved)
        w.pairing_running=w.setup_refreshing=False
        self.assertEqual(w.setup_pair_button_label(),"Pairing saved ✓")

    def test_setup_refresh_failure_preserves_verified_state(self):
        w=self.window
        w.events=queue.Queue()
        w.events.put(("setup_refresh",({"error":"timeout"},False,"console",None)))
        w.garlic_login_reading=True
        account={"signedIn":True,"username":"user","stored":True}
        w.show_garlic_login(account)
        w.verified_username="user"
        w.link=SimpleNamespace(paired=True)
        verified_link=w.link
        w.show_account_detail=Mock()
        w.refresh_pairing_status=Mock()
        w.refresh_console_instructions=Mock()
        w.dispatch_queue=Mock()
        w.start_garlic_login=Mock()
        w.start_home_pairing=Mock()
        w.poll()
        self.assertIs(w.link,verified_link)
        self.assertEqual(w.verified_username,"user")
        self.assertFalse(w.garlic_login_reading)
        w.setup_idle=Mock(return_value=True)
        w.setup_account_idle=Mock(return_value=True)
        w.transfer_queue=SimpleNamespace(state="online")
        w.console_observation=SimpleNamespace(state="needs_pairing")
        self.assertFalse(w.setup_can_pair())
        w.setup_pair()
        w.show_garlic_login(account)
        self.assertTrue(w.setup_can_pair())
        w.start_garlic_login.assert_not_called()
        w.start_home_pairing.assert_not_called()

    def test_missing_runtime_never_starts_handshake(self):
        self.window.runtime_missing = True
        self.window.handshake = Mock()
        self.window.run = Mock()
        for mode in dashboard.SHUTTLE_MODES:
            request = SimpleNamespace(mode=mode)
            self.window.submit(request)
            self.window.start_request(request)
        self.window.quick_action("download")
        self.window.handshake.start.assert_not_called()
        self.window.run.assert_not_called()

    def test_regular_mode_guards_developer_actions(self):
        w=self.window
        w.developer_mode=False
        w.show_moses()
        w.show_workspace()
        w.quick_action("keep")
        w.quick_action("send")
        self.assertFalse(hasattr(w,"view"))

    def test_donor_requires_developer_mode_and_selection(self):
        w=self.window
        w.single_origin=Mock()
        w.single_origin.get.return_value=dashboard.DONOR_SESSION
        w.developer_mode=False
        self.assertFalse(w.using_donor())
        w.developer_mode=True
        self.assertTrue(w.using_donor())
        w.single_origin.get.return_value=dashboard.LATEST_SESSION
        self.assertFalse(w.using_donor())

    def test_slow_badge_independent_of_engine(self):
        w=self.window
        w.badge_generation=4
        w.runtime_missing=False
        w.garlic_login_running=True
        w.show_account_detail=Mock()
        w.garlic_account_detail=Mock()
        w.apply_slow_badge(4,("Example",True,("active","Priority active")))
        self.assertIn("Signed in",self.account_text())
        self.assertIn("Example",self.account_text())
        self.assertTrue(w.garlic_login_running)
        w.expire_badge(4)
        self.assertIn("Example",self.account_text())
        w.apply_slow_badge(4,("Different",True,("inactive","Inactive")))
        self.assertNotIn("Different",self.account_text())

    def test_slow_badge_does_not_override_completed_login(self):
        w=self.window
        w.badge_generation=2
        w.garlic_login_running=True
        w.expire_badge(2)
        self.assertIn("delayed",self.account_text())
        w.garlic_login_running=False
        w.show_garlic_login({"refused":True})
        w.apply_slow_badge(2,("Old",True,("active","Active")))
        self.assertIn("refused",self.account_text())

    def test_badge_survives_local_gap_but_not_account_change(self):
        w=self.window
        w.runtime_missing=False
        for change in ({"refused":True},{"signedIn":False},{"signedIn":True,"username":"Other"}):
            w.show_account_badge(("Example",True,("active","Priority active")))
            w.show_garlic_login({},available=False)
            self.assertIn("Recently verified",self.account_text())
            self.assertIn("Example",self.account_text())
            w.show_garlic_login(change)
            self.assertNotIn("Example",self.account_text())

    def test_badge_expiry_after_missing_status(self):
        w=self.window
        w.runtime_missing=False
        w.show_account_badge(("Example",True,("active","Priority active")))
        with patch.object(dashboard,"monotonic",return_value=w.recent_badge[1]+1):
            w.show_garlic_login({},available=False)
        self.assertNotIn("Example",self.account_text())

    def test_download_precheck_is_not_a_receipt_wait(self):
        w=self.window
        w.runtime_missing=False
        for field in ("handshake","transfer_line","transfer_cancel_note","home_info","home_progress","run",
                      "download_from","download_from_box"):
            setattr(w,field,Mock())
        w.start_request(SimpleNamespace(mode="quick-download"))
        w.handshake.reset.assert_called_once()
        w.handshake.start.assert_not_called()
        w.busy=True
        w.mode="quick-download"
        w.engine_active=w.transfer_cancel_running=False
        w.show_transfer_snapshot({"active":False,"line":"Shuttle idle"})
        self.assertIn("Download requested",w.transfer_line.configure.call_args.kwargs["text"])
        self.assertFalse(w.console_power_prompt)
        w.show_transfer_snapshot({"active":True,"line":"Console","need_power":True})
        self.assertTrue(w.console_power_prompt)
        w.show_transfer_snapshot({"active":True,"line":"Reading"})
        self.assertFalse(w.console_power_prompt)

    def test_refreshed_profile_is_submitted_only_by_continue(self):
        w=self.window
        w.refresh_console_instructions=Mock()
        w.busy=True
        w.mode="quick-download"
        w.refresh_download_profile_controls=Mock()
        w.download_from=Mock()
        w.download_from_box=Mock()
        w.download_switch=Mock()
        w.home_info=Mock()
        w.download_from.get.return_value="Player"
        profile={"id":"00000001","title":"game","name":"Player"}
        picker=Mock()
        w.show_download_accounts([profile],picker,True)
        w.root.after_idle.assert_called_once_with(w.open_profile_list,picker)
        w.download_from.get.return_value=""
        w.open_profile_list(picker)
        w.download_from_box.event_generate.assert_called_once_with("<Down>")
        w.download_from.get.return_value="Player"
        w.download_from.set.assert_called_once_with("")
        w.download_switch.set.assert_called_once_with(True)
        picker.confirm.assert_not_called()
        self.assertIn("Saved profile unavailable",w.home_info.configure.call_args.kwargs["text"])
        w.choose_download_from()
        picker.confirm.assert_called_once_with(profile)
        self.assertIsNone(w.download_picker)
        w.open_profile_list(picker)
        w.download_from_box.event_generate.assert_called_once_with("<Down>")

    def test_duplicate_profile_labels_are_distinct_and_stable(self):
        profiles=[{"id":"00000001","name":"Player"},{"id":"00000002","name":"Player"},
                  {"id":"00000003","name":"Player (1)"}]
        labels=self.window.label_download_accounts(profiles)
        self.assertEqual(len(labels),3)
        self.assertEqual(labels["Player (1)"],profiles[2])
        self.assertEqual(labels,self.window.label_download_accounts(list(reversed(profiles))))

    def test_console_instruction_changes_with_operation(self):
        w=self.window
        w.console_state=Mock()
        w.console_instruction=Mock()
        w.source=w.checked_source="console"
        w.link=SimpleNamespace(paired=True)
        w.missing_pairing_source=w.pairing_unavailable_source=None
        w.console_pair_prompt=w.console_power_prompt=w.console_download_stopped=False
        w.pairing_running=w.busy=False
        w.refresh_console_instructions()
        self.assertEqual(w.console_state.configure.call_args.kwargs["text"],"Paired")

        with patch.object(dashboard.connection,"PAIR_WAIT","Open Data Transfer"):
            w.pairing_running=w.console_pair_prompt=True
            w.refresh_console_instructions()
        self.assertEqual(w.console_instruction.configure.call_args.kwargs["text"],"Open Data Transfer")

        w.pairing_running=w.console_pair_prompt=False
        w.busy=True
        w.mode="quick-download"
        w.refresh_console_instructions()
        self.assertEqual(w.console_state.configure.call_args.kwargs["text"],"Downloading")
        w.console_power_prompt=True
        w.refresh_console_instructions()
        self.assertIn("Briefly press",w.console_instruction.configure.call_args.kwargs["text"])
        w.console_power_prompt=w.busy=False
        w.console_download_stopped=True
        w.refresh_console_instructions()
        self.assertEqual(w.console_state.configure.call_args.kwargs["text"],"Download stopped")

    def test_busy_does_not_erase_current_pairing(self):
        w=self.window
        w.monitoring=False
        w.busy=True
        w.mode="quick-download"
        w.link=SimpleNamespace(paired=True)
        w.source=w.checked_source="console"
        w.pairing_status=Mock()
        w.refresh_pairing_status()
        self.assertIn("Paired", w.pairing_status.configure.call_args.kwargs["text"])

    def test_idle_close_cancels_queue_and_destroys_window(self):
        w=self.window
        w.busy=w.engine_active=w.transfer_cancel_running=False
        w.transfer_queue=Mock()
        w.close()
        w.transfer_queue.cancel.assert_called_once()
        w.root.destroy.assert_called_once()

    def test_active_job_prevents_silent_shutdown(self):
        w=self.window
        w.busy=w.transfer_cancel_running=False
        w.engine_active=True
        with patch.object(dashboard.messagebox,"showwarning") as warn:
            w.close()
            warn.assert_called_once()
        w.root.destroy.assert_not_called()

    def test_missing_pairing_on_home_is_separate_from_account(self):
        w=self.window
        w.busy=w.monitoring=False
        w.source=w.checked_source="console"
        w.link=SimpleNamespace(paired=True)
        w.pairing_unavailable_source=None
        w.pairing_status=Mock()
        w.show_garlic_login({"signedIn":True})
        msg=w.describe_download_result("error","No matching Shuttle pairing. Choose Pair PS5.")
        self.assertNotIn("Choose",msg)
        w.refresh_pairing_status()
        self.assertIn("Pairing needed",w.pairing_status.configure.call_args.kwargs["text"])
        self.assertIn("Signed in",self.account_text())
        w.source="other"
        w.refresh_pairing_status()
        self.assertNotIn("Pairing needed",w.pairing_status.configure.call_args.kwargs["text"])
        w.describe_download_result("done","Finished")
        self.assertIsNone(w.missing_pairing_source)

    def account_text(self):
        return self.window.garlic_login.configure.call_args.kwargs["text"]

    def priority_text(self):
        return self.window.transfer_priority.configure.call_args.kwargs["text"]

    def test_account_distinguishes_refused_unavailable_signed_out_and_unknown(self):
        for data, available, expected in (
            ({"signedIn": True, "refused": True}, True, "Sign-in refused"),
            ({"signedIn": False}, False, "Unavailable"),
            ({"signedIn": False}, True, "Signed out"),
            ({}, True, "Unknown"),
            ({"signedIn": False, "signin": {"status": "waiting"}}, True, "Checking…"),
        ):
            with self.subTest(expected=expected):
                self.window.show_garlic_login(data, available=available)
                self.assertEqual(self.account_text(), "Garlic account · " + expected)

    def test_upload_file_preview_keeps_known_metadata_and_missing_size_separate(self):
        w=self.window
        w.single_destination=Mock()
        w.single_destination.get.return_value="Manual save 14"
        w.single_slots={"Manual save 14":"SARC0013"}
        w.single_slot_details={"SARC0013":{"title":"Coffee Break"}}
        w.single_source=Mock(name="source")
        w.single_source.name="SARC0001"
        w.single_source.stat.side_effect=OSError("unavailable")
        w.single_current_title=Mock()
        w.single_current_saved=Mock()
        w.single_replacement_name=Mock()
        w.single_replacement_size=Mock()
        w.refresh_single_file_preview()
        w.single_current_title.configure.assert_called_once_with(text="Coffee Break")
        w.single_current_saved.configure.assert_called_once_with(text="SARC0013 · Save date unavailable")
        w.single_replacement_name.configure.assert_called_once_with(text="SARC0001")
        w.single_replacement_size.configure.assert_called_once_with(text="File size unavailable")
        w.single_source.stat.side_effect=None
        w.single_source.stat.return_value=SimpleNamespace(st_size=2*1048576)
        w.refresh_single_file_preview()
        self.assertEqual(w.single_replacement_size.configure.call_args.kwargs["text"],"2.00 MiB")

    def test_upload_session_date_uses_local_stamp(self):
        self.assertEqual(self.window.single_session_date_text("20261222-110830"),"22 Dec 2026, 11:08")
        self.assertEqual(self.window.single_session_date_text("invalid"),"Date unavailable")

    def test_priority_result_can_add_only_a_verified_nonconflicting_username(self):
        self.window.show_garlic_login({"signedIn": True, "username": "SampleUser"})
        self.assertEqual(self.account_text(), "Garlic account · Signed in")
        epoch = self.window.account_epoch
        self.window.show_priority_status(epoch, ("inactive", "Priority inactive", "SampleUser"))
        self.assertEqual(self.account_text(), "Garlic account · Signed in · SampleUser")
        self.assertEqual(self.priority_text(), "Priority inactive")
        self.window.show_priority_status(epoch, ("active", "Priority active", "DifferentUser"))
        self.assertEqual(self.account_text(), "Garlic account · Signed in")
        self.assertEqual(self.priority_text(), "Priority unavailable")

    def test_old_priority_result_cannot_restore_account_identity_after_loss(self):
        signed_in = {"signedIn": True}
        self.window.show_garlic_login(signed_in)
        epoch = self.window.account_epoch
        result = ("active", "Priority active", "SampleUser")
        self.window.show_priority_status(epoch, result)
        self.window.show_garlic_login({"signedIn": False}, available=True)
        self.window.show_priority_status(epoch, result)
        self.assertEqual(self.account_text(), "Garlic account · Signed out")
        self.assertEqual(self.priority_text(), "Priority · Unavailable")
        self.window.show_garlic_login(signed_in)
        self.window.show_priority_status(epoch, result)
        self.assertEqual(self.account_text(), "Garlic account · Signed in")
        self.assertEqual(self.priority_text(), "Priority · Unknown")

    def test_pairing_observations_only_apply_to_current_source(self):
        self.window.monitoring = False
        self.window.busy = False
        self.window.mode = ""
        self.window.source = "current"
        self.window.pairing_status = Mock()
        cases = (
            (None, None, None, "Unknown"),
            (SimpleNamespace(paired=True), "other", None, "Unknown"),
            (SimpleNamespace(paired=True), "current", None, "Paired"),
            (SimpleNamespace(paired=False), "current", None, "Pairing needed"),
            (None, "current", "current", "Unavailable"),
            (None, "other", "other", "Unknown"),
        )
        for link, source, failure, expected in cases:
            with self.subTest(expected=expected):
                self.window.link = link
                self.window.checked_source = source
                self.window.pairing_unavailable_source = failure
                self.window.refresh_pairing_status()
                self.window.pairing_status.configure.assert_called_with(
                    text="PS5 pairing · " + expected,
                    foreground=unittest.mock.ANY,
                )

    def test_service_event_updates_service_independently_of_account(self):
        self.window.events = queue.Queue()
        self.window.events.put(("garlic_health", ("offline", "Service timed out")))
        self.window.transfer_queue = SimpleNamespace(
            state="offline", detail="Service timed out", report=Mock(),
        )
        self.window.health_probe_again = False
        self.window.garlic_label = Mock()
        self.window.garlic_light = Mock()
        self.window.light_dot = 1
        self.window.garlic_detail = Mock()
        self.window.refresh = Mock()
        self.window.dispatch_queue = Mock()
        self.window.show_garlic_login({"signedIn": True})
        self.window.poll()
        self.assertEqual(self.account_text(), "Garlic account · Signed in")
        self.window.garlic_label.configure.assert_called_with(
            text="Garlic service · Unavailable",
            foreground=dashboard.STATUS_BAD,
        )


class AutomaticSlotPickerTests(unittest.TestCase):
    stamp="20261222-123456"
    scope=("0123456789AB","game","00000001","0100000000000000")

    def setUp(self):
        w=self.window=dashboard.Window.__new__(dashboard.Window)
        w.root=Mock()
        w.root.grab_current.return_value=None
        w.view="home"
        w.summary={}
        w.summary_pending=True
        w.home_summary_epoch=8
        w.pending_slot_picker=(self.stamp,self.scope)
        w.transfer_epoch=4
        w.transfer_status_epoch=None
        w.transfer_cancel_running=False
        w.engine_active=True
        w.transfer_queue=SimpleNamespace(pending=None)
        w.slot_dialog=None
        w.busy=w.monitoring=False
        w.setup_window=None
        w.events=queue.Queue()
        w.home_details={}
        for field in ("refresh","dispatch_queue","update_slot_summary","schedule_transfer_status"):
            setattr(w,field,Mock())
        w.show_transfer_snapshot=lambda status: setattr(w,"engine_active",status["active"])
        def display():
            w.slot_dialog=Mock()
            w.slot_dialog_offer=w.slot_offer_identity()
            w.consume_slot_picker_offer()
        w.show_slot_picker=Mock(side_effect=display)

    def summary_event(self,stamp=None,*,epoch=None):
        stamp=stamp or self.stamp
        self.window.events.put(("home_summary",(epoch if epoch is not None else self.window.home_summary_epoch,{
            "session_stamp":stamp,"session_scope":self.scope,"session_selection":"selection",
            "available_slots":[dashboard.AUTOSAVE],
        })))

    def status_event(self,active=False,*,epoch=None,line="Shuttle idle"):
        self.window.events.put(("transfer_snapshot",(epoch if epoch is not None else self.window.transfer_epoch,
                                                    {"active":active,"line":line})))

    def test_summary_before_idle_opens_once_only_after_idle(self):
        w=self.window
        self.summary_event()
        w.poll()
        w.show_slot_picker.assert_not_called()
        self.status_event()
        w.poll()
        w.show_slot_picker.assert_called_once_with()
        w.poll()
        w.show_slot_picker.assert_called_once_with()

    def test_idle_before_summary_opens_when_matching_summary_arrives(self):
        w=self.window
        self.status_event()
        w.poll()
        w.show_slot_picker.assert_not_called()
        self.summary_event()
        w.poll()
        w.show_slot_picker.assert_called_once_with()

    def test_manual_open_and_close_consumes_delayed_auto_offer(self):
        w=self.window
        self.summary_event()
        w.poll()
        w.engine_active=False
        w.show_slot_picker()
        w.close_slot_picker(save=False)
        w.show_slot_picker.reset_mock()
        self.status_event()
        self.summary_event()
        w.poll()
        w.show_slot_picker.assert_not_called()
        self.assertIsNone(w.pending_slot_picker)

    def test_old_summary_and_old_or_unavailable_monitor_status_cannot_open(self):
        w=self.window
        self.summary_event(epoch=7)
        self.status_event(epoch=3)
        w.poll()
        w.show_slot_picker.assert_not_called()
        self.assertTrue(w.summary_pending)
        self.summary_event()
        self.status_event(line="Shuttle status unavailable · check history")
        w.poll()
        w.show_slot_picker.assert_not_called()
        self.status_event()
        w.poll()
        w.show_slot_picker.assert_called_once_with()

    def test_different_download_cancels_the_pending_offer(self):
        w=self.window
        self.summary_event(stamp="20261222-140000")
        self.status_event()
        w.poll()
        self.assertIsNone(w.pending_slot_picker)
        w.show_slot_picker.assert_not_called()

    def test_completion_captures_only_the_new_inbox_for_confirmed_profile(self):
        previous=SimpleNamespace(name="20261222-100000")
        downloaded=SimpleNamespace(name=self.stamp)
        fake_quick=SimpleNamespace(_inbox=Mock(side_effect=[previous,downloaded]),
                                   _inbox_profile=Mock(return_value=(self.scope,"owner",None)))
        def finish(progress,_):
            progress(("download_selected",{"id":self.scope[2],"name":"owner"},True))
            return "Finished."
        request=SimpleNamespace(mode="quick-download",run=finish)
        with patch.dict(sys.modules,{"quick":fake_quick}):
            result=self.window.track_completed_inbox(request,Mock(),None,None)
        self.assertEqual(result.identity,(self.stamp,self.scope))
        fake_quick._inbox.side_effect=[downloaded,downloaded]
        with patch.dict(sys.modules,{"quick":fake_quick}):
            result=self.window.track_completed_inbox(request,Mock(),None,None)
        self.assertIsNone(result.identity)


if __name__ == "__main__":
    unittest.main()
