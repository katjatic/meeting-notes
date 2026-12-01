import { describe, expect, it } from 'vitest'
import { makeItem, makeNote } from '../test/factories'
import {
  buildRows,
  filterRows,
  listAssigneeNames,
  normalizeForSearch,
  sortRowsByDueDate,
  type ActionRow,
} from './rows'

function rowOf(overrides: Parameters<typeof makeItem>[0] = {}): ActionRow {
  const item = makeItem(overrides)
  return { item, note: makeNote({ action_items: [item] }) }
}

const tasks = (rows: ActionRow[]) => rows.map(({ item }) => item.task)

describe('buildRows', () => {
  it('lists every item together with the meeting it came from', () => {
    const first = makeNote({ action_items: [makeItem({ task: 'A' }), makeItem({ task: 'B' })] })
    const second = makeNote({ action_items: [makeItem({ task: 'C' })] })

    const rows = buildRows([first, second])

    expect(tasks(rows)).toEqual(['A', 'B', 'C'])
    expect(rows[1].note).toBe(first)
    expect(rows[2].note).toBe(second)
  })

  it('gives no rows for notes without action items', () => {
    expect(buildRows([makeNote({ action_items: [] })])).toEqual([])
  })
})

describe('normalizeForSearch', () => {
  it('ignores case, diacritics and surrounding spaces', () => {
    expect(normalizeForSearch('  Češnja ŠUŠTAR ')).toBe('cesnja sustar')
  })
})

describe('filterRows', () => {
  const none = { showCompleted: true, name: '', query: '' }

  it('hides completed tasks unless they are asked for', () => {
    const rows = [rowOf({ task: 'Open' }), rowOf({ task: 'Closed', done: true })]

    expect(tasks(filterRows(rows, { ...none, showCompleted: false }))).toEqual(['Open'])
    expect(tasks(filterRows(rows, { ...none, showCompleted: true }))).toEqual(['Open', 'Closed'])
  })

  it('filters by name, ignoring case and diacritics', () => {
    const rows = [
      rowOf({ task: 'One', assignee: 'Žan Novak' }),
      rowOf({ task: 'Two', assignee: 'Ana' }),
    ]

    expect(tasks(filterRows(rows, { ...none, name: 'zan' }))).toEqual(['One'])
    expect(tasks(filterRows(rows, { ...none, name: 'ANA' }))).toEqual(['Two'])
  })

  it('matches a part of a name', () => {
    const rows = [rowOf({ task: 'One', assignee: 'Janez Novak' })]

    expect(filterRows(rows, { ...none, name: 'nov' })).toHaveLength(1)
  })

  it('finds tasks by what the Who column shows: Everyone and Unassigned', () => {
    const rows = [
      rowOf({ task: 'All', assignee: null, assigned_to_everyone: true }),
      rowOf({ task: 'Nobody', assignee: null }),
      rowOf({ task: 'Ana task', assignee: 'Ana' }),
    ]

    expect(tasks(filterRows(rows, { ...none, name: 'everyone' }))).toEqual(['All'])
    expect(tasks(filterRows(rows, { ...none, name: 'unassigned' }))).toEqual(['Nobody'])
  })

  it('searches the text of the task', () => {
    const rows = [rowOf({ task: 'Send the report' }), rowOf({ task: 'Fix the login bug' })]

    expect(tasks(filterRows(rows, { ...none, query: 'LOGIN' }))).toEqual(['Fix the login bug'])
  })

  it('combines all the filters', () => {
    const rows = [
      rowOf({ task: 'Report A', assignee: 'Ana' }),
      rowOf({ task: 'Report B', assignee: 'Janez' }),
      rowOf({ task: 'Report C', assignee: 'Ana', done: true }),
      rowOf({ task: 'Other', assignee: 'Ana' }),
    ]

    const result = filterRows(rows, { showCompleted: false, name: 'ana', query: 'report' })

    expect(tasks(result)).toEqual(['Report A'])
  })

  it('does not filter on empty or blank values', () => {
    const rows = [rowOf(), rowOf()]

    expect(filterRows(rows, { ...none, name: '  ', query: ' ' })).toHaveLength(2)
  })
})

describe('sortRowsByDueDate', () => {
  const rows = [
    rowOf({ task: 'No date 1' }),
    rowOf({ task: 'Dec 8', due_date: '2026-12-08' }),
    rowOf({ task: 'Only words', due_text: 'next week' }),
    rowOf({ task: 'Dec 2', due_date: '2026-12-02' }),
    rowOf({ task: 'Dec 5', due_date: '2026-12-05' }),
  ]

  it('puts the earliest date first', () => {
    expect(tasks(sortRowsByDueDate(rows, 'asc')).slice(0, 3)).toEqual(['Dec 2', 'Dec 5', 'Dec 8'])
  })

  it('puts the latest date first when descending', () => {
    expect(tasks(sortRowsByDueDate(rows, 'desc')).slice(0, 3)).toEqual(['Dec 8', 'Dec 5', 'Dec 2'])
  })

  it.each(['asc', 'desc'] as const)(
    'keeps the rows without an exact date at the end (%s), in their original order',
    (direction) => {
      const sorted = tasks(sortRowsByDueDate(rows, direction))

      expect(sorted.slice(3)).toEqual(['No date 1', 'Only words'])
    },
  )

  it('keeps rows with the same date in their original order', () => {
    const same = [
      rowOf({ task: 'First', due_date: '2026-12-02' }),
      rowOf({ task: 'Second', due_date: '2026-12-02' }),
    ]

    expect(tasks(sortRowsByDueDate(same, 'asc'))).toEqual(['First', 'Second'])
    expect(tasks(sortRowsByDueDate(same, 'desc'))).toEqual(['First', 'Second'])
  })

  it('sorts across a change of the year', () => {
    const years = [
      rowOf({ task: '2027', due_date: '2027-01-02' }),
      rowOf({ task: '2026', due_date: '2026-12-30' }),
    ]

    expect(tasks(sortRowsByDueDate(years, 'asc'))).toEqual(['2026', '2027'])
  })

  it('does not change the list it was given', () => {
    const copy = [...rows]

    sortRowsByDueDate(rows, 'asc')

    expect(rows).toEqual(copy)
  })
})

describe('listAssigneeNames', () => {
  it('lists each name once, sorted, as the table shows them', () => {
    const rows = [
      rowOf({ assignee: 'Janez' }),
      rowOf({ assignee: 'Ana' }),
      rowOf({ assignee: 'Janez' }),
      rowOf({ assignee: null }),
      rowOf({ assignee: null, assigned_to_everyone: true }),
    ]

    expect(listAssigneeNames(rows)).toEqual(['Ana', 'Everyone', 'Janez', 'Unassigned'])
  })
})
