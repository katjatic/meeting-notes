# Meeting Notes to Action Items

An internal tool that turns raw meeting notes into a list of action items. The user pastes free text, the backend asks an LLM (Groq, with Google AI Studio as fallback) for structured action items, saves them, and the UI lets the user mark them done.

## 1. How to run the project

Prerequisites: Python 3.11+, Node.js 22.22+ (or 24.15+, or 26+).

### Configuration
1. Copy `.env.example` to `.env` in the project root.
2. Fill in `GROQ_API_KEY` (primary provider) and `GOOGLE_API_KEY` (fallback). Without any key the app starts, but an extraction returns `502`. With only one key, that provider is used alone. When a provider reports that its usage limit (for example the daily limit) is reached, the other one is used first until the limit is over.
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
Open http://localhost:5173. The backend must be running on port 8000: the dev server forwards `/notes` and `/action-items` to it, so no extra setup is needed. If the page says it cannot reach the server, start the backend first.

### Using the app
The page has two tabs.

**New notes**
1. Paste or type the meeting notes, or click **Import .txt file** (the text is put into the field, so you can edit it before sending; a file over 20,000 characters is refused, never cut).
2. Optionally enter the **meeting date** (it turns "by Friday" into a date; a line such as `Datum: 1. 12. 2026` inside the notes works too) and **your name** (so that "I" or "jaz" in the notes is assigned to you; the name is remembered in the browser).
3. Click **Extract action items**. If there is no meeting date (neither in the field nor on a `Datum:` line in the notes), a warning asks you to confirm: the deadlines are then counted from today. The page then switches to the second tab and tells how many tasks were found.

**Action items** (a table: What, Who, When, Done, Details)
- The icon button in the **Done** column marks a task as done (or not done again). Done tasks are hidden unless **Show completed** is ticked.
- **When** shows the due date as a date. Click it to sort by date; tasks without an exact date (shown as "—", the words of the notes are in the tooltip and in the details) always stay at the end. If you do not enter a meeting date, relative dates such as "by Friday" are counted from today.
- The two fields under the column titles filter the table: **Search** (the What column) and **Name** (the Who column, also finds "Everyone" and "Unassigned"; a task for several people is found under each of their names).
- The arrow in the **Details** column opens the meeting details: meeting date, when the notes were added, who added them, and the original notes in a scrollable field with **Copy notes**.
- **Delete task…** (in the details) removes a task for good. A window asks you to type the word `delete` first. The notes the task came from stay.
- **Copy list** copies the tasks that are shown as plain text.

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
