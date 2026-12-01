import { useState, type ReactNode } from 'react'
import type { ActionRow, SortDirection } from '../lib/rows'
import type { ActionItem } from '../types/notes'
import { ActionItemTableRow } from './ActionItemTableRow'
import { SortIcon } from './icons'

const COLUMN_COUNT = 5

interface ActionItemsTableProps {
  rows: ActionRow[]
  sortDirection: SortDirection
  onSortDirectionChange: (direction: SortDirection) => void
  onToggleDone: (item: ActionItem) => Promise<void>
  onDelete: (item: ActionItem) => Promise<void>
  // The filters are part of the table: one field under each column they belong to.
  query: string
  onQueryChange: (query: string) => void
  name: string
  onNameChange: (name: string) => void
  knownNames: string[]
  // Shown instead of the rows when the filters leave nothing. The header (and so the filter
  // fields) stays, otherwise the user could not change the filter any more.
  emptyMessage: ReactNode
}

export function ActionItemsTable({
  rows,
  sortDirection,
  onSortDirectionChange,
  onToggleDone,
  onDelete,
  query,
  onQueryChange,
  name,
  onNameChange,
  knownNames,
  emptyMessage,
}: ActionItemsTableProps) {
  const [expandedIds, setExpandedIds] = useState<ReadonlySet<number>>(new Set())

  function toggleExpanded(itemId: number) {
    setExpandedIds((current) => {
      const next = new Set(current)
      if (!next.delete(itemId)) next.add(itemId)
      return next
    })
  }

  return (
    <div className="table-wrapper">
      <table className="action-table">
        <thead>
          <tr>
            <th scope="col">What</th>
            <th scope="col">Who</th>
            <th scope="col" aria-sort={sortDirection === 'asc' ? 'ascending' : 'descending'}>
              <button
                type="button"
                className="sort-button"
                title="Sort by due date. Tasks without a date stay at the end."
                onClick={() => onSortDirectionChange(sortDirection === 'asc' ? 'desc' : 'asc')}
              >
                When <SortIcon direction={sortDirection} />
              </button>
            </th>
            <th scope="col" className="cell-icon">
              Done
            </th>
            <th scope="col" className="cell-icon">
              Details
            </th>
          </tr>
          <tr className="filter-row">
            <td>
              <input
                type="search"
                aria-label="Search tasks"
                placeholder="Search"
                value={query}
                onChange={(event) => onQueryChange(event.target.value)}
              />
            </td>
            <td>
              <input
                type="search"
                aria-label="Filter by name"
                placeholder="Name"
                list="assignee-names"
                value={name}
                onChange={(event) => onNameChange(event.target.value)}
              />
              <datalist id="assignee-names">
                {knownNames.map((assignee) => (
                  <option key={assignee} value={assignee} />
                ))}
              </datalist>
            </td>
            <td colSpan={COLUMN_COUNT - 2} />
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 ? (
            <tr>
              <td colSpan={COLUMN_COUNT} className="empty">
                {emptyMessage}
              </td>
            </tr>
          ) : (
            rows.map((row) => (
              <ActionItemTableRow
                key={row.item.id}
                row={row}
                isExpanded={expandedIds.has(row.item.id)}
                onToggleExpanded={toggleExpanded}
                onToggleDone={onToggleDone}
                onDelete={onDelete}
              />
            ))
          )}
        </tbody>
      </table>
    </div>
  )
}
