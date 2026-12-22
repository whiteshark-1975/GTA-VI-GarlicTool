"""Local workbench initialization only. No console or service access."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import quick


class LocalWorkspaceTests(unittest.TestCase):
    def test_first_start_and_lock_release(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/"batch15"/"private"
            with patch.object(quick, "ROOT", root):
                noop = quick._action(lambda progress: "ok")
                self.assertEqual(noop(None), "ok")
                self.assertTrue((root/"quick.lock").is_file())
                self.assertEqual(noop(None), "ok")

    def test_invalid_workspace_is_not_overwritten(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/"private"
            root.write_text("existing")
            with patch.object(quick, "ROOT", root):
                with self.assertRaisesRegex(quick.b.Blocked, "local workspace"):
                    quick._action(lambda progress: self.fail())(None)
            self.assertEqual(root.read_text(), "existing")

    def test_first_and_existing_sessions(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)/"sessions"
            self.assertEqual(quick._session_names(folder), set())
            (folder/"example").mkdir(parents=True)
            self.assertEqual(quick._session_names(folder), {"example"})

    def test_permission_error_is_not_an_empty_history(self):
        with patch.object(Path, "iterdir", side_effect=PermissionError()):
            with self.assertRaises(PermissionError):
                quick._session_names(Path("unreadable"))

    def test_sanitized_exit_messages(self):
        for reason,expected in [
            ("API GET /private?token=SECRET HTTP 503: SECRET", "HTTP 503"),
            ("engine not reachable at SECRET", "unreachable"),
            ("engine did not become ready; see SECRET", "timed out"),
            ("REFUSED SECRET", "declined"),
            ("SECRET", "without a recognized reason"),
        ]:
            label = quick.action_error(SystemExit(reason))
            self.assertIn(expected, label)
            self.assertNotIn("SECRET",label)

    def test_action_preserves_category_without_disclosing_body(self):
        def fake_action(progress):
            raise SystemExit("API GET /example HTTP 403: SECRET")
        with TemporaryDirectory() as tmp, patch.object(quick, "ROOT", Path(tmp)):
            with self.assertRaisesRegex(quick.b.Blocked, "HTTP 403") as exc:
                quick._action(fake_action)(None)
            self.assertNotIn("SECRET",str(exc.exception))
