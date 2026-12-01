import { useState } from 'react'
import { ActionItemsTab } from './components/ActionItemsTab'
import { ErrorMessage } from './components/ErrorMessage'
import { NoteForm } from './components/NoteForm'
import { Tabs } from './components/Tabs'
import { useNotes } from './hooks/useNotes'
import type { Note } from './types/notes'

const NEW_NOTES_TAB = 'new-notes'
const ACTION_ITEMS_TAB = 'action-items'

function describeResult(note: Note): string {
  const count = note.action_items.length
  if (count === 0) return 'No action items were found in these notes.'
  return count === 1 ? 'Added 1 action item.' : `Added ${count} action items.`
}

function App() {
  const { notes, isLoading, loadError, reload, addNote, toggleDone, deleteItem } = useNotes()
  const [selectedTab, setSelectedTab] = useState(NEW_NOTES_TAB)
  const [result, setResult] = useState<string | null>(null)

  function handleExtracted(note: Note) {
    addNote(note)
    // The result is on the list: switch there and say how many tasks were found.
    setResult(describeResult(note))
    setSelectedTab(ACTION_ITEMS_TAB)
  }

  function handleSelect(tabId: string) {
    setSelectedTab(tabId)
    if (tabId === NEW_NOTES_TAB) setResult(null)
  }

  const actionItemsPanel = (
    <>
      {result && (
        <p role="status" className="info result">
          {result}
        </p>
      )}
      {isLoading && <p className="hint">Loading action items…</p>}
      <ErrorMessage message={loadError} />
      {loadError && (
        <button type="button" className="button button-secondary" onClick={reload}>
          Try again
        </button>
      )}
      {!isLoading && !loadError && <ActionItemsTab notes={notes} onToggleDone={toggleDone} onDelete={deleteItem} />}
    </>
  )

  return (
    <div className="page">
      <header className="page-header">
        <h1>Meeting Notes</h1>
        <p className="hint">Paste meeting notes and get a list of action items.</p>
      </header>

      <main>
        <Tabs
          selectedId={selectedTab}
          onSelect={handleSelect}
          tabs={[
            { id: NEW_NOTES_TAB, label: 'New notes', panel: <NoteForm onExtracted={handleExtracted} /> },
            { id: ACTION_ITEMS_TAB, label: 'Action items', panel: actionItemsPanel },
          ]}
        />
      </main>
    </div>
  )
}

export default App
