import pytest
from pydantic import ValidationError

from app.schemas.llm import LLMExtraction
from app.schemas.notes import ExtractRequest
from tests.cases import CASES, CASES_WITH_LLM_RESPONSE


def test_case_ids_are_unique() -> None:
    case_ids = [case["id"] for case in CASES]
    assert len(case_ids) == len(set(case_ids))


@pytest.mark.parametrize("case", CASES_WITH_LLM_RESPONSE, ids=lambda case: case["id"])
def test_canned_llm_response_matches_schema(case: dict) -> None:
    LLMExtraction.model_validate(case["canned_llm_response"])


@pytest.mark.parametrize("case", CASES_WITH_LLM_RESPONSE, ids=lambda case: case["id"])
def test_canned_item_count_is_within_expected_bounds(case: dict) -> None:
    bounds = case["expected"]["item_count"]
    item_count = len(case["canned_llm_response"]["action_items"])
    assert bounds.get("min", 0) <= item_count <= bounds.get("max", item_count)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_notes_are_accepted_or_rejected_as_expected(case: dict) -> None:
    if case["expected"].get("expected_status") == 422:
        with pytest.raises(ValidationError):
            ExtractRequest(text=case["notes"], meeting_date=case["meeting_date"])
    else:
        request = ExtractRequest(text=case["notes"], meeting_date=case["meeting_date"])
        assert request.text
