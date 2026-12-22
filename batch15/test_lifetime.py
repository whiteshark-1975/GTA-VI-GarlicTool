import contextlib
from pathlib import Path
import queue
import subprocess
import sys
import threading
import unittest


MODULE_DIR = Path(__file__).resolve().parent
SLEEP = "import time; time.sleep(60)"
CHILD = f"""
import subprocess, sys, time
grandchild = subprocess.Popen([sys.executable, "-B", "-c", {SLEEP!r}])
print(grandchild.pid, flush=True)
time.sleep(60)
"""
OWNER = f"""
import subprocess, sys
from lifetime import bind_process_lifetime
bind_process_lifetime()
bind_process_lifetime()
child = subprocess.Popen([sys.executable, "-B", "-c", {CHILD!r}], stdout=subprocess.PIPE, text=True)
print(child.pid, child.stdout.readline().strip(), flush=True)
sys.stdin.read(1)
"""


@unittest.skipUnless(sys.platform == "win32", "Windows Job Objects")
class ProcessLifetimeTests(unittest.TestCase):
    def test_owner_exit_ends_only_its_descendants(self):
        import _winapi

        for force_exit in (False, True):
            with self.subTest(force_exit=force_exit), contextlib.ExitStack() as cleanup:
                sibling = self.start_process(SLEEP, cleanup)
                owner = self.start_process(OWNER, cleanup, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
                ready = queue.Queue()
                threading.Thread(target=lambda: ready.put(owner.stdout.readline()), daemon=True).start()
                line = ready.get(timeout=10)
                self.assertRegex(line, r"^\d+ \d+\s*$")

                handles = []
                for pid in map(int, line.split()):
                    handle = _winapi.OpenProcess(_winapi.SYNCHRONIZE, False, pid)
                    cleanup.callback(_winapi.CloseHandle, handle)
                    self.assertEqual(_winapi.WaitForSingleObject(handle, 0), _winapi.WAIT_TIMEOUT)
                    handles.append(handle)

                if force_exit:
                    owner.kill()
                    owner.wait(timeout=10)
                else:
                    owner.stdin.write("x")
                    owner.stdin.flush()
                    self.assertEqual(owner.wait(timeout=10), 0)
                for handle in handles:
                    self.assertEqual(
                        _winapi.WaitForSingleObject(handle, 5000),
                        _winapi.WAIT_OBJECT_0,
                    )
                self.assertIsNone(sibling.poll())

    def start_process(self, code, cleanup, **kwargs):
        process = subprocess.Popen(
            [sys.executable, "-B", "-c", code],
            cwd=MODULE_DIR,
            text=True,
            stderr=subprocess.STDOUT if kwargs.get("stdout") else subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
            **kwargs,
        )
        cleanup.enter_context(process)

        def finish():
            if process.poll() is None:
                process.kill()
            process.wait(timeout=10)

        cleanup.callback(finish)
        return process


if __name__ == "__main__":
    unittest.main()
