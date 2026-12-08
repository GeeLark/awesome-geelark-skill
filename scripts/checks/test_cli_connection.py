"""Offline transport-contract tests; never contact or operate a real phone."""

import importlib.util
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "cli_connection", Path(__file__).resolve().parents[1] / "runtime" / "cli_connection.py"
)
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)

PHONE = "selected-phone"
SERIAL = "192.0.2.1:12345"
SECRET = "test-secret-never-output"


def envelope(data=None, code=0):
    return json.dumps({"code": code, "data": data, "msg": SECRET})


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.which = patch.object(bridge.shutil, "which", side_effect=lambda name: "/bin/" + name)
        self.which.start()
        self.addCleanup(self.which.stop)

    def test_business_failure_with_zero_exit(self):
        with patch.object(bridge, "_run", return_value=envelope(code=401)):
            with self.assertRaisesRegex(bridge.ConnectionError, "code=401") as ctx:
                bridge.cli_json(["auth", "status"])
        self.assertNotIn(SECRET, str(ctx.exception))

    def test_partial_failure(self):
        for data in ({"failAmount": 1}, {"failDetails": [{"msg": SECRET}]},
                     {"items": [{"id": PHONE, "code": 49001, "pwd": SECRET}]}):
            with self.subTest(data_type=list(data)), patch.object(
                bridge, "_run", return_value=envelope(data)
            ):
                with self.assertRaises(bridge.ConnectionError) as ctx:
                    bridge.cli_json(["phone", "adb", "get-info", "--ids", PHONE])
                self.assertNotIn(SECRET, str(ctx.exception))

    def test_requires_exact_phone(self):
        for rows in ([{"id": "other", "code": 0}], [{"id": PHONE}, {"id": PHONE}]):
            with self.assertRaises(bridge.ConnectionError):
                bridge._one_phone({"items": rows}, PHONE, "items")

    def test_timeout_does_not_expose_argv_or_output(self):
        error = subprocess.TimeoutExpired(["adb", "glogin", SECRET], 1, output=SECRET)
        with patch.object(bridge.subprocess, "run", side_effect=error):
            with self.assertRaises(bridge.ConnectionError) as ctx:
                bridge._run(["adb", "glogin", SECRET])
        self.assertNotIn(SECRET, str(ctx.exception))
        self.assertTrue(ctx.exception.__suppress_context__)

    def test_invalid_json_is_redacted(self):
        with patch.object(bridge, "_run", return_value=SECRET):
            with self.assertRaises(bridge.ConnectionError) as ctx:
                bridge.cli_json(["auth", "status"])
        self.assertNotIn(SECRET, str(ctx.exception))

    def fixture(self, shell_reply="geelark_cli_bridge_ready", refresh=False):
        responses = [envelope({"successDetails": [{"id": PHONE, "status": 0}]})]
        if refresh:
            responses.append(envelope({}))
        responses.extend([
            envelope({"items": [{"id": PHONE, "code": 0, "ip": "192.0.2.1",
                                  "port": "12345", "pwd": SECRET}]}),
            "connected to " + SERIAL, "", "device\n", shell_reply,
        ])
        return responses

    def test_connect_targets_exact_device_and_returns_no_secret(self):
        with patch.object(bridge, "_run", side_effect=self.fixture()) as run:
            result = bridge.connect_phone(PHONE)
        self.assertEqual(result["adb_target"], SERIAL)
        self.assertTrue(result["connected"])
        self.assertNotIn(SECRET, json.dumps(result))
        calls = [call.args[0] for call in run.call_args_list]
        self.assertEqual(calls[3][:5], ["/bin/adb", "-s", SERIAL, "shell", "-T"])
        self.assertNotIn(SECRET, repr(calls))
        self.assertEqual(run.call_args_list[3].kwargs["private_input"], SECRET + "\n")
        self.assertIn('glogin "$code"', calls[3][-1])
        self.assertFalse(any("set-status" in call or "start" in call or "stop" in call
                             for call in calls))

    def test_stdout_omits_device_details(self):
        from io import StringIO
        with (patch("sys.argv", ["bridge", "connect", PHONE]),
              patch("sys.stdout", new_callable=StringIO) as stream,
              patch.object(bridge, "_run", side_effect=self.fixture())):
            self.assertEqual(bridge.main(), 0)
            self.assertEqual(json.loads(stream.getvalue()), {"connected": True, "backend": "geelark-cli"})

    def test_multiline_code_rejected_before_transport(self):
        replies = self.fixture()[:2]
        replies[1] = replies[1].replace(SECRET, SECRET + "\\nextra")
        with patch.object(bridge, "_run", side_effect=replies) as run:
            with self.assertRaises(bridge.ConnectionError):
                bridge.connect_phone(PHONE)
            self.assertEqual(run.call_count, 2)

    def test_private_input_is_not_in_process_arguments(self):
        with patch.object(bridge.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "")) as proc:
            bridge._run(["adb", "shell", "-T"], private_input=SECRET)
            self.assertNotIn(SECRET, repr(proc.call_args.args))
            self.assertEqual(proc.call_args.kwargs["input"], SECRET)

    def test_refresh_is_explicit_and_once(self):
        with (patch.object(bridge, "_run", side_effect=self.fixture(refresh=True)) as run,
              patch.object(bridge.time, "sleep") as sleep):
            bridge.connect_phone(PHONE, refresh_adb=True)
        calls = [call.args[0] for call in run.call_args_list]
        self.assertEqual(sum("set-status" in call for call in calls), 1)
        sleep.assert_called_once_with(3)

    def test_transport_ready_does_not_imply_authenticated(self):
        with patch.object(bridge, "_run", side_effect=self.fixture(shell_reply="denied")):
            with self.assertRaisesRegex(bridge.ConnectionError, "shell probe"):
                bridge.connect_phone(PHONE)

    def test_stopped_phone_not_started_implicitly(self):
        with patch.object(bridge, "_run", return_value=envelope(
            {"successDetails": [{"id": PHONE, "status": 2}]}
        )) as run:
            with self.assertRaisesRegex(bridge.ConnectionError, "not confirmed running"):
                bridge.connect_phone(PHONE)
        self.assertEqual(run.call_count, 1)

    def test_starting_phone_is_polled_without_restarting(self):
        replies = [envelope({"successDetails": [{"id": PHONE, "status": 1}]})]
        replies.extend(self.fixture())
        with (patch.object(bridge, "_run", side_effect=replies) as run,
              patch.object(bridge.time, "sleep") as sleep):
            result = bridge.connect_phone(PHONE)
        self.assertTrue(result["connected"])
        self.assertEqual(sleep.call_count, 1)
        self.assertFalse(any("start" in c.args[0] for c in run.call_args_list))

    def test_starting_phone_timeout_is_bounded(self):
        with patch.object(bridge, "_run", return_value=envelope(
            {"successDetails": [{"id": PHONE, "status": 1}]}
        )) as run:
            with self.assertRaisesRegex(bridge.ConnectionError, "readiness wait timed out"):
                bridge.connect_phone(PHONE, wait_ready=0)
        self.assertEqual(run.call_count, 1)

    def test_glogin_failure_identifies_stage_without_secret(self):
        replies = self.fixture()[:3] + [bridge.ConnectionError("Command failed")]
        with patch.object(bridge, "_run", side_effect=replies):
            with self.assertRaisesRegex(bridge.ConnectionError, "glogin failed.*refresh-adb") as ctx:
                bridge.connect_phone(PHONE)
        self.assertNotIn(SECRET, str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
