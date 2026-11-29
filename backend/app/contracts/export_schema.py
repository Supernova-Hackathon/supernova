"""Write the JSON schema of each contract model to contracts/schema/.

Run from backend/: python -m app.contracts.export_schema
"""

import json
from pathlib import Path

from app.contracts.models import ALL_MODELS

SCHEMA_DIR = Path(__file__).parent / "schema"


def export() -> list[Path]:
    SCHEMA_DIR.mkdir(exist_ok=True)
    written = []
    for model in ALL_MODELS:
        path = SCHEMA_DIR / f"{model.__name__}.json"
        schema = model.model_json_schema()
        path.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        written.append(path)
    return written


if __name__ == "__main__":
    for p in export():
        print(p)
