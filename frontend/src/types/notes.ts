// These types mirror backend/app/schemas/notes.py. Change both together.
// Dates are ISO strings: "YYYY-MM-DD" for dates, ISO 8601 for timestamps.

export interface ExtractRequest {
  text: string
  meeting_date?: string | null
  author?: string | null
}

export interface ActionItem {
  id: number
  task: string
  assignee: string | null
  assigned_to_everyone: boolean
  due_date: string | null
  due_text: string | null
  note: string | null
  done: boolean
  completed_at: string | null
}

export interface Note {
  id: number
  text: string
  meeting_date: string | null
  author: string | null
  created_at: string
  action_items: ActionItem[]
}

export interface ActionItemUpdate {
  done: boolean
}

export interface ErrorResponse {
  detail: string
}
