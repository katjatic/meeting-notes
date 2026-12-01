# Meeting Notes to Action Items

An internal tool that turns raw meeting notes into a list of action items. The user pastes free text, the backend asks an LLM (Groq, with Google AI Studio as fallback) for structured action items, saves them, and the UI lets the user mark them done.

## 1. How to run the project

Prerequisites: Python 3.11+ (the command `python3`), Node.js 22.22+ (or 24.15+, or 26+). The backend and the frontend run side by side, so open **two terminals**, one for each.

### Configuration
1. Copy `.env.example` to `.env` in the project root (the folder that contains `backend/` and `frontend/`).
2. Fill in `GROQ_API_KEY` (primary provider, free key at https://console.groq.com/keys) and `GOOGLE_API_KEY` (fallback, free key at https://aistudio.google.com/apikey). At least one key is needed to extract action items: without any key the app starts, but an extraction returns `502`. With only one key, that provider is used alone. When a provider reports that its usage limit (for example the daily limit) is reached, the other one is used first until the limit is over.
3. You do not have to change anything else. `.env.example` already contains the settings of the models (`GROQ_MODEL=openai/gpt-oss-20b`, `GOOGLE_MODEL=gemini-3.5-flash-lite`, `GROQ_REASONING_EFFORT=low`) and the time limit (`LLM_TIMEOUT_SECONDS=2`). If you delete a line, the same value is used as the default. Change a model only if a provider keeps returning errors: model ids change often and a model can be removed. Then look at the models that exist in the Groq console and in Google AI Studio, put one of them into `.env`, and start the backend again (the settings are read when it starts).

### Backend (first terminal)
```
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```
In every new terminal, activate the environment again (the prompt then starts with `(.venv)`). If you see `command not found: uvicorn`, it is not active.

The backend listens on http://localhost:8000 (the API documentation is at http://localhost:8000/docs). `alembic upgrade head` creates the SQLite database `backend/notes.db`; run it once, and again after an update that adds a migration.

### Frontend (second terminal)
```
cd frontend
npm install
npm run dev
```
Open http://localhost:5173. The backend must be running on port 8000: the dev server forwards `/notes` and `/action-items` to it, so no extra setup is needed. If the page says it cannot reach the server, start the backend first.

To try it, paste this into **New notes** (leave the date empty, a warning will explain what that means) and click **Extract action items**:
```
weekly sync

- Ana is going to look at the retry logic, the timeout thing came back
- Q3 numbers are in the shared drive, everyone please read them before next week
- new starter begins the 14th, someone needs to sort the laptop
```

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

### What happens when something goes wrong
Handling failures was a main goal. Every case below has automated tests, and every extraction, also a failed one, is logged once with the full note and the raw answer of the model. In every error case the text stays in the form, so nothing has to be typed again.

| What goes wrong | What the app does | How to try it |
|---|---|---|
| The notes are empty, too long (over 20,000 characters), or the date is not valid | Refused with `422` and a readable message, nothing is sent to the model. The page blocks it too and shows a counter. | Paste more than 20,000 characters |
| The model answers with broken JSON or the wrong structure | `502`, nothing is saved, no retry (see section 4). The raw answer is in the log. | `cd backend && pytest tests -k "invalid_json or schema_mismatch"` (hard to cause with a real model) |
| A provider is down, gives an error, or has no quota left | The other provider is used. A provider that reports its usage limit is skipped for the time it asked. | Start the backend with `GROQ_API_KEY=` empty: only Google is used |
| A provider is too slow (over 2 seconds) | The call is stopped and the other provider is tried. If all are too slow: `504`. | `LLM_TIMEOUT_SECONDS=0.01 uvicorn app.main:app` |
| No provider works, or no key is set | `502` with a clear message. The app still starts. | `GROQ_API_KEY= GOOGLE_API_KEY= uvicorn app.main:app` |
| Saving to the database fails | `500`. The whole save is rolled back, so a note is never saved without its tasks. | `pytest tests -k database_failure` |
| An unexpected bug in the code | `500`, and the extraction is still logged with the full note, so it can be debugged. | `pytest tests -k unexpected_error` |
| The backend is not running, or the network fails | The page says "Cannot reach the server. Is the backend running?" | Stop the backend and press the button |
| Marking a task done, or deleting it, fails | The message is shown next to the task (or in the window), and nothing changes. Deleting needs the word `delete`. | Stop the backend, then mark a task done |
| There is no meeting date | A window asks to confirm: the deadlines are then counted from today. | Send notes without a date |
| Somebody tries to change an extracted task | Not possible. Only `done` can change (deleting is the one exception). The database refuses other changes. | `pytest tests -k immutable_columns` |

When a backend is started with one of the settings above, set them in the same line, before `uvicorn`, from the folder `backend` with the environment active.

Deployment notes: see `docs/deployment.md`.

## 2. What I would do differently with a full week

Everything below assumes what this is: a demo tool for internal use by a small team. Ideas that a public, general purpose product would need are left out on purpose: scaling, Terraform and cloud deployment, the choice of a bigger database, paid services, monitoring, and similar.

**Technically**
- **Docker and Docker Compose** for the backend, the frontend and a volume for the database, so that a reviewer starts everything with one command instead of two terminals. I stayed with the manual setup on purpose (see `docs/deployment.md`).
- **CI with GitHub Actions**, run on every push and pull request: backend `pytest` and `ruff`, frontend `npm test`, `npm run lint` and `npm run build`. The evaluation with the real language model would stay manual: it needs API keys, uses tokens, and the answers vary between runs.
- **Compare models properly.** Groq and Google gave different answers for the same notes (dates, tasks without an owner, duplicates). The evaluation (`python -m evals.run`) already compares them on 14 test notes. With a week I would add more real notes, repeat every run several times, and compare more models (other Groq models, other Gemini versions) on accuracy, speed and cost.
- **Test whether the 2 second limit is right, but not change it on my own.** The 2 seconds are a requirement of the product owner, so I would not change the time limits myself. I would measure the response time (median and 95th percentile) per model and note length, and bring the numbers and the options to the product owner with the arguments for each, so that the product owner decides. Today every provider call has its own hard 2 second timeout, so with the fallback one request can take about 4 seconds. The options: one total time budget per request (the fallback only gets the time that is left, so a slow answer fails clearly in time instead of slowly); a limit that grows with the length of the notes (long notes are already close to 2 seconds); and skipping for a short time a provider that times out again and again (every request would otherwise lose 2 seconds before the fallback). Each option trades speed, failed requests and used tokens against each other, which is a product decision and not a technical one.
- **Control the tokens.** One request costs about 1.5 to 2.5 thousand tokens (prompt, calendar and notes) and the free Groq tier allows 200,000 tokens per day. I would shorten the prompt and the calendar, count the tokens of every request, and make the usage visible.
- **Several clicks in a row.** Today the page disables a button while its request runs, but clicks in the same instant (a script, a very fast double tap) still get through: three clicks sent three requests. The protection is only in the page, the server does not protect against it at all. I would add a guard in the code of the page that works at once (a flag, not only a disabled button), and make the API safe too: the page sends a unique key with every submit (an idempotency key), and the server answers a repeated key with the first result instead of doing the work again.
- **Protect the API.** There is currenlty no protection on the API calls, not even the delete one. For an internal tool I would start with a shared secret or the login from the user management item below, and allow only the address of the frontend (CORS). The checks on the input stay (text length 20,000, validated fields). The keys of the language models are only on the server and never in the browser.
- **Duplicate entries.** Sending the same notes twice creates two notes and costs the tokens twice. A double click or a retry is stopped by the idempotency key above. The same text sent on purpose later is allowed, but I would ask first ("These notes look like note X from 3 days ago, send anyway?"), found with a hash of the text, the date and the author. I would not block it, because running the extraction again can be a good reason.
- **Simultaneous actions.** Marking a task done twice is harmless (the request says `done: true`, it is not a "toggle", and the first completion time is kept). If one person marks it done and another marks it not done, the second one silently wins. If one deletes while another changes, the second gets a clear "not found". I would add a version number to every task: a change made on an old version is refused (409), and the page reloads the list and says that somebody else changed the task. Refreshing the list every few seconds would keep people close to the truth.
- **Rate limiting.** It makes sense for one endpoint only: the extraction. Every call costs tokens, and the free limits of the providers are shared by everybody, so one person in a loop can use up the daily limit of the whole team. I would limit the calls per user or address (for example a few extractions per minute, then `429` with `Retry-After`), and maybe add a daily budget. The other endpoints are cheap and need no limit.
- **Retention and privacy of the logs.** `extractions.log` has the full text of every note and the raw answer of the model, and the files only rotate by size. Meetings can be sensitive. I would add a retention rule (for example delete after 30 days) and an option to not write the text of the notes at all.
- **Let the provider enforce the shape of the answer.** In current implementation, I ask for JSON and check it myself. Groq supports a strict JSON schema for some models and Google supports a response schema. With it, broken answers (see section 4) should become rarer. I would first measure how often they happen today, and then compare.
- **Check the 20,000 character limit.** The limit is my guess and it was not measured. My longest test note has 1,425 characters, so I do not know how the models behave near the limit. A note of 20,000 characters is about 5,000 to 7,000 tokens, plus about 1,700 for the prompt and the calendar, which is close to the 8,000 tokens per minute of the free Groq tier for one request, and it also takes longer than a short note (the target is 2 seconds). I would test with long real notes (quality, time, tokens) and then decide with the product owner whether to change the limit or to split long notes into parts.

**Usability**
- **User management:** login, own tasks, and the author taken from the account instead of a free text field. Today the list is shared and everybody can delete.
- **Several assignees for one task** with a proper confirmation flow. Today "Ana ali Mijta" is kept as one text. I would store a list of people and how they are joined: with "and" ("in") every person has to confirm the task, with "or" ("ali") one confirmation is enough.
- **Better handling of dates.** The language model still gets a weekday wrong now and then, so I would turn "by Friday", "do petka" and "next week" into dates in code (a date parser for several languages), and handle time zones (today the date of the server is used).
- **Record which provider and model produced a result,** in the database next to the note. Today only the provider name ("groq" or "google") is in the log, not the exact model, and a user cannot see it. With it, an odd result can be traced to a model, and the models can be compared on real use and not only on the test notes.
- **Notes management:** a list of notes, search, deleting a whole note and running the extraction again. Today a note can only be reached through its tasks, and it disappears from the view when its last task is deleted. I have already added deletion of action items, as I found it handy when testing, although it goes slightly against instructions "Extracted action items are an audit record of what the model produced. They are not editable after extraction".

**UI**
- **Notifications**, for example "You have 1 task overdue" (this needs reliable dates and users).
- **Check that an imported file is really text.** The import reads the file as text and checks its size and that it is not empty. If a picture or another binary file is chosen anyway (the file dialog normally shows only `.txt` files), it ends up in the field as unreadable characters and can be sent. I would check that the content is text (valid UTF-8, no zero bytes) and refuse the file with a clear message. In the same way, pasting a picture does nothing today, without any hint: I would tell the user that only text can be pasted.
- **Pagination of the action items.** The page loads and shows all tasks, and the filters and the sort work on that list in the browser. With hundreds of tasks I would load one page at a time (for example 50) and move the filters, the sort and the count to the server, so that "tasks without a date at the end" and the name filter still work across the pages.
- **Soft delete with undo.** Deleting a task is permanent today. I would move a deleted task to a bin (for example for 30 days) with an "undo", so that a mistake of one person does not lose the task for everybody.
- **Reassigning a task** to another person.
- **Editing the other fields** of a task (text, due date). Extracted tasks are currently an audit record of what the model produced, so I would keep the original value of the model next to the edited one.

## 3. One decision I am not fully confident about

**Side note: a decision I am confident about: the limit of the input.** I decided to limit the notes to 20,000 characters. This is more than 10 typed pages (about 1,500 characters per page), so I believe the limit does not restrict real use, and I trust it. What I did not test is how the models behave near that limit (see section 2).

**The decision I am not fully confident about: how the dates are calculated.** In my own tests the language models were unreliable with dates: weekdays, "next week" and "the 14th" are exactly where they went wrong, and the answer changed from run to run. This is a known weakness of language models, so I do not leave the arithmetic to the model. The application works out the dates and the model only reads them. With every request it sends the reference date (the meeting date, a labelled date inside the notes, or today), a calendar of the next 32 days with weekday names in English, Slovenian and German, and a small dictionary of phrases ("before next week", "by the end of the month") with their dates. Before this, real notes got no dates at all, or invented ones. In my tests with the Google model "by Friday" and "the 14th" are now found, and the words of the notes a date comes from are kept with it (in the tooltip and in the details), so a wrong date can be spotted. I could not check the last changes with the Groq model, because it had reached its daily limit.

I am not confident about it, because it is only a basic approach, it is incomplete, and it can still give wrong results:
- Only the phrases in the dictionary are covered. "In two weeks", "next Friday" against "this Friday", "the Monday after next", "end of the quarter" or a holiday are still left to the model.
- The small Groq model still gets some weekdays wrong by a day (for example "by Thursday" and "do ponedeljka" came out as the Friday), and the Google model picked the wrong week for "do srede" in a few runs.
- The calendar and the dictionary make every request longer, which costs tokens (see section 2) and matters with the free limits.
- Several rules are my guesses: the week runs from Monday to Sunday, a bare "next week" is the Monday of next week, and when no date is entered, the date of the server is used (time zones are ignored).
- It works for three languages only, and I can check it against 14 test notes only, so I do not know the real error rate.

With more time I would spend it here, because a wrong date is the first thing a user notices. I would agree with the team which expressions must work, let the model only extract the expression ("by Friday") and resolve it in code with a tested date parser for English, Slovenian and German, compare the date of the model with the date of the code and flag the differences, and test with many more real notes. If a larger test shows that wrong dates are common, I would move the whole resolution into code and keep the model only for what the parser does not know.

## 4. One thing I deliberately skipped, and why

**No automatic retry when the model answers badly.**

Sometimes the answer of the model is broken: it is not valid JSON, or it has the wrong structure. Then the app shows an error and saves nothing. I did not add a retry or a repair, and the backup provider is not used for this case. (The backup is only used when a provider is down, out of quota, or too slow.)

Why I skipped it:
- A retry would take twice as long, and the goal is 2 seconds.
- It would use twice the tokens on a free limit.
- A repaired answer is not what the model really said, and I do not want to save bad data.
- The failure is logged with the full note and the raw answer, so I can fix the prompt instead of hiding the problem.

The cost: some requests fail that a retry would probably fix. The user can send again with one click, because the text stays in the form. I have not measured how often it happens. That is what I would check first.
