import { describe, it, expect } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { AppProvider } from '../context/AppContext'
import ManualJourneyForm from '../components/journey/ManualJourneyForm'

function renderForm() {
  return render(
    <AppProvider initialHealth="online" pollMs={0}>
      <ManualJourneyForm samples={[]} />
    </AppProvider>,
  )
}

describe('ManualJourneyForm validation', () => {
  it('shows validation errors when required fields are empty on submit', () => {
    renderForm()
    fireEvent.click(screen.getByRole('button', { name: /assess connection risk/i }))

    expect(screen.getByText(/incoming train a number is required/i)).toBeInTheDocument()
    expect(screen.getByText(/boarding station code is required/i)).toBeInTheDocument()
    expect(screen.getByText(/final destination station code is required/i)).toBeInTheDocument()
  })

  it('requires interchange station when Connecting Train B is provided', () => {
    renderForm()
    fireEvent.change(screen.getByLabelText(/incoming train a/i), { target: { value: '12004' } })
    fireEvent.change(screen.getByLabelText(/connecting train b/i), { target: { value: '12179' } })
    fireEvent.change(screen.getByLabelText(/boarding station/i), { target: { value: 'NDLS' } })
    fireEvent.change(screen.getByLabelText(/final destination/i), { target: { value: 'LKO' } })

    fireEvent.click(screen.getByRole('button', { name: /assess connection risk/i }))

    expect(
      screen.getByText(/interchange station is required when connecting train b is set/i),
    ).toBeInTheDocument()
  })
})
