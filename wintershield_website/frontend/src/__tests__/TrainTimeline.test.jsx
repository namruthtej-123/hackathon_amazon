import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import TrainTimeline from '../components/journey/TrainTimeline'

describe('TrainTimeline null-safe rendering', () => {
  it('renders cleanly with em-dash placeholders when stop fields and weather are null', () => {
    const partialTrain = {
      role: 'A',
      train_number: '12004',
      train_name: null,
      category: null,
      board_code: 'NDLS',
      alight_code: 'CNB',
      provenance: null,
      stops: [
        {
          seq: 1,
          code: 'NDLS',
          name: 'New Delhi',
          scheduled_arrival: null,
          scheduled_departure: '2026-01-15T06:10:00+05:30',
          predicted_arrival: null,
          predicted_departure: null,
          actual_arrival: null,
          predicted_delay_min: null,
          sigma_min: null,
          status: 'ORIGIN',
          weather: null,
          fog_risk: null,
        },
        {
          seq: 2,
          code: 'CNB',
          name: null,
          scheduled_arrival: null,
          predicted_arrival: null,
          actual_arrival: null,
          predicted_delay_min: 18,
          sigma_min: null,
          status: 'PREDICTED',
          weather: { temperature: null, humidity: null },
          fog_risk: 'HIGH',
        },
      ],
    }

    render(
      <TrainTimeline
        train={partialTrain}
        boardingCode="NDLS"
        interchangeCode="CNB"
        destinationCode="LKO"
      />,
    )

    expect(screen.getByText(/Train A · 12004/i)).toBeInTheDocument()
    expect(screen.getByText('BOARD')).toBeInTheDocument()
    expect(screen.getByText('INTERCHANGE')).toBeInTheDocument()
    expect(screen.getAllByText('ORIGIN').length).toBeGreaterThanOrEqual(1)
    expect(screen.getAllByText('PREDICTED').length).toBeGreaterThanOrEqual(1)
    expect(screen.getAllByText('—').length).toBeGreaterThan(0)
    expect(screen.getByTestId('station-detail-panel')).toBeInTheDocument()
    expect(screen.getAllByText('Not available').length).toBeGreaterThan(0)
  })
})
