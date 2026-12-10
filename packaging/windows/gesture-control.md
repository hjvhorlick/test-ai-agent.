# One-package Windows installer

`build_installer.bat` stages the complete AI Agent application, a private CPython
3.11 x64 runtime, every package in the Windows `requirements.txt` (including
MediaPipe and the matching OpenCV contrib wheel), and Playwright's Chromium and
Firefox browser engines. Inno Setup then produces one user-facing
`dist\\AIAgentSetup.exe`. The person installing AI Agent does not install Python,
pip packages, MediaPipe, OpenCV, or Eidak separately. The build machine needs
Python 3.11 x64 and Inno Setup 6; the build downloads package wheels and browser
engines before making the installer. Since it contains browser engines and
computer-vision dependencies, the installer will be substantially larger than
a source-only app download.

The hand-gesture controller is a built-in part of the AI Agent screen, using
Eidak's bundled engine and the same private Python runtime. It starts
automatically when the assistant runtime is ready, in mouse mode. Its processed
camera frames appear as a dimmed live backdrop **behind the AI Agent interface**;
no separate Eidak window is opened and frames are processed locally. A persistent
gesture status/start/stop control stays visible at the top-right of the main HUD.
The normal AI Agent camera preview is stopped before gesture capture starts, so
the two camera streams do not compete. Configuration and diagnostics are kept
under `config\\gesture_control\\` in the per-user app data folder.

The control remains available in **Controls** as well. It is marked **BUILT IN**
in **Plugins** and cannot be disabled there; use the always-visible HUD control
to stop or restart it. Because mouse mode can move and click the system pointer,
keep the visible status control in reach. AI Agent still needs its normal setup
and Windows webcam permissions; if the camera cannot open, the interface leaves
the gesture control OFF and logs the startup failure. The installer is per-user
and needs no administrator rights.
