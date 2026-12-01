import { Fragment, useState } from 'react'
import { ApiError } from '../api/client'
import { describeAssignee, describeDue } from '../lib/format'
import type { ActionRow } from '../lib/rows'
import type { ActionItem } from '../types/notes'
import { ErrorMessage } from './ErrorMessage'
import { CheckIcon, ChevronIcon } from './icons'
import { MeetingDetails } from './MeetingDetails'

const COLUMN_COUNT = 5

interface ActionItemTableRowProps {
  row: ActionRow
  isExpanded: boolean
  onToggleExpanded: (itemId: number) => void
  onToggleDone: (item: ActionItem) => Promise<void>
  onDelete: (item: ActionItem) => Promise<void>
}

export function ActionItemTableRow({
  row,
  isExpanded,
  onToggleExpanded,
  onToggleDone,
  onDelete,
}: ActionItemTableRowProps) {
  const { item, note } = row
  const [isBusy, setIsBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleToggleDone() {
    setIsBusy(true)
    setError(null)
    try {
      await onToggleDone(item)
    } catch (toggleError) {
      // The icon keeps the state of the server: nothing changed.
      setError(
        toggleError instanceof ApiError
          ? toggleError.message
          : 'The change could not be saved. Please try again.',
      )
    } finally {
      setIsBusy(false)
    }
  }

  const due = describeDue(item)
  const detailsId = `details-${item.id}`

  return (
    <Fragment>
      <tr className={item.done ? 'row row-done' : 'row'}>
        <td className="cell-what">
          <span className="task">{item.task}</span>
          {item.note && <span className="task-note">{item.note}</span>}
          <ErrorMessage message={error} />
        </td>
        <td>{describeAssignee(item)}</td>
        {/* The words of the notes ("by Friday") are in the tooltip, the date is the value. */}
        <td title={item.due_text ? `As written: ${item.due_text}` : undefined}>
          {due ?? <span className="muted">—</span>}
        </td>
        <td className="cell-icon">
          <button
            type="button"
            className={item.done ? 'icon-button icon-button-done' : 'icon-button'}
            aria-label={`Done: ${item.task}`}
            aria-pressed={item.done}
            title={item.done ? 'Mark as not done' : 'Mark as done'}
            disabled={isBusy}
            onClick={handleToggleDone}
          >
            <CheckIcon filled={item.done} />
          </button>
        </td>
        <td className="cell-icon">
          <button
            type="button"
            className="icon-button"
            aria-label={`Details: ${item.task}`}
            aria-expanded={isExpanded}
            aria-controls={detailsId}
            title={isExpanded ? 'Hide the meeting details' : 'Show the meeting details'}
            onClick={() => onToggleExpanded(item.id)}
          >
            <ChevronIcon open={isExpanded} />
          </button>
        </td>
      </tr>
      {isExpanded && (
        <tr id={detailsId} className="row-details">
          <td colSpan={COLUMN_COUNT}>
            <MeetingDetails item={item} note={note} onDelete={onDelete} />
          </td>
        </tr>
      )}
    </Fragment>
  )
}
