import { describe, expect, it } from 'vitest'
import { makeItem, makeNote } from '../test/factories'
import {
  describeAssignee,
  describeDue,
  describeNote,
  formatActionItemsAsText,
  formatDate,
} from './format'

describe('formatDate', () => {
  it('formats an ISO date without shifting the day', () => {
    expect(formatDate('2026-12-04')).toBe('4 Dec 2026')
    expect(formatDate('2027-01-01')).toBe('1 Jan 2027')
  })
})

describe('describeAssignee', () => {
  it('shows the name', () => {
    expect(describeAssignee(makeItem({ assignee: 'Ana' }))).toBe('Ana')
  })

  it('shows Everyone for tasks for all attendees', () => {
    expect(describeAssignee(makeItem({ assignee: null, assigned_to_everyone: true }))).toBe(
      'Everyone',
    )
  })

  it('shows Unassigned when nobody is responsible', () => {
    expect(describeAssignee(makeItem({ assignee: null }))).toBe('Unassigned')
  })

  it('shows labels from the backend as they are', () => {
    expect(describeAssignee(makeItem({ assignee: 'Avtor zapisnika' }))).toBe('Avtor zapisnika')
  })
})

describe('describeDue', () => {
  it('shows the date and the original wording together', () => {
    expect(describeDue(makeItem({ due_date: '2026-12-04', due_text: 'do petka' }))).toBe(
      '4 Dec 2026 (do petka)',
    )
  })

  it('shows only the date', () => {
    expect(describeDue(makeItem({ due_date: '2026-12-04' }))).toBe('4 Dec 2026')
  })

  it('shows only the wording when there is no exact date', () => {
    expect(describeDue(makeItem({ due_text: 'next week' }))).toBe('next week')
  })

  it('shows nothing without a due date', () => {
    expect(describeDue(makeItem())).toBeNull()
  })
})

describe('describeNote', () => {
  it('uses the meeting date when there is one', () => {
    expect(describeNote(makeNote({ meeting_date: '2026-12-01' }))).toBe('Meeting 1 Dec 2026')
  })

  it('falls back to the time the note was added', () => {
    expect(describeNote(makeNote({ meeting_date: null }))).toMatch(/^Added 1 Dec 2026/)
  })
})

describe('formatActionItemsAsText', () => {
  it('lists every item with a checkbox, assignee and due date', () => {
    const note = makeNote({
      action_items: [
        makeItem({ task: 'Send the report', assignee: 'Ana', due_date: '2026-12-04' }),
        makeItem({ task: 'Fix the bug', assignee: null, done: true }),
        makeItem({ task: 'Check keys', assignee: null, assigned_to_everyone: true }),
      ],
    })

    expect(formatActionItemsAsText(note)).toBe(
      [
        '- [ ] Send the report (Ana, due 4 Dec 2026)',
        '- [x] Fix the bug (Unassigned)',
        '- [ ] Check keys (Everyone)',
      ].join('\n'),
    )
  })

  it('says so when there are no action items', () => {
    expect(formatActionItemsAsText(makeNote({ action_items: [] }))).toBe('No action items.')
  })
})
