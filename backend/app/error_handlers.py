"""Turns errors into the response body documented in docs/api-contract.md: {"detail": "..."}."""

import json

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.services.extraction_logging import log_rejected_request, new_request_id
from app.services.extraction_service import (
    AllProvidersTimedOut,
    ExtractionError,
)
from app.services.notes_repository import NoteSaveError

EXTRACT_PATH = "/notes/extract"


def describe_validation_errors(error: RequestValidationError) -> str:
    """One readable message. Only the error text, never the submitted values."""
    messages = []
    for detail in error.errors():
        field = ".".join(str(part) for part in detail["loc"] if part != "body")
        messages.append(f"{field}: {detail['msg']}" if field else str(detail["msg"]))
    return "; ".join(messages)


async def submitted_text_length(request: Request) -> int:
    """Length of the submitted note text, or 0 if the body has none. The text is not kept."""
    try:
        body = json.loads(await request.body())
    except ValueError:
        return 0
    text = body.get("text") if isinstance(body, dict) else None
    return len(text) if isinstance(text, str) else 0


async def handle_validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
    message = describe_validation_errors(error)
    if request.url.path == EXTRACT_PATH:
        log_rejected_request(new_request_id(), message, await submitted_text_length(request))
    return JSONResponse(status_code=422, content={"detail": message})


async def handle_extraction_error(_request: Request, error: ExtractionError) -> JSONResponse:
    status_code = 504 if isinstance(error, AllProvidersTimedOut) else 502
    return JSONResponse(status_code=status_code, content={"detail": str(error)})


async def handle_save_error(_request: Request, error: NoteSaveError) -> JSONResponse:
    return JSONResponse(status_code=500, content={"detail": str(error)})


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, handle_validation_error)  # type: ignore[arg-type]
    app.add_exception_handler(ExtractionError, handle_extraction_error)  # type: ignore[arg-type]
    app.add_exception_handler(NoteSaveError, handle_save_error)  # type: ignore[arg-type]
