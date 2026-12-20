import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { formatDuration, formatSignedDuration } from '../utils/format'
import AlternativeJourneyCard from '../components/journey/AlternativeJourneyCard'

describe('formatDuration utility', () => {
  it.each([
    [15, '15 min'],
    [45, '45 min'],
    [60, '60 min'],
    [65, '1h 5m'],
    [120, '2h'],
    [183, '3h 3m'],
    [663, '11h 3m'],
    [1520, '25h 20m'],
  ])('formats %i minutes as "%s"', (input, expected) => {
    expect(formatDuration(input)).toBe(expected)
  })

  it('returns fallback for null/undefined', () => {
    expect(formatDuration(null)).toBe('Not available')
    expect(formatDuration(undefined)).toBe('Not available')
  })

  it('formats signed delays & buffers cleanly', () => {
    expect(formatSignedDuration(16)).toBe('+16 min')
    expect(formatSignedDuration(75)).toBe('+1h 15m')
    expect(formatSignedDuration(-209)).toBe('−3h 29m')
    expect(formatSignedDuration(0)).toBe('0 min')
  })
})

describe('AlternativeJourneyCard', () => {
  it('renders a direct train with formatted hours/minutes and no misleading transfer buffer', () => {
    const directItem = {
      rank: 1,
      legs: [
        {
          train_number: '22818',
          train_name: 'MYS SHM EXP',
          from: 'SBC',
          from_name: 'KSR Bengaluru',
          to: 'CTC',
          to_name: 'Cuttack',
          departure: '2026-12-20T02:10:00+05:30',
          arrival: '2026-12-21T03:30:00+05:30',
        },
      ],
      interchange: null,
      departure: '2026-12-20T02:10:00+05:30',
      arrival: '2026-12-21T03:30:00+05:30',
      duration_min: 1520,
      transfer_min: 0,
      margin_min: null,
      expected_delay_min: 55,
      risk: 'SAFE',
      provenance: 'TIMETABLE/DATASET ESTIMATE ONLY',
      score_explanation: 'Direct single-train service from boarding to destination (zero transfer risk).',
    }

    render(<AlternativeJourneyCard item={directItem} rank={1} isTopRecommendation />)

    expect(screen.getByText('22818')).toBeInTheDocument()
    expect(screen.getByText('MYS SHM EXP')).toBeInTheDocument()
    expect(screen.getByText('02:10')).toBeInTheDocument()
    expect(screen.getByText('03:30')).toBeInTheDocument()
    expect(screen.getAllByText('25h 20m').length).toBeGreaterThanOrEqual(2)
    expect(screen.getByText('Direct · 0 transfers')).toBeInTheDocument()
    expect(screen.getByText('No transfer needed')).toBeInTheDocument()
    expect(screen.getByText('+55 min')).toBeInTheDocument()
    expect(screen.queryByText('1520 min')).not.toBeInTheDocument()
  })

  it('renders a 2-train connecting itinerary with both segments and transfer details', () => {
    const connItem = {
      rank: 1,
      legs: [
        {
          train_number: '12723',
          train_name: 'TELANGANA EXP',
          from: 'HYB',
          from_name: 'Hyderabad',
          to: 'NDLS',
          to_name: 'New Delhi',
          scheduled_departure: '2026-12-20T06:00:00+05:30',
          scheduled_arrival: '2026-12-21T07:40:00+05:30',
          expected_delay_min: 18,
        },
        {
          train_number: '12004',
          train_name: 'SHATABDI EXP',
          from: 'NDLS',
          from_name: 'New Delhi',
          to: 'LKO',
          to_name: 'Lucknow',
          scheduled_departure: '2026-12-21T09:10:00+05:30',
          scheduled_arrival: '2026-12-21T15:40:00+05:30',
          expected_delay_min: 10,
        },
      ],
      interchange: 'NDLS',
      interchange_name: 'New Delhi',
      departure: '2026-12-20T06:00:00+05:30',
      arrival: '2026-12-21T15:40:00+05:30',
      duration_min: 2020,
      wait_min: 90,
      transfer_min: 15,
      transfer_buffer_min: 67,
      expected_delay_min: 18,
      risk: 'SAFE',
      explanation: 'Safe transfer at New Delhi (NDLS) with a +1h 7m buffer.',
    }

    render(<AlternativeJourneyCard item={connItem} rank={1} isTopRecommendation />)

    expect(screen.getByText('1 Transfer')).toBeInTheDocument()
    expect(screen.getAllByText('33h 40m').length).toBeGreaterThanOrEqual(2)
    expect(screen.getAllByText(/Transfer at/i).length).toBeGreaterThanOrEqual(1)
    expect(screen.getByText('Wait 1h 30m')).toBeInTheDocument()
    expect(screen.getAllByText('+1h 7m').length).toBeGreaterThanOrEqual(1)
  })
})
