import type { ActionItem, Note } from '../types/notes'

let nextId = 1

export function makeItem(overrides: Partial<ActionItem> = {}): ActionItem {
  return {
    id: nextId++,
    task: 'Send the report',
    assignee: 'Ana',
    assigned_to_everyone: false,
    due_date: null,
    due_text: null,
    note: null,
    done: false,
    completed_at: null,
    ...overrides,
  }
}

export function makeNote(overrides: Partial<Note> = {}): Note {
  return {
    id: nextId++,
    text: 'Ana sends the report by Friday.',
    meeting_date: '2026-12-01',
    author: null,
    created_at: '2026-12-01T09:30:00Z',
    action_items: [makeItem()],
    ...overrides,
  }
}
