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
} from 'lucide-react'
import RiskBadge from '../RiskBadge'
import ProvenanceBadge from '../ProvenanceBadge'
import {
  hhmm,
  isNum,
  num,
  pct,
  signed,
  toMinutes,
  riskVerdict,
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
          <h3 className="text-sm font-semibold text-slate-900">Visual Connection Timeline</h3>
          <p className="text-xs text-slate-500">
            Compares your incoming arrival window, platform walking time, and connecting departure window (IST).
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-[11px] font-mono text-slate-600">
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

      {/* 3 Separate Non-Overlapping Lanes */}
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

      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500 font-mono tnum">
        <span>Scheduled Arr A: {hhmm(conn.scheduled_arrival_a)}</span>
        <span>
          Scheduled Buffer: {isNum(conn.scheduled_margin_min) ? `${signed(conn.scheduled_margin_min)} min` : DASH}
        </span>
        <span>Scheduled Dep B: {hhmm(conn.scheduled_departure_b)}</span>
      </div>
    </div>
  )
}

export default function ConnectionProtectionHero({ assessment, replay, onJumpToAlternatives }) {
  const [showTech, setShowTech] = useState(false)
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
        {/* Route Breadcrumb + Provenance */}
        <div className="flex flex-wrap items-center justify-between gap-2.5">
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <span className="font-mono font-semibold text-[#0066cc]">{trainA?.train_number || DASH}</span>
            <span className="text-slate-800 font-medium">{trainA?.train_name || 'Incoming Train A'}</span>
            {!conn.single_train && trainB && (
              <>
                <ArrowRight className="w-3.5 h-3.5 text-slate-400" />
                <span className="font-mono text-xs font-semibold px-2 py-0.5 rounded-full bg-white border border-slate-300 text-slate-800">
                  {assessment.request?.interchange || DASH}
                </span>
                <ArrowRight className="w-3.5 h-3.5 text-slate-400" />
                <span className="font-mono font-semibold text-emerald-700">{trainB.train_number || DASH}</span>
                <span className="text-slate-800 font-medium">{trainB.train_name || 'Connecting Train B'}</span>
              </>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {isDemo && <ProvenanceBadge source="DEMO FIXTURE — NOT REAL DATA" />}
            {assessment.mode === 'REPLAY' && <ProvenanceBadge source="REPLAY / SIMULATED" />}
            <ProvenanceBadge source="MODEL PREDICTION" />
            <RiskBadge risk={conn.risk} size="lg" />
          </div>
        </div>

        {/* Plain-Language Headline & Recommended Next Action */}
        <div className="flex items-start gap-3.5">
          <div className="mt-0.5">
            <VerdictIcon risk={conn.risk} singleTrain={conn.single_train} />
          </div>
          <div className="space-y-1.5 flex-1 min-w-0">
            <h2 className="display-heading text-2xl sm:text-[28px] font-bold text-slate-900">
              {verdict.headline}
            </h2>
            <p className="text-sm sm:text-[15px] text-slate-700 leading-relaxed max-w-3xl">
              {verdict.nextAction}
            </p>
            {isRisky && onJumpToAlternatives && (
              <div className="pt-1.5">
                <button
                  type="button"
                  onClick={onJumpToAlternatives}
                  className="btn btn-primary !py-1.5 !px-3.5 text-xs"
                >
                  View Backup Trains
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            )}
          </div>
        </div>

        {/* 4-Column Passenger Key Numbers (hairline dividers, no nested cards) */}
        <div className="grid grid-cols-2 lg:grid-cols-4 divide-y lg:divide-y-0 lg:divide-x divide-slate-200 border border-slate-200/90 rounded-xl bg-white">
          <div className="p-4">
            <div className="text-xs font-medium text-slate-500">Transfer Buffer</div>
            <div className={`text-2xl font-mono font-bold mt-1 tnum ${marginColor}`}>
              {conn.single_train
                ? 'Single Leg'
                : isNum(conn.margin_min)
                  ? `${signed(conn.margin_min)} min`
                  : DASH}
            </div>
            <div className="text-xs text-slate-500 mt-1">
              {conn.single_train ? 'No transfer configured' : 'After platform walk time'}
            </div>
          </div>

          <div className="p-4">
            <div className="text-xs font-medium text-slate-500">Incoming Train Arrives</div>
            <div className="text-2xl font-mono font-bold text-[#0066cc] mt-1 tnum">
              {hhmm(conn.predicted_arrival_a)}
            </div>
            <div className="text-xs font-mono text-slate-500 mt-1 tnum">
              Scheduled {hhmm(conn.scheduled_arrival_a)}
            </div>
          </div>

          <div className="p-4">
            <div className="text-xs font-medium text-slate-500">Connecting Train Departs</div>
            <div className="text-2xl font-mono font-bold text-emerald-700 mt-1 tnum">
              {conn.single_train ? DASH : hhmm(conn.predicted_departure_b)}
            </div>
            <div className="text-xs font-mono text-slate-500 mt-1 tnum">
              {conn.single_train ? 'Not set' : `Scheduled ${hhmm(conn.scheduled_departure_b)}`}
            </div>
          </div>

          <div className="p-4">
            <div className="text-xs font-medium text-slate-500">Platform Transfer Time</div>
            <div className="text-2xl font-mono font-bold text-slate-900 mt-1 tnum">
              {isNum(conn.transfer_min) ? `${conn.transfer_min} min` : DASH}
            </div>
            <div className="text-xs font-mono text-slate-500 mt-1">
              {assessment.request?.boarding || DASH} → {assessment.request?.destination || DASH}
            </div>
          </div>
        </div>
      </div>

      {/* Body: Visual Timeline + What Changed + Progressive Disclosure */}
      <div className="px-5 sm:px-6 py-5 space-y-5 bg-white">
        <ConnectionWindowRuler conn={conn} />

        {(explanation.length > 0 || (whatChanged?.messages && whatChanged.messages.length > 0)) && (
          <div className="border-t border-slate-200 pt-4 space-y-2.5">
            <h3 className="text-sm font-semibold text-slate-900">What Changed?</h3>
            <ul className="space-y-1.5 text-sm text-slate-700 leading-relaxed">
              {arr(whatChanged?.messages).map((m, idx) => (
                <li key={`wc-${idx}`} className="flex items-start gap-2 text-amber-900 bg-amber-50 border border-amber-200/80 rounded-lg px-3 py-2">
                  <span className="font-mono text-amber-600 mt-0.5">›</span>
                  <span>{String(m).replaceAll('HIGH_RISK', 'HIGH RISK')}</span>
                </li>
              ))}
              {explanation.map((line, idx) => (
                <li key={`ex-${idx}`} className="flex items-start gap-2">
                  <span className="font-mono text-slate-400 mt-0.5">•</span>
                  <span>{String(line).replaceAll('HIGH_RISK', 'HIGH RISK')}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {warnings.length > 0 && (
          <div className="rounded-lg bg-amber-50 border border-amber-200 px-3.5 py-2.5 flex items-start gap-2 text-xs text-amber-900">
            <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
            <span>{warnings.join(' · ')}</span>
          </div>
        )}

        {/* Progressive Disclosure: Technical & Uncertainty Details */}
        <div className="border-t border-slate-200 pt-3">
          <button
            type="button"
            onClick={() => setShowTech((v) => !v)}
            aria-expanded={showTech}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-900 transition-colors"
          >
            {showTech ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
            {showTech ? 'Hide technical & uncertainty details' : 'Show technical & uncertainty details'}
          </button>

          {showTech && (
            <div className="mt-3 rounded-xl bg-slate-50 border border-slate-200 p-4 grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
              <div>
                <div className="text-slate-500">Combined Uncertainty (σ)</div>
                <div className="font-mono font-semibold text-slate-900 mt-1 tnum">
                  {isNum(conn.combined_sigma_min) ? `±${num(conn.combined_sigma_min, 1)} min` : DASH}
                </div>
                <div className="text-[11px] font-mono text-slate-500 mt-0.5">
                  √(σ_A² + σ_B²)
                </div>
              </div>
              <div>
                <div className="text-slate-500">Estimated Miss Probability</div>
                <div className="font-mono font-semibold text-slate-900 mt-1 tnum">
                  {isNum(conn.miss_probability) ? pct(conn.miss_probability, 1) : DASH}
                </div>
                <div className="text-[11px] font-mono text-slate-500 mt-0.5">
                  Φ(−margin / σ)
                </div>
              </div>
              <div>
                <div className="text-slate-500">Prediction Model</div>
                <div className="font-mono font-semibold text-slate-900 mt-1">
                  {assessment.model?.name || 'Stacked Ensemble'}
                </div>
                <div className="text-[11px] font-mono text-slate-500 mt-0.5">
                  {assessment.model?.version || 'wintershield_fog_delay_v1'}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </motion.section>
  )
}
