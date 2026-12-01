from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.llm import LLMProvider, get_llm_providers
from app.services.provider_health import ProviderHealth, get_provider_health

DbSession = Annotated[Session, Depends(get_db)]
LLMProviders = Annotated[list[LLMProvider], Depends(get_llm_providers)]
HealthTracker = Annotated[ProviderHealth, Depends(get_provider_health)]
