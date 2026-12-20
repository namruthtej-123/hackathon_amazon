import { riskMeta } from '../utils/format'

const VALID = new Set(['SAFE', 'TIGHT', 'HIGH_RISK', 'MISSED', 'UNKNOWN'])

const DOT = {
  SAFE: 'bg-emerald-500',
  TIGHT: 'bg-amber-500',
  HIGH_RISK: 'bg-orange-500',
  MISSED: 'bg-rose-500',
  UNKNOWN: 'bg-slate-400',
}

const SIZES = {
  sm: 'text-[11px] px-2 py-0.5 gap-1.5',
  md: 'text-xs px-2.5 py-1 gap-1.5',
  lg: 'text-xs px-3 py-1.5 gap-2 font-semibold tracking-wider',
}

export default function RiskBadge({ risk, size = 'md', dark = false, className = '' }) {
  const key = risk && VALID.has(risk) ? risk : 'UNKNOWN'
  const meta = riskMeta(key)
  const sizeCls = SIZES[size] || SIZES.md
  const toneCls = dark ? meta.opsCls : meta.cls

  return (
    <span
      data-testid="risk-badge"
      data-risk={key}
      className={`inline-flex items-center rounded-full border font-mono uppercase whitespace-nowrap ${toneCls} ${sizeCls} ${className}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${DOT[key]}`} aria-hidden="true" />
      <span>{meta.label}</span>
    </span>
  )
}
