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
- Extracted action items are immutable after creation. Only the `done` status can change.
- Log the full note text and the raw LLM response for every extraction.
- Extraction should complete in under 2 seconds. Report when this target is missed.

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
- Run the dev server: `cd frontend && npm run dev`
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
- `backend/app/` FastAPI application (routes, services, models)
- `backend/tests/` backend tests
- `backend/migrations/` database migrations
- `frontend/src/` React application
- `frontend/src/api/` API calls to the backend
- `docs/` documentation (`project-description.md`, `deployment.md`)