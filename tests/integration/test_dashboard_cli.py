"""Launcher works with installed packages and reports missing setup gracefully."""

import contextlib
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from mini_c.__main__ import main


class DashboardLauncherTests(unittest.TestCase):
    def test_missing_ui_extra_is_actionable(self):
        stream = io.StringIO()
        with patch("mini_c.__main__.importlib.util.find_spec", return_value=None), contextlib.redirect_stderr(stream):
            self.assertEqual(main(["dashboard"]), 2)
        self.assertIn(".[ui]", stream.getvalue())
        self.assertNotIn("Traceback", stream.getvalue())

    def test_launch_uses_current_interpreter_and_package_app(self):
        with patch("mini_c.__main__.importlib.util.find_spec", return_value=object()), patch(
            "mini_c.__main__.subprocess.run"
        ) as run:
            run.return_value.returncode = 0
            self.assertEqual(main(["dashboard", "--port", "8502"]), 0)
        args = run.call_args.args[0]
        self.assertEqual(args[:4], [sys.executable, "-m", "streamlit", "run"])
        self.assertTrue(Path(args[4]).is_file())
        self.assertEqual(args[args.index("--server.address")+1], "127.0.0.1")
        self.assertEqual(args[args.index("--server.port")+1], "8502")
        self.assertFalse(run.call_args.kwargs.get("shell", False))

    def test_invalid_port_is_usage_error(self):
        for port in ("0", "65536"):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                main(["dashboard", "--port", port])
            self.assertEqual(error.exception.code, 2)

    def test_keyboard_interrupt_returns_cleanly(self):
        with patch("mini_c.__main__.importlib.util.find_spec", return_value=object()), patch(
            "mini_c.__main__.subprocess.run", side_effect=KeyboardInterrupt
        ):
            self.assertEqual(main(["dashboard"]), 0)
