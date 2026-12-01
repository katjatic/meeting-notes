# CLAUDE.md

## Project brief
Full scope and context: `docs/project-description.md`. Read it when starting a new feature.

## Architecture
- Frontend: React (Vite, TypeScript)
- Backend: Python with FastAPI
- Database: SQLite, accessed with SQLAlchemy, migrations with Alembic
- LLM: Groq (primary, official `groq` SDK), Google AI Studio (fallback if Groq fails, official `google-genai` SDK)
- API keys are read from `.env`. Never print their values.

## Core rules
- The extraction endpoint is `POST /notes/extract`.
- If the LLM response is invalid or unusable, discard the submission and return an error. Never save partial or bad data.
- Extracted action items are immutable after creation. Only the `done` status can change (the server maintains `completed_at` from it). The one exception is deleting an item (`DELETE /action-items/{id}`), which the user has to confirm by typing the word `delete` in the interface. A deleted item is logged, and the note with its original text stays.
- Log the full note text and the raw LLM response for every extraction (see the Logging section).
- Extraction should complete in under 2 seconds. Report when this target is missed.

## LLM
- The API contract (endpoints, bodies, status codes) is in `docs/api-contract.md`. Read it before changing endpoints, and update it with every API change.
- The system prompt lives in `backend/app/prompts/extraction_system_prompt.md`. Load it from the file; never inline it in code.
- The prompt output schema, the Pydantic response model, and the frontend types must always match. Change all three together.
- The prompt is provider-independent: the same prompt is used for Groq and Google AI Studio. Keep it compact, because it costs tokens on every call.
- The user message wraps the notes in `<notes>...</notes>`. It also contains, when known, `<meeting_date>` (always present: the field, else a labelled date inside the notes, else today, see `reference_date`) `<calendar>` (the next 32 days; the first 14 with weekday names) and `<anchors>` (phrases such as "before next week" with their dates). Both are built in code: never let the model work out weekdays or phrase dates. A due date must come from a deadline in the notes and always has `due_text`; no deadline means null. The author is not sent to the model.
- Action items are saved exactly as the model returned them (audit record). A first person word ("Jaz", "I", "Ich") is only resolved when a response is built (`services/assignee.py`, `services/presentation.py`): it is shown as the author, or as a label such as "Avtor zapisnika" / "Notes author" when the author is unknown. Never write the resolved value to the database.
- Prefer the provider's structured output mode (JSON mode / response schema), and still validate every response with the Pydantic model.
- Providers live in `backend/app/services/providers/`. Model ids are settings (`GROQ_MODEL`, `GOOGLE_MODEL`). Both use JSON mode and temperature 0. SDK retries are disabled, and a hard total deadline wraps every call.
- Each task is one clear sentence with its context (what and for what, with words from the notes), not a bare "Sort the laptop". Evaluation case 16 checks that tasks have 4 to 22 words and name the occasion.
- A task for several people ("A or B", "A and B") keeps all the names in `assignee` as written ("Ana ali Mijta"); it is not split and not left empty.
- A provider that reports a usage limit (429) goes on a cooldown (`services/provider_health.py`) for the time it asked, and the other provider is primary meanwhile. Timeouts and server errors do not start a cooldown. Tests must use a fresh `ProviderHealth` with a fake clock (the `provider_health` fixture), never the shared instance.
- A provider is only used if its API key is set. Never put API keys in code, logs, or error messages.
- An empty `action_items` list is a valid result and is saved normally.
- Return an error and save nothing when: the response is not valid JSON, does not match the schema, or the provider returns an error.
- Use the fallback provider only when the primary provider call fails (API error, rate limit, timeout). Try the fallback once. Do not retry on an invalid or non-matching response.
- Every LLM provider call has a hard timeout of 2 seconds (`LLM_TIMEOUT_SECONDS`). A timeout counts as a provider failure and triggers the fallback. If every attempted call times out, return 504. If the total time exceeds 2 seconds (for example after a fallback), log it as a missed target.
- In tests, always mock the LLM. Cover: valid result, empty list, invalid JSON, schema mismatch, provider error with fallback, and both providers failing.

## Logging
- Logging is set up in `backend/app/logging_config.py` (JSON lines, console and rotating files in `LOG_DIR`). Use the `app` and `extraction` loggers, never `print`.
- Write exactly one record per extraction attempt with `log_extraction` from `backend/app/services/extraction_logging.py`, on every path, including failures.
- A record contains the full note text, the meeting date, each provider attempt with its raw response or error (also when the response is invalid), the outcome, duration, and whether the 2 second target was missed.
- Requests rejected before any LLM call (HTTP 422) use `log_rejected_request`. Log only the reason and the text length, never the text.
- Never log API keys or other secrets. Logs contain full meeting notes, so `logs/` stays in `.gitignore`.

## README
- `README.md` must always be kept up to date. Update it in the same change whenever something it must cover changes.
- It must contain these four sections:
  1. How to run the project (from unzipped folder to running app)
  2. What would be done differently with a full week
  3. One decision that is not fully confident, and why
  4. One thing deliberately skipped, and why
- Before finishing any task, check whether it affects one of these sections and update it if so.

## General rules
- Write all code, comments, identifiers, commit messages, and documentation in English.
- For larger changes, outline the plan first, then write the code.
- For commit messages, ask for confirmation first. 
- Do not use emojis in code, comments, or documentation.

## Code style
- Use descriptive names for variables and functions (e.g. `total_price`, not `x`).
- Separate logical sections with visual breaks (a blank line or a comment divider).
- Add a short comment to complex logic that explains why, not only what.
- Each function should do one thing. If a function exceeds ~40 lines, split it.
- Avoid duplicated code. If logic repeats, extract a helper function.
- Handle errors explicitly with clear messages. Never fail silently.

## Backend (FastAPI, Python)
- Use type hints on all function signatures.
- Use Pydantic models for request and response bodies.
- Keep route handlers thin. Put business logic in separate service modules.
- Use dependency injection (`Depends`) for database sessions and configuration.
- Return proper HTTP status codes and use `HTTPException` for client errors.
- Run the server: `cd backend && uvicorn app.main:app --reload`
- Install dependencies: `cd backend && python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
- Run migrations: `cd backend && alembic upgrade head`
- Lint: `cd backend && ruff check .`
- Format: `cd backend && ruff format .`

## Database (SQLite)
- Always use parameterized queries or the ORM. Never build SQL with string formatting.
- Enable foreign key enforcement on every connection (`PRAGMA foreign_keys = ON`).
- Store schema changes as migrations (e.g. Alembic). Do not change tables by hand.
- Keep transactions short and commit or roll back explicitly.
- The database file path is set in `.env`. Do not commit the database file.

## Frontend (React)
- Use functional components and hooks only.
- Keep components small. Move API calls into a separate `api/` module.
- Use TypeScript types that match the backend response models.
- Install dependencies: `cd frontend && npm install`
- Run the dev server: `cd frontend && npm run dev` (needs the backend on port 8000; Vite proxies `/notes` and `/action-items`)
- Structure: `src/api/` (the only place that calls the backend), `src/components/`, `src/hooks/`, `src/lib/` (pure helpers: filtering and sorting of the table are in `lib/rows.ts`), `src/types/` (mirrors the backend schemas).
- The page has two tabs (new notes, table of action items). The selected tab and its panel are drawn as one shape; check the look in a browser after CSS changes (a screenshot with Playwright and the installed Chrome works).
- The filters are fields in a second header row of the table, so the table (with its header) stays visible when the filters match nothing.
- Submitting notes without a meeting date asks for confirmation (a dialog); the warning is skipped when the notes have a labelled date line. `lib/meetingDate.ts` mirrors the backend rule (`find_meeting_date_in_text`): change both together.
- The table shows due dates as dates only (never "by Friday"); the words of the notes are in a tooltip, in the details, and in a copied list when there is no exact date.
- UI texts are English. Limits in `src/lib/limits.ts` mirror the backend; change both together.
- Never cut or change the text of the user silently (for example an imported file that is too long is refused with a message).
- Component tests mock `src/api/notes` and use Testing Library with `userEvent`; test what the user sees (labels, roles, messages), not implementation details.
- Lint: `cd frontend && npm run lint`

## Git
- Keep commit messages short and clear, in English.
- Never commit secrets (.env files, keys, passwords) or the SQLite database file.
- In the first development phase, commit directly to `main`.
- Use a separate branch only for complex parts of the work. When a task looks complex, suggest a separate branch and wait for the user's decision.

## Testing
- Write tests for new backend logic with `pytest`. Use FastAPI's `TestClient` for endpoints.
- Write tests for React components with Vitest and React Testing Library.
- Run the linters and the test suites before finishing and report the result.
- TDD tests for behaviour that is not implemented yet carry the `pending` marker from `backend/tests/markers.py` (`xfail`, strict). When implementing, remove only the marker. Never change a test to make it pass; change the code. Tests must use the public API (`GET /notes` etc.), not the ORM models, so they stay valid when the implementation changes.
- The manual evaluation with the real LLM is `cd backend && python -m evals.run`. It is not part of pytest. Never run it without the user asking, because it needs API keys and costs tokens.
- Backend test command: `cd backend && pytest`
- Frontend test command: `cd frontend && npm test`

## Environment
- Environment variables live in `.env`. Never print their values in responses.
- `.env.example` lists every variable with empty or dummy values. Update it whenever a variable is added or removed.

## Deployment
- Full stages and rules: `docs/deployment.md`. Read it before any deployment, Docker, or infrastructure change.
- Stay at Stage 1 (manual). Do not prepare, create, or mention Docker or Terraform files, config, or ignore rules until the user explicitly asks for that stage. Terraform is only a long-term goal.
- Only move to the next stage with the user's approval, and update `docs/deployment.md` with every deployment change.

## Folder structure
- `README.md` project overview and run instructions (see README section)
- `.env.example` template for environment variables
- `backend/requirements.txt` Python dependencies
- `backend/app/` FastAPI application (routes, services, models, schemas, prompts)
- `backend/app/schemas/` Pydantic request, response, and LLM output models
- `backend/tests/` backend tests
- `backend/migrations/` database migrations
- `backend/evals/` manual evaluation of the real LLM providers (not part of pytest)
- `frontend/src/` React application
- `frontend/src/api/` API calls to the backend
- `docs/` documentation (`project-description.md`, `deployment.md`, `api-contract.md`)