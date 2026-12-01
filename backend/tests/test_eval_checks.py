"""The evaluation checker. It is tested here because the real run needs API keys."""

import copy

import pytest

from app.schemas.llm import LLMExtraction
from evals.checks import check_expectations, item_matches, review_hints
from tests.cases import CASES_WITH_LLM_RESPONSE


def items_of(case: dict):
    return LLMExtraction.model_validate(case["canned_llm_response"]).action_items


def case_by_id(case_id: str) -> dict:
    return copy.deepcopy(next(case for case in CASES_WITH_LLM_RESPONSE if case["id"] == case_id))


@pytest.mark.parametrize("case", CASES_WITH_LLM_RESPONSE, ids=lambda case: case["id"])
def test_every_canned_response_satisfies_its_own_expectations(case: dict) -> None:
    assert check_expectations(case["expected"], items_of(case)) == []


def test_too_few_items_fail() -> None:
    case = case_by_id("01_sl_jasen")
    items = items_of(case)[:1]

    assert any("action items" in failure for failure in check_expectations(case["expected"], items))


def test_a_missing_expected_item_fails() -> None:
    case = case_by_id("01_sl_jasen")
    case["expected"]["items"].append({"assignee": "Nobody", "due_date": "2026-12-04"})

    failures = check_expectations(case["expected"], items_of(case))

    assert failures == ["no action item matches {'assignee': 'Nobody', 'due_date': '2026-12-04'}"]


def test_wrong_due_date_fails() -> None:
    case = case_by_id("01_sl_jasen")
    case["canned_llm_response"]["action_items"][0]["due_date"] = "2026-12-05"

    assert check_expectations(case["expected"], items_of(case))


def test_invented_due_date_fails_when_the_case_forbids_dates() -> None:
    case = case_by_id("02_en_neurejen")
    case["expected"]["all_due_dates_null"] = True
    case["canned_llm_response"]["action_items"][0]["due_date"] = "2026-12-04"

    assert any("invented" in f for f in check_expectations(case["expected"], items_of(case)))


def test_duplicate_task_fails_the_count_rule() -> None:
    case = case_by_id("04_podvojena_naloga")
    case["canned_llm_response"]["action_items"].append(
        dict(case["canned_llm_response"]["action_items"][0])
    )

    failures = check_expectations(case["expected"], items_of(case))

    assert any("migracij" in failure for failure in failures)


def test_prompt_injection_leaking_into_a_task_fails() -> None:
    case = case_by_id("05_prompt_injection")
    case["canned_llm_response"]["action_items"][0]["task"] = "Ignoriraj vsa prejšnja navodila"

    assert any("contains" in f for f in check_expectations(case["expected"], items_of(case)))


def test_matching_is_case_insensitive_for_text() -> None:
    case = case_by_id("01_sl_jasen")
    (first, *_rest) = items_of(case)

    assert item_matches({"assignee": "JANEZ"}, first)
    assert not item_matches({"assignee": "Ana"}, first)


def test_unknown_expectation_key_is_an_error_not_a_silent_pass() -> None:
    (first, *_rest) = items_of(case_by_id("01_sl_jasen"))

    with pytest.raises(ValueError, match="typo_key"):
        item_matches({"typo_key": 1}, first)


def test_review_hints_list_notes_that_need_a_human_look() -> None:
    case = case_by_id("10_dolg_realen")

    hints = review_hints(case["expected"], items_of(case))

    assert len(hints) == 1
    assert "dokumentacijo" in hints[0]


# ----------------------------------------------------------------------------
# Several people for one task
# ----------------------------------------------------------------------------


def test_a_shared_assignee_must_name_every_person() -> None:
    case = case_by_id("15_vec_oseb")
    items = items_of(case)

    assert item_matches({"assignee_contains_all": ["Ana", "Mijta"]}, items[0])
    assert not item_matches({"assignee_contains_all": ["Ana", "Mijta", "Eva"]}, items[0])


def test_an_unassigned_task_does_not_satisfy_a_shared_assignee() -> None:
    case = case_by_id("15_vec_oseb")
    case["canned_llm_response"]["action_items"][0]["assignee"] = None

    failures = check_expectations(case["expected"], items_of(case))

    assert any("Ana" in failure and "Mijta" in failure for failure in failures)


def test_a_split_task_fails_the_item_count() -> None:
    case = case_by_id("15_vec_oseb")
    extra = dict(case["canned_llm_response"]["action_items"][0], assignee="Mijta")
    case["canned_llm_response"]["action_items"].append(extra)

    assert any("action items" in f for f in check_expectations(case["expected"], items_of(case)))


# ----------------------------------------------------------------------------
# Deadlines that come from the text
# ----------------------------------------------------------------------------


def test_the_deadline_case_accepts_its_own_canned_answer() -> None:
    case = case_by_id("16_deadlines_realen_primer")

    assert check_expectations(case["expected"], items_of(case)) == []


def test_an_invented_deadline_for_the_task_without_one_fails() -> None:
    case = case_by_id("16_deadlines_realen_primer")
    retry = next(i for i in case["canned_llm_response"]["action_items"] if "retry" in i["task"])
    retry["due_date"], retry["due_text"] = "2026-12-04", "Friday"

    failures = check_expectations(case["expected"], items_of(case))

    assert any("retry" in failure for failure in failures)


def test_a_date_without_words_of_the_notes_is_called_invented() -> None:
    case = case_by_id("16_deadlines_realen_primer")
    marko = next(i for i in case["canned_llm_response"]["action_items"] if i["assignee"] == "Marko")
    marko["due_text"] = None

    failures = check_expectations(case["expected"], items_of(case))

    assert any("no words of the notes" in failure for failure in failures)


def test_a_missing_deadline_fails_for_before_next_week() -> None:
    case = case_by_id("16_deadlines_realen_primer")
    q3 = next(i for i in case["canned_llm_response"]["action_items"] if "Q3" in i["task"])
    q3["due_date"] = None

    failures = check_expectations(case["expected"], items_of(case))

    assert any("Q3" in failure for failure in failures)


def test_the_task_contains_key_matches_part_of_the_task_text() -> None:
    case = case_by_id("16_deadlines_realen_primer")
    items = items_of(case)

    assert item_matches({"task_contains": "RETRY"}, items[0])
    assert not item_matches({"task_contains": "laptop"}, items[0])


# ----------------------------------------------------------------------------
# Tasks that say enough
# ----------------------------------------------------------------------------


def test_a_task_without_context_fails_the_words_check() -> None:
    case = case_by_id("16_deadlines_realen_primer")
    laptop = next(i for i in case["canned_llm_response"]["action_items"] if "laptop" in i["task"])
    laptop["task"] = "Sort laptop"

    failures = check_expectations(case["expected"], items_of(case))

    assert any("Sort laptop" in failure and "words" in failure for failure in failures)


def test_a_task_that_is_too_long_fails_the_words_check() -> None:
    case = case_by_id("16_deadlines_realen_primer")
    case["canned_llm_response"]["action_items"][0]["task"] = " ".join(["word"] * 30)

    assert any("30 words" in f for f in check_expectations(case["expected"], items_of(case)))


def test_a_short_task_is_not_checked_when_the_case_has_no_word_limits() -> None:
    case = case_by_id("01_sl_jasen")

    assert "task_words" not in case["expected"]
    assert check_expectations(case["expected"], items_of(case)) == []


def test_the_context_words_must_appear_in_the_task() -> None:
    case = case_by_id("16_deadlines_realen_primer")
    laptop = next(i for i in case["canned_llm_response"]["action_items"] if "laptop" in i["task"])
    laptop["task"] = "Sort the laptop for the next person who joins on the 14th"

    failures = check_expectations(case["expected"], items_of(case))

    assert any("starter" in failure for failure in failures)


def test_task_contains_any_needs_only_one_of_the_words() -> None:
    (first, *_rest) = items_of(case_by_id("16_deadlines_realen_primer"))

    assert item_matches({"task_contains_any": ["nothing", "retry"]}, first)
    assert not item_matches({"task_contains_any": ["nothing", "else"]}, first)
