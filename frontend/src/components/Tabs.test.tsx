import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it } from 'vitest'
import { Tabs } from './Tabs'

function Harness() {
  const [selected, setSelected] = useState('one')
  return (
    <Tabs
      selectedId={selected}
      onSelect={setSelected}
      tabs={[
        { id: 'one', label: 'First', panel: <p>Content of the first tab</p> },
        { id: 'two', label: 'Second', panel: <p>Content of the second tab</p> },
        { id: 'three', label: 'Third', panel: <p>Content of the third tab</p> },
      ]}
    />
  )
}

describe('Tabs', () => {
  it('shows only the content of the selected tab', () => {
    render(<Harness />)

    expect(screen.getByRole('tab', { name: 'First' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByRole('tab', { name: 'Second' })).toHaveAttribute('aria-selected', 'false')
    expect(screen.getByText('Content of the first tab')).toBeInTheDocument()
    expect(screen.queryByText('Content of the second tab')).not.toBeInTheDocument()
  })

  it('switches the content when another tab is clicked', async () => {
    const user = userEvent.setup()
    render(<Harness />)

    await user.click(screen.getByRole('tab', { name: 'Second' }))

    expect(screen.getByText('Content of the second tab')).toBeInTheDocument()
    expect(screen.queryByText('Content of the first tab')).not.toBeInTheDocument()
    expect(screen.getByRole('tabpanel')).toHaveAccessibleName('Second')
  })

  it('moves between the tabs with the arrow keys, wrapping around', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    screen.getByRole('tab', { name: 'First' }).focus()

    await user.keyboard('{ArrowRight}')
    expect(screen.getByRole('tab', { name: 'Second' })).toHaveFocus()
    expect(screen.getByText('Content of the second tab')).toBeInTheDocument()

    await user.keyboard('{ArrowLeft}{ArrowLeft}')
    expect(screen.getByRole('tab', { name: 'Third' })).toHaveFocus()
  })

  it('lets only the selected tab take part in the tab order', () => {
    render(<Harness />)

    expect(screen.getByRole('tab', { name: 'First' })).toHaveAttribute('tabindex', '0')
    expect(screen.getByRole('tab', { name: 'Second' })).toHaveAttribute('tabindex', '-1')
  })
})
