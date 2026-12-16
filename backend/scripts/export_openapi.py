"""Write the API contract to openapi/openapi.json at the repo root.

The Android and iOS clients are generated from that file, so it is committed and CI
fails if it is out of date (run this script after changing any route or schema).

    PYTHONPATH=. uv run python scripts/export_openapi.py
"""

import json
from pathlib import Path

from app.main import app

OUTPUT = Path(__file__).resolve().parents[2] / "openapi" / "openapi.json"


def main() -> None:
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n")
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
