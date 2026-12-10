"""AI Agent lifecycle bridge for the vendored Eidak hand-gesture controller."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import threading
from pathlib import Path

from core.paths import app_dir

PLUGIN = {
    "name": "gesture_control",
    "description": (
        "Built-in AI Agent hand-gesture control. It starts automatically in mouse "
        "mode when the app runtime is ready, shows camera frames as the dimmed "
        "backdrop behind the AI Agent interface, and keeps a visible gesture status/stop "
        "control on the main screen. The user can stop or restart it there; stop "
        "immediately when asked. Mouse mode moves and clicks the system pointer."
    ),
    "always_on": True,
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "enum": ["start", "stop", "status"],
                "description": "Start, stop, or report the gesture-control worker.",
            },
            "mode": {
                "type": "STRING",
                "enum": ["mouse", "media"],
                "description": "Optional starting mode, used only with start.",
            },
        },
        "required": ["action"],
    },
    "behavior": "NON_BLOCKING",
    "tier": "extra",
    "brief": "Built-in gesture control; auto-starts with the app and has an on-screen stop control.",
}

_ROOT = Path(__file__).resolve().parents[1]
_ENGINE = _ROOT / "plugins" / "_eidak" / "hand_gesture_control.py"
_STATE_DIR = Path(app_dir()) / "config" / "gesture_control"
_UI_LOCK = threading.Lock()
_UI = None
_WORKER_THREAD = None
_WORKER_STOP = None


def _paths() -> tuple[Path, Path, Path]:
    _STATE_DIR.mkdir(parents=True, exist_ok=True)
    return _STATE_DIR / "worker.json", _STATE_DIR / "stop.request", _STATE_DIR / "worker.log"


def _read_state() -> dict:
    state_path, _, _ = _paths()
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _worker_alive(state: dict) -> bool:
    try:
        pid = int(state.get("pid", 0))
        if pid <= 0:
            return False
        import psutil
        process = psutil.Process(pid)
        command = " ".join(process.cmdline()).casefold()
        identity = str(state.get("worker", "")).casefold()
        return process.is_running() and identity and identity in command
    except Exception:
        return False


def _worker_command(mode: str, stop_file: Path, ready_file: Path) -> tuple[list[str], Path]:
    if not _ENGINE.is_file():
        raise RuntimeError(f"Eidak engine is missing: {_ENGINE}")
    # The Windows installer ships a private Python runtime plus this source, so
    # the worker uses the exact same bundled dependency set as AI Agent.
    return [sys.executable, str(_ENGINE), "--mode", mode, "--stop-file", str(stop_file),
            "--ready-file", str(ready_file), "--parent-pid", str(os.getpid())], _ENGINE


def _worker_finished(state_path: Path, stop_file: Path, ready_file: Path) -> None:
    state_path.unlink(missing_ok=True)
    stop_file.unlink(missing_ok=True)
    ready_file.unlink(missing_ok=True)
    with _UI_LOCK:
        ui = _UI
        globals()["_WORKER_THREAD"] = None
        globals()["_WORKER_STOP"] = None
    if ui is not None:
        try:
            ui.stop_gesture_camera()
        except Exception:
            pass


def _run_integrated_worker(mode: str, ui, state_path: Path, stop_file: Path,
                           ready_file: Path, stop_event: threading.Event) -> None:
    try:
        engine_dir = str(_ENGINE.parent)
        if engine_dir not in sys.path:
            sys.path.insert(0, engine_dir)
        os.environ["EIDAK_CONFIG_PATH"] = str(_STATE_DIR / "eidak.json")
        os.environ["EIDAK_LOG_PATH"] = str(_STATE_DIR / "eidak.log")
        import hand_gesture_control as engine
        cfg = engine.load_config()
        cfg["mode"] = mode
        cfg.update({
            "_stop_event": stop_event,
            "_frame_callback": ui.show_gesture_camera_frame,
            "_ready_callback": lambda: ready_file.write_text("ready\n", encoding="utf-8"),
            "_show_window": False,
            "_control_hint": "GESTURE CONTROL ACTIVE  ·  click the top-right stop control",
        })
        result = engine.run(cfg)
        if result and not stop_event.is_set():
            ui.write_log("SYS: Hand-gesture camera could not start. Check Windows camera privacy permission and config/gesture_control/eidak.log.")
    except Exception as exc:
        try:
            ui.write_log(f"SYS: Hand-gesture startup failed: {exc}. See config/gesture_control/eidak.log.")
        except Exception:
            pass
        try:
            with (_STATE_DIR / "eidak.log").open("a", encoding="utf-8") as log:
                import traceback
                log.write(traceback.format_exc() + "\n")
        except OSError:
            pass
    finally:
        _worker_finished(state_path, stop_file, ready_file)


def run(parameters: dict, player=None, session_memory=None) -> str:
    action = str(parameters.get("action", "status")).strip().lower()
    mode = str(parameters.get("mode", "mouse")).strip().lower()
    if action not in {"start", "stop", "status"}:
        return "Choose start, stop, or status for gesture control."
    if mode not in {"mouse", "media"}:
        return "Gesture mode must be mouse or media."

    try:
        state_path, stop_file, log_file = _paths()
        state = _read_state()
        alive = _worker_alive(state)
        ui = player if player is not None and hasattr(player, "start_gesture_camera") else None
        with _UI_LOCK:
            integrated_alive = bool(_WORKER_THREAD and _WORKER_THREAD.is_alive())
        alive = alive or (state.get("worker") == "integrated" and integrated_alive)

        if action == "status":
            if alive:
                if stop_file.exists():
                    return "Eidak gesture control is stopping and releasing the webcam."
                if Path(state.get("ready_file", "")).is_file():
                    return f"Eidak gesture control is running in {state.get('mode', 'mouse')} mode."
                return "Eidak gesture control is starting and checking the camera."
            return "Eidak gesture control is not running."

        if action == "start":
            if alive:
                if Path(state.get("ready_file", "")).is_file():
                    return (f"Eidak gesture control is already running in {state.get('mode', 'mouse')} mode. "
                            "Stop it first to change modes.")
                return "Eidak gesture control is already starting; ask for status shortly."
            stop_file.unlink(missing_ok=True)
            ready_file = _STATE_DIR / "ready"
            ready_file.unlink(missing_ok=True)
            if ui is not None and all(hasattr(ui, name) for name in
                                      ("start_gesture_camera", "show_gesture_camera_frame",
                                       "stop_gesture_camera")):
                stop_event = threading.Event()
                if not ui.start_gesture_camera(stop_event.set):
                    ui.stop_gesture_camera()
                    return "Could not start gesture control: AI Agent camera stream is still shutting down. Try again shortly."
                state_path.write_text(json.dumps({
                    "mode": mode, "worker": "integrated", "ready_file": str(ready_file),
                    "started": time.time(),
                }, indent=2), encoding="utf-8")
                worker_thread = threading.Thread(
                    target=_run_integrated_worker,
                    args=(mode, ui, state_path, stop_file, ready_file, stop_event),
                    daemon=True, name="eidak-gesture-control",
                )
                with _UI_LOCK:
                    globals()["_UI"] = ui
                    globals()["_WORKER_THREAD"] = worker_thread
                    globals()["_WORKER_STOP"] = stop_event
                worker_thread.start()
                return (f"Eidak gesture control is starting in {mode} mode inside the AI Agent interface. "
                        "The webcam backdrop will appear as soon as the camera is ready; use the "
                        "top-right stop control or ask me to stop.")
            command, worker = _worker_command(mode, stop_file, ready_file)
            env = os.environ.copy()
            env["EIDAK_CONFIG_PATH"] = str(_STATE_DIR / "eidak.json")
            env["EIDAK_LOG_PATH"] = str(_STATE_DIR / "eidak.log")
            flags = 0
            if os.name == "nt":
                flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            with log_file.open("ab") as output:
                process = subprocess.Popen(
                    command, cwd=str(worker.parent), env=env,
                    stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                    creationflags=flags,
                )
            state = {
                "pid": process.pid, "mode": mode, "worker": str(worker),
                "ready_file": str(ready_file), "started": time.time(),
            }
            state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
            time.sleep(0.35)
            if process.poll() is not None:
                state_path.unlink(missing_ok=True)
                tail = ""
                for diagnostic in (log_file, _STATE_DIR / "eidak.log"):
                    try:
                        tail = "\n".join(
                            diagnostic.read_text(encoding="utf-8", errors="replace").splitlines()[-8:]
                        )
                        if tail:
                            break
                    except OSError:
                        continue
                return "Eidak could not start. For a source install, install its optional hand-tracking " \
                       "dependency with `pip install mediapipe==0.10.21`, then verify camera/desktop " \
                       "permissions." + (f" Worker log: {tail}" if tail else "")
            if ready_file.is_file():
                return (f"Eidak gesture control is running in {mode} mode. Its camera/HUD window is open; "
                        "use Q/Ctrl+Alt+Q or ask me to stop it to exit.")
            return (f"Eidak gesture control is starting in {mode} mode and checking the webcam. "
                    "Ask for status to confirm when its camera/HUD window is ready.")

        if not alive:
            with _UI_LOCK:
                stop_event = _WORKER_STOP
                worker_thread = _WORKER_THREAD
            if worker_thread is not None and worker_thread.is_alive() and stop_event is not None:
                stop_event.set()
                return "Stop requested. The AI Agent interface is closing gesture control and releasing the webcam."
            state_path.unlink(missing_ok=True)
            stop_file.unlink(missing_ok=True)
            return "Eidak gesture control was already stopped."
        with _UI_LOCK:
            stop_event = _WORKER_STOP
        if stop_event is not None:
            stop_event.set()
            return "Stop requested. The AI Agent interface is closing gesture control and releasing the webcam."
        stop_file.write_text("stop\n", encoding="utf-8")
        return "Stop requested. Eidak is releasing the webcam; ask for status to confirm."
    except Exception as exc:
        return f"Could not control Eidak gesture control: {exc}"
