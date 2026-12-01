import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { ApiError } from './api/client'
import { deleteActionItem, extractNotes, listNotes, setActionItemDone } from './api/notes'
import { makeItem, makeNote } from './test/factories'

vi.mock('./api/notes')

const mockedList = vi.mocked(listNotes)
const mockedExtract = vi.mocked(extractNotes)
const mockedSetDone = vi.mocked(setActionItemDone)
const mockedDelete = vi.mocked(deleteActionItem)

beforeEach(() => {
  vi.resetAllMocks()
})

const goToList = (user: ReturnType<typeof userEvent.setup>) =>
  user.click(screen.getByRole('tab', { name: 'Action items' }))

const doneButton = (task: string, pressed?: boolean) =>
  screen.getByRole('button', { name: `Done: ${task}`, pressed })

describe('the two tabs', () => {
  it('starts on the form for new notes', async () => {
    mockedList.mockResolvedValue([])
    render(<App />)

    expect(screen.getByRole('tab', { name: 'New notes' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByLabelText('Notes')).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Action items' })).toBeInTheDocument()
    await waitFor(() => expect(mockedList).toHaveBeenCalled())
  })

  it('shows the table of action items on the second tab', async () => {
    mockedList.mockResolvedValue([makeNote({ action_items: [makeItem({ task: 'Send the report' })] })])
    const user = userEvent.setup()
    render(<App />)

    await goToList(user)

    expect(await screen.findByRole('table')).toBeInTheDocument()
    expect(doneButton('Send the report')).toBeInTheDocument()
    expect(screen.queryByLabelText('Notes')).not.toBeInTheDocument()
  })
})

describe('loading the saved notes', () => {
  it('shows a loading message and then the tasks', async () => {
    mockedList.mockResolvedValue([makeNote({ action_items: [makeItem({ task: 'Send the report' })] })])
    const user = userEvent.setup()
    render(<App />)
    await goToList(user)

    expect(await screen.findByRole('table')).toBeInTheDocument()
    expect(screen.queryByText(/loading action items/i)).not.toBeInTheDocument()
  })

  it('invites the user to add notes when there are no tasks yet', async () => {
    mockedList.mockResolvedValue([])
    const user = userEvent.setup()
    render(<App />)
    await goToList(user)

    expect(await screen.findByText(/no action items yet/i)).toBeInTheDocument()
  })

  it('shows why loading failed and can try again', async () => {
    mockedList.mockRejectedValueOnce(
      new ApiError('Cannot reach the server. Is the backend running?', null),
    )
    mockedList.mockResolvedValueOnce([
      makeNote({ action_items: [makeItem({ task: 'Send the report' })] }),
    ])
    const user = userEvent.setup()
    render(<App />)
    await goToList(user)

    expect(await screen.findByRole('alert')).toHaveTextContent(/cannot reach the server/i)

    await user.click(screen.getByRole('button', { name: /try again/i }))

    expect(await screen.findByRole('table')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
})

describe('adding notes', () => {
  async function submitNotes(user: ReturnType<typeof userEvent.setup>) {
    await user.type(screen.getByLabelText('Notes'), 'Ana sends the report')
    // With a date, so that the warning about the missing date does not get in the way.
    await user.type(screen.getByLabelText(/meeting date/i), '2026-12-01')
    await user.click(screen.getByRole('button', { name: /extract action items/i }))
  }

  it('switches to the list and says how many tasks were found', async () => {
    mockedList.mockResolvedValue([])
    mockedExtract.mockResolvedValue(
      makeNote({ action_items: [makeItem({ task: 'Send the report' }), makeItem({ task: 'Fix the bug' })] }),
    )
    const user = userEvent.setup()
    render(<App />)

    await submitNotes(user)

    expect(await screen.findByText('Added 2 action items.')).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Action items' })).toHaveAttribute('aria-selected', 'true')
    expect(doneButton('Send the report')).toBeInTheDocument()
    expect(doneButton('Fix the bug')).toBeInTheDocument()
  })

  it('uses the singular for one task', async () => {
    mockedList.mockResolvedValue([])
    mockedExtract.mockResolvedValue(makeNote({ action_items: [makeItem()] }))
    const user = userEvent.setup()
    render(<App />)

    await submitNotes(user)

    expect(await screen.findByText('Added 1 action item.')).toBeInTheDocument()
  })

  it('says so when no tasks were found', async () => {
    mockedList.mockResolvedValue([])
    mockedExtract.mockResolvedValue(makeNote({ action_items: [] }))
    const user = userEvent.setup()
    render(<App />)

    await submitNotes(user)

    expect(await screen.findByText(/no action items were found in these notes/i)).toBeInTheDocument()
  })

  it('removes the message when the user goes back to the form', async () => {
    mockedList.mockResolvedValue([])
    mockedExtract.mockResolvedValue(makeNote({ action_items: [makeItem()] }))
    const user = userEvent.setup()
    render(<App />)
    await submitNotes(user)
    await screen.findByText('Added 1 action item.')

    await user.click(screen.getByRole('tab', { name: 'New notes' }))
    await goToList(user)

    expect(screen.queryByText('Added 1 action item.')).not.toBeInTheDocument()
  })

  it('asks about the missing date first and sends nothing until it is answered', async () => {
    mockedList.mockResolvedValue([])
    mockedExtract.mockResolvedValue(makeNote({ action_items: [makeItem({ task: 'Send the report' })] }))
    const user = userEvent.setup()
    render(<App />)
    await user.type(screen.getByLabelText('Notes'), 'Ana sends the report by Friday')

    await user.click(screen.getByRole('button', { name: /extract action items/i }))

    expect(screen.getByRole('alertdialog')).toBeInTheDocument()
    expect(mockedExtract).not.toHaveBeenCalled()

    await user.click(screen.getByRole('button', { name: /send anyway/i }))

    expect(await screen.findByText('Added 1 action item.')).toBeInTheDocument()
    expect(mockedExtract).toHaveBeenCalledTimes(1)
  })

  it('stays on the form and keeps the text when extraction fails', async () => {
    mockedList.mockResolvedValue([])
    mockedExtract.mockRejectedValue(
      new ApiError('The language model is currently unavailable. Try again.', 502),
    )
    const user = userEvent.setup()
    render(<App />)

    await submitNotes(user)

    expect(await screen.findByRole('alert')).toHaveTextContent(/currently unavailable/i)
    expect(screen.getByRole('tab', { name: 'New notes' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByLabelText('Notes')).toHaveValue('Ana sends the report')
  })

  it('shows the new tasks together with the old ones', async () => {
    mockedList.mockResolvedValue([
      makeNote({ action_items: [makeItem({ task: 'Old task' })] }),
    ])
    mockedExtract.mockResolvedValue(makeNote({ action_items: [makeItem({ task: 'New task' })] }))
    const user = userEvent.setup()
    render(<App />)
    await waitFor(() => expect(mockedList).toHaveBeenCalled())

    await submitNotes(user)

    expect(await screen.findByRole('button', { name: 'Done: New task' })).toBeInTheDocument()
    expect(doneButton('Old task')).toBeInTheDocument()
  })
})

describe('marking tasks done', () => {
  const setupWithOneTask = async (overrides = {}) => {
    const item = makeItem({ task: 'Send the report', ...overrides })
    mockedList.mockResolvedValue([makeNote({ action_items: [item] })])
    const user = userEvent.setup()
    render(<App />)
    await goToList(user)
    // The table is absent when the only task is already completed (hidden by default),
    // so wait for the toolbar, which is there as soon as the list has loaded.
    await screen.findByRole('checkbox', { name: /show completed/i })
    return { item, user }
  }

  it('saves the change and then hides the completed task', async () => {
    const { item, user } = await setupWithOneTask()
    mockedSetDone.mockResolvedValue({ ...item, done: true, completed_at: '2026-12-02T10:15:00Z' })

    await user.click(doneButton('Send the report'))

    expect(mockedSetDone).toHaveBeenCalledWith(item.id, true)
    await waitFor(() =>
      expect(screen.queryByRole('button', { name: 'Done: Send the report' })).not.toBeInTheDocument(),
    )
    expect(screen.getByText(/no action items match the filters/i)).toBeInTheDocument()
  })

  it('shows the completed task again with "Show completed", marked as done', async () => {
    const { item, user } = await setupWithOneTask()
    mockedSetDone.mockResolvedValue({ ...item, done: true, completed_at: '2026-12-02T10:15:00Z' })
    await user.click(doneButton('Send the report'))
    await screen.findByText(/no action items match the filters/i)

    await user.click(screen.getByRole('checkbox', { name: /show completed/i }))

    expect(doneButton('Send the report', true)).toBeInTheDocument()
  })

  it('can mark a completed task as not done again', async () => {
    const { item, user } = await setupWithOneTask({ done: true, completed_at: '2026-12-02T10:15:00Z' })
    await user.click(screen.getByRole('checkbox', { name: /show completed/i }))
    mockedSetDone.mockResolvedValue({ ...item, done: false, completed_at: null })

    await user.click(doneButton('Send the report', true))

    expect(mockedSetDone).toHaveBeenCalledWith(item.id, false)
    await waitFor(() => expect(doneButton('Send the report', false)).toBeInTheDocument())
  })

  it('changes only the task that was clicked', async () => {
    const first = makeItem({ task: 'First task' })
    const second = makeItem({ task: 'Second task' })
    mockedList.mockResolvedValue([makeNote({ action_items: [first, second] })])
    mockedSetDone.mockResolvedValue({ ...second, done: true, completed_at: '2026-12-02T10:15:00Z' })
    const user = userEvent.setup()
    render(<App />)
    await goToList(user)
    await screen.findByRole('table')

    await user.click(doneButton('Second task'))

    await waitFor(() => expect(screen.queryByRole('button', { name: 'Done: Second task' })).not.toBeInTheDocument())
    expect(doneButton('First task', false)).toBeInTheDocument()
  })

  it('keeps the task and shows the problem when saving fails', async () => {
    const { user } = await setupWithOneTask()
    mockedSetDone.mockRejectedValue(new ApiError('Action item 1 not found', 404))

    await user.click(doneButton('Send the report'))

    const row = doneButton('Send the report').closest('tr') as HTMLElement
    expect(await within(row).findByRole('alert')).toHaveTextContent('Action item 1 not found')
    expect(doneButton('Send the report', false)).toBeInTheDocument()
  })
})


describe('deleting tasks', () => {
  async function openDelete(user: ReturnType<typeof userEvent.setup>, task: string) {
    await user.click(screen.getByRole('button', { name: `Details: ${task}` }))
    await user.click(screen.getByRole('button', { name: /delete task/i }))
  }

  async function setupWithTasks() {
    const first = makeItem({ task: 'First task' })
    const second = makeItem({ task: 'Second task' })
    mockedList.mockResolvedValue([makeNote({ action_items: [first, second] })])
    const user = userEvent.setup()
    render(<App />)
    await goToList(user)
    await screen.findByRole('table')
    return { first, second, user }
  }

  it('removes the task from the list after the word is typed', async () => {
    const { first, user } = await setupWithTasks()
    mockedDelete.mockResolvedValue(undefined)
    await openDelete(user, 'First task')

    await user.type(screen.getByLabelText(/type delete to confirm/i), 'delete')
    await user.click(screen.getByRole('button', { name: /^delete task$/i }))

    expect(mockedDelete).toHaveBeenCalledWith(first.id)
    await waitFor(() =>
      expect(screen.queryByRole('button', { name: 'Done: First task' })).not.toBeInTheDocument(),
    )
    expect(screen.getByRole('button', { name: 'Done: Second task' })).toBeInTheDocument()
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(screen.getByText('Showing 1 of 1 action items')).toBeInTheDocument()
  })

  it('does not call the server when the word was not typed', async () => {
    const { user } = await setupWithTasks()
    await openDelete(user, 'First task')

    await user.type(screen.getByLabelText(/type delete to confirm/i), 'nope')
    await user.click(screen.getByRole('button', { name: /^delete task$/i }))

    expect(mockedDelete).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: 'Done: First task' })).toBeInTheDocument()
  })

  it('keeps the task and shows the problem when the server refuses', async () => {
    const { user } = await setupWithTasks()
    mockedDelete.mockRejectedValue(new ApiError('Action item 1 could not be deleted', 500))
    await openDelete(user, 'First task')

    await user.type(screen.getByLabelText(/type delete to confirm/i), 'delete')
    await user.click(screen.getByRole('button', { name: /^delete task$/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent('could not be deleted')
    expect(screen.getByRole('button', { name: 'Done: First task' })).toBeInTheDocument()
  })

  it('shows the empty message when the last task is deleted', async () => {
    const only = makeItem({ task: 'Only task' })
    mockedList.mockResolvedValue([makeNote({ action_items: [only] })])
    mockedDelete.mockResolvedValue(undefined)
    const user = userEvent.setup()
    render(<App />)
    await goToList(user)
    await screen.findByRole('table')
    await openDelete(user, 'Only task')

    await user.type(screen.getByLabelText(/type delete to confirm/i), 'delete')
    await user.click(screen.getByRole('button', { name: /^delete task$/i }))

    expect(await screen.findByText(/no action items yet/i)).toBeInTheDocument()
  })
})
