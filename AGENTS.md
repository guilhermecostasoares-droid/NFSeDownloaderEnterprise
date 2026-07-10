# AGENTS.md

## Cursor Cloud specific instructions

This is an early-stage **PySide6 desktop GUI** application ("NFSe Downloader Enterprise",
Portuguese/Brazilian). It is a single Python product; there is no backend/web service.

### Environment
- Python **3.12** with a virtualenv at `./venv` (gitignored). The startup update script
  creates/refreshes it and installs dependencies.
- Dependencies are `requirements.txt` **plus `PySide6`**. `PySide6` is required by the actual
  UI code (`app/ui/main_window.py`, `app/ui/dashboard_page.py`, `dashboard_log.py`) but is
  **not** listed in `requirements.txt`, so the update script installs it explicitly.
- Qt needs system libraries beyond pip packages (`libegl1`, `libgl1`, `libxkbcommon0`, several
  `libxcb-*`, etc.). These are installed at the OS level during initial setup; they are not part
  of the update script.

### Running the app
- A desktop display is available at `DISPLAY=:1` (used for GUI/computer-use testing).
- For headless/CI checks use `QT_QPA_PLATFORM=offscreen`.
- **`main.py` does NOT run as-is**: it imports modules that do not exist yet
  (`app.config`, `app.ui.bridge`, `app.ui.windows.main_window`) and a missing theme file under
  `app/resources/themes/`. Do not treat this as an environment problem — the code is incomplete.
- The only runnable application is the Qt window `app.ui.main_window.MainWindow`. Launch it with:
  ```
  DISPLAY=:1 ./venv/bin/python -c "from PySide6.QtWidgets import QApplication; from app.ui.main_window import MainWindow; app=QApplication([]); w=MainWindow(); w.show(); app.exec()"
  ```

### Repo state caveats (non-obvious)
- Most files under `app/` (`app/core/*`, `app/database/database.py`,
  `app/services/configuration_service.py`, `app/ui/sidebar.py`, `app/ui/splash.py`, and all
  `__init__.py`) are **empty stubs**.
- The `teste_*.py` scripts at the repo root reference not-yet-existing modules
  (`app.core`, `app.database`, `app.services`, `app.automation.*`, `app.models`,
  `app.repositories`) and will fail with `ModuleNotFoundError`. They are scaffolding, not a
  working test suite. `teste_playwright.py` / `teste_login.py` also block on `input()`.
- `requirements.txt` lists Tkinter libs (`customtkinter`, `ttkbootstrap`) that the current code
  does not import; they are installed but unused.

### Lint / test / build
- There is no configured linter, no automated test suite, and no build step.
- Syntax-check runnable files with:
  `./venv/bin/python -m py_compile main.py dashboard_log.py app/ui/main_window.py app/ui/dashboard_page.py`
