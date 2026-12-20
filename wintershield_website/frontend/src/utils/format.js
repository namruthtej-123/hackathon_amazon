// Null-safe formatting & passenger-friendly verdict helpers
export const DASH = '—'

export const isNum = (v) => typeof v === 'number' && Number.isFinite(v)

export function num(v, digits = 0, suffix = '') {
  return isNum(v) ? `${v.toFixed(digits)}${suffix}` : DASH
}

export function signed(v, digits = 0, suffix = '') {
  if (!isNum(v)) return DASH
  const s = v > 0 ? '+' : v < 0 ? '−' : '±'
  return `${s}${Math.abs(v).toFixed(digits)}${suffix}`
}

export function pct(v, digits = 0) {
  return isNum(v) ? `${(v * 100).toFixed(digits)}%` : DASH
}

/** Accepts ISO timestamps or "HH:MM"; returns HH:MM or — */
export function hhmm(v) {
  if (!v || typeof v !== 'string') return DASH
  if (/^\d{1,2}:\d{2}/.test(v)) return v.slice(0, 5)
  const m = v.match(/T(\d{2}:\d{2})/)
  return m ? m[1] : DASH
}

export function toMinutes(v) {
  if (!v || typeof v !== 'string') return null
  const d = Date.parse(v)
  if (!Number.isNaN(d)) return d / 60000
  return null
}

export function vis(m) {
  if (!isNum(m)) return DASH
  return m >= 1000 ? `${(m / 1000).toFixed(1)} km` : `${Math.round(m)} m`
}

export const RISK_META = {
  SAFE: {
    label: 'SAFE',
    cls: 'bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-500/15 dark:text-emerald-300 dark:border-emerald-500/40',
    opsCls: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
    color: '#059669',
  },
  TIGHT: {
    label: 'TIGHT',
    cls: 'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-500/15 dark:text-amber-300 dark:border-amber-500/40',
    opsCls: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
    color: '#d97706',
  },
  HIGH_RISK: {
    label: 'HIGH RISK',
    cls: 'bg-orange-50 text-orange-800 border-orange-200 dark:bg-orange-500/15 dark:text-orange-300 dark:border-orange-500/40',
    opsCls: 'bg-orange-500/15 text-orange-300 border-orange-500/40',
    color: '#ea580c',
  },
  MISSED: {
    label: 'MISSED',
    cls: 'bg-rose-50 text-rose-800 border-rose-200 dark:bg-rose-500/15 dark:text-rose-300 dark:border-rose-500/40',
    opsCls: 'bg-rose-500/15 text-rose-300 border-rose-500/40',
    color: '#e11d48',
  },
  UNKNOWN: {
    label: 'UNKNOWN',
    cls: 'bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-500/15 dark:text-slate-300 dark:border-slate-500/40',
    opsCls: 'bg-slate-500/15 text-slate-300 border-slate-500/40',
    color: '#64748b',
  },
}

export function riskMeta(risk) {
  return RISK_META[risk] || RISK_META.UNKNOWN
}

export function riskVerdict(risk, singleTrain = false) {
  if (singleTrain) {
    return {
      headline: 'Single-train delay forecast ready.',
      nextAction:
        'Add a connecting train and interchange station if you need WinterShield to check whether you will make a transfer.',
    }
  }
  switch (risk) {
    case 'SAFE':
      return {
        headline: 'Your connection looks safe.',
        nextAction:
          'No action needed right now. Check back about an hour before your interchange in case fog conditions change.',
      }
    case 'TIGHT':
      return {
        headline: 'Your connection is tight. Allow for a quick transfer.',
        nextAction:
          'Prepare to disembark early and move straight to your connecting platform. Review the backup trains below just in case.',
      }
    case 'HIGH_RISK':
      return {
        headline: 'Your connection is at high risk.',
        nextAction:
          'Projected delays are cutting heavily into your transfer window. Review the alternative journeys below so you have a backup plan ready.',
      }
    case 'MISSED':
      return {
        headline: 'You are unlikely to make this connection.',
        nextAction:
          'Your incoming train is projected to arrive too late to board your connecting train. Explore the safer alternative itineraries below.',
      }
    default:
      return {
        headline: 'We cannot determine the connection risk with the available information.',
        nextAction:
          'Double-check your train numbers, interchange station, and journey date, or try again once schedule and forecast data are available.',
      }
  }
}

export const FOG_COLORS = { LOW: '#10b981', MEDIUM: '#f59e0b', HIGH: '#f43f5e', UNKNOWN: '#64748b' }
export const fogColor = (r) => FOG_COLORS[r] || FOG_COLORS.UNKNOWN

export const arr = (v) => (Array.isArray(v) ? v : [])
