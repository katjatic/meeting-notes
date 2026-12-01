// Finds a labelled meeting date inside the notes, like the backend does. This mirrors
// backend/app/services/meeting_date.py (find_meeting_date_in_text): change both together.
//
// Only a labelled line counts ("Datum: 1. 12. 2026", "Date: 2026-12-01"). Any other date in
// the text can just as well be a due date.
const LABEL = '(?:datum(?:\\s+sestanka)?|date|meeting\\s+date)'
const DAY_FIRST = '(\\d{1,2})\\s*[./]\\s*(\\d{1,2})\\s*[./]\\s*(\\d{4})'
const ISO = '(\\d{4})-(\\d{2})-(\\d{2})'
const LABELLED_DATE_LINE = new RegExp(
  `^\\s*${LABEL}\\s*[:\\-]\\s*(?:${DAY_FIRST}|${ISO})\\s*$`,
  'gim',
)

// 31 February must not count as a date.
function isRealDate(year: number, month: number, day: number): boolean {
  const date = new Date(Date.UTC(year, month - 1, day))
  return (
    date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day
  )
}

// The first labelled, valid date as "YYYY-MM-DD", or null.
export function findMeetingDateInText(text: string): string | null {
  for (const match of text.matchAll(LABELLED_DATE_LINE)) {
    const [, dayText, monthText, yearText, isoYear, isoMonth, isoDay] = match
    const [year, month, day] = yearText
      ? [Number(yearText), Number(monthText), Number(dayText)]
      : [Number(isoYear), Number(isoMonth), Number(isoDay)]
    if (isRealDate(year, month, day)) {
      return `${String(year).padStart(4, '0')}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`
    }
  }
  return null
}
