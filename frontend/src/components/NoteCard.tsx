import { useEffect, useState } from 'react'
import { copyText } from '../lib/clipboard'
import { describeNote, formatActionItemsAsText } from '../lib/format'
import type { ActionItem, Note } from '../types/notes'
import { ActionItemRow } from './ActionItemRow'

const COPY_STATUS_DURATION_MS = 2500

interface NoteCardProps {
  note: Note
  onToggle: (item: ActionItem) => Promise<void>
}

export function NoteCard({ note, onToggle }: NoteCardProps) {
  const [copyStatus, setCopyStatus] = useState<string | null>(null)

  // The status message disappears on its own, so an old "Copied" is never misleading.
  useEffect(() => {
    if (copyStatus === null) return
    const timer = setTimeout(() => setCopyStatus(null), COPY_STATUS_DURATION_MS)
    return () => clearTimeout(timer)
  }, [copyStatus])

  async function handleCopy(what: string, text: string) {
    const copied = await copyText(text)
    setCopyStatus(copied ? `Copied ${what}.` : 'Copying failed. Select the text and copy it by hand.')
  }

  return (
    <article className="card note-card">
      <header className="note-card-header">
        <h3>{describeNote(note)}</h3>
        {note.author && <p className="hint">by {note.author}</p>}
      </header>

      {note.action_items.length === 0 ? (
        <p className="hint">No action items were found in these notes.</p>
      ) : (
        <ul className="action-items">
          {note.action_items.map((item) => (
            <ActionItemRow key={item.id} item={item} onToggle={onToggle} />
          ))}
        </ul>
      )}

      <details className="original-notes">
        <summary>Original notes</summary>
        <pre>{note.text}</pre>
      </details>

      <div className="actions">
        <button
          type="button"
          className="button button-secondary"
          onClick={() => handleCopy('the notes', note.text)}
        >
          Copy notes
        </button>
        <button
          type="button"
          className="button button-secondary"
          onClick={() => handleCopy('the action items', formatActionItemsAsText(note))}
        >
          Copy action items
        </button>
        <span role="status" className="hint">
          {copyStatus}
        </span>
      </div>
    </article>
  )
}
