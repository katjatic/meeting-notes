# Meeting Notes to Action Items

An internal tool that turns raw meeting notes into a list of action items. The user pastes free text, the backend asks an LLM (Groq, with Google AI Studio as fallback) for structured action items, saves them, and the UI lets the user mark them done.

## 1. How to run the project

Prerequisites: Python 3.11+, Node.js 22.22+ (or 24.15+, or 26+).

### Configuration
1. Copy `.env.example` to `.env` in the project root.
2. Fill in `GROQ_API_KEY` (primary provider) and `GOOGLE_API_KEY` (fallback). Without any key the app starts, but an extraction returns `502`. With only one key, that provider is used alone.
3. Optionally change `GROQ_MODEL` and `GOOGLE_MODEL`. Model ids change often, so check them in the Groq console and Google AI Studio if a provider returns errors.

### Backend
```
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

### Frontend
```
cd frontend
npm install
npm run dev
```

### Tests
```
cd backend && pytest
cd frontend && npm test
```

### Lint
```
cd backend && ruff check . && ruff format .
cd frontend && npm run lint
```

### Evaluating the LLM
Unit tests never call a real LLM. To check the prompt and the providers against the test notes with real API calls (needs keys, uses tokens, answers can vary between runs):
```
cd backend
python -m evals.run                    # all providers, all notes
python -m evals.run --provider groq --runs 5 --show-raw
```
It prints PASS or FAIL per note and provider with the response time, and marks calls slower than 2 seconds.

### Logs
Logs are written to the console and to `LOG_DIR` (default `backend/logs/`): `extractions.log` has one JSON record per extraction (full note text and raw LLM response), `app.log` has general events. They contain full meeting notes, so do not share or commit them.

Deployment notes: see `docs/deployment.md`.

## 2. What I would do differently with a full week
To be filled in.

## 3. One decision I am not fully confident about
To be filled in.

## 4. One thing I deliberately skipped, and why
To be filled in.
