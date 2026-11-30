"""Write the JSON Schema of the evaluation format (run after changing hweval.models)."""

from __future__ import annotations

import json
from pathlib import Path

from hweval.models import SCHEMA_VERSION, Evaluation

target = Path(__file__).parent.parent / "schemas" / f"evaluation-{SCHEMA_VERSION}.schema.json"
target.write_text(json.dumps(Evaluation.model_json_schema(), indent=2) + "\n")
print(target)
