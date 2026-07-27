"""Compat: gera o template fiscal_lotes via builder unificado."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from build_expedire_input_templates import main

if __name__ == "__main__":
    raise SystemExit(main(["fiscal_lotes"]))
