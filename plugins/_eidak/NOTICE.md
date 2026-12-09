# Third-party notice: Eidak

The gesture recognition, stabilization, camera recovery, and input-dispatch
code in this directory is adapted from
[abdullahwalyd178-afk/eidak-hand-gesture-control](https://github.com/abdullahwalyd178-afk/eidak-hand-gesture-control),
release v0.2.0 (MIT License). The upstream license is included as `LICENSE`.

Jarvis wraps Eidak as an optional worker process and supplies per-install
configuration and clean shutdown signals. The upstream project remains the
source for its gesture algorithm and camera recovery logic.
