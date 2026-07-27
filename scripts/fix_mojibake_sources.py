"""Corrige mojibake UTF-8/Latin-1 em arquivos-fonte do Expedire."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

TARGET_GLOBS = (
    "app/ui/**/*.py",
    "app/services/**/*.py",
    "app/controllers/**/*.py",
    "app/repositories/**/*.py",
    "tests/**/*.py",
)

MARKER_RE = re.compile(r"(Ã.|Â.|â€.|ðŸ.|â.|Ã)")


def looks_mojibake(text: str) -> bool:
    return bool(MARKER_RE.search(text))


def _try_fix_chunk(chunk: str) -> str | None:
    for encoding in ("latin-1", "cp1252"):
        try:
            fixed = chunk.encode(encoding).decode("utf-8")
        except UnicodeError:
            continue
        if fixed and fixed != chunk:
            return fixed
    return None


def fix_mojibake_text(text: str) -> str:
    if not looks_mojibake(text):
        return text
    out: list[str] = []
    i = 0
    length = len(text)
    while i < length:
        ch = text[i]
        if ch in {"Ã", "Â", "â", "ð"}:
            matched = False
            for size in range(min(16, length - i), 1, -1):
                chunk = text[i : i + size]
                fixed = _try_fix_chunk(chunk)
                if fixed is None:
                    continue
                # Aceita se removeu marcadores ou encurtou para glyph util.
                if not looks_mojibake(fixed) or len(fixed) < len(chunk):
                    out.append(fixed)
                    i += size
                    matched = True
                    break
            if matched:
                continue
            out.append(ch)
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def iter_targets() -> list[Path]:
    files: list[Path] = []
    for pattern in TARGET_GLOBS:
        files.extend(ROOT.glob(pattern))
    return sorted(
        {
            path.resolve()
            for path in files
            if path.is_file() and path.suffix.lower() == ".py" and "__pycache__" not in path.parts
        }
    )


def fix_file(path: Path, *, dry_run: bool) -> tuple[bool, int]:
    original = path.read_text(encoding="utf-8")
    if not looks_mojibake(original):
        return False, 0

    fixed_lines: list[str] = []
    changes = 0
    for line in original.splitlines(keepends=True):
        if not looks_mojibake(line):
            fixed_lines.append(line)
            continue
        new_line = fix_mojibake_text(line)
        if new_line != line:
            changes += 1
        fixed_lines.append(new_line)

    fixed = "".join(fixed_lines)
    if fixed == original:
        return False, 0
    if not dry_run:
        # Normaliza newlines para LF para evitar churn desnecessario no Windows.
        path.write_text(fixed, encoding="utf-8", newline="\n")
    return True, changes


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    changed_files = 0
    total_lines = 0
    for path in iter_targets():
        changed, count = fix_file(path, dry_run=args.dry_run)
        if not changed:
            continue
        changed_files += 1
        total_lines += count
        print(f"{path.relative_to(ROOT)}: {count} linha(s)")
    mode = "Would change" if args.dry_run else "Changed"
    print(f"{mode} {changed_files} file(s), {total_lines} line(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
