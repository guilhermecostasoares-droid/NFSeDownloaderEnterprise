from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.mobile_api import create_server


def main() -> None:
    parser = argparse.ArgumentParser(description="Executa a API do Expedire Mobile.")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args()
    server = create_server(args.host, args.port)
    print(f"Expedire Mobile API em http://{args.host}:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
