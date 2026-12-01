import json
from pathlib import Path
from typing import Any

FIXTURES_FILE = Path(__file__).parent / "fixtures" / "notes_cases.json"

CASES: list[dict[str, Any]] = json.loads(FIXTURES_FILE.read_text(encoding="utf-8"))["cases"]
CASES_WITH_LLM_RESPONSE = [case for case in CASES if case["canned_llm_response"] is not None]
REJECTED_CASES = [case for case in CASES if case["expected"].get("expected_status") == 422]
