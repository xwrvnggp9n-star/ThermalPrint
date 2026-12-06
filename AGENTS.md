# AGENTS.md

README.md says what this is and how it is built. This file holds the commands to run.

## Commands
- Setup: `python3 -m venv .venv && .venv/bin/python -m pip install bleak Pillow`
- Run the GUI: `.venv/bin/python gui.py`
- Check the dithering with no printer: `.venv/bin/python mxprint.py preview photo.jpg` writes `photo.preview.png`.
- Dev app: `bash app/build_app.sh`. Release build: `bash app/build_release.sh`. Publish: `bash app/publish_release.sh` (bump `__version__` in `version.py` first).
- iOS port: `ios/`, generated from `ios/project.yml`. See `ios/README.md`.
- Swift and Python parity check: `bash tools/verify/run.sh` compiles the iOS protocol code and diffs its output against `mxw01.py`.

## Before a push
- There are no unit tests. A non-trivial change to `mxw01.py` adds one.
- This repo is public.
