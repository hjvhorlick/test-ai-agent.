"""Small, hardware-free lifecycle tests for Jarvis's Eidak bridge."""
from __future__ import annotations

import json
import tempfile
import textwrap
import unittest
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from plugins import gesture_control as bridge


class _Process:
    pid = 424242

    def poll(self):
        return None


class GestureControlBridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.old_state_dir = bridge._STATE_DIR
        bridge._STATE_DIR = Path(self.temp.name)
        self.addCleanup(setattr, bridge, "_STATE_DIR", self.old_state_dir)

    def test_builtin_gesture_service_is_always_available(self):
        from core.plugin_loader import discover_plugins
        import tempfile

        source = textwrap.dedent('''\
        PLUGIN = {
            "name": "gesture_control",
            "description": "Built-in hand gesture service.",
            "parameters": {"type": "OBJECT", "properties": {}},
            "always_on": True,
        }
        def run(parameters):
            return "gesture service ready"
        ''')
        with tempfile.TemporaryDirectory() as tmp:
            plugins_dir = Path(tmp) / "plugins"
            plugins_dir.mkdir()
            (plugins_dir / "always_on_demo.py").write_text(source, encoding="utf-8")
            with patch("core.plugin_loader.get_plugin_enabled", return_value=False):
                registry = discover_plugins(plugins_dir, set(), logger=lambda _msg: None)
                row = registry.list_for_ui()[0]
                self.assertTrue(row["builtin"])
                self.assertTrue(row["enabled"])
                self.assertEqual(registry.run("gesture_control", {}), "gesture service ready")
                self.assertEqual(registry.get_tool_declarations()[0]["name"], "gesture_control")

    def test_status_when_not_running(self):
        self.assertEqual(bridge.run({"action": "status"}), "Eidak gesture control is not running.")

    def test_rejects_unknown_action(self):
        self.assertIn("Choose start", bridge.run({"action": "launch"}))

    def test_start_records_worker_metadata(self):
        with patch.object(bridge.subprocess, "Popen", return_value=_Process()) as popen, \
             patch.object(bridge.time, "sleep"):
            result = bridge.run({"action": "start", "mode": "media"})
        self.assertIn("starting in media mode", result)
        state = json.loads((Path(self.temp.name) / "worker.json").read_text(encoding="utf-8"))
        self.assertEqual(state["pid"], 424242)
        self.assertEqual(state["mode"], "media")
        self.assertEqual(popen.call_args.kwargs["env"]["EIDAK_CONFIG_PATH"],
                         str(Path(self.temp.name) / "eidak.json"))

    def test_status_waits_for_camera_ready_marker(self):
        ready = Path(self.temp.name) / "ready"
        state_path = Path(self.temp.name) / "worker.json"
        state_path.write_text(json.dumps({"pid": 424242, "mode": "mouse", "worker": "eidak",
                                          "ready_file": str(ready)}), encoding="utf-8")
        with patch.object(bridge, "_worker_alive", return_value=True):
            self.assertIn("starting", bridge.run({"action": "status"}))
            ready.touch()
            self.assertIn("running in mouse mode", bridge.run({"action": "status"}))

    def test_integrated_worker_uses_hud_ui_and_stops_camera(self):
        import threading

        class FakeUI:
            def __init__(self):
                self.started = threading.Event()
                self.stopped = threading.Event()
                self.stop_callback = None
                self.frame = None

            def start_gesture_camera(self, stop_callback):
                self.stop_callback = stop_callback
                return True

            def show_gesture_camera_frame(self, frame):
                self.frame = frame

            def stop_gesture_camera(self):
                self.stopped.set()

        ui = FakeUI()

        def fake_worker(mode, worker_ui, state_path, stop_file, ready_file, stop_event):
            ui.started.set()
            ready_file.write_text("ready\n", encoding="utf-8")
            stop_event.wait(2)
            bridge._worker_finished(state_path, stop_file, ready_file)

        with patch.object(bridge, "_run_integrated_worker", side_effect=fake_worker):
            result = bridge.run({"action": "start", "mode": "mouse"}, player=ui)
            self.assertIn("inside the AI Agent interface", result)
            self.assertTrue(ui.started.wait(1))
            self.assertIn("running in mouse mode", bridge.run({"action": "status"}))
            self.assertIn("Stop requested", bridge.run({"action": "stop"}))
            self.assertTrue(ui.stopped.wait(1))
            worker = bridge._WORKER_THREAD
            if worker is not None:
                worker.join(1)
        self.assertTrue(ui.stopped.is_set())
        self.assertIsNotNone(ui.stop_callback)

    def test_stop_is_nonblocking_and_signals_worker(self):
        state_path = Path(self.temp.name) / "worker.json"
        state_path.write_text(json.dumps({"pid": 424242, "mode": "mouse", "worker": "eidak"}),
                              encoding="utf-8")
        with patch.object(bridge, "_worker_alive", return_value=True):
            result = bridge.run({"action": "stop"})
        self.assertIn("Stop requested", result)
        self.assertTrue((Path(self.temp.name) / "stop.request").is_file())


if __name__ == "__main__":
    unittest.main()
