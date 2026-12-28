"""Exercise Windows smoke cleanup with an unrelated same-name process."""

import contextlib
import io
import os
import subprocess
import tempfile
import unittest
from itertools import count
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from scripts import smoke_sidecar_outside as smoke


@unittest.skipUnless(os.name == "nt", "Windows process inventory contract")
class TestWindowsSmokeOwnership(unittest.TestCase):
    def test_smoke_leaves_unrelated_sidecar_alone(self):
        self.run_smoke_with_fixture(forced=False)

    def test_smoke_fails_when_stdin_does_not_stop_sidecar(self):
        self.run_smoke_with_fixture(forced=True)

    def run_smoke_with_fixture(self, *, forced: bool) -> None:
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as root:
            source = Path(root) / "heretic-studio-backend.exe"
            source.write_bytes(b"fixture")
            work = Path(root) / "smoke"
            unrelated = Path(root) / "different-application" / source.name
            proc = Mock(pid=990)
            proc.poll.return_value = None

            def wait(*, timeout):
                if timeout == smoke.EXIT_TIMEOUT_SECONDS and forced:
                    raise subprocess.TimeoutExpired(str(source), timeout)
                proc.poll.return_value = 0
                return 0

            proc.wait.side_effect = wait

            def inventory(argv, **_kwargs):
                if argv[0] == "tasklist":
                    output = "" if forced else f'"{source.name}","991","Console","1","4 K"\n'
                else:
                    output = f'"ProcessId","ExecutablePath"\n"991","{unrelated}"\n'
                return subprocess.CompletedProcess(argv, 0, stdout=output, stderr="")

            with (
                patch.object(smoke, "resolve_sidecar", return_value=(source, "x86_64-pc-windows-msvc")),
                patch.object(smoke, "_outside_work", return_value=work),
                patch.object(smoke, "_write_trap"),
                patch.object(smoke, "_assert_python_is_trap"),
                patch.object(smoke, "_assert_no_system_python"),
                patch.object(smoke, "_free_port", return_value=18000),
                patch.object(smoke, "_status", side_effect=[200, 401, 200]),
                patch.object(smoke, "time", SimpleNamespace(monotonic=count().__next__, sleep=lambda _: None)),
                patch.object(smoke.subprocess, "Popen", return_value=proc),
                patch.object(smoke.subprocess, "run", side_effect=inventory),
                patch.object(smoke, "_kill_tree") as kill_tree,
                patch.object(smoke.os, "kill") as kill,
                patch.object(smoke.signal, "SIGKILL", 9, create=True),
                contextlib.redirect_stdout(io.StringIO()) as output,
                contextlib.redirect_stderr(io.StringIO()) as errors,
            ):
                exit_code = smoke.main()
                kill.assert_not_called()
                proc.stdin.close.assert_called_once_with()
                if forced:
                    self.assertEqual(exit_code, 1)
                    self.assertIn("did not exit after stdin closed", errors.getvalue())
                    self.assertNotIn("sidecar_smoke=ok", output.getvalue())
                    kill_tree.assert_called_once_with(proc.pid)
                else:
                    self.assertEqual(exit_code, 0)
                    self.assertIn("sidecar_smoke=ok", output.getvalue())
                    kill_tree.assert_not_called()
