import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import { makeItem, makeNote } from '../test/factories'
import type { ActionItem, Note } from '../types/notes'
import { ActionItemsTab } from './ActionItemsTab'

function setup(
  notes: Note[],
  onToggleDone = vi.fn().mockResolvedValue(undefined),
  onDelete = vi.fn().mockResolvedValue(undefined),
) {
  const user = userEvent.setup()
  // user-event installs a clipboard stub on setup. Spy on it to see what was copied.
  const writeText = vi.spyOn(navigator.clipboard, 'writeText')
  render(<ActionItemsTab notes={notes} onToggleDone={onToggleDone} onDelete={onDelete} />)
  return { user, onToggleDone, onDelete, writeText }
}

// The tasks in the order the table shows them, read from the labels of the "done" buttons.
function shownTasks(): string[] {
  return screen
    .queryAllByRole('button', { name: /^Done: / })
    .map((button) => (button.getAttribute('aria-label') ?? '').replace('Done: ', ''))
}

const noteWith = (...items: ActionItem[]) => makeNote({ action_items: items })

describe('the table', () => {
  it('has the columns What, Who, When, Done and Details', () => {
    setup([noteWith(makeItem())])

    const headers = screen.getAllByRole('columnheader').map((header) => header.textContent?.trim())
    expect(headers).toEqual(['What', 'Who', 'When', 'Done', 'Details'])
  })

  it('shows what, who and when of every task', () => {
    setup([
      noteWith(
        makeItem({ task: 'Send the report', assignee: 'Ana', due_date: '2026-12-04', due_text: 'do petka' }),
        makeItem({ task: 'Fix the bug', assignee: null, assigned_to_everyone: true }),
        makeItem({ task: 'Check keys', assignee: null }),
      ),
    ])

    const rows = screen.getAllByRole('row').slice(2) // two header rows: the titles and the filters
    expect(within(rows[0]).getByText('Send the report')).toBeInTheDocument()
    expect(within(rows[0]).getByText('Ana')).toBeInTheDocument()
    expect(within(rows[0]).getByText('4 Dec 2026')).toBeInTheDocument()
    expect(within(rows[0]).queryByText(/do petka/)).not.toBeInTheDocument()
    expect(within(rows[1]).getByText('Everyone')).toBeInTheDocument()
    expect(within(rows[1]).getByText('—')).toBeInTheDocument()
    expect(within(rows[2]).getByText('Unassigned')).toBeInTheDocument()
  })

  it('keeps the words of the notes in a tooltip of the date', () => {
    setup([
      noteWith(
        makeItem({ task: 'Send', due_date: '2026-12-04', due_text: 'do petka' }),
        makeItem({ task: 'Review', due_text: 'next week' }),
      ),
    ])

    expect(screen.getByText('4 Dec 2026').closest('td')).toHaveAttribute('title', 'As written: do petka')
    // No exact date: the cell shows a dash, and the words are still reachable in the tooltip.
    const reviewRow = screen.getByRole('button', { name: 'Done: Review' }).closest('tr') as HTMLElement
    expect(within(reviewRow).getByText('—').closest('td')).toHaveAttribute('title', 'As written: next week')
    expect(screen.queryByText('next week')).not.toBeInTheDocument()
  })

  it('counts the tasks without a date', () => {
    setup([
      noteWith(
        makeItem({ task: 'Dated', due_date: '2026-12-04' }),
        makeItem({ task: 'Words only', due_text: 'next week' }),
        makeItem({ task: 'Nothing' }),
      ),
    ])

    expect(screen.getByText(/2 without a date, always at the end/)).toBeInTheDocument()
  })

  it('does not mention tasks without a date when every task has one', () => {
    setup([noteWith(makeItem({ task: 'Dated', due_date: '2026-12-04' }))])

    expect(screen.queryByText(/without a date/)).not.toBeInTheDocument()
  })

  it('shows the note of the model under an unclear task', () => {
    setup([noteWith(makeItem({ task: 'Improve docs', note: 'Ni jasno, kdo' }))])

    expect(screen.getByText('Ni jasno, kdo')).toBeInTheDocument()
  })

  it('says so when there are no action items at all', () => {
    setup([noteWith()])

    expect(screen.getByText(/no action items yet/i)).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })
})

describe('show completed', () => {
  const notes = () => [
    noteWith(
      makeItem({ task: 'Open task' }),
      makeItem({ task: 'Finished task', done: true, completed_at: '2026-12-02T10:00:00Z' }),
    ),
  ]

  it('hides completed tasks by default', () => {
    setup(notes())

    expect(shownTasks()).toEqual(['Open task'])
    expect(screen.getByText('Showing 1 of 2 action items')).toBeInTheDocument()
  })

  it('shows them when the box is ticked, and hides them again', async () => {
    const { user } = setup(notes())
    const box = screen.getByRole('checkbox', { name: /show completed/i })
    expect(box).not.toBeChecked()

    await user.click(box)
    expect(shownTasks()).toEqual(['Open task', 'Finished task'])
    expect(screen.getByText('Showing 2 of 2 action items')).toBeInTheDocument()

    await user.click(box)
    expect(shownTasks()).toEqual(['Open task'])
  })

  it('offers to show them when only completed tasks exist', async () => {
    const { user } = setup([noteWith(makeItem({ task: 'Finished', done: true }))])

    expect(screen.getByText(/no action items match the filters/i)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /^show completed$/i }))

    expect(shownTasks()).toEqual(['Finished'])
  })
})

describe('sorting by date', () => {
  const notes = () => [
    noteWith(
      makeItem({ task: 'No date' }),
      makeItem({ task: 'Dec 8', due_date: '2026-12-08' }),
      makeItem({ task: 'Dec 2', due_date: '2026-12-02' }),
      makeItem({ task: 'Words only', due_text: 'next week' }),
      makeItem({ task: 'Dec 5', due_date: '2026-12-05' }),
    ),
  ]
  const sortButton = () => screen.getByRole('button', { name: /^when/i })

  it('starts with the earliest date and puts tasks without a date at the end', () => {
    setup(notes())

    expect(shownTasks()).toEqual(['Dec 2', 'Dec 5', 'Dec 8', 'No date', 'Words only'])
    expect(screen.getByRole('columnheader', { name: /when/i })).toHaveAttribute(
      'aria-sort',
      'ascending',
    )
  })

  it('reverses when the header is clicked, tasks without a date still at the end', async () => {
    const { user } = setup(notes())

    await user.click(sortButton())

    expect(shownTasks()).toEqual(['Dec 8', 'Dec 5', 'Dec 2', 'No date', 'Words only'])
    expect(screen.getByRole('columnheader', { name: /when/i })).toHaveAttribute(
      'aria-sort',
      'descending',
    )

    await user.click(sortButton())
    expect(shownTasks()).toEqual(['Dec 2', 'Dec 5', 'Dec 8', 'No date', 'Words only'])
  })

  it('keeps the order when the filters change', async () => {
    const { user } = setup(notes())
    await user.click(sortButton())

    await user.type(screen.getByLabelText(/search tasks/i), 'dec')

    expect(shownTasks()).toEqual(['Dec 8', 'Dec 5', 'Dec 2'])
  })
})

describe('filters in the table', () => {
  it('are in a row of the table header, under the columns they belong to', () => {
    setup([noteWith(makeItem({ task: 'Task' }))])

    const filterRow = screen.getAllByRole('row')[1]
    const [whatCell, whoCell] = within(filterRow).getAllByRole('cell')
    expect(within(whatCell).getByLabelText('Search tasks')).toBeInTheDocument()
    expect(within(whoCell).getByLabelText('Filter by name')).toBeInTheDocument()
  })

  it('stay usable when the filters leave no row, so the user can change them', async () => {
    const { user } = setup([noteWith(makeItem({ task: 'Send the report', assignee: 'Ana' }))])

    await user.type(screen.getByLabelText('Search tasks'), 'zzz')
    expect(shownTasks()).toEqual([])

    await user.clear(screen.getByLabelText('Search tasks'))
    await user.type(screen.getByLabelText('Search tasks'), 'report')

    expect(shownTasks()).toEqual(['Send the report'])
  })
})

describe('filtering', () => {
  const notes = () => [
    noteWith(
      makeItem({ task: 'Send the report', assignee: 'Ana' }),
      makeItem({ task: 'Fix the bug', assignee: 'Žan Novak' }),
      makeItem({ task: 'Check the keys', assignee: null, assigned_to_everyone: true }),
      makeItem({ task: 'Report the bug', assignee: 'Janez' }),
    ),
  ]

  it('filters by name', async () => {
    const { user } = setup(notes())

    await user.type(screen.getByLabelText(/filter by name/i), 'ana')

    expect(shownTasks()).toEqual(['Send the report'])
    expect(screen.getByText('Showing 1 of 4 action items')).toBeInTheDocument()
  })

  it('finds names without the diacritics', async () => {
    const { user } = setup(notes())

    await user.type(screen.getByLabelText(/filter by name/i), 'zan')

    expect(shownTasks()).toEqual(['Fix the bug'])
  })

  it('searches the text of the tasks', async () => {
    const { user } = setup(notes())

    await user.type(screen.getByLabelText(/search tasks/i), 'bug')

    expect(shownTasks()).toEqual(['Fix the bug', 'Report the bug'])
  })

  it('combines the name and the text', async () => {
    const { user } = setup(notes())

    await user.type(screen.getByLabelText(/filter by name/i), 'janez')
    await user.type(screen.getByLabelText(/search tasks/i), 'bug')

    expect(shownTasks()).toEqual(['Report the bug'])
  })

  it('offers the known names while typing', () => {
    const { container } = render(
      <ActionItemsTab notes={notes()} onToggleDone={vi.fn()} onDelete={vi.fn()} />,
    )

    const offered = [...container.querySelectorAll('datalist option')].map((o) =>
      o.getAttribute('value'),
    )
    expect(offered).toEqual(['Ana', 'Everyone', 'Janez', 'Žan Novak'])
  })

  it('explains when nothing matches and clears the filters on request', async () => {
    const { user } = setup(notes())
    await user.type(screen.getByLabelText(/filter by name/i), 'nobody')

    expect(screen.getByText(/no action items match the filters/i)).toBeInTheDocument()
    // The filters are part of the table, so the table (and its filter fields) stays.
    expect(screen.getByRole('table')).toBeInTheDocument()
    expect(screen.getByLabelText(/filter by name/i)).toHaveValue('nobody')
    expect(shownTasks()).toEqual([])

    await user.click(screen.getByRole('button', { name: /clear filters/i }))

    expect(screen.getByLabelText(/filter by name/i)).toHaveValue('')
    expect(shownTasks()).toHaveLength(4)
  })
})

describe('marking done', () => {
  it('uses an icon button that tells its state', () => {
    setup([noteWith(makeItem({ task: 'Open' }), makeItem({ task: 'Closed', done: true }))])
    fireShowCompleted()

    expect(screen.getByRole('button', { name: 'Done: Open', pressed: false })).toBeInTheDocument()
  })

  it('asks the parent to toggle the task', async () => {
    const item = makeItem({ task: 'Send the report' })
    const { user, onToggleDone } = setup([noteWith(item)])

    await user.click(screen.getByRole('button', { name: 'Done: Send the report' }))

    expect(onToggleDone).toHaveBeenCalledWith(item)
  })

  it('blocks the button while the change is saved', async () => {
    let finish: () => void = () => {}
    const { user } = setup(
      [noteWith(makeItem({ task: 'Slow' }))],
      vi.fn(() => new Promise<void>((resolve) => (finish = resolve))),
    )

    await user.click(screen.getByRole('button', { name: 'Done: Slow' }))
    expect(screen.getByRole('button', { name: 'Done: Slow' })).toBeDisabled()

    finish()
    await waitFor(() => expect(screen.getByRole('button', { name: 'Done: Slow' })).toBeEnabled())
  })

  it('shows the message of the server next to the task when saving fails', async () => {
    const { user } = setup(
      [noteWith(makeItem({ task: 'Broken' }))],
      vi.fn().mockRejectedValue(new ApiError('Action item 3 not found', 404)),
    )

    await user.click(screen.getByRole('button', { name: 'Done: Broken' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Action item 3 not found')
    expect(screen.getByRole('button', { name: 'Done: Broken', pressed: false })).toBeEnabled()
  })

  it('shows a generic message for an unexpected error', async () => {
    const { user } = setup(
      [noteWith(makeItem({ task: 'Broken' }))],
      vi.fn().mockRejectedValue(new Error('boom')),
    )

    await user.click(screen.getByRole('button', { name: 'Done: Broken' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/could not be saved/i)
  })

  // The checkbox is the one in the toolbar, so these tests can show finished tasks too.
  function fireShowCompleted() {
    screen.getByRole('checkbox', { name: /show completed/i }).click()
  }
})

describe('details of the meeting', () => {
  const note = () =>
    makeNote({
      meeting_date: '2026-12-01',
      author: 'Mojca',
      created_at: '2026-12-01T09:30:00Z',
      text: 'Weekly sync.\nAna sends the report by Friday.',
      action_items: [
        makeItem({ task: 'Send the report' }),
        makeItem({ task: 'Fix the bug', done: true, completed_at: '2026-12-02T10:15:00Z' }),
      ],
    })

  it('are hidden until the row is expanded', () => {
    setup([note()])

    expect(screen.getByRole('button', { name: 'Details: Send the report' })).toHaveAttribute(
      'aria-expanded',
      'false',
    )
    expect(screen.queryByLabelText('Notes of the meeting')).not.toBeInTheDocument()
  })

  it('show the known facts and the notes in a read-only field', async () => {
    const { user } = setup([note()])

    await user.click(screen.getByRole('button', { name: 'Details: Send the report' }))

    expect(screen.getByRole('button', { name: 'Details: Send the report' })).toHaveAttribute(
      'aria-expanded',
      'true',
    )
    expect(screen.getByText('Meeting date').nextSibling).toHaveTextContent('1 Dec 2026')
    expect(screen.getByText('Added by').nextSibling).toHaveTextContent('Mojca')
    expect(screen.getByText('Notes added')).toBeInTheDocument()
    const field = screen.getByLabelText('Notes of the meeting')
    expect(field).toHaveValue('Weekly sync.\nAna sends the report by Friday.')
    expect(field).toHaveAttribute('readonly')
  })

  it('show the due date as it was written in the notes', async () => {
    const { user } = setup([
      noteWith(makeItem({ task: 'Send', due_date: '2026-12-04', due_text: 'do petka' })),
    ])

    await user.click(screen.getByRole('button', { name: 'Details: Send' }))

    expect(screen.getByText('Due, as written').nextSibling).toHaveTextContent('do petka')
  })

  it('say when something is not known', async () => {
    const { user } = setup([
      makeNote({ meeting_date: null, author: null, action_items: [makeItem({ task: 'Task' })] }),
    ])

    await user.click(screen.getByRole('button', { name: 'Details: Task' }))

    expect(screen.getByText('Meeting date').nextSibling).toHaveTextContent('Not given')
    expect(screen.getByText('Added by').nextSibling).toHaveTextContent('Not given')
  })

  it('show when a completed task was completed', async () => {
    const { user } = setup([note()])
    await user.click(screen.getByRole('checkbox', { name: /show completed/i }))

    await user.click(screen.getByRole('button', { name: 'Details: Fix the bug' }))

    expect(screen.getByText('Completed')).toBeInTheDocument()
    expect(screen.getByText(/^2 Dec 2026/)).toBeInTheDocument()
  })

  it('can be opened for several tasks and closed again', async () => {
    const { user } = setup([note()])
    await user.click(screen.getByRole('checkbox', { name: /show completed/i }))

    await user.click(screen.getByRole('button', { name: 'Details: Send the report' }))
    await user.click(screen.getByRole('button', { name: 'Details: Fix the bug' }))
    expect(screen.getAllByLabelText('Notes of the meeting')).toHaveLength(2)

    await user.click(screen.getByRole('button', { name: 'Details: Send the report' }))
    expect(screen.getAllByLabelText('Notes of the meeting')).toHaveLength(1)
  })

  it('copy the notes', async () => {
    const { user, writeText } = setup([note()])
    await user.click(screen.getByRole('button', { name: 'Details: Send the report' }))

    await user.click(screen.getByRole('button', { name: 'Copy notes' }))

    expect(writeText).toHaveBeenCalledWith('Weekly sync.\nAna sends the report by Friday.')
    expect(await screen.findByText('Copied the notes.')).toBeInTheDocument()
  })

  it('tell the user when copying fails', async () => {
    const { user, writeText } = setup([note()])
    writeText.mockRejectedValue(new Error('denied'))
    await user.click(screen.getByRole('button', { name: 'Details: Send the report' }))

    await user.click(screen.getByRole('button', { name: 'Copy notes' }))

    expect(await screen.findByText(/copying failed/i)).toBeInTheDocument()
  })

  it('give the notes field a limited height', async () => {
    const { user } = setup([note()])
    await user.click(screen.getByRole('button', { name: 'Details: Send the report' }))

    // The limit itself is in the stylesheet (jsdom does not load it): the field must be a
    // textarea with the class that carries it.
    expect(screen.getByLabelText('Notes of the meeting')).toHaveClass('notes-text')
  })
})

describe('copying the list', () => {
  it('copies the tasks that are shown, in the order shown', async () => {
    const { user, writeText } = setup([
      noteWith(
        makeItem({ task: 'Later', assignee: 'Ana', due_date: '2026-12-08' }),
        makeItem({ task: 'Sooner', assignee: 'Ana', due_date: '2026-12-02' }),
        makeItem({ task: 'Hidden because done', done: true }),
        makeItem({ task: 'Other person', assignee: 'Janez' }),
      ),
    ])
    await user.type(screen.getByLabelText(/filter by name/i), 'ana')

    await user.click(screen.getByRole('button', { name: 'Copy list' }))

    expect(writeText).toHaveBeenCalledWith(
      '- [ ] Sooner (Ana, due 2 Dec 2026)\n- [ ] Later (Ana, due 8 Dec 2026)',
    )
    expect(await screen.findByText('Copied the list.')).toBeInTheDocument()
  })
})

describe('deleting a task', () => {
  const item = () => makeItem({ task: 'Send the report', assignee: 'Ana' })

  async function openDeleteDialog(user: ReturnType<typeof userEvent.setup>) {
    await user.click(screen.getByRole('button', { name: 'Details: Send the report' }))
    await user.click(screen.getByRole('button', { name: /delete task/i }))
  }

  const dialog = () => screen.getByRole('alertdialog')
  const confirmButton = () => within(dialog()).getByRole('button', { name: /^delete task$/i })
  const typedWord = () => within(dialog()).getByLabelText(/type delete to confirm/i)

  it('has a delete button in the details of the task, not in the table row', async () => {
    const { user } = setup([noteWith(item())])

    expect(screen.queryByRole('button', { name: /delete task/i })).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Details: Send the report' }))

    expect(screen.getByRole('button', { name: /delete task/i })).toBeInTheDocument()
  })

  it('asks for confirmation first, shows which task, and deletes nothing yet', async () => {
    const { user, onDelete } = setup([noteWith(item())])

    await openDeleteDialog(user)

    expect(dialog()).toHaveAccessibleName('Delete this task?')
    expect(dialog()).toHaveTextContent('Send the report')
    expect(dialog()).toHaveTextContent(/cannot be undone/i)
    expect(onDelete).not.toHaveBeenCalled()
  })

  it('puts the focus in the field where the word has to be typed', async () => {
    const { user } = setup([noteWith(item())])

    await openDeleteDialog(user)

    expect(typedWord()).toHaveFocus()
  })

  it('keeps the delete button disabled until the word delete is typed', async () => {
    const { user } = setup([noteWith(item())])
    await openDeleteDialog(user)
    expect(confirmButton()).toBeDisabled()

    await user.type(typedWord(), 'dele')
    expect(confirmButton()).toBeDisabled()

    await user.type(typedWord(), 'te')
    expect(confirmButton()).toBeEnabled()
  })

  it.each(['DELETE', '  Delete  '])('accepts "%s" (capital letters and spaces do not matter)', async (typed) => {
    const { user } = setup([noteWith(item())])
    await openDeleteDialog(user)

    await user.type(typedWord(), typed)

    expect(confirmButton()).toBeEnabled()
  })

  it.each(['deleted', 'del ete', 'yes', 'remove', 'de1ete'])(
    'does not accept "%s"',
    async (typed) => {
      const { user } = setup([noteWith(item())])
      await openDeleteDialog(user)

      await user.type(typedWord(), typed)

      expect(confirmButton()).toBeDisabled()
    },
  )

  it('deletes the task once the word is typed and the button is clicked', async () => {
    const task = item()
    const { user, onDelete } = setup([noteWith(task)])
    await openDeleteDialog(user)
    await user.type(typedWord(), 'delete')

    await user.click(confirmButton())

    expect(onDelete).toHaveBeenCalledWith(task)
    expect(onDelete).toHaveBeenCalledTimes(1)
  })

  it('also confirms with the Enter key, but only when the word is right', async () => {
    const task = item()
    const { user, onDelete } = setup([noteWith(task)])
    await openDeleteDialog(user)

    await user.type(typedWord(), 'delet{Enter}')
    expect(onDelete).not.toHaveBeenCalled()

    await user.type(typedWord(), 'e{Enter}')
    expect(onDelete).toHaveBeenCalledWith(task)
  })

  it('does not delete when the form is submitted without the word, by any way', async () => {
    const { user, onDelete } = setup([noteWith(item())])
    await openDeleteDialog(user)
    await user.type(typedWord(), 'nope')

    // The browser would not submit with a disabled button; a script could.
    fireEvent.submit(typedWord().closest('form') as HTMLFormElement)

    expect(onDelete).not.toHaveBeenCalled()
  })

  it('keeps the task when the user chooses to keep it', async () => {
    const { user, onDelete } = setup([noteWith(item())])
    await openDeleteDialog(user)
    await user.type(typedWord(), 'delete')

    await user.click(within(dialog()).getByRole('button', { name: /keep task/i }))

    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(onDelete).not.toHaveBeenCalled()
  })

  it('is cancelled with the Escape key', async () => {
    const { user, onDelete } = setup([noteWith(item())])
    await openDeleteDialog(user)

    await user.keyboard('{Escape}')

    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(onDelete).not.toHaveBeenCalled()
  })

  it('starts empty the next time, so a typed word is never remembered', async () => {
    const { user } = setup([noteWith(item())])
    await openDeleteDialog(user)
    await user.type(typedWord(), 'delete')
    await user.keyboard('{Escape}')

    await user.click(screen.getByRole('button', { name: /delete task/i }))

    expect(typedWord()).toHaveValue('')
    expect(confirmButton()).toBeDisabled()
  })

  it('keeps the keyboard inside the dialog', async () => {
    const { user } = setup([noteWith(item())])
    await openDeleteDialog(user)
    await user.type(typedWord(), 'delete')

    await user.tab() // the keep button
    await user.tab() // the delete button
    await user.tab() // wraps around to the field
    expect(typedWord()).toHaveFocus()
    await user.tab({ shift: true })
    expect(confirmButton()).toHaveFocus()
  })

  it('shows the message of the server and stays open when deleting fails', async () => {
    const { user } = setup(
      [noteWith(item())],
      undefined,
      vi.fn().mockRejectedValue(new ApiError('Action item 3 not found', 404)),
    )
    await openDeleteDialog(user)
    await user.type(typedWord(), 'delete')

    await user.click(confirmButton())

    expect(await within(dialog()).findByRole('alert')).toHaveTextContent('Action item 3 not found')
    expect(confirmButton()).toBeEnabled() // the user can try again
  })

  it('shows a generic message for an unexpected error', async () => {
    const { user } = setup([noteWith(item())], undefined, vi.fn().mockRejectedValue(new Error('x')))
    await openDeleteDialog(user)
    await user.type(typedWord(), 'delete')

    await user.click(confirmButton())

    expect(await within(dialog()).findByRole('alert')).toHaveTextContent(/could not be deleted/i)
  })

  it('blocks a second click while the task is being deleted', async () => {
    let finish: () => void = () => {}
    const { user, onDelete } = setup(
      [noteWith(item())],
      undefined,
      vi.fn(() => new Promise<void>((resolve) => (finish = resolve))),
    )
    await openDeleteDialog(user)
    await user.type(typedWord(), 'delete')

    await user.click(confirmButton())

    expect(within(dialog()).getByRole('button', { name: /deleting/i })).toBeDisabled()
    expect(typedWord()).toBeDisabled()
    expect(onDelete).toHaveBeenCalledTimes(1)
    finish()
  })
})
