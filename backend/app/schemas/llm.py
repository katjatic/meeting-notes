"""Schema of the JSON the LLM must return.

It mirrors the output format in prompts/extraction_system_prompt.md. Change the
prompt, this module, and frontend/src/types together.
"""

from datetime import date
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class LLMActionItem(BaseModel):
    # Unknown keys and missing keys both count as a schema mismatch.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    task: str = Field(min_length=1)
    assignee: str | None
    assigned_to_everyone: bool
    due_date: date | None
    due_text: str | None
    note: str | None

    @model_validator(mode="after")
    def assignee_and_everyone_are_exclusive(self) -> Self:
        # The prompt says "everyone" means assignee is null; both set is contradictory.
        if self.assignee is not None and self.assigned_to_everyone:
            raise ValueError("assignee must be null when assigned_to_everyone is true")
        return self


class LLMExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_items: list[LLMActionItem]
