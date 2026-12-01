# API contract

This is the contract that tests, backend, and frontend are built against. The Pydantic models in `backend/app/schemas/` and the TypeScript types in `frontend/src/types/notes.ts` must match it. Change all of them together.

## Endpoints

### POST /notes/extract
Extract action items from raw meeting notes, save the note and its items, and return them.

Request body:
```json
{ "text": "raw meeting notes", "meeting_date": "2026-12-01" }
```
- `text`: required, whitespace is stripped, 1 to 20,000 characters.
- `meeting_date`: optional, `YYYY-MM-DD`. Used to convert relative due dates.

Response `201`:
```json
{
  "id": 1,
  "text": "raw meeting notes",
  "meeting_date": "2026-12-01",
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

`PUT` and `DELETE` on `/action-items/{id}` are not available (`405`).

## Errors
Every error response has the body `{ "detail": "human readable message" }`.

| Status | When |
|---|---|
| 404 | `PATCH` on an action item that does not exist |
| 405 | `PUT` or `DELETE` on an action item |
| 422 | Invalid request: empty or too long `text`, invalid `meeting_date`, extra fields in `PATCH` |
| 502 | The LLM response is unusable (not valid JSON, schema mismatch), or the providers failed |
| 504 | Every provider call that was attempted timed out |
| 500 | The language model answered, but saving to the database failed (nothing is saved), or an unexpected error |

On every `502` and `504`, nothing is saved: the note and its items are saved in one transaction only after the response is validated.

## LLM behaviour
- The prompt is `backend/app/prompts/extraction_system_prompt.md`. The expected JSON is described by `backend/app/schemas/llm.py`.
- Each provider call has a hard timeout of 2 seconds (`LLM_TIMEOUT_SECONDS`).
- The fallback provider (Google AI Studio) is used once, and only when the primary provider (Groq) fails: API error, rate limit, or timeout. An unusable response is never retried and never sent to the fallback.
- With a fallback the total time can exceed the 2 second extraction target. This is logged as `target_missed`.
- Every extraction attempt writes one log record (see CLAUDE.md, Logging).
