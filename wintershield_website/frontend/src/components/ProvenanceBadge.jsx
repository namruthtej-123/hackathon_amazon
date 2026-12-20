const DOT_COLOR = {
  'LIVE-CONFIRMED': 'bg-emerald-500',
  'OPEN-METEO FORECAST': 'bg-sky-500',
  'OPEN-METEO HISTORICAL': 'bg-sky-400',
  'HISTORICAL DATA': 'bg-slate-400',
  'MODEL PREDICTION': 'bg-[#0066cc]',
  'GPS-ESTIMATED': 'bg-amber-500',
  'TIMETABLE/DATASET ESTIMATE ONLY': 'bg-slate-400',
  'REPLAY / SIMULATED': 'bg-amber-500',
  CACHED: 'bg-teal-500',
  UNAVAILABLE: 'bg-rose-500',
}

export default function ProvenanceBadge({ source, label, dark = false, className = '' }) {
  const raw = source || 'UNAVAILABLE'
  const isDemo = raw.toUpperCase().includes('DEMO FIXTURE')
  const dot = isDemo ? 'bg-amber-500' : DOT_COLOR[raw] || 'bg-slate-400'

  const toneCls = isDemo
    ? dark
      ? 'border-amber-500/40 bg-amber-500/15 text-amber-200'
      : 'border-amber-300 bg-amber-50 text-amber-900'
    : dark
      ? 'border-[#334155] bg-[#0d1424] text-slate-300'
      : 'border-slate-200 bg-slate-100/90 text-slate-600'

  return (
    <span
      title={`Data provenance: ${raw}`}
      className={`inline-flex items-center gap-1.5 font-mono text-[10.5px] tracking-wide uppercase px-2 py-0.5 rounded-full border whitespace-nowrap ${toneCls} ${className}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${dot}`} aria-hidden="true" />
      <span>{label || raw}</span>
    </span>
  )
}
