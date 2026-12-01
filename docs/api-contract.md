# API contract

This is the contract that tests, backend, and frontend are built against. The Pydantic models in `backend/app/schemas/` and the TypeScript types in `frontend/src/types/notes.ts` must match it. Change all of them together.

## Endpoints

### POST /notes/extract
Extract action items from raw meeting notes, save the note and its items, and return them.

Request body:
```json
{ "text": "raw meeting notes", "meeting_date": "2026-12-01", "author": "Mojca" }
```
- `text`: required, whitespace is stripped, 1 to 20,000 characters.
- `meeting_date`: optional, `YYYY-MM-DD`. Used to convert relative due dates ("Friday") into dates. If it is missing, a labelled date line inside the notes (for example `Datum: 1. 12. 2026`, `Date: 2026-12-01`) is used for the conversion instead, and if there is none, today (the day the notes are submitted, server date) is used. Without a reference date the model cannot turn "by Friday" into a date. The saved `meeting_date` stays what was sent (null when it was not sent).
- `author`: optional, up to 100 characters, the person who submits the notes. A blank value counts as no author. The author is not sent to the language model; it is used when a response is built: a task that the speaker states for themselves ("I", "jaz", "ich") is shown with the author as assignee. The stored item keeps exactly what the model returned ("Jaz"); the assignee is only resolved in the responses. Without an author the assignee is a label in the language of that word: "Avtor zapisnika" ("jaz"), "Notes author" ("I", "me"), "Verfasser des Protokolls" ("ich"). If the notes name the speaker ("Ana: Jaz pripravim ..."), that name is used.

Response `201`:
```json
{
  "id": 1,
  "text": "raw meeting notes",
  "meeting_date": "2026-12-01",
  "author": "Mojca",
  "created_at": "2026-12-01T09:00:00Z",
  "action_items": [
    {
      "id": 1,
      "task": "Send the report",
      "assignee": "Ana",
      "assigned_to_everyone": false,
      "due_date": "2026-12-04",
      "due_text": "Friday",
      "note": null,
      "done": false,
      "completed_at": null
    }
  ]
}
```
An empty `action_items` list is a valid result: the note is saved and `201` is returned.

### GET /notes
Return all saved notes with their action items, newest first. No pagination. Response `200`: a list of the note objects above.

### PATCH /action-items/{id}
Change the `done` status of one action item. Nothing else can change.

Request body: `{ "done": true }`. Any other field is rejected. Response `200`: the updated action item object.

`completed_at` is set by the server and cannot be sent by the client: it is set to the current time (UTC) when the item becomes done, it keeps its original value if the item is already done, and it is `null` again when the item is marked as not done.

### DELETE /action-items/{id}
Delete one action item. This is an explicit decision of the user: the interface asks to type the word `delete` first. Response `204` without a body. The note with its original text stays, even when its last action item is deleted. The deletion is logged (item id, note id and the text of the task); the raw answer of the model stays in the extraction log.

`PUT` on `/action-items/{id}` is not available (`405`).

## Errors
Every error response has the body `{ "detail": "human readable message" }`.

| Status | When |
|---|---|
| 404 | `PATCH` or `DELETE` on an action item that does not exist |
| 405 | `PUT` on an action item |
| 422 | Invalid request: empty or too long `text`, invalid `meeting_date`, extra fields in `PATCH` |
| 502 | The LLM response is unusable (not valid JSON, schema mismatch), or the providers failed |
| 504 | Every provider call that was attempted timed out |
| 500 | The language model answered, but saving to the database failed (nothing is saved), or an unexpected error |

On every `502` and `504`, nothing is saved: the note and its items are saved in one transaction only after the response is validated.

## LLM behaviour
- The dates are worked out by the application, not by the model: it sends the meeting date, a calendar of the following 32 days (the first 14 with weekday names in English, Slovenian and German) and a small dictionary of phrases ("before next week", "by the end of the week/month") with their dates. A due date must come from a deadline stated in the notes for that task, or from the date of an event the task prepares for; the model must not invent one, and a date always comes with the words of the notes it comes from (`due_text`). The model copies a first person word as written ("Jaz"), and the application replaces it with the author or an author label in the responses (not in the database). The raw response is logged unchanged.
- The prompt is `backend/app/prompts/extraction_system_prompt.md`. The expected JSON is described by `backend/app/schemas/llm.py`.
- Each provider call has a hard timeout of 2 seconds (`LLM_TIMEOUT_SECONDS`).
- The fallback provider (Google AI Studio) is used once, and only when the primary provider (Groq) fails: API error, rate limit, or timeout.
- A provider that answers with a usage limit (HTTP 429, for example the daily token limit) is skipped by the next requests for as long as it asked (the `retry-after` header or the text of the error; default 60 seconds, at most 1 hour), so the other provider is primary meanwhile. After that time the configured order applies again. If every provider is limited they are all still tried, in the configured order. The state is kept in memory only. Other failures (timeouts, server errors) do not start a cooldown. An unusable response is never retried and never sent to the fallback.
- With a fallback the total time can exceed the 2 second extraction target. This is logged as `target_missed`.
- Every extraction attempt writes one log record (see CLAUDE.md, Logging).
