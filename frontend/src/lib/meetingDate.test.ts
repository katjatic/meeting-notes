import { describe, expect, it } from 'vitest'
import { findMeetingDateInText } from './meetingDate'

// The same cases as backend/tests/test_meeting_date.py: both sides must agree.
describe('findMeetingDateInText', () => {
  it.each([
    'Datum: 1. 12. 2026',
    'Datum: 1.12.2026',
    'datum: 01.12.2026',
    'Datum sestanka: 1. 12. 2026',
    'Date: 1/12/2026',
    'Meeting date - 2026-12-01',
    '  DATUM:  2026-12-01  ',
  ])('finds the labelled date in "%s"', (line) => {
    expect(findMeetingDateInText(`Weekly sync\n${line}\nAna sends the report.`)).toBe('2026-12-01')
  })

  it.each([
    ['no date at all', 'No date at all.'],
    ['a due date in a sentence', 'Ana pošlje poročilo do 15. 12. 2026.'],
    ['an unlabelled date', 'Sestanek 1. 12. 2026 ob 10h'],
    ['words instead of a date', 'Datum: naslednji torek'],
    ['a day that does not exist', 'Datum: 31. 2. 2026'],
    ['a month that does not exist', 'Datum: 13. 13. 2026'],
    ['an empty text', ''],
    ['a label in the middle of a sentence', 'Date for the audit: 1. 12. 2026 is fixed.'],
  ])('ignores %s', (_name, text) => {
    expect(findMeetingDateInText(text)).toBeNull()
  })

  it('takes the first valid labelled date', () => {
    expect(findMeetingDateInText('Datum: 31. 2. 2026\nDatum: 5. 12. 2026\nDatum: 6. 12. 2026')).toBe(
      '2026-12-05',
    )
  })
})
