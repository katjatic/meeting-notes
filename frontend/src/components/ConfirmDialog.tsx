import { useEffect, useId, useRef, type FormEvent, type KeyboardEvent, type ReactNode } from 'react'
import { createPortal } from 'react-dom'

interface ConfirmDialogProps {
  title: string
  children: ReactNode
  confirmLabel: string
  cancelLabel: string
  onConfirm: () => void
  onCancel: () => void
  // The confirm button stays disabled until the user has done what the dialog asks for (for
  // example typed a word).
  confirmDisabled?: boolean
  // 'cancel': the safe answer gets the focus, so Enter alone confirms nothing.
  // 'content': the first field in the dialog, for a dialog that asks the user to type.
  initialFocus?: 'cancel' | 'content'
  // A red confirm button, for something that cannot be undone.
  danger?: boolean
}

const FOCUSABLE = 'input, textarea, select, button:not(:disabled)'

// A modal dialog that the user has to answer. Written by hand instead of <dialog>, because the
// test environment does not implement showModal. It follows the dialog pattern: focus moves
// into the dialog, Tab stays inside, Escape cancels, and focus returns to where it was.
export function ConfirmDialog({
  title,
  children,
  confirmLabel,
  cancelLabel,
  onConfirm,
  onCancel,
  confirmDisabled = false,
  initialFocus = 'cancel',
  danger = false,
}: ConfirmDialogProps) {
  const titleId = useId()
  const descriptionId = useId()
  const dialogRef = useRef<HTMLDivElement>(null)
  const cancelRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    const previouslyFocused = document.activeElement as HTMLElement | null
    if (initialFocus === 'content') {
      dialogRef.current?.querySelector<HTMLElement>('input, textarea, select')?.focus()
    } else {
      cancelRef.current?.focus()
    }
    return () => previouslyFocused?.focus()
  }, [initialFocus])

  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === 'Escape') {
      event.stopPropagation()
      onCancel()
      return
    }
    if (event.key !== 'Tab') return
    // Keep Tab and Shift+Tab inside the dialog. A disabled button is skipped by the browser,
    // so the list is read at the moment of the key press.
    const focusable = [...(dialogRef.current?.querySelectorAll<HTMLElement>(FOCUSABLE) ?? [])]
    const first = focusable[0]
    const last = focusable[focusable.length - 1]
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault()
      last?.focus()
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault()
      first?.focus()
    }
  }

  // A form, so that Enter in a field confirms (when it is allowed to). React events also travel
  // up through a portal to the components around the dialog: stopPropagation keeps the submit
  // from reaching a form that the dialog is used in (the notes form).
  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    event.stopPropagation()
    if (!confirmDisabled) onConfirm()
  }

  // A portal puts the dialog at the end of the page, outside any form it is used in (forms
  // must not be nested) and above everything else.
  return createPortal(
    <div
      className="dialog-backdrop"
      onMouseDown={(event) => event.target === event.currentTarget && onCancel()}
    >
      <div
        ref={dialogRef}
        role="alertdialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descriptionId}
        className="dialog"
        onKeyDown={handleKeyDown}
      >
        <h2 id={titleId}>{title}</h2>
        <form onSubmit={handleSubmit}>
          <div id={descriptionId} className="dialog-body">
            {children}
          </div>
          <div className="actions">
            <button ref={cancelRef} type="button" className="button" onClick={onCancel}>
              {cancelLabel}
            </button>
            <button
              type="submit"
              className={danger ? 'button button-danger' : 'button button-secondary'}
              disabled={confirmDisabled}
            >
              {confirmLabel}
            </button>
          </div>
        </form>
      </div>
    </div>,
    document.body,
  )
}
