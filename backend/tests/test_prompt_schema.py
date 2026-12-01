import re
from pathlib import Path

from app.schemas.llm import LLMActionItem, LLMExtraction

PROMPT_FILE = Path(__file__).parents[1] / "app" / "prompts" / "extraction_system_prompt.md"


def prompt_output_format_line() -> str:
    lines = PROMPT_FILE.read_text(encoding="utf-8").splitlines()
    (format_line,) = [line for line in lines if line.startswith('{"action_items"')]
    return format_line


def test_prompt_file_exists_and_is_not_empty() -> None:
    assert PROMPT_FILE.read_text(encoding="utf-8").strip()


def test_prompt_item_keys_match_the_llm_schema() -> None:
    format_line = prompt_output_format_line()
    top_level_key, *item_keys = re.findall(r'"(\w+)":', format_line)

    assert top_level_key == "action_items"
    assert set(item_keys) == set(LLMActionItem.model_fields)
    assert len(item_keys) == len(set(item_keys))


def test_prompt_top_level_key_matches_the_llm_schema() -> None:
    assert set(LLMExtraction.model_fields) == {"action_items"}


def test_prompt_asks_to_keep_the_language_of_the_notes() -> None:
    assert "Keep the language of the notes" in PROMPT_FILE.read_text(encoding="utf-8")


def test_prompt_explains_every_tag_of_the_user_message() -> None:
    prompt = PROMPT_FILE.read_text(encoding="utf-8")

    for tag in ("<notes>", "<meeting_date>", "<calendar>"):
        assert tag in prompt
