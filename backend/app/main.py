from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings
from app.error_handlers import register_error_handlers
from app.logging_config import setup_logging
from app.routes import action_items, notes


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    setup_logging(get_settings().log_dir)
    yield


app = FastAPI(title="Meeting Notes", lifespan=lifespan)
register_error_handlers(app)
app.include_router(notes.router)
app.include_router(action_items.router)
