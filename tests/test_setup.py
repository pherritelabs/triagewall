"""Guided setup boundaries. Compose config needs the plugin but no daemon."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import setup


class SetupTests(unittest.TestCase):
    def test_offline_demo_needs_no_docker(self):
        with patch("builtins.input", return_value="3"), patch("subprocess.run") as run, \
                patch("webbrowser.open") as browser:
            setup.install(True)
            run.assert_not_called()
            browser.assert_called_once_with((setup.ROOT / "demo/index.html").as_uri())

    def test_remote_docker_environment_is_rejected_before_connecting(self):
        with patch.dict(os.environ, {"DOCKER_HOST": "ssh://remote"}), patch("subprocess.run") as run:
            with self.assertRaises(setup.SetupError):
                setup.check_docker()
            run.assert_not_called()

    def test_rejects_credentials_paths_and_container_loopback(self):
        for host in ("http://localhost:11434", "http://127.0.0.1", "file:///x",
                     "http://user:pass@sensor", "https://sensor/secret", "http://host?token=x"):
            with self.subTest(host=host), self.assertRaises(ValueError):
                setup.endpoint(host)
        self.assertEqual(setup.endpoint("http://host.docker.internal:11434/"),
                         "http://host.docker.internal:11434")

    def test_model_check_requires_installed_tag(self):
        tags = {"models": [{"name": "tiny:latest"}, {"name": "other:q5"}]}
        self.assertTrue(setup.has_model(tags, "tiny"))
        self.assertTrue(setup.has_model(tags, "other:q5"))
        self.assertFalse(setup.has_model(tags, "other"))
        self.assertFalse(setup.has_model({}, "tiny"))

    def test_live_mount_must_be_a_dedicated_directory_with_regular_eve(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with self.assertRaises(ValueError):
                setup.sensor_dir(folder)
            (root / "eve.json").symlink_to(__file__)
            with self.assertRaises(ValueError):
                setup.sensor_dir(folder)
            (root / "eve.json").unlink()
            (root / "eve.json").touch()
            self.assertEqual(setup.sensor_dir(folder), root.resolve())

    def test_existing_directory_is_never_reused(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(setup, "ROOT", Path(folder)):
            saved = Path(folder) / ".triagewall/demo"
            saved.mkdir(parents=True)
            with self.assertRaisesRegex(setup.SetupError, "already"):
                setup.destination("demo")

    def test_declining_preview_does_not_start_or_save(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(setup, "ROOT", Path(folder)), \
                patch.object(setup, "check_docker"), patch.object(setup, "check_project"), \
                patch.object(setup, "free_port", return_value=8084), \
                patch("builtins.input", return_value=""), patch("subprocess.run") as run:
            setup.install(False)
            run.assert_not_called()
            self.assertEqual(list(Path(folder).iterdir()), [])

    @unittest.skipUnless(shutil.which("docker"), "Docker CLI unavailable")
    def test_rendered_projects_isolate_inputs_and_ignore_shell_overrides(self):
        if subprocess.run(["docker", "compose", "version"], capture_output=True).returncode:
            self.skipTest("Compose plugin unavailable")
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {
            "MODE": "local", "HOST_DATA_DIR": "/old", "HOST_EVE_DIR": "/old",
            "TRIAGEWALL_API_KEYS": "private", "COMPOSE_PROJECT_NAME": "other",
        }):
            base = Path(folder)
            for mode in ("demo", "live"):
                data = base / mode / "data"
                sensor = base / "sensor logs" if mode == "live" else None
                config = setup.render(mode, data, sensor, 8912, "http://model:11434", "tiny", "10.0.0.0/8")
                parsed = json.loads(subprocess.check_output(
                    ["docker", "compose", "--env-file", os.devnull, "-p", config["name"],
                     "-f", "-", "config", "--format", "json"], input=json.dumps(config), text=True))
                self.assertEqual(config["name"], "triagewall-guided-" + mode)
                if hasattr(os, "getuid"):
                    for service in parsed["services"].values():
                        self.assertEqual(service["user"], f"{os.getuid()}:{os.getgid()}")
                dashboard = parsed["services"]["dashboard"]
                self.assertEqual(dashboard["ports"][0]["host_ip"], "127.0.0.1")
                self.assertEqual(str(dashboard["ports"][0]["published"]), "8912")
                self.assertEqual(dashboard["environment"]["MODE"], "")
                # Only bundled synthetic alerts may show reasoning in demo mode.
                self.assertEqual(dashboard["environment"].get("TRIAGEWALL_DEMO_SHOW_REASONING"),
                                 "true" if mode == "demo" else None)
                self.assertNotIn("private", json.dumps(parsed))
                ingest = parsed["services"]["ingest"]
                self.assertEqual(ingest["environment"]["DEMO_MODE"], str(mode == "demo").lower())
                mounts = {m["target"]: m for m in ingest["volumes"]}
                self.assertEqual(mounts["/var/lib/triagewall"]["source"], str(data))
                if sensor:
                    self.assertEqual(mounts["/var/log/suricata"]["source"], str(sensor))
                    self.assertTrue(mounts["/var/log/suricata"]["read_only"])
                    self.assertFalse(mounts["/var/log/suricata"]["bind"]["create_host_path"])
                else:
                    self.assertNotIn("/var/log/suricata", mounts)

class SavedProjectTests(unittest.TestCase):
    def test_management_is_limited_to_an_existing_guided_project(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(setup, "ROOT", Path(folder)), \
                patch.object(setup, "check_docker"), patch.object(setup, "docker") as docker:
            with self.assertRaises(setup.SetupError):
                setup.manage("demo", "status")
            docker.assert_not_called()
            path = setup.ROOT / ".triagewall/demo/compose.json"
            path.parent.mkdir(parents=True)
            path.write_text("{}")
            for action, command in (("start", ["up", "-d"]), ("stop", ["down"]),
                                    ("status", ["ps", "-a"]), ("logs", ["logs", "--tail=30"])):
                setup.manage("demo", action)
                docker.assert_called_with("compose", "--env-file", os.devnull, "-p",
                                          "triagewall-guided-demo", "-f", str(path), *command, stream=True)

    def test_management_refuses_linked_configuration(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(setup, "ROOT", Path(folder)), \
                patch.object(setup, "check_docker"), patch.object(setup, "docker") as docker:
            path = setup.ROOT / ".triagewall/live/compose.json"
            path.parent.mkdir(parents=True)
            path.symlink_to(__file__)
            with self.assertRaises(setup.SetupError):
                setup.manage("live", "start")
            docker.assert_not_called()
