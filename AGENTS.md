# AGENTS.md

## Cursor Cloud specific instructions

### Project overview
This repo is **NFSe Downloader Enterprise**, a Portuguese-language **PySide6 (Qt) desktop GUI**
application for automating the download of Brazilian *Nota Fiscal de Serviço eletrônica* (NFSe).
Key stacks: PySide6 (UI), Playwright + Chromium (browser automation), SQLAlchemy (SQLite DB),
pandas/openpyxl (reports), loguru (logging), pydantic (models).

The active development branch is `develop`; `main` is an older/partial snapshot.

### Environment (already provisioned by the update script)
- Python dependencies live in a virtualenv at `/workspace/venv`. Run tools with
  `./venv/bin/python`, `./venv/bin/pip`, `./venv/bin/playwright`.
- System Qt/X11 libraries, `xvfb`, and Playwright's Chromium (+ its OS deps) are baked into the
  VM snapshot, so they are not reinstalled on every startup.
- `PySide6` is required by the app but was historically missing from `requirements.txt`; the
  update script installs it explicitly and it is now pinned in `requirements.txt`.

### Running the GUI
This is a desktop GUI app, so it needs a display:
- Visible GUI (for screenshots / computer-use): a TigerVNC/XFCE desktop runs on `DISPLAY=:1`.
  Launch with `DISPLAY=:1 ./venv/bin/python main.py`.
- Headless smoke test (no desktop): `QT_QPA_PLATFORM=offscreen ./venv/bin/python main.py`
  (the app opens its event loop and stays running; you must time it out / kill it).
  The `offscreen` platform prints a harmless `does not support propagateSizeHints()` line.

### Known caveats (non-obvious)
- The app entry point (`main.py` -> `app.core.ApplicationManager`) at the current `develop` tip and
  on `main` fails with a **circular import** (`app.core` -> `application` -> `service_container` ->
  `app.services.*` -> `from app.core import EventBus`). This is a code bug, not an environment issue.
  A recent runnable snapshot of the full GUI is `develop` commit `576b0f9`.
- The `teste_*.py` files at the repo root are **ad-hoc developer scripts, not a formal test suite**
  (there is no pytest/CI test config). They are frequently out of sync with the code; some run
  (e.g. `teste_db.py`, `teste_singleton.py`) and some fail with import/signature mismatches.
  Some (e.g. `teste_playwright.py`, `teste_login.py`) call `input()` and block waiting for Enter.
- The SQLite database file is created in the working directory at runtime and is gitignored.
