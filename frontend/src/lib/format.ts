import type { ActionItem, Note } from '../types/notes'

const DATE_FORMAT: Intl.DateTimeFormatOptions = {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  timeZone: 'UTC',
}

// "2026-12-04" -> "4 Dec 2026". The date is read as UTC so that the local time zone can
// never shift it by a day.
export function formatDate(isoDate: string): string {
  return new Date(`${isoDate}T00:00:00Z`).toLocaleDateString('en-GB', DATE_FORMAT)
}

export function formatDateTime(isoDateTime: string): string {
  return new Date(isoDateTime).toLocaleString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

// Who is responsible. The backend already turns "Jaz" into the author or a label.
export function describeAssignee(item: ActionItem): string {
  if (item.assigned_to_everyone) return 'Everyone'
  return item.assignee ?? 'Unassigned'
}

// The due date as a person wants to read it: the date, the original wording, or both.
export function describeDue(item: ActionItem): string | null {
  if (item.due_date && item.due_text) {
    return `${formatDate(item.due_date)} (${item.due_text})`
  }
  if (item.due_date) return formatDate(item.due_date)
  return item.due_text
}

export function describeNote(note: Note): string {
  return note.meeting_date
    ? `Meeting ${formatDate(note.meeting_date)}`
    : `Added ${formatDateTime(note.created_at)}`
}

// Plain text of the action items, for copying into a chat or an email.
export function formatActionItemsAsText(note: Note): string {
  if (note.action_items.length === 0) return 'No action items.'
  return note.action_items
    .map((item) => {
      const due = describeDue(item)
      const details = [describeAssignee(item), due ? `due ${due}` : null].filter(Boolean)
      return `- [${item.done ? 'x' : ' '}] ${item.task} (${details.join(', ')})`
    })
    .join('\n')
}
