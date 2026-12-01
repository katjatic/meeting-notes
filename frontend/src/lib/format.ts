import type { ActionItem } from '../types/notes'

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

// The due date, as a date only. "by Friday" is not shown in the table: the backend turns it
// into a date (and the list can be sorted by it). Tasks without an exact date give null.
export function describeDue(item: ActionItem): string | null {
  return item.due_date ? formatDate(item.due_date) : null
}

// Plain text of action items, for copying into a chat or an email.
export function formatItemsAsText(items: ActionItem[]): string {
  if (items.length === 0) return 'No action items.'
  return items
    .map((item) => {
      // A copied list should not lose "next week" just because it is not an exact date.
      const due = describeDue(item) ?? item.due_text
      const details = [describeAssignee(item), due ? `due ${due}` : null].filter(Boolean)
      return `- [${item.done ? 'x' : ' '}] ${item.task} (${details.join(', ')})`
    })
    .join('\n')
}
