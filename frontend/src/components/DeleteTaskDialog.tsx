import { useState } from 'react'
import { ApiError } from '../api/client'
import type { ActionItem } from '../types/notes'
import { ConfirmDialog } from './ConfirmDialog'
import { ErrorMessage } from './ErrorMessage'

// The word the user has to type. Deleting cannot be undone, so a click is not enough.
export const DELETE_CONFIRMATION_WORD = 'delete'

interface DeleteTaskDialogProps {
  item: ActionItem
  onDelete: (item: ActionItem) => Promise<void>
  onClose: () => void
}

export function DeleteTaskDialog({ item, onDelete, onClose }: DeleteTaskDialogProps) {
  const [typed, setTyped] = useState('')
  const [isWorking, setIsWorking] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Capital letters and spaces around the word do not matter.
  const isConfirmed = typed.trim().toLowerCase() === DELETE_CONFIRMATION_WORD

  async function handleConfirm() {
    setIsWorking(true)
    setError(null)
    try {
      await onDelete(item)
      // The task is gone from the list, so this dialog goes away with its row.
    } catch (deleteError) {
      setError(
        deleteError instanceof ApiError
          ? deleteError.message
          : 'The task could not be deleted. Please try again.',
      )
      setIsWorking(false)
    }
  }

  return (
    <ConfirmDialog
      title="Delete this task?"
      confirmLabel={isWorking ? 'Deleting…' : 'Delete task'}
      cancelLabel="Keep task"
      confirmDisabled={!isConfirmed || isWorking}
      initialFocus="content"
      danger
      onConfirm={handleConfirm}
      onCancel={onClose}
    >
      <p className="dialog-task">{item.task}</p>
      <p>
        The task is removed from the list for good. The notes it came from stay. This cannot be
        undone.
      </p>
      <label htmlFor="delete-confirmation">
        Type <strong>{DELETE_CONFIRMATION_WORD}</strong> to confirm
      </label>
      <input
        id="delete-confirmation"
        type="text"
        autoComplete="off"
        value={typed}
        disabled={isWorking}
        onChange={(event) => setTyped(event.target.value)}
      />
      <ErrorMessage message={error} />
    </ConfirmDialog>
  )
}
