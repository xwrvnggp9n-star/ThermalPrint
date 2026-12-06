# AGENTS.md

README.md says what this is and how it is built. This file holds the commands to run.

## Commands
- Setup: `python3 -m venv .venv && .venv/bin/python -m pip install bleak Pillow`
- Tests: `.venv/bin/python -m unittest discover -s tests` (no printer needed).
- Run the GUI: `.venv/bin/python gui.py`
- Check the dithering with no printer: `.venv/bin/python mxprint.py preview photo.jpg` writes `photo.preview.png`.
- Dev app: `bash app/build_app.sh`. Release build: `bash app/build_release.sh`. Publish: `bash app/publish_release.sh` (bump `__version__` in `version.py` first).
- iOS port: `ios/`, generated from `ios/project.yml`. See `ios/README.md`.
- Swift and Python parity check: `bash tools/verify/run.sh` compiles the iOS protocol code and diffs its output against `mxw01.py`.

## Before a push
- The tests cover the pure parts of `mxw01.py` (CRC, command framing, rendering, packing). The Bluetooth client, the CLI and the GUI have none.
- This repo is public.
