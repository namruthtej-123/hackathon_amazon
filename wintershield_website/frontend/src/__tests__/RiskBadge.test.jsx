import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import RiskBadge from '../components/RiskBadge'

describe('RiskBadge', () => {
  it.each([
    ['SAFE', 'SAFE', 'emerald'],
    ['TIGHT', 'TIGHT', 'amber'],
    ['HIGH_RISK', 'HIGH RISK', 'orange'],
    ['MISSED', 'MISSED', 'rose'],
    ['UNKNOWN', 'UNKNOWN', 'slate'],
  ])('maps %s to label "%s" with %s styling', (risk, label, colorToken) => {
    render(<RiskBadge risk={risk} />)
    const badge = screen.getByTestId('risk-badge')
    expect(badge).toHaveAttribute('data-risk', risk)
    expect(badge).toHaveTextContent(label)
    expect(badge.className).toContain(colorToken)
  })

  it('falls back to UNKNOWN for null or unrecognized values', () => {
    render(<RiskBadge risk={null} />)
    const badge = screen.getByTestId('risk-badge')
    expect(badge).toHaveAttribute('data-risk', 'UNKNOWN')
    expect(badge).toHaveTextContent('UNKNOWN')
  })
})
