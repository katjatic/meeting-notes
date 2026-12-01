import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import { makeItem } from '../test/factories'
import { ActionItemRow } from './ActionItemRow'

function setup(item = makeItem(), onToggle = vi.fn().mockResolvedValue(undefined)) {
  render(
    <ul>
      <ActionItemRow item={item} onToggle={onToggle} />
    </ul>,
  )
  return { onToggle, user: userEvent.setup() }
}

describe('what is shown', () => {
  it('shows the task and who is responsible', () => {
    setup(makeItem({ task: 'Send the report', assignee: 'Ana' }))

    expect(screen.getByLabelText('Send the report')).not.toBeChecked()
    expect(screen.getByText('Ana')).toBeInTheDocument()
  })

  it('shows Everyone and Unassigned', () => {
    setup(makeItem({ assignee: null, assigned_to_everyone: true }))
    expect(screen.getByText('Everyone')).toBeInTheDocument()
  })

  it('shows Unassigned when nobody is responsible', () => {
    setup(makeItem({ assignee: null }))
    expect(screen.getByText('Unassigned')).toBeInTheDocument()
  })

  it('shows the due date with the original wording', () => {
    setup(makeItem({ due_date: '2026-12-04', due_text: 'do petka' }))
    expect(screen.getByText('Due 4 Dec 2026 (do petka)')).toBeInTheDocument()
  })

  it('shows the note of the model for an unclear task', () => {
    setup(makeItem({ note: 'Ni jasno, kdo bo to naredil' }))
    expect(screen.getByText('Ni jasno, kdo bo to naredil')).toBeInTheDocument()
  })

  it('shows when a done task was completed', () => {
    setup(makeItem({ done: true, completed_at: '2026-12-02T10:15:00Z' }))

    expect(screen.getByRole('checkbox')).toBeChecked()
    expect(screen.getByText(/^Done 2 Dec 2026/)).toBeInTheDocument()
  })

  it('does not show a completion time for an open task', () => {
    setup(makeItem({ done: false, completed_at: null }))
    expect(screen.queryByText(/^Done/)).not.toBeInTheDocument()
  })
})

describe('marking done', () => {
  it('asks the parent to toggle the item', async () => {
    const item = makeItem()
    const { user, onToggle } = setup(item)

    await user.click(screen.getByRole('checkbox'))

    expect(onToggle).toHaveBeenCalledWith(item)
  })

  it('works by clicking the task text too', async () => {
    const item = makeItem({ task: 'Fix the bug' })
    const { user, onToggle } = setup(item)

    await user.click(screen.getByText('Fix the bug'))

    expect(onToggle).toHaveBeenCalledWith(item)
  })

  it('blocks the checkbox while the change is saved', async () => {
    let finish: () => void = () => {}
    const { user } = setup(
      makeItem(),
      vi.fn(() => new Promise<void>((resolve) => (finish = resolve))),
    )

    await user.click(screen.getByRole('checkbox'))
    expect(screen.getByRole('checkbox')).toBeDisabled()

    finish()
    await waitFor(() => expect(screen.getByRole('checkbox')).toBeEnabled())
  })

  it('shows the message of the server and does not change the checkbox when saving fails', async () => {
    const { user } = setup(
      makeItem(),
      vi.fn().mockRejectedValue(new ApiError('Action item 3 not found', 404)),
    )

    await user.click(screen.getByRole('checkbox'))

    expect(await screen.findByRole('alert')).toHaveTextContent('Action item 3 not found')
    expect(screen.getByRole('checkbox')).not.toBeChecked()
    expect(screen.getByRole('checkbox')).toBeEnabled()
  })

  it('shows a generic message for an unexpected error', async () => {
    const { user } = setup(makeItem(), vi.fn().mockRejectedValue(new Error('boom')))

    await user.click(screen.getByRole('checkbox'))

    expect(await screen.findByRole('alert')).toHaveTextContent(/could not be saved/i)
  })
})
