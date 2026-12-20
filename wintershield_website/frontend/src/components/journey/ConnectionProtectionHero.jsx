import { useState } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import {
  ArrowRight,
  AlertTriangle,
  CheckCircle2,
  Clock,
  XCircle,
  HelpCircle,
  ChevronDown,
  ChevronUp,
  Compass,
  CloudFog,
} from 'lucide-react'
import RiskBadge from '../RiskBadge'
import ProvenanceBadge from '../ProvenanceBadge'
import {
  hhmm,
  isNum,
  num,
  pct,
  toMinutes,
  riskVerdict,
  formatDuration,
  formatSignedDuration,
  delayColorCls,
  DASH,
  arr,
} from '../../utils/format'

function VerdictIcon({ risk, singleTrain }) {
  if (singleTrain) return <Compass className="w-6 h-6 text-[#0066cc] shrink-0" aria-hidden="true" />
  switch (risk) {
    case 'SAFE':
      return <CheckCircle2 className="w-6 h-6 text-emerald-600 shrink-0" aria-hidden="true" />
    case 'TIGHT':
      return <Clock className="w-6 h-6 text-amber-600 shrink-0" aria-hidden="true" />
    case 'HIGH_RISK':
      return <AlertTriangle className="w-6 h-6 text-orange-600 shrink-0" aria-hidden="true" />
    case 'MISSED':
      return <XCircle className="w-6 h-6 text-rose-600 shrink-0" aria-hidden="true" />
    default:
      return <HelpCircle className="w-6 h-6 text-slate-500 shrink-0" aria-hidden="true" />
  }
}

function formatPlainDelay(delayMin) {
  if (!isNum(delayMin)) return 'Not available'
  const rounded = Math.round(delayMin)
  if (rounded <= 2 && rounded >= -2) return 'On time'
  if (rounded < -2) return `About ${formatDuration(Math.abs(rounded))} early`
  return `About ${formatDuration(rounded)} late`
}

function summarizeFogLevel(ws) {
  const ratio = ws?.fog_point_ratio
  const minVis = ws?.min_visibility_m
  if (isNum(minVis) && minVis <= 250) return { label: 'High', cls: 'text-rose-700 bg-rose-50 border-rose-200' }
  if (isNum(ratio) && ratio >= 0.35) return { label: 'High', cls: 'text-rose-700 bg-rose-50 border-rose-200' }
  if ((isNum(minVis) && minVis <= 1000) || (isNum(ratio) && ratio > 0)) {
    return { label: 'Moderate', cls: 'text-amber-800 bg-amber-50 border-amber-200' }
  }
  if (isNum(ratio) || isNum(minVis)) return { label: 'Low', cls: 'text-emerald-800 bg-emerald-50 border-emerald-200' }
  return { label: 'Not available', cls: 'text-slate-600 bg-slate-100 border-slate-200' }
}

function ConnectionWindowRuler({ conn }) {
  if (!conn || conn.single_train) return null
  const arrA = toMinutes(conn.predicted_arrival_a)
  const depB = toMinutes(conn.predicted_departure_b)
  if (!isNum(arrA) || !isNum(depB)) return null

  const sigA = isNum(conn.sigma_a_min) ? conn.sigma_a_min : 0
  const sigB = isNum(conn.sigma_b_min) ? conn.sigma_b_min : 0
  const transfer = isNum(conn.transfer_min) ? conn.transfer_min : 15

  const minT = Math.min(arrA - sigA, depB - sigB) - 15
  const maxT = Math.max(arrA + sigA + transfer, depB + sigB) + 15
  const span = Math.max(maxT - minT, 40)
  const pos = (t) => `${Math.max(0, Math.min(100, ((t - minT) / span) * 100))}%`
  const wid = (a, b) => `${Math.max(2, Math.min(100, ((b - a) / span) * 100))}%`

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">Your Transfer Window</h3>
          <p className="text-xs text-slate-500">
            Expected arrival of your first train, walking time between platforms, and departure of your connecting train.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-[11px] font-medium text-slate-600">
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2 rounded-[2px] bg-[#0066cc]" />
            Train A Arrival
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2 rounded-[2px] bg-amber-500" />
            Transfer ({num(transfer, 0)}m)
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2 rounded-[2px] bg-emerald-600" />
            Train B Departure
          </span>
        </div>
      </div>

      <div className="rounded-xl bg-slate-50 border border-slate-200 divide-y divide-slate-200/80 overflow-hidden">
        <div className="grid grid-cols-[84px_1fr_60px] sm:grid-cols-[120px_1fr_76px] items-center px-3 sm:px-4 h-10 gap-2 sm:gap-3">
          <span className="text-xs font-medium text-[#0066cc] truncate">Train A Arr</span>
          <div className="relative h-5 bg-slate-200/70 rounded overflow-hidden">
            <div
              className="absolute top-0.5 bottom-0.5 min-w-[6px] bg-[#0066cc]/30 border border-[#0066cc] rounded-[3px]"
              style={{ left: pos(arrA - sigA), width: wid(arrA - sigA, arrA + sigA) }}
            />
            <div className="absolute top-0 bottom-0 w-1 bg-[#0066cc] rounded-full" style={{ left: pos(arrA) }} />
          </div>
          <span className="text-xs font-mono font-semibold text-slate-900 text-right tnum">
            {hhmm(conn.predicted_arrival_a)}
          </span>
        </div>

        <div className="grid grid-cols-[84px_1fr_60px] sm:grid-cols-[120px_1fr_76px] items-center px-3 sm:px-4 h-10 gap-2 sm:gap-3">
          <span className="text-xs font-medium text-amber-700 truncate">Transfer</span>
          <div className="relative h-5 bg-slate-200/70 rounded overflow-hidden">
            <div
              className="absolute top-0.5 bottom-0.5 min-w-[6px] bg-amber-400/45 border border-amber-600 rounded-[3px]"
              style={{ left: pos(arrA), width: wid(arrA, arrA + transfer) }}
            />
          </div>
          <span className="text-xs font-mono font-semibold text-amber-700 text-right tnum">
            {num(transfer, 0)}m
          </span>
        </div>

        <div className="grid grid-cols-[84px_1fr_60px] sm:grid-cols-[120px_1fr_76px] items-center px-3 sm:px-4 h-10 gap-2 sm:gap-3">
          <span className="text-xs font-medium text-emerald-700 truncate">Train B Dep</span>
          <div className="relative h-5 bg-slate-200/70 rounded overflow-hidden">
            <div
              className="absolute top-0.5 bottom-0.5 min-w-[6px] bg-emerald-500/30 border border-emerald-600 rounded-[3px]"
              style={{ left: pos(depB - sigB), width: wid(depB - sigB, depB + sigB) }}
            />
            <div className="absolute top-0 bottom-0 w-1 bg-emerald-600 rounded-full" style={{ left: pos(depB) }} />
          </div>
          <span className="text-xs font-mono font-semibold text-slate-900 text-right tnum">
            {hhmm(conn.predicted_departure_b)}
          </span>
        </div>
      </div>
    </div>
  )
}

export default function ConnectionProtectionHero({ assessment, replay, onJumpToAlternatives }) {
  const [showDetails, setShowDetails] = useState(false)
  const reduceMotion = useReducedMotion()

  if (!assessment) return null
  const conn = assessment.connection || {}
  const trainA = assessment.train_a
  const trainB = assessment.train_b
  const explanation = arr(assessment.explanation)
  const warnings = arr(assessment.warnings)
  const whatChanged = replay?.what_changed
  const isDemo = assessment.mode === 'DEMO' || Boolean(assessment._fixture)
  const verdict = riskVerdict(conn.risk, conn.single_train)
  const isRisky = conn.risk === 'TIGHT' || conn.risk === 'HIGH_RISK' || conn.risk === 'MISSED'
  const fogSummary = summarizeFogLevel(assessment.weather_summary)

  // Compute plain-language expected delay for Train A at interchange/destination
  const stopsA = arr(trainA?.stops)
  const targetStopA =
    stopsA.find((s) => s.code === trainA?.alight_code) ||
    stopsA[stopsA.length - 1]
  const delayA = targetStopA?.actual_delay_min ?? targetStopA?.predicted_delay_min ?? null

  const marginColor =
    conn.risk === 'SAFE'
      ? 'text-emerald-700'
      : conn.risk === 'TIGHT'
        ? 'text-amber-700'
        : conn.risk === 'HIGH_RISK'
          ? 'text-orange-700'
          : conn.risk === 'MISSED'
            ? 'text-rose-700'
            : 'text-slate-800'

  const headerTint =
    conn.risk === 'SAFE'
      ? 'bg-emerald-50/70 border-b border-emerald-200/70'
      : conn.risk === 'TIGHT'
        ? 'bg-amber-50/70 border-b border-amber-200/70'
        : conn.risk === 'HIGH_RISK'
          ? 'bg-orange-50/70 border-b border-orange-200/70'
          : conn.risk === 'MISSED'
            ? 'bg-rose-50/70 border-b border-rose-200/70'
            : 'bg-slate-50 border-b border-slate-200'

  return (
    <motion.section
      initial={reduceMotion ? { opacity: 1 } : { opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={reduceMotion ? { duration: 0.01 } : { type: 'spring', bounce: 0, duration: 0.32 }}
      aria-label="Connection Protection Summary"
      className="panel overflow-hidden"
    >
      {/* Top Plain-Language Verdict Banner */}
      <div className={`px-5 sm:px-6 py-5 sm:py-6 space-y-5 ${headerTint}`}>
        {/* Route Breadcrumb + Simple Status */}
        <div className="flex flex-wrap items-center justify-between gap-2.5">
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <span className="font-mono font-semibold text-[#0066cc]">{trainA?.train_number || DASH}</span>
            <span className="text-slate-800 font-medium">{trainA?.train_name || 'Incoming Train'}</span>
            {!conn.single_train && trainB && (
              <>
                <ArrowRight className="w-3.5 h-3.5 text-slate-400" />
                <span className="font-mono text-xs font-semibold px-2 py-0.5 rounded-full bg-white border border-slate-300 text-slate-800">
                  {assessment.request?.interchange || DASH}
                </span>
                <ArrowRight className="w-3.5 h-3.5 text-slate-400" />
                <span className="font-mono font-semibold text-emerald-700">{trainB.train_number || DASH}</span>
                <span className="text-slate-800 font-medium">{trainB.train_name || 'Connecting Train'}</span>
              </>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {isDemo && <ProvenanceBadge source="DEMO FIXTURE — NOT REAL DATA" />}
            {assessment.mode === 'REPLAY' && <ProvenanceBadge source="REPLAY / SIMULATED" />}
            <RiskBadge risk={conn.risk} size="lg" />
          </div>
        </div>

        {/* Plain-Language Headline & Recommended Next Action */}
        <div className="flex items-start gap-3.5">
          <div className="mt-0.5">
            <VerdictIcon risk={conn.risk} singleTrain={conn.single_train} />
          </div>
          <div className="space-y-2 flex-1 min-w-0">
            <h2 className="display-heading text-2xl sm:text-[28px] font-bold text-slate-900">
              {verdict.headline}
            </h2>
            <p className="text-sm sm:text-[15px] text-slate-700 leading-relaxed max-w-3xl">
              {verdict.nextAction}
            </p>
            <div className="flex flex-wrap items-center gap-2.5 pt-1">
              <span className={`inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-full border ${fogSummary.cls}`}>
                <CloudFog className="w-3.5 h-3.5" />
                Fog risk along your route: {fogSummary.label}
              </span>
              {isRisky && onJumpToAlternatives && (
                <button
                  type="button"
                  onClick={onJumpToAlternatives}
                  className="btn btn-primary !py-1.5 !px-3.5 text-xs"
                >
                  View Alternative Trains
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>
        </div>

        {/* 4-Column Passenger Key Numbers */}
        <div className="grid grid-cols-2 lg:grid-cols-4 divide-y lg:divide-y-0 lg:divide-x divide-slate-200 border border-slate-200/90 rounded-xl bg-white">
          <div className="p-4">
            <div className="text-xs font-medium text-slate-500">
              {conn.single_train ? 'Expected Delay' : 'Transfer Buffer'}
            </div>
            <div className={`text-2xl font-mono font-bold mt-1 tnum ${marginColor}`}>
              {conn.single_train
                ? formatPlainDelay(delayA)
                : isNum(conn.margin_min)
                  ? formatSignedDuration(conn.margin_min)
                  : 'Not available'}
            </div>
            <div className="text-xs text-slate-500 mt-1">
              {conn.single_train ? 'Projected at destination' : 'Extra time after walking'}
            </div>
          </div>

          <div className="p-4">
            <div className="text-xs font-medium text-slate-500">Expected Arrival</div>
            <div className="text-2xl font-mono font-bold text-teal-700 dark:text-emerald-400 mt-1 tnum">
              {hhmm(conn.predicted_arrival_a)}
            </div>
            <div className="text-xs text-slate-500 mt-1">
              Scheduled {hhmm(conn.scheduled_arrival_a)} ·{' '}
              <span className={`font-semibold ${delayColorCls(delayA)}`}>{formatPlainDelay(delayA)}</span>
            </div>
          </div>

          <div className="p-4">
            <div className="text-xs font-medium text-slate-500">Connecting Train Departs</div>
            <div className="text-2xl font-mono font-bold text-[#0077A8] dark:text-[#38BDF8] mt-1 tnum">
              {conn.single_train ? '—' : hhmm(conn.predicted_departure_b)}
            </div>
            <div className="text-xs text-slate-500 mt-1">
              {conn.single_train ? 'Single-train journey' : `Scheduled ${hhmm(conn.scheduled_departure_b)}`}
            </div>
          </div>

          <div className="p-4">
            <div className="text-xs font-medium text-slate-500">Platform Transfer Time</div>
            <div className="text-2xl font-mono font-bold text-slate-900 mt-1 tnum">
              {isNum(conn.transfer_min) ? formatDuration(conn.transfer_min) : 'Not available'}
            </div>
            <div className="text-xs font-mono text-slate-500 mt-1">
              {assessment.request?.boarding || DASH} → {assessment.request?.destination || DASH}
            </div>
          </div>
        </div>
      </div>

      {/* Body: Transfer Window + Compact Optional "View prediction details" Button */}
      <div className="px-5 sm:px-6 py-4 space-y-4 bg-white">
        <ConnectionWindowRuler conn={conn} />

        {warnings.length > 0 && (
          <div className="rounded-lg bg-amber-50 border border-amber-200 px-3.5 py-2.5 flex items-start gap-2 text-xs text-amber-900">
            <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
            <span>{warnings.join(' · ')}</span>
          </div>
        )}

        {/* Single Optional Collapsible Button — Hidden by default for passengers */}
        <div className={conn.single_train ? '' : 'border-t border-slate-200 pt-3'}>
          <button
            type="button"
            onClick={() => setShowDetails((v) => !v)}
            aria-expanded={showDetails}
            className="btn btn-ghost !py-1.5 !px-3 text-xs"
          >
            {showDetails ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
            {showDetails ? 'Hide prediction details' : 'View prediction details'}
          </button>

          {showDetails && (
            <div className="mt-3 rounded-xl bg-slate-50 border border-slate-200 p-4 space-y-4 text-xs">
              {(explanation.length > 0 || (whatChanged?.messages && whatChanged.messages.length > 0)) && (
                <div className="space-y-1.5">
                  <div className="font-semibold text-slate-900">Prediction Summary</div>
                  <ul className="space-y-1.5 text-slate-700 leading-relaxed">
                    {arr(whatChanged?.messages).map((m, idx) => (
                      <li key={`wc-${idx}`} className="flex items-start gap-2 text-amber-900 bg-amber-50 border border-amber-200/80 rounded-lg px-2.5 py-1.5">
                        <span className="font-mono text-amber-600">›</span>
                        <span>{String(m).replaceAll('HIGH_RISK', 'HIGH RISK')}</span>
                      </li>
                    ))}
                    {explanation.map((line, idx) => (
                      <li key={`ex-${idx}`} className="flex items-start gap-2">
                        <span className="font-mono text-slate-400">•</span>
                        <span>{String(line).replaceAll('HIGH_RISK', 'HIGH RISK')}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 border-t border-slate-200 pt-3">
                <div>
                  <div className="text-slate-500">Prediction Uncertainty</div>
                  <div className="font-mono font-semibold text-slate-900 mt-1 tnum">
                    {isNum(conn.combined_sigma_min) ? `±${num(conn.combined_sigma_min, 1)} min` : 'Not available'}
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">Estimated Risk of Missing</div>
                  <div className="font-mono font-semibold text-slate-900 mt-1 tnum">
                    {isNum(conn.miss_probability) ? pct(conn.miss_probability, 1) : 'Not available'}
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">Data Source</div>
                  <div className="mt-1">
                    <ProvenanceBadge source={assessment.mode === 'REPLAY' ? 'REPLAY / SIMULATED' : 'MODEL PREDICTION'} />
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </motion.section>
  )
}
