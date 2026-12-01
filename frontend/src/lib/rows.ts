import type { ActionItem, Note } from '../types/notes'
import { describeAssignee } from './format'

// One line of the table: an action item together with the meeting it came from.
export interface ActionRow {
  item: ActionItem
  note: Note
}

export type SortDirection = 'asc' | 'desc'

export interface RowFilters {
  showCompleted: boolean
  name: string
  query: string
}

export function buildRows(notes: Note[]): ActionRow[] {
  return notes.flatMap((note) => note.action_items.map((item) => ({ item, note })))
}

// "Češnja" and "cesnja" must find each other: letters are compared without diacritics and case.
export function normalizeForSearch(text: string): string {
  return text
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()
    .trim()
}

export function filterRows(rows: ActionRow[], filters: RowFilters): ActionRow[] {
  const name = normalizeForSearch(filters.name)
  const query = normalizeForSearch(filters.query)
  return rows.filter(({ item }) => {
    if (!filters.showCompleted && item.done) return false
    // The name is matched against what the table shows in the "Who" column.
    if (name && !normalizeForSearch(describeAssignee(item)).includes(name)) return false
    if (query && !normalizeForSearch(item.task).includes(query)) return false
    return true
  })
}

// Sorted by due date. Rows without an exact date always stay at the end, in both directions,
// in the order they came in (newest meeting first). Array.sort is stable, so rows with the
// same date also keep their order.
export function sortRowsByDueDate(rows: ActionRow[], direction: SortDirection): ActionRow[] {
  const dated = rows.filter(({ item }) => item.due_date !== null)
  const undated = rows.filter(({ item }) => item.due_date === null)
  const sign = direction === 'asc' ? 1 : -1
  dated.sort((a, b) => sign * (a.item.due_date as string).localeCompare(b.item.due_date as string))
  return [...dated, ...undated]
}

// The names offered in the filter: what the "Who" column shows, without duplicates.
export function listAssigneeNames(rows: ActionRow[]): string[] {
  const names = new Set(rows.map(({ item }) => describeAssignee(item)))
  return [...names].sort((a, b) => a.localeCompare(b))
}
