import { useState } from 'react'
import { ApiError } from '../api/client'
import { describeAssignee, describeDue, formatDateTime } from '../lib/format'
import type { ActionItem } from '../types/notes'
import { ErrorMessage } from './ErrorMessage'

interface ActionItemRowProps {
  item: ActionItem
  onToggle: (item: ActionItem) => Promise<void>
}

export function ActionItemRow({ item, onToggle }: ActionItemRowProps) {
  const [isBusy, setIsBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleChange() {
    setIsBusy(true)
    setError(null)
    try {
      await onToggle(item)
    } catch (toggleError) {
      // The checkbox keeps the state of the server: nothing changed.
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
  const inputId = `action-item-${item.id}`

  return (
    <li className={item.done ? 'action-item action-item-done' : 'action-item'}>
      <input id={inputId} type="checkbox" checked={item.done} disabled={isBusy} onChange={handleChange} />
      <div className="action-item-body">
        <label htmlFor={inputId} className="action-item-task">
          {item.task}
        </label>
        <p className="action-item-meta">
          <span className="chip">{describeAssignee(item)}</span>
          {due && <span className="chip">Due {due}</span>}
          {item.done && item.completed_at && (
            <span className="chip chip-done">Done {formatDateTime(item.completed_at)}</span>
          )}
        </p>
        {item.note && <p className="action-item-note">{item.note}</p>}
        <ErrorMessage message={error} />
      </div>
    </li>
  )
}
