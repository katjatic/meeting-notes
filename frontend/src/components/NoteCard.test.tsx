import { act, fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { makeItem, makeNote } from '../test/factories'
import { NoteCard } from './NoteCard'

function setup(note = makeNote()) {
  const user = userEvent.setup()
  // user-event installs a clipboard stub on setup. Spy on it to see what was copied.
  const writeText = vi.spyOn(navigator.clipboard, 'writeText')
  render(<NoteCard note={note} onToggle={vi.fn()} />)
  return { user, writeText }
}

afterEach(() => {
  vi.useRealTimers()
})

describe('what is shown', () => {
  it('shows the meeting date, the author and every action item', () => {
    setup(
      makeNote({
        meeting_date: '2026-12-01',
        author: 'Mojca',
        action_items: [makeItem({ task: 'First task' }), makeItem({ task: 'Second task' })],
      }),
    )

    expect(screen.getByRole('heading', { name: 'Meeting 1 Dec 2026' })).toBeInTheDocument()
    expect(screen.getByText('by Mojca')).toBeInTheDocument()
    expect(screen.getAllByRole('checkbox')).toHaveLength(2)
  })

  it('says so when the notes contained no action items', () => {
    setup(makeNote({ action_items: [] }))

    expect(screen.getByText(/no action items were found/i)).toBeInTheDocument()
    expect(screen.queryByRole('checkbox')).not.toBeInTheDocument()
  })

  it('keeps the original notes available but folded away', () => {
    setup(makeNote({ text: 'Original text of the meeting' }))

    const summary = screen.getByText('Original notes')
    expect(summary.closest('details')).not.toHaveAttribute('open')
    expect(screen.getByText('Original text of the meeting')).toBeInTheDocument()
  })

  it('shows no author line when there is no author', () => {
    setup(makeNote({ author: null }))
    expect(screen.queryByText(/^by /)).not.toBeInTheDocument()
  })
})

describe('copying', () => {
  it('copies the original notes', async () => {
    const { user, writeText } = setup(makeNote({ text: 'Original text\nSecond line' }))

    await user.click(screen.getByRole('button', { name: 'Copy notes' }))

    expect(writeText).toHaveBeenCalledWith('Original text\nSecond line')
    expect(await screen.findByRole('status')).toHaveTextContent('Copied the notes.')
  })

  it('copies the action items as plain text', async () => {
    const { user, writeText } = setup(
      makeNote({
        action_items: [
          makeItem({ task: 'Send the report', assignee: 'Ana', due_date: '2026-12-04' }),
          makeItem({ task: 'Fix the bug', assignee: null, done: true }),
        ],
      }),
    )

    await user.click(screen.getByRole('button', { name: 'Copy action items' }))

    expect(writeText).toHaveBeenCalledWith(
      '- [ ] Send the report (Ana, due 4 Dec 2026)\n- [x] Fix the bug (Unassigned)',
    )
    expect(await screen.findByRole('status')).toHaveTextContent('Copied the action items.')
  })

  it('tells the user when the browser refuses to copy', async () => {
    const { user, writeText } = setup()
    writeText.mockRejectedValue(new Error('denied'))

    await user.click(screen.getByRole('button', { name: 'Copy notes' }))

    expect(await screen.findByRole('status')).toHaveTextContent(/copying failed/i)
  })

  it('tells the user when the clipboard is not available at all', async () => {
    const { user } = setup()
    Object.defineProperty(navigator, 'clipboard', { value: undefined, configurable: true })

    await user.click(screen.getByRole('button', { name: 'Copy notes' }))

    expect(await screen.findByRole('status')).toHaveTextContent(/copying failed/i)
  })

  it('removes the status message after a short time', async () => {
    vi.useFakeTimers()
    setup()

    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Copy notes' }))
    })
    expect(screen.getByRole('status')).toHaveTextContent('Copied the notes.')

    act(() => {
      vi.advanceTimersByTime(3000)
    })

    expect(screen.getByRole('status')).toBeEmptyDOMElement()
  })
})
