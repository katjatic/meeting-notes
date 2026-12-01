import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { ApiError } from './api/client'
import { extractNotes, listNotes, setActionItemDone } from './api/notes'
import { makeItem, makeNote } from './test/factories'

vi.mock('./api/notes')

const mockedList = vi.mocked(listNotes)
const mockedExtract = vi.mocked(extractNotes)
const mockedSetDone = vi.mocked(setActionItemDone)

beforeEach(() => {
  vi.resetAllMocks()
})

describe('loading the saved notes', () => {
  it('shows a loading message and then the notes', async () => {
    mockedList.mockResolvedValue([makeNote({ meeting_date: '2026-12-01' })])
    render(<App />)

    expect(screen.getByText(/loading notes/i)).toBeInTheDocument()

    expect(await screen.findByRole('heading', { name: 'Meeting 1 Dec 2026' })).toBeInTheDocument()
    expect(screen.queryByText(/loading notes/i)).not.toBeInTheDocument()
  })

  it('invites the user to add the first note when there are none', async () => {
    mockedList.mockResolvedValue([])
    render(<App />)

    expect(await screen.findByText(/no notes yet/i)).toBeInTheDocument()
  })

  it('shows why loading failed and can try again', async () => {
    mockedList.mockRejectedValueOnce(new ApiError('Cannot reach the server. Is the backend running?', null))
    mockedList.mockResolvedValueOnce([makeNote({ meeting_date: '2026-12-01' })])
    const user = userEvent.setup()
    render(<App />)

    expect(await screen.findByRole('alert')).toHaveTextContent(/cannot reach the server/i)
    expect(screen.queryByText(/no notes yet/i)).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /try again/i }))

    expect(await screen.findByRole('heading', { name: 'Meeting 1 Dec 2026' })).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
})

describe('adding notes', () => {
  it('puts a new note at the top of the list', async () => {
    mockedList.mockResolvedValue([makeNote({ meeting_date: '2026-11-24', action_items: [] })])
    mockedExtract.mockResolvedValue(
      makeNote({
        meeting_date: '2026-12-01',
        action_items: [makeItem({ task: 'Send the report' })],
      }),
    )
    const user = userEvent.setup()
    render(<App />)
    await screen.findByRole('heading', { name: 'Meeting 24 Nov 2026' })

    await user.type(screen.getByLabelText('Notes'), 'Ana sends the report')
    await user.click(screen.getByRole('button', { name: /extract action items/i }))

    await screen.findByLabelText('Send the report')
    const headings = screen.getAllByRole('heading', { level: 3 }).map((h) => h.textContent)
    expect(headings).toEqual(['Meeting 1 Dec 2026', 'Meeting 24 Nov 2026'])
  })

  it('keeps the old notes when a new one fails', async () => {
    mockedList.mockResolvedValue([makeNote({ meeting_date: '2026-11-24' })])
    mockedExtract.mockRejectedValue(new ApiError('The language model is currently unavailable. Try again.', 502))
    const user = userEvent.setup()
    render(<App />)
    await screen.findByRole('heading', { name: 'Meeting 24 Nov 2026' })

    await user.type(screen.getByLabelText('Notes'), 'Something')
    await user.click(screen.getByRole('button', { name: /extract action items/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/currently unavailable/i)
    expect(screen.getByRole('heading', { name: 'Meeting 24 Nov 2026' })).toBeInTheDocument()
  })
})

describe('marking tasks done', () => {
  it('updates the task from the answer of the server', async () => {
    const item = makeItem({ task: 'Send the report' })
    mockedList.mockResolvedValue([makeNote({ action_items: [item] })])
    mockedSetDone.mockResolvedValue({ ...item, done: true, completed_at: '2026-12-02T10:15:00Z' })
    const user = userEvent.setup()
    render(<App />)

    await user.click(await screen.findByLabelText('Send the report'))

    expect(mockedSetDone).toHaveBeenCalledWith(item.id, true)
    await waitFor(() => expect(screen.getByLabelText('Send the report')).toBeChecked())
    expect(screen.getByText(/^Done 2 Dec 2026/)).toBeInTheDocument()
  })

  it('can mark the task as not done again', async () => {
    const item = makeItem({ task: 'Send the report', done: true, completed_at: '2026-12-02T10:15:00Z' })
    mockedList.mockResolvedValue([makeNote({ action_items: [item] })])
    mockedSetDone.mockResolvedValue({ ...item, done: false, completed_at: null })
    const user = userEvent.setup()
    render(<App />)

    await user.click(await screen.findByLabelText('Send the report'))

    expect(mockedSetDone).toHaveBeenCalledWith(item.id, false)
    await waitFor(() => expect(screen.getByLabelText('Send the report')).not.toBeChecked())
    expect(screen.queryByText(/^Done/)).not.toBeInTheDocument()
  })

  it('changes only the task that was clicked', async () => {
    const first = makeItem({ task: 'First task' })
    const second = makeItem({ task: 'Second task' })
    mockedList.mockResolvedValue([makeNote({ action_items: [first, second] })])
    mockedSetDone.mockResolvedValue({ ...second, done: true, completed_at: '2026-12-02T10:15:00Z' })
    const user = userEvent.setup()
    render(<App />)

    await user.click(await screen.findByLabelText('Second task'))

    await waitFor(() => expect(screen.getByLabelText('Second task')).toBeChecked())
    expect(screen.getByLabelText('First task')).not.toBeChecked()
  })

  it('shows the problem next to the task when saving fails', async () => {
    const item = makeItem({ task: 'Send the report' })
    mockedList.mockResolvedValue([makeNote({ action_items: [item] })])
    mockedSetDone.mockRejectedValue(new ApiError('Action item 1 not found', 404))
    const user = userEvent.setup()
    render(<App />)

    await user.click(await screen.findByLabelText('Send the report'))

    const row = screen.getByLabelText('Send the report').closest('li') as HTMLElement
    expect(await within(row).findByRole('alert')).toHaveTextContent('Action item 1 not found')
    expect(screen.getByLabelText('Send the report')).not.toBeChecked()
  })
})
