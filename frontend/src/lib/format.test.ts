import { describe, expect, it } from 'vitest'
import { makeItem } from '../test/factories'
import { describeAssignee, describeDue, formatDate, formatItemsAsText } from './format'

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
  it('shows only the date, not the words of the notes', () => {
    expect(describeDue(makeItem({ due_date: '2026-12-04', due_text: 'do petka' }))).toBe('4 Dec 2026')
  })

  it('shows the date when there are no words', () => {
    expect(describeDue(makeItem({ due_date: '2026-12-04' }))).toBe('4 Dec 2026')
  })

  it('shows nothing when there is no exact date, even if there are words', () => {
    expect(describeDue(makeItem({ due_text: 'next week' }))).toBeNull()
  })

  it('shows nothing without a due date', () => {
    expect(describeDue(makeItem())).toBeNull()
  })
})

describe('formatItemsAsText', () => {
  it('lists every item with a checkbox, assignee and due date', () => {
    const items = [
      makeItem({ task: 'Send the report', assignee: 'Ana', due_date: '2026-12-04' }),
      makeItem({ task: 'Fix the bug', assignee: null, done: true }),
      makeItem({ task: 'Check keys', assignee: null, assigned_to_everyone: true }),
    ]

    expect(formatItemsAsText(items)).toBe(
      [
        '- [ ] Send the report (Ana, due 4 Dec 2026)',
        '- [x] Fix the bug (Unassigned)',
        '- [ ] Check keys (Everyone)',
      ].join('\n'),
    )
  })

  it('keeps the words of the notes in a copied list when there is no exact date', () => {
    const items = [makeItem({ task: 'Review', assignee: 'Ana', due_text: 'next week' })]

    expect(formatItemsAsText(items)).toBe('- [ ] Review (Ana, due next week)')
  })

  it('prefers the date over the words in a copied list', () => {
    const items = [
      makeItem({ task: 'Send', assignee: 'Ana', due_date: '2026-12-04', due_text: 'by Friday' }),
    ]

    expect(formatItemsAsText(items)).toBe('- [ ] Send (Ana, due 4 Dec 2026)')
  })

  it('says so when there are no action items', () => {
    expect(formatItemsAsText([])).toBe('No action items.')
  })
})
