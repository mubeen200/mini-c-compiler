"""Launcher works with installed packages and reports missing setup gracefully."""

import contextlib
import io
import unittest
from unittest.mock import patch

from mini_c.__main__ import main


class DashboardLauncherTests(unittest.TestCase):
    def test_missing_react_build_is_actionable(self):
        stream = io.StringIO()
        with patch("mini_c.dashboard_server.Path.is_file", return_value=False), contextlib.redirect_stderr(stream):
            self.assertEqual(main(["dashboard"]), 2)
        self.assertIn("npm run build --prefix frontend", stream.getvalue())
        self.assertNotIn("Traceback", stream.getvalue())

    def test_launch_uses_same_origin_react_server(self):
        with patch("mini_c.dashboard_server.serve_dashboard") as serve:
            self.assertEqual(main(["dashboard", "--port", "8502"]), 0)
        serve.assert_called_once_with("127.0.0.1", 8502, api_only=False)

    def test_api_only_is_forwarded(self):
        with patch("mini_c.dashboard_server.serve_dashboard") as serve:
            self.assertEqual(main(["dashboard", "--api-only"]), 0)
        serve.assert_called_once_with("127.0.0.1", 8501, api_only=True)

    def test_invalid_port_is_usage_error(self):
        for port in ("0", "65536"):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                main(["dashboard", "--port", port])
            self.assertEqual(error.exception.code, 2)

    def test_keyboard_interrupt_returns_cleanly(self):
        with patch("mini_c.dashboard_server.serve_dashboard", side_effect=KeyboardInterrupt):
            self.assertEqual(main(["dashboard"]), 0)
