import { useEffect, useState } from 'react'
import { copyText } from '../lib/clipboard'
import { formatDate, formatDateTime } from '../lib/format'
import type { ActionItem, Note } from '../types/notes'
import { DeleteTaskDialog } from './DeleteTaskDialog'

const COPY_STATUS_DURATION_MS = 2500

interface MeetingDetailsProps {
  item: ActionItem
  note: Note
  onDelete: (item: ActionItem) => Promise<void>
}

// What is known about the meeting of an action item, and the notes it came from.
export function MeetingDetails({ item, note, onDelete }: MeetingDetailsProps) {
  const [copyStatus, setCopyStatus] = useState<string | null>(null)
  const [isDeleting, setIsDeleting] = useState(false)

  // The message disappears on its own, so an old "Copied" is never misleading.
  useEffect(() => {
    if (copyStatus === null) return
    const timer = setTimeout(() => setCopyStatus(null), COPY_STATUS_DURATION_MS)
    return () => clearTimeout(timer)
  }, [copyStatus])

  async function handleCopy() {
    const copied = await copyText(note.text)
    setCopyStatus(copied ? 'Copied the notes.' : 'Copying failed. Select the text and copy it by hand.')
  }

  return (
    <div className="meeting-details">
      <dl className="meeting-facts">
        <div>
          <dt>Meeting date</dt>
          <dd>{note.meeting_date ? formatDate(note.meeting_date) : 'Not given'}</dd>
        </div>
        <div>
          <dt>Notes added</dt>
          <dd>{formatDateTime(note.created_at)}</dd>
        </div>
        <div>
          <dt>Added by</dt>
          <dd>{note.author ?? 'Not given'}</dd>
        </div>
        {item.due_text && (
          <div>
            <dt>Due, as written</dt>
            <dd>{item.due_text}</dd>
          </div>
        )}
        {item.done && item.completed_at && (
          <div>
            <dt>Completed</dt>
            <dd>{formatDateTime(item.completed_at)}</dd>
          </div>
        )}
      </dl>

      <label htmlFor={`notes-${item.id}`} className="details-label">
        Notes of the meeting
      </label>
      {/* A text field of limited height: long notes scroll instead of stretching the table. */}
      <textarea id={`notes-${item.id}`} className="notes-text" readOnly value={note.text} />

      <div className="actions">
        <button type="button" className="button button-secondary" onClick={handleCopy}>
          Copy notes
        </button>
        <span role="status" className="hint">
          {copyStatus}
        </span>
        <button
          type="button"
          className="button button-danger-outline push-right"
          onClick={() => setIsDeleting(true)}
        >
          Delete task…
        </button>
      </div>
      {isDeleting && (
        <DeleteTaskDialog item={item} onDelete={onDelete} onClose={() => setIsDeleting(false)} />
      )}
    </div>
  )
}
