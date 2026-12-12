import datetime as dt
import importlib.util
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

script = Path(__file__).with_name("web-push-window.py")
spec = importlib.util.spec_from_file_location("web_push_window", script)
window = importlib.util.module_from_spec(spec)
spec.loader.exec_module(window)


class WindowTests(unittest.TestCase):
    def baseline(self):
        return {
            window.ENABLED: "false", window.CLOSES: window.EPOCH, window.QUEUE: "true",
            window.PUBLIC: "false", window.REGISTER: "true", window.REVOKE: "true",
        }

    def test_open_close_and_reconcile_without_touching_other_settings(self):
        values = self.baseline()

        def read():
            return values.copy()

        def update(changes):
            values.update(changes)

        with patch.object(window, "settings", side_effect=read), patch.object(window, "update", side_effect=update):
            self.assertEqual("closed", window.operate("status"))
            self.assertEqual("open", window.operate("open", "OPEN-WEB-PUSH-WINDOW", 15))
            self.assertEqual("false", values[window.QUEUE])
            self.assertEqual("open", window.operate("status"))
            self.assertEqual("closed", window.operate("close", "CLOSE-WEB-PUSH-WINDOW"))
            self.assertEqual("true", values[window.QUEUE])
            self.assertEqual(window.EPOCH, values[window.CLOSES])

    def test_public_queue_stays_enabled_after_close(self):
        values = self.baseline() | {window.PUBLIC: "true", window.QUEUE: "false"}
        with patch.object(window, "settings", return_value=values), patch.object(window, "update") as update:
            self.assertEqual("closed", window.operate("close", "CLOSE-WEB-PUSH-WINDOW"))
            self.assertEqual("false", update.call_args.args[0][window.QUEUE])

    def test_expiry_and_confirmation_fail_closed(self):
        values = self.baseline()
        now = dt.datetime.now(dt.timezone.utc)
        values[window.ENABLED] = "true"
        values[window.CLOSES] = (now - dt.timedelta(seconds=1)).isoformat()
        self.assertFalse(window.is_open(values, now))
        with patch.object(window, "settings", return_value=values):
            with self.assertRaisesRegex(RuntimeError, "not reconciled"):
                window.operate("status")
        with patch.object(window, "settings", return_value=self.baseline()), patch.object(window, "update") as update:
            with self.assertRaises(ValueError):
                window.operate("open", "wrong", 15)
            with self.assertRaises(ValueError):
                window.operate("open", "OPEN-WEB-PUSH-WINDOW", 31)
            update.assert_not_called()

    def test_old_keys_block_operation(self):
        with patch.object(window, "az", return_value='[{"name":"AzureWebJobs.register-subscription.Disabled","value":"false"}]'):
            with self.assertRaisesRegex(RuntimeError, "migration"):
                window.settings()

    def test_cli_failure_does_not_expose_sensitive_output(self):
        failed = subprocess.CompletedProcess(args=[], returncode=1, stdout="sensitive-value", stderr="sensitive-value")
        with patch.object(window.subprocess, "run", return_value=failed):
            with self.assertRaises(RuntimeError) as error:
                window.az("list", "--output", "json")
        self.assertNotIn("sensitive-value", str(error.exception))

    def test_interrupted_open_can_be_closed_and_reconciled(self):
        values = self.baseline()
        values[window.ENABLED] = "true"
        values[window.CLOSES] = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=10)).isoformat()
        values[window.QUEUE] = "false"

        def update(changes):
            values.update(changes)

        with patch.object(window, "settings", side_effect=lambda: values.copy()), patch.object(window, "update", side_effect=update):
            self.assertEqual("closed", window.operate("close", "CLOSE-WEB-PUSH-WINDOW"))
            self.assertEqual("closed", window.operate("status"))


if __name__ == "__main__":
    unittest.main()
