import { useState, type ChangeEvent, type FormEvent } from 'react'
import { ApiError } from '../api/client'
import { extractNotes } from '../api/notes'
import { readFileAsText } from '../lib/files'
import { MAX_AUTHOR_LENGTH, MAX_NOTE_LENGTH } from '../lib/limits'
import { findMeetingDateInText } from '../lib/meetingDate'
import type { Note } from '../types/notes'
import { ConfirmDialog } from './ConfirmDialog'
import { ErrorMessage } from './ErrorMessage'

const AUTHOR_STORAGE_KEY = 'notes.author'

// Storage can be unavailable (private mode, blocked cookies): the form must work without it.
function readStoredAuthor(): string {
  try {
    return localStorage.getItem(AUTHOR_STORAGE_KEY) ?? ''
  } catch {
    return ''
  }
}

function storeAuthor(author: string): void {
  try {
    localStorage.setItem(AUTHOR_STORAGE_KEY, author)
  } catch {
    // Not remembering the name is not an error.
  }
}

// The backend counts characters, not UTF-16 units, so an emoji must count as one.
function countCharacters(text: string): number {
  return Array.from(text).length
}

interface NoteFormProps {
  onExtracted: (note: Note) => void
}

export function NoteForm({ onExtracted }: NoteFormProps) {
  const [text, setText] = useState('')
  const [meetingDate, setMeetingDate] = useState('')
  const [author, setAuthor] = useState(readStoredAuthor)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [importInfo, setImportInfo] = useState<string | null>(null)
  const [isAskingAboutDate, setIsAskingAboutDate] = useState(false)

  const characterCount = countCharacters(text)
  const isTooLong = characterCount > MAX_NOTE_LENGTH
  const canSubmit = text.trim().length > 0 && !isTooLong && !isSubmitting

  async function handleFileChosen(event: ChangeEvent<HTMLInputElement>) {
    const input = event.target
    const file = input.files?.[0]
    // Reset the input so that choosing the same file again still triggers a change.
    input.value = ''
    if (!file) return

    setError(null)
    setImportInfo(null)
    try {
      const content = (await readFileAsText(file)).replace(/^﻿/, '')
      const length = countCharacters(content)
      if (content.trim().length === 0) {
        setError(`The file ${file.name} is empty. Nothing was imported.`)
      } else if (length > MAX_NOTE_LENGTH) {
        // Never cut the text: the user would not know what was lost.
        setError(
          `The file ${file.name} has ${length.toLocaleString('en-GB')} characters, the maximum is ${MAX_NOTE_LENGTH.toLocaleString('en-GB')}. Nothing was imported.`,
        )
      } else {
        setText(content)
        setImportInfo(`Imported ${file.name} (${length.toLocaleString('en-GB')} characters).`)
      }
    } catch (readError) {
      setError(readError instanceof Error ? readError.message : 'The file could not be read.')
    }
  }

  // Without a meeting date the deadlines ("by Friday") are counted from today. The warning is
  // pointless when the notes carry the date on a labelled line, so it is skipped then.
  const hasMeetingDate = meetingDate !== '' || findMeetingDateInText(text) !== null

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!canSubmit) return
    if (!hasMeetingDate) {
      setIsAskingAboutDate(true)
      return
    }
    void sendNotes()
  }

  function handleSendAnyway() {
    setIsAskingAboutDate(false)
    void sendNotes()
  }

  async function sendNotes() {
    setIsSubmitting(true)
    setError(null)
    try {
      const note = await extractNotes({
        text: text.trim(),
        // Empty values are left out of the request, the fields are optional.
        meeting_date: meetingDate || undefined,
        author: author.trim() || undefined,
      })
      storeAuthor(author.trim())
      onExtracted(note)
      setText('')
      setMeetingDate('')
      setImportInfo(null)
    } catch (submitError) {
      // The text stays in the form so nothing has to be typed again.
      setError(
        submitError instanceof ApiError
          ? submitError.message
          : 'Something went wrong. Please try again.',
      )
    } finally {
      setIsSubmitting(false)
    }
  }

  function handleClear() {
    setText('')
    setMeetingDate('')
    setError(null)
    setImportInfo(null)
  }

  return (
    <form className="note-form" onSubmit={handleSubmit} aria-busy={isSubmitting}>
      <h2>New meeting notes</h2>

      <div className="field">
        <label htmlFor="note-text">Notes</label>
        <textarea
          id="note-text"
          value={text}
          onChange={(event) => setText(event.target.value)}
          rows={12}
          placeholder="Paste or type the notes here, or import a .txt file."
          disabled={isSubmitting}
        />
        <div className="field-footer">
          <span className={isTooLong ? 'counter counter-over' : 'counter'}>
            {characterCount.toLocaleString('en-GB')} / {MAX_NOTE_LENGTH.toLocaleString('en-GB')}
          </span>
          <label className="button button-secondary file-button">
            Import .txt file
            <input
              type="file"
              accept=".txt,text/plain"
              onChange={handleFileChosen}
              disabled={isSubmitting}
              className="visually-hidden"
            />
          </label>
        </div>
        {importInfo && <p className="info">{importInfo}</p>}
      </div>

      <div className="field-row">
        <div className="field">
          <label htmlFor="meeting-date">Meeting date (optional)</label>
          <input
            id="meeting-date"
            type="date"
            value={meetingDate}
            onChange={(event) => setMeetingDate(event.target.value)}
            disabled={isSubmitting}
          />
          <p className="hint">
            Turns "by Friday" into a date. A line such as "Datum: 1. 12. 2026" in the notes works
            too.
          </p>
        </div>

        <div className="field">
          <label htmlFor="author">Your name (optional)</label>
          <input
            id="author"
            type="text"
            value={author}
            maxLength={MAX_AUTHOR_LENGTH}
            onChange={(event) => setAuthor(event.target.value)}
            disabled={isSubmitting}
          />
          <p className="hint">So that "I" or "jaz" in the notes is assigned to you.</p>
        </div>
      </div>

      <ErrorMessage message={isTooLong ? `The notes are too long: the maximum is ${MAX_NOTE_LENGTH.toLocaleString('en-GB')} characters.` : error} />

      {isAskingAboutDate && (
        <ConfirmDialog
          title="No meeting date"
          confirmLabel="Send anyway"
          cancelLabel="Go back"
          onConfirm={handleSendAnyway}
          onCancel={() => setIsAskingAboutDate(false)}
        >
          <p>
            Without the date of the meeting the deadlines in the notes (for example "by Friday")
            cannot be worked out exactly. They will be counted from <strong>today</strong>, which is
            wrong if the meeting took place on another day.
          </p>
          <p>
            Enter the date in the field, or write a line such as "Datum: 1. 12. 2026" in the notes.
            If the date is already part of the notes in another way, you can ignore this warning.
          </p>
        </ConfirmDialog>
      )}

      <div className="actions">
        <button type="submit" className="button" disabled={!canSubmit}>
          {isSubmitting ? 'Extracting…' : 'Extract action items'}
        </button>
        <button
          type="button"
          className="button button-secondary"
          onClick={handleClear}
          disabled={isSubmitting}
        >
          Clear
        </button>
      </div>
    </form>
  )
}
