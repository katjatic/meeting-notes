import type { KeyboardEvent, ReactNode } from 'react'

export interface TabDefinition {
  id: string
  label: string
  panel: ReactNode
}

interface TabsProps {
  tabs: TabDefinition[]
  selectedId: string
  onSelect: (id: string) => void
}

// Tabs as described in the WAI-ARIA tabs pattern: arrow keys move between the tabs.
export function Tabs({ tabs, selectedId, onSelect }: TabsProps) {
  function handleKeyDown(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    const step = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0
    if (step === 0) return
    event.preventDefault()
    const next = tabs[(index + step + tabs.length) % tabs.length]
    onSelect(next.id)
    document.getElementById(`tab-${next.id}`)?.focus()
  }

  return (
    <div>
      <div role="tablist" aria-label="Sections" className="tabs">
        {tabs.map((tab, index) => (
          <button
            key={tab.id}
            id={`tab-${tab.id}`}
            type="button"
            role="tab"
            aria-selected={tab.id === selectedId}
            aria-controls={`panel-${tab.id}`}
            tabIndex={tab.id === selectedId ? 0 : -1}
            className={tab.id === selectedId ? 'tab tab-selected' : 'tab'}
            onClick={() => onSelect(tab.id)}
            onKeyDown={(event) => handleKeyDown(event, index)}
          >
            {tab.label}
          </button>
        ))}
      </div>
      {tabs.map((tab) => (
        <div
          key={tab.id}
          id={`panel-${tab.id}`}
          role="tabpanel"
          className="tab-panel"
          aria-labelledby={`tab-${tab.id}`}
          hidden={tab.id !== selectedId}
        >
          {tab.id === selectedId && tab.panel}
        </div>
      ))}
    </div>
  )
}
