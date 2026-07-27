from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET_ROOTS = ("app", "docs", "scripts", "tests")
TARGET_SUFFIXES = {".py", ".md", ".json", ".toml", ".ps1", ".txt"}
SKIP_PARTS = {
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "__pycache__",
    "node_modules",
    "venv",
}
SKIP_FILES = {
    "scripts/check_encoding.py",
    "scripts/fix_mojibake_residuals.py",
    "scripts/fix_mojibake_sources.py",
}

MOJIBAKE_RE = re.compile(
    r"\ufffd|"
    r"Ãƒ.|Ã‚.|Ã¢â‚¬.|Ã¢.|Ã°Å¸.|"
    r"Ã[¡¢£©ª­³µº¼§]|"
    r"Â[^\s]"
)


def iter_files() -> list[Path]:
    return sorted(
        path
        for root_name in TARGET_ROOTS
        for path in (ROOT / root_name).rglob("*")
        if path.is_file()
        and path.suffix.lower() in TARGET_SUFFIXES
        and not (set(path.parts) & SKIP_PARTS)
        and path.relative_to(ROOT).as_posix() not in SKIP_FILES
    )


def main() -> int:
    failures: list[str] = []
    for path in iter_files():
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as error:
            failures.append(f"{path.relative_to(ROOT)}: invalid UTF-8 ({error})")
            continue
        for line_no, line in enumerate(text.splitlines(), start=1):
            if MOJIBAKE_RE.search(line):
                failures.append(f"{path.relative_to(ROOT)}:{line_no}: possible mojibake")
                break

    if failures:
        print("Encoding check failed:")
        for item in failures:
            print(f"  {item}")
        return 1

    print("Encoding check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
