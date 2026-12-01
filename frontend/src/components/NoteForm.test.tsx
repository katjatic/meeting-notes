import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import { extractNotes } from '../api/notes'
import { makeNote } from '../test/factories'
import { NoteForm } from './NoteForm'

vi.mock('../api/notes')

const mockedExtract = vi.mocked(extractNotes)

function setup() {
  const onExtracted = vi.fn()
  const user = userEvent.setup()
  render(<NoteForm onExtracted={onExtracted} />)
  return { user, onExtracted }
}

const notesField = () => screen.getByLabelText('Notes')
const submitButton = () => screen.getByRole('button', { name: /extract action items/i })
const textFile = (content: string, name = 'meeting.txt') =>
  new File([content], name, { type: 'text/plain' })

beforeEach(() => {
  vi.resetAllMocks()
})

describe('submitting', () => {
  it('cannot be submitted while the notes are empty or only whitespace', async () => {
    const { user } = setup()
    expect(submitButton()).toBeDisabled()

    await user.type(notesField(), '   ')
    expect(submitButton()).toBeDisabled()

    await user.type(notesField(), 'Ana sends the report')
    expect(submitButton()).toBeEnabled()
  })

  it('sends the trimmed text, the date and the author, then clears the notes and the date', async () => {
    const note = makeNote()
    mockedExtract.mockResolvedValue(note)
    const { user, onExtracted } = setup()

    await user.type(notesField(), '  Ana sends the report  ')
    await user.type(screen.getByLabelText(/meeting date/i), '2026-12-01')
    await user.type(screen.getByLabelText(/your name/i), ' Mojca ')
    await user.click(submitButton())

    expect(mockedExtract).toHaveBeenCalledWith({
      text: 'Ana sends the report',
      meeting_date: '2026-12-01',
      author: 'Mojca',
    })
    await waitFor(() => expect(onExtracted).toHaveBeenCalledWith(note))
    expect(notesField()).toHaveValue('')
    expect(screen.getByLabelText(/meeting date/i)).toHaveValue('')
    expect(screen.getByLabelText(/your name/i)).toHaveValue(' Mojca ')
  })

  it('leaves the empty optional fields out of the request', async () => {
    mockedExtract.mockResolvedValue(makeNote())
    const { user } = setup()

    await user.type(notesField(), 'Hello')
    await user.type(screen.getByLabelText(/meeting date/i), '2026-12-01')
    await user.click(submitButton())

    expect(mockedExtract).toHaveBeenCalledWith({
      text: 'Hello',
      meeting_date: '2026-12-01',
      author: undefined,
    })
  })

  it('shows progress and blocks a second submit while the server works', async () => {
    let finish: (note: ReturnType<typeof makeNote>) => void = () => {}
    mockedExtract.mockReturnValue(new Promise((resolve) => (finish = resolve)))
    const { user } = setup()

    await user.type(notesField(), 'Hello')
    await user.type(screen.getByLabelText(/meeting date/i), '2026-12-01')
    await user.click(submitButton())

    const busyButton = screen.getByRole('button', { name: /extracting/i })
    expect(busyButton).toBeDisabled()
    expect(notesField()).toBeDisabled()

    finish(makeNote())
    await waitFor(() => expect(submitButton()).toBeDisabled()) // the notes were cleared
    expect(mockedExtract).toHaveBeenCalledTimes(1)
  })

  it.each([
    [422, 'text: String should have at least 1 character'],
    [502, 'The language model is currently unavailable. Try again.'],
    [504, 'The language model took too long to respond. Try again.'],
  ])('shows the message of the server for status %i and keeps the text', async (status, detail) => {
    mockedExtract.mockRejectedValue(new ApiError(detail, status))
    const { user, onExtracted } = setup()

    await user.type(notesField(), 'Ana sends the report')
    await user.type(screen.getByLabelText(/meeting date/i), '2026-12-01')
    await user.click(submitButton())

    expect(await screen.findByRole('alert')).toHaveTextContent(detail)
    expect(notesField()).toHaveValue('Ana sends the report')
    expect(onExtracted).not.toHaveBeenCalled()
    expect(submitButton()).toBeEnabled()
  })

  it('shows a generic message for an unexpected error', async () => {
    mockedExtract.mockRejectedValue(new Error('boom'))
    const { user } = setup()

    await user.type(notesField(), 'Hello')
    await user.type(screen.getByLabelText(/meeting date/i), '2026-12-01')
    await user.click(submitButton())

    expect(await screen.findByRole('alert')).toHaveTextContent(/something went wrong/i)
  })

  it('removes an old error when the next submit starts', async () => {
    mockedExtract.mockRejectedValueOnce(new ApiError('Failed once', 502))
    mockedExtract.mockResolvedValueOnce(makeNote())
    const { user } = setup()

    await user.type(notesField(), 'Hello')
    await user.type(screen.getByLabelText(/meeting date/i), '2026-12-01')
    await user.click(submitButton())
    expect(await screen.findByRole('alert')).toBeInTheDocument()

    await user.click(submitButton())

    await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument())
  })
})

describe('the author', () => {
  it('is remembered for the next time', async () => {
    mockedExtract.mockResolvedValue(makeNote())
    const { user } = setup()

    await user.type(screen.getByLabelText(/your name/i), 'Mojca')
    await user.type(notesField(), 'Hello')
    await user.type(screen.getByLabelText(/meeting date/i), '2026-12-01')
    await user.click(submitButton())

    await waitFor(() => expect(localStorage.getItem('notes.author')).toBe('Mojca'))
  })

  it('is filled in from the last time', () => {
    localStorage.setItem('notes.author', 'Mojca')
    setup()

    expect(screen.getByLabelText(/your name/i)).toHaveValue('Mojca')
  })
})

describe('the length of the notes', () => {
  it('shows the number of characters', async () => {
    const { user } = setup()

    await user.type(notesField(), 'Hello')

    expect(screen.getByText('5 / 20,000')).toBeInTheDocument()
  })

  it('counts an emoji as one character, like the backend', () => {
    setup()

    fireEvent.change(notesField(), { target: { value: '😀😀' } })

    expect(screen.getByText('2 / 20,000')).toBeInTheDocument()
  })

  it('refuses notes over the limit with an explanation', () => {
    setup()

    fireEvent.change(notesField(), { target: { value: 'a'.repeat(20_001) } })

    expect(screen.getByRole('alert')).toHaveTextContent(/too long.*20,000/i)
    expect(submitButton()).toBeDisabled()
  })

  it('accepts notes of exactly the maximum length', () => {
    setup()

    fireEvent.change(notesField(), { target: { value: 'a'.repeat(20_000) } })

    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(submitButton()).toBeEnabled()
  })
})

describe('importing a .txt file', () => {
  const fileInput = () => screen.getByLabelText(/import \.txt file/i)

  it('puts the text of the file into the notes and says so', async () => {
    const { user } = setup()

    await user.upload(fileInput(), textFile('Sestanek\nAna pošlje poročilo do petka.'))

    await waitFor(() =>
      expect(notesField()).toHaveValue('Sestanek\nAna pošlje poročilo do petka.'),
    )
    expect(screen.getByText(/imported meeting\.txt \(38 characters\)/i)).toBeInTheDocument()
  })

  it('removes a byte order mark that some editors put at the start', async () => {
    const { user } = setup()

    await user.upload(fileInput(), textFile('﻿Hello'))

    await waitFor(() => expect(notesField()).toHaveValue('Hello'))
  })

  it('refuses a file over the limit and keeps what was typed', async () => {
    const { user } = setup()
    await user.type(notesField(), 'Typed before')

    await user.upload(fileInput(), textFile('a'.repeat(20_001), 'big.txt'))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      /big\.txt has 20,001 characters.*maximum is 20,000.*nothing was imported/i,
    )
    expect(notesField()).toHaveValue('Typed before')
  })

  it('refuses an empty file', async () => {
    const { user } = setup()

    await user.upload(fileInput(), textFile('  \n ', 'empty.txt'))

    expect(await screen.findByRole('alert')).toHaveTextContent(/empty\.txt is empty/i)
    expect(notesField()).toHaveValue('')
  })

  it('can import the same file twice', async () => {
    const { user } = setup()
    const file = textFile('First')

    await user.upload(fileInput(), file)
    await waitFor(() => expect(notesField()).toHaveValue('First'))
    await user.clear(notesField())
    await user.upload(fileInput(), file)

    await waitFor(() => expect(notesField()).toHaveValue('First'))
  })

  it('imported text can still be edited before it is sent', async () => {
    mockedExtract.mockResolvedValue(makeNote())
    const { user } = setup()
    await user.upload(fileInput(), textFile('Imported'))
    await waitFor(() => expect(notesField()).toHaveValue('Imported'))

    await user.type(notesField(), ' and edited')
    await user.type(screen.getByLabelText(/meeting date/i), '2026-12-01')
    await user.click(submitButton())

    expect(mockedExtract).toHaveBeenCalledWith(
      expect.objectContaining({ text: 'Imported and edited' }),
    )
  })
})

describe('clearing', () => {
  it('empties the form', async () => {
    const { user } = setup()
    await user.type(notesField(), 'Hello')
    await user.type(screen.getByLabelText(/meeting date/i), '2026-12-01')

    await user.click(screen.getByRole('button', { name: /clear/i }))

    expect(notesField()).toHaveValue('')
    expect(screen.getByLabelText(/meeting date/i)).toHaveValue('')
  })
})


describe('the warning about a missing meeting date', () => {
  const dialog = () => screen.getByRole('alertdialog')

  it('appears when there is no date, and nothing is sent yet', async () => {
    const { user } = setup()
    await user.type(notesField(), 'Ana sends the report by Friday')

    await user.click(submitButton())

    expect(dialog()).toHaveAccessibleName('No meeting date')
    expect(dialog()).toHaveTextContent(/counted from today/i)
    expect(dialog()).toHaveTextContent(/ignore this warning/i)
    expect(mockedExtract).not.toHaveBeenCalled()
  })

  it('sends the notes once the user confirms', async () => {
    mockedExtract.mockResolvedValue(makeNote())
    const { user, onExtracted } = setup()
    await user.type(notesField(), 'Ana sends the report by Friday')
    await user.click(submitButton())

    await user.click(screen.getByRole('button', { name: /send anyway/i }))

    expect(mockedExtract).toHaveBeenCalledWith({
      text: 'Ana sends the report by Friday',
      meeting_date: undefined,
      author: undefined,
    })
    await waitFor(() => expect(onExtracted).toHaveBeenCalled())
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
  })

  it('sends nothing and keeps the text when the user goes back', async () => {
    const { user } = setup()
    await user.type(notesField(), 'Ana sends the report by Friday')
    await user.click(submitButton())

    await user.click(screen.getByRole('button', { name: /go back/i }))

    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(mockedExtract).not.toHaveBeenCalled()
    expect(notesField()).toHaveValue('Ana sends the report by Friday')
  })

  it('is cancelled with the Escape key', async () => {
    const { user } = setup()
    await user.type(notesField(), 'Hello')
    await user.click(submitButton())

    await user.keyboard('{Escape}')

    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(mockedExtract).not.toHaveBeenCalled()
  })

  it('puts the focus on the safe answer, so Enter alone does not send', async () => {
    const { user } = setup()
    await user.type(notesField(), 'Hello')
    await user.click(submitButton())

    expect(screen.getByRole('button', { name: /go back/i })).toHaveFocus()
  })

  it('keeps the keyboard inside the dialog', async () => {
    const { user } = setup()
    await user.type(notesField(), 'Hello')
    await user.click(submitButton())

    await user.tab()
    expect(screen.getByRole('button', { name: /send anyway/i })).toHaveFocus()
    await user.tab()
    expect(screen.getByRole('button', { name: /go back/i })).toHaveFocus()
    await user.tab({ shift: true })
    expect(screen.getByRole('button', { name: /send anyway/i })).toHaveFocus()
  })

  it('returns the focus to the send button when it is closed', async () => {
    const { user } = setup()
    await user.type(notesField(), 'Hello')
    await user.click(submitButton())

    await user.click(screen.getByRole('button', { name: /go back/i }))

    expect(submitButton()).toHaveFocus()
  })

  it('does not appear when the date field is filled in', async () => {
    mockedExtract.mockResolvedValue(makeNote())
    const { user } = setup()
    await user.type(notesField(), 'Hello')
    await user.type(screen.getByLabelText(/meeting date/i), '2026-12-01')

    await user.click(submitButton())

    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(mockedExtract).toHaveBeenCalled()
  })

  it.each(['Datum: 1. 12. 2026', 'Date: 2026-12-01', 'Meeting date - 1/12/2026'])(
    'does not appear when the notes contain the date on a labelled line ("%s")',
    async (line) => {
      mockedExtract.mockResolvedValue(makeNote())
      setup()
      fireEvent.change(notesField(), { target: { value: `Sync\n${line}\nAna sends the report.` } })

      await userEvent.click(submitButton())

      expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
      expect(mockedExtract).toHaveBeenCalled()
    },
  )

  it('still appears when the date in the notes is not a real date or not labelled', async () => {
    const { user } = setup()
    fireEvent.change(notesField(), { target: { value: 'Datum: 31. 2. 2026\nSestanek 1. 12. 2026' } })

    await user.click(submitButton())

    expect(screen.getByRole('alertdialog')).toBeInTheDocument()
  })

  it('is not shown at all when the notes cannot be sent yet', async () => {
    const { user } = setup()

    await user.click(submitButton())

    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
  })
})
