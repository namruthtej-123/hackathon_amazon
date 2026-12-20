import { describe, it, expect } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { AppProvider, useApp } from '../context/AppContext'
import OfflineBanner from '../components/OfflineBanner'
import ConnectionProtectionHero from '../components/journey/ConnectionProtectionHero'

function DemoHarness() {
  const { assessment, replay, mode } = useApp()
  return (
    <div>
      <span data-testid="current-mode">{mode}</span>
      <OfflineBanner />
      <ConnectionProtectionHero assessment={assessment} replay={replay} />
    </div>
  )
}

describe('Offline Demo Mode', () => {
  it('shows offline banner without silently loading demo data, then loads demo fixture on explicit click', () => {
    render(
      <MemoryRouter>
        <AppProvider initialHealth="offline" pollMs={0}>
          <DemoHarness />
        </AppProvider>
      </MemoryRouter>,
    )

    // Before clicking: offline banner visible, no demo hero rendered
    expect(screen.getByTestId('offline-banner')).toBeInTheDocument()
    expect(screen.queryByTestId('demo-mode-banner')).not.toBeInTheDocument()
    expect(screen.queryByText(/DEMO SHATABDI/i)).not.toBeInTheDocument()

    // Explicit click on Open Offline Demo
    fireEvent.click(screen.getByRole('button', { name: /open offline demo/i }))

    expect(screen.getByTestId('demo-mode-banner')).toBeInTheDocument()
    expect(screen.getAllByText(/DEMO FIXTURE — OFFLINE MODE/i).length).toBeGreaterThanOrEqual(1)
    expect(screen.getByTestId('current-mode')).toHaveTextContent('OFFLINE DEMO')
    expect(screen.getByText(/DEMO SHATABDI/i)).toBeInTheDocument()
  })
})
