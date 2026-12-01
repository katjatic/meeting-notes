from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.llm import LLMProvider, get_llm_providers

DbSession = Annotated[Session, Depends(get_db)]
LLMProviders = Annotated[list[LLMProvider], Depends(get_llm_providers)]
