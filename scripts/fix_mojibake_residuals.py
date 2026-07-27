"""Corrige residuos de mojibake que o pass generico deixou."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REPLACEMENTS = [
    ("nÃ£o", "não"),
    ("NÃ£o", "Não"),
    ("estÃ¡", "está"),
    ("disponÃ­vel", "disponível"),
    ("excluÃ­do", "excluído"),
    ("parÃ¢metros", "parâmetros"),
    ("FormulÃ¡rio", "Formulário"),
    ("dinÃ¢mico", "dinâmico"),
    ("InstÃ¢ncia", "Instância"),
    ("injeÃ§Ã£o", "injeção"),
]


def main() -> int:
    changed = 0
    for path in [
        *ROOT.glob("app/**/*.py"),
        *ROOT.glob("tests/**/*.py"),
    ]:
        if "__pycache__" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        new = text
        for old, fixed in REPLACEMENTS:
            new = new.replace(old, fixed)
        # Soft hyphen leftovers from bad decode of í
        new = new.replace("exclu\u00adi", "excluí")
        if new != text:
            path.write_text(new, encoding="utf-8", newline="\n")
            changed += 1
            print(path.relative_to(ROOT))
    print(f"Updated {changed} file(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
