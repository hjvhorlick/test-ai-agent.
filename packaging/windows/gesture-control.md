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

The gesture controller uses Eidak's vendored engine and AI Agent's bundled Python runtime.
When started through Jarvis, its camera is owned by the gesture controller and
its processed frames are delivered into the full AI Agent interface background layer as a
dimmed live backdrop. The AI Agent interface remains in front, including a
foreground stop control. No separate Eidak camera window is opened, and the
normal AI Agent camera preview is stopped before gesture capture starts so the
webcam is never opened by two AI Agent streams at once. This is an in-app camera
backdrop, not a transparent desktop overlay. Configuration and logs are kept
under `config\\gesture_control\\` in the per-user app data folder.

Use **Controls → Start Hand Gesture** to open the live camera backdrop and turn
on mouse control, or ask Jarvis to start it in mouse or media mode. Stop it with
the foreground HUD control, the Controls button, or by asking Jarvis. The plugin
is listed in **Plugins** and should be ON; no separate Eidak window is required. The installer is per-user and
requires no administrator rights. On first launch, Jarvis still needs the user's
Gemini API key and normal Windows webcam/microphone permissions. Validate the
finished installer and camera interaction on Windows 10/11 with a real webcam
before distributing it. This Linux workspace cannot build or smoke-test the
Windows installer.
