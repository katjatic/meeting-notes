import { ErrorMessage } from './components/ErrorMessage'
import { NoteCard } from './components/NoteCard'
import { NoteForm } from './components/NoteForm'
import { useNotes } from './hooks/useNotes'

function App() {
  const { notes, isLoading, loadError, reload, addNote, toggleDone } = useNotes()

  return (
    <div className="page">
      <header className="page-header">
        <h1>Meeting Notes</h1>
        <p className="hint">Paste meeting notes and get a list of action items.</p>
      </header>

      <main>
        <NoteForm onExtracted={addNote} />

        <section aria-labelledby="saved-notes-heading">
          <h2 id="saved-notes-heading">Saved notes</h2>
          {isLoading && <p className="hint">Loading notes…</p>}
          <ErrorMessage message={loadError} />
          {loadError && (
            <button type="button" className="button button-secondary" onClick={reload}>
              Try again
            </button>
          )}
          {!isLoading && !loadError && notes.length === 0 && (
            <p className="hint">No notes yet. Add the first one above.</p>
          )}
          {notes.map((note) => (
            <NoteCard key={note.id} note={note} onToggle={toggleDone} />
          ))}
        </section>
      </main>
    </div>
  )
}

export default App
