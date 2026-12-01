import { useMemo, useState } from 'react'
import { copyText } from '../lib/clipboard'
import { formatItemsAsText } from '../lib/format'
import {
  buildRows,
  filterRows,
  listAssigneeNames,
  sortRowsByDueDate,
  type SortDirection,
} from '../lib/rows'
import type { ActionItem, Note } from '../types/notes'
import { ActionItemsTable } from './ActionItemsTable'

interface ActionItemsTabProps {
  notes: Note[]
  onToggleDone: (item: ActionItem) => Promise<void>
  onDelete: (item: ActionItem) => Promise<void>
}

export function ActionItemsTab({ notes, onToggleDone, onDelete }: ActionItemsTabProps) {
  const [showCompleted, setShowCompleted] = useState(false)
  const [name, setName] = useState('')
  const [query, setQuery] = useState('')
  const [sortDirection, setSortDirection] = useState<SortDirection>('asc')
  const [copyStatus, setCopyStatus] = useState<string | null>(null)

  const allRows = useMemo(() => buildRows(notes), [notes])
  const visibleRows = useMemo(
    () => sortRowsByDueDate(filterRows(allRows, { showCompleted, name, query }), sortDirection),
    [allRows, showCompleted, name, query, sortDirection],
  )
  const names = useMemo(() => listAssigneeNames(allRows), [allRows])
  const hasFilter = name.trim() !== '' || query.trim() !== ''
  const withoutDate = visibleRows.filter(({ item }) => item.due_date === null).length

  function clearFilters() {
    setName('')
    setQuery('')
  }

  async function handleCopy() {
    const copied = await copyText(formatItemsAsText(visibleRows.map(({ item }) => item)))
    setCopyStatus(copied ? 'Copied the list.' : 'Copying failed. Select the text and copy it by hand.')
  }

  const emptyMessage = (
    <>
      <p>No action items match the filters.</p>
      <div className="actions">
        {hasFilter && (
          <button type="button" className="button button-secondary" onClick={clearFilters}>
            Clear filters
          </button>
        )}
        {!showCompleted && (
          <button
            type="button"
            className="button button-secondary"
            onClick={() => setShowCompleted(true)}
          >
            Show completed
          </button>
        )}
      </div>
    </>
  )

  return (
    <section aria-label="Action items">
      <div className="toolbar">
        <label className="checkbox-label">
          <input
            type="checkbox"
            checked={showCompleted}
            onChange={(event) => setShowCompleted(event.target.checked)}
          />
          Show completed
        </label>
      </div>

      <p className="hint" role="status">
        Showing {visibleRows.length} of {allRows.length} action items
        {withoutDate > 0 && <span> · {withoutDate} without a date, always at the end</span>}
      </p>

      {allRows.length === 0 ? (
        <p className="empty">No action items yet. Add meeting notes in the first tab.</p>
      ) : (
        <ActionItemsTable
          rows={visibleRows}
          sortDirection={sortDirection}
          onSortDirectionChange={setSortDirection}
          onToggleDone={onToggleDone}
          onDelete={onDelete}
          query={query}
          onQueryChange={setQuery}
          name={name}
          onNameChange={setName}
          knownNames={names}
          emptyMessage={emptyMessage}
        />
      )}

      {visibleRows.length > 0 && (
        <div className="actions">
          <button type="button" className="button button-secondary" onClick={handleCopy}>
            Copy list
          </button>
          <span role="status" className="hint">
            {copyStatus}
          </span>
        </div>
      )}
    </section>
  )
}
