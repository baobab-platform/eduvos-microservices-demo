"""Local HTTP and allowlist tests for the optional controller, without Docker."""
import http.client
import importlib.util
import json
from pathlib import Path
import tempfile
from threading import Thread
import unittest
from unittest.mock import Mock, patch

SPEC = importlib.util.spec_from_file_location("lab", Path(__file__).resolve().parents[1] / "scripts" / "lab.py")
lab = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(lab)


class ControllerTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.controller = lab.Lab(Path(temporary.name) / "recovery")
        self.server = lab.ThreadingHTTPServer(("127.0.0.1", 0), lab.Handler)
        self.server.lab = self.controller
        self.addCleanup(self.server.server_close)
        self.port = self.server.server_port
        self.host = f"127.0.0.1:{self.port}"
        self.origin = "http://" + self.host
        self.enterContext(patch.multiple(lab, HOST=self.host, ORIGIN=self.origin))
        worker = Thread(target=self.server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(self.server.shutdown)

    def send(self, payload, *, origin=None, token=None, host=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {"Host": host or self.host, "Content-Type": "application/json"}
        if origin is not None:
            headers["Origin"] = origin
        if token is not None:
            headers["X-TradeLab-Token"] = token
        try:
            connection.request("POST", "/lab/action", json.dumps(payload), headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def test_host_origin_csrf_and_authorization(self):
        payload = {"action": "stop-inventory"}
        token = self.controller.token
        with patch.object(self.controller, "run") as run:
            self.assertEqual(self.send(payload, origin=self.origin)[0], 401)
            self.assertEqual(self.send(payload, origin=self.origin, token="wrong")[0], 401)
            self.assertEqual(self.send(payload, token=token)[0], 403)
            self.assertEqual(self.send(payload, origin="http://evil.invalid", token=token)[0], 403)
            self.assertEqual(self.send(payload, origin=self.origin, token=token, host="evil.invalid")[0], 403)
            run.assert_not_called()

    def test_rejects_arbitrary_commands_parameters_and_invalid_delay(self):
        invalid = [
            [], {"action": ["stop-inventory"]}, {"action": "stop-inventory;whoami"},
            {"action": "stop-inventory", "service": "orders"},
            {"action": "set-delay", "project": "elsewhere", "seconds": 1.5},
            {"action": "set-delay", "seconds": "1.5"}, {"action": "set-delay", "seconds": 9},
            {"action": "set-delay", "seconds": 0.42}, {"action": "set-delay", "seconds": True},
        ]
        with patch.object(self.controller, "run") as run:
            for value in invalid:
                with self.subTest(value=value):
                    self.assertEqual(self.send(value, origin=self.origin, token=self.controller.token)[0], 400)
            run.assert_not_called()

    def test_serialized_operations_and_recovery_marker(self):
        payload = {"action": "stop-inventory"}
        with self.controller.lock:
            self.assertEqual(self.send(payload, origin=self.origin, token=self.controller.token)[0], 409)
        with patch.object(self.controller, "run") as run, patch.object(self.controller, "status") as status:
            status.return_value = {"services":{"inventory":{"state":"exited"}}, "response_delay":0}
            self.assertEqual(self.send(payload, origin=self.origin, token=self.controller.token)[0], 200)
            run.assert_called_once_with(["stop", "inventory"])
            self.assertTrue(self.controller.state.is_file())
            status.return_value = {"services":{"inventory":{"state":"running"}}, "response_delay":0}
            self.assertEqual(self.send({"action":"restore-defaults"}, origin=self.origin, token=self.controller.token)[0], 200)
            self.assertFalse(self.controller.state.exists())

    @patch.object(lab.subprocess, "run")
    def test_command_prefix_environment_and_no_shell(self, runner):
        runner.return_value = Mock(returncode=0, stdout="")
        with patch.dict(lab.os.environ, {"COMPOSE_PROJECT_NAME":"wrong", "DOCKER_HOST":"tcp://wrong"}):
            self.controller.run(["stop", "inventory"])
        args, kwargs = runner.call_args
        self.assertEqual(args[0][:4], ["docker","compose","--project-name",lab.PROJECT])
        self.assertEqual(args[0][-2:], ["stop","inventory"])
        self.assertNotIn("DOCKER_HOST", kwargs["env"])
        self.assertNotIn("COMPOSE_PROJECT_NAME", kwargs["env"])
        self.assertFalse(kwargs.get("shell", False))


if __name__ == "__main__":
    unittest.main()
