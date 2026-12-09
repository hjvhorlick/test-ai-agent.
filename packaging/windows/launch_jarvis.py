"""Installer entry point: find bundled Playwright browsers, then start Jarvis."""
from __future__ import annotations

import os
import runpy
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
BROWSER_DIR = Path(sys.executable).resolve().parent / "ms-playwright"
if BROWSER_DIR.is_dir():
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(BROWSER_DIR))
os.chdir(APP_DIR)
sys.path.insert(0, str(APP_DIR))
runpy.run_path(str(APP_DIR / "main.py"), run_name="__main__")
