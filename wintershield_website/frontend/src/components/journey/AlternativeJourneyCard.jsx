import {
  ArrowRight,
  ArrowLeftRight,
  ExternalLink,
  Loader2,
  ShieldCheck,
  Train,
  Sparkles,
} from 'lucide-react'
import RiskBadge from '../RiskBadge'
import ProvenanceBadge from '../ProvenanceBadge'
import {
  arr,
  bufferColorCls,
  DASH,
  delayColorCls,
  durationBetween,
  formatDuration,
  formatSignedDuration,
  hhmm,
  isNum,
} from '../../utils/format'

function TrainSegmentRow({ leg, index }) {
  const depTime = hhmm(leg.scheduled_departure || leg.departure)
  const arrTime = hhmm(leg.scheduled_arrival || leg.arrival)
  const segDur = durationBetween(
    leg.scheduled_departure || leg.departure,
    leg.scheduled_arrival || leg.arrival,
  )

  return (
    <div className="rounded-xl bg-[#F4F8FD] dark:bg-[#0D1424] border border-[#D4E2F1] dark:border-[#1E293B] px-3.5 py-2.5 space-y-1.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2 min-w-0">
          <span className="text-[10.5px] font-mono uppercase px-1.5 py-0.5 rounded bg-white dark:bg-[#111A2E] border border-[#D4E2F1] dark:border-[#334155] text-slate-600 dark:text-slate-300">
            Train {index + 1}
          </span>
          <span className="font-mono text-xs font-bold text-[#0077A8] dark:text-[#38BDF8]">
            {leg.train_number || DASH}
          </span>
          <span className="text-xs font-semibold text-slate-900 dark:text-slate-100 truncate">
            {leg.train_name || 'Train'}
          </span>
        </div>
        {isNum(leg.expected_delay_min) && (
          <span className={`font-mono text-xs font-semibold tnum ${delayColorCls(leg.expected_delay_min)}`}>
            Delay {formatSignedDuration(leg.expected_delay_min)}
          </span>
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-mono tnum">
        <div className="flex items-center gap-1.5">
          <span className="font-bold text-[#0077A8] dark:text-[#38BDF8]">{depTime}</span>
          <span className="text-slate-600 dark:text-slate-300">{leg.from || DASH}</span>
        </div>

        <div className="flex items-center gap-2 flex-1 max-w-[180px] px-2">
          <span className="h-px flex-1 bg-[#B8CEE4] dark:bg-[#334155]" />
          <span className="text-[10.5px] font-sans font-medium text-slate-600 dark:text-slate-300 whitespace-nowrap">
            {segDur !== null ? formatDuration(segDur) : DASH}
          </span>
          <span className="h-px flex-1 bg-[#B8CEE4] dark:bg-[#334155]" />
        </div>

        <div className="flex items-center gap-1.5">
          <span className="font-bold text-teal-700 dark:text-emerald-400">{arrTime}</span>
          <span className="text-slate-600 dark:text-slate-300">{leg.to || DASH}</span>
        </div>
      </div>

      {leg.reliability && (
        <p className="text-[11px] text-slate-500 dark:text-slate-400">{leg.reliability}</p>
      )}
    </div>
  )
}

function TransferBanner({ legA, legB, interchange, interchangeName, waitMin, transferMin, bufferMin, risk }) {
  const arrA = hhmm(legA?.scheduled_arrival || legA?.arrival)
  const depB = hhmm(legB?.scheduled_departure || legB?.departure)
  const computedWait = isNum(waitMin)
    ? waitMin
    : durationBetween(legA?.scheduled_arrival || legA?.arrival, legB?.scheduled_departure || legB?.departure)

  return (
    <div className="ws-surface-cream rounded-xl bg-[#FFFDF2] border border-amber-200/90 dark:border-amber-500/30 px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
      <div className="flex items-center gap-2 min-w-0">
        <ArrowLeftRight className="w-3.5 h-3.5 text-amber-600 dark:text-amber-400 shrink-0" />
        <span className="font-medium text-slate-800 dark:text-slate-100">
          Transfer at{' '}
          <strong className="text-slate-900 dark:text-white">
            {interchangeName || interchange || DASH}
          </strong>
          {interchange && interchangeName && interchangeName !== interchange ? ` (${interchange})` : ''}
        </span>
      </div>
      <div className="flex flex-wrap items-center gap-3 font-mono text-[11px] tnum">
        <span className="text-slate-600 dark:text-slate-300">
          {arrA} → {depB}
        </span>
        {isNum(computedWait) && (
          <span className="text-slate-700 dark:text-slate-200 font-semibold">
            Wait {formatDuration(computedWait)}
          </span>
        )}
        {isNum(transferMin) && (
          <span className="text-slate-500 dark:text-slate-400">
            Walk {formatDuration(transferMin)}
          </span>
        )}
        {isNum(bufferMin) && (
          <span className={`font-semibold ${bufferColorCls(bufferMin, risk)}`}>
            Buffer {formatSignedDuration(bufferMin)}
          </span>
        )}
      </div>
    </div>
  )
}

export default function AlternativeJourneyCard({
  item,
  rank,
  isTopRecommendation = false,
  onAction,
  actionLabel = 'Check Fog & Connection Risk',
  actionLoading = false,
  actionDisabled = false,
}) {
  if (!item) return null

  const legs = arr(item.legs)
  const firstLeg = legs[0] || {}
  const lastLeg = legs[legs.length - 1] || firstLeg

  const isMultiLeg = legs.length >= 2
  const isDirect = !isMultiLeg && !item.interchange
  const transferCount = isMultiLeg ? legs.length - 1 : item.interchange ? 1 : 0
  const journeyTypeLabel =
    transferCount === 0
      ? 'Direct journey'
      : transferCount === 1
        ? '1 Transfer'
        : `${transferCount} Transfers`

  // Overall first departure -> final arrival
  const overallDepIso = item.departure || firstLeg.scheduled_departure || firstLeg.departure
  const overallArrIso = item.arrival || lastLeg.scheduled_arrival || lastLeg.arrival
  const depTime = hhmm(overallDepIso)
  const arrTime = hhmm(overallArrIso)
  const fromCode = firstLeg.from || DASH
  const toCode = lastLeg.to || DASH

  const totalDurMin = isNum(item.duration_min)
    ? item.duration_min
    : durationBetween(overallDepIso, overallArrIso)

  const bufferMin = isNum(item.transfer_buffer_min)
    ? item.transfer_buffer_min
    : isNum(item.margin_min)
      ? item.margin_min
      : null

  const waitMin = isNum(item.wait_min) ? item.wait_min : null
  const transferMin = isNum(item.transfer_min) ? item.transfer_min : null
  const expectedDelay = isNum(item.expected_delay_min) ? item.expected_delay_min : null
  const explanation = item.explanation || item.score_explanation || null

  const availability = lastLeg.availability || firstLeg.availability || null
  const bookingUrl = availability?.booking_url || 'https://www.irctc.co.in/nget/train-search'

  const cardCls = isTopRecommendation
    ? 'ws-card-recommended rounded-2xl p-4 sm:p-5 space-y-4 transition-all'
    : 'rounded-2xl bg-white dark:bg-[#111A2E] border border-[#D4E2F1] dark:border-[#1E293B] p-4 sm:p-5 space-y-4 shadow-xs transition-all hover:border-[#00ABE4]/60'

  const displayRank = rank ?? item.rank

  return (
    <article className={cardCls} data-testid="alternative-journey-card">
      {/* Row 1: Rank, Journey Type, Risk & Provenance */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          {displayRank != null && (
            <span
              className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full font-mono text-xs font-semibold border ${
                isTopRecommendation
                  ? 'bg-[#00ABE4] text-white border-[#00ABE4]'
                  : 'bg-[#E9F1FA] dark:bg-[#17223A] text-[#0077A8] dark:text-[#38BDF8] border-[#B8CEE4] dark:border-[#334155]'
              }`}
            >
              {isTopRecommendation && <Sparkles className="w-3 h-3" />}
              #{displayRank}
              {isTopRecommendation ? ' Recommended' : ''}
            </span>
          )}

          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#E9F1FA] dark:bg-[#17223A] text-[#0F2544] dark:text-slate-200 border border-[#B8CEE4] dark:border-[#334155]">
            <Train className="w-3 h-3 text-[#0077A8] dark:text-[#38BDF8]" />
            {journeyTypeLabel}
          </span>

          <RiskBadge risk={item.risk} size="sm" />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <ProvenanceBadge source={item.provenance || 'TIMETABLE/DATASET ESTIMATE ONLY'} />
          {onAction && (
            <button
              type="button"
              onClick={onAction}
              disabled={actionDisabled || actionLoading}
              className="btn btn-primary !py-1.5 !px-3 text-xs"
            >
              {actionLoading ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <ShieldCheck className="w-3.5 h-3.5" />
              )}
              {actionLabel}
            </button>
          )}
        </div>
      </div>

      {/* Row 2: Cocanada SF Express–inspired Railway Itinerary Header */}
      <div className="space-y-3">
        {/* Train Number + Prominent Train Name */}
        <div className="flex flex-wrap items-baseline gap-2.5">
          <span className="font-mono text-base sm:text-lg font-bold text-[#0077A8] dark:text-[#38BDF8] tracking-tight">
            {firstLeg.train_number || DASH}
          </span>
          <h3 className="text-base sm:text-lg font-bold text-[#0F2544] dark:text-white tracking-[-0.015em]">
            {firstLeg.train_name || 'Train Service'}
          </h3>
          {isMultiLeg && (
            <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-600 dark:text-slate-300">
              <ArrowRight className="w-3.5 h-3.5 text-[#00ABE4]" />
              <span className="font-mono font-bold text-[#0077A8] dark:text-[#38BDF8]">
                {lastLeg.train_number}
              </span>
              <span>{lastLeg.train_name}</span>
            </span>
          )}
        </div>

        {/* Large Scannable Horizontal Journey Strip: 19:00 LPI ───── 11h 3m ───── 06:03 CCT */}
        <div className="flex items-center justify-between gap-3 sm:gap-5 py-3 px-4 rounded-xl bg-[#E9F1FA] dark:bg-[#0D1424] border border-[#B8CEE4] dark:border-[#1E293B]">
          {/* Departure */}
          <div className="shrink-0">
            <div className="flex items-baseline gap-1.5">
              <span className="font-mono text-xl sm:text-2xl font-bold text-[#0077A8] dark:text-[#38BDF8] tnum">
                {depTime}
              </span>
              <span className="font-mono text-sm sm:text-base font-semibold text-slate-700 dark:text-slate-300">
                {fromCode}
              </span>
            </div>
            {firstLeg.from_name && (
              <div className="text-[11px] text-slate-500 dark:text-slate-400 truncate max-w-[130px] sm:max-w-[180px]">
                {firstLeg.from_name}
              </div>
            )}
          </div>

          {/* Center Duration Line & Pill */}
          <div className="flex-1 flex flex-col items-center justify-center min-w-[84px]">
            <div className="w-full flex items-center gap-2">
              <span className="h-[2px] flex-1 bg-gradient-to-r from-[#00ABE4]/60 to-[#B8CEE4] dark:from-[#38BDF8]/60 dark:to-[#334155] rounded-full" />
              <span className="px-2.5 py-0.5 rounded-full bg-white dark:bg-[#111A2E] border border-[#B8CEE4] dark:border-[#334155] font-mono text-xs sm:text-[13px] font-bold text-slate-900 dark:text-white whitespace-nowrap tnum shadow-2xs">
                {formatDuration(totalDurMin)}
              </span>
              <span className="h-[2px] flex-1 bg-gradient-to-r from-[#B8CEE4] to-teal-500/60 dark:from-[#334155] dark:to-emerald-400/60 rounded-full" />
            </div>
            {item.interchange && (
              <span className="text-[10.5px] font-mono text-amber-700 dark:text-amber-300 mt-1">
                via {item.interchange}
              </span>
            )}
          </div>

          {/* Arrival */}
          <div className="shrink-0 text-right">
            <div className="flex items-baseline justify-end gap-1.5">
              <span className="font-mono text-xl sm:text-2xl font-bold text-teal-700 dark:text-emerald-400 tnum">
                {arrTime}
              </span>
              <span className="font-mono text-sm sm:text-base font-semibold text-slate-700 dark:text-slate-300">
                {toCode}
              </span>
            </div>
            {lastLeg.to_name && (
              <div className="text-[11px] text-slate-500 dark:text-slate-400 truncate max-w-[130px] sm:max-w-[180px] ml-auto">
                {lastLeg.to_name}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Row 3: Multi-Train Segments & Transfer Details (shown for connecting itineraries) */}
      {isMultiLeg && (
        <div className="space-y-2">
          <TrainSegmentRow leg={legs[0]} index={0} />
          <TransferBanner
            legA={legs[0]}
            legB={legs[1]}
            interchange={item.interchange}
            interchangeName={item.interchange_name}
            waitMin={waitMin}
            transferMin={transferMin}
            bufferMin={bufferMin}
            risk={item.risk}
          />
          <TrainSegmentRow leg={legs[1]} index={1} />
        </div>
      )}

      {/* Row 4: Clean 4-Column Journey Metrics Grid (Direct vs Connecting) */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2 border-t border-[#E9F1FA] dark:border-[#1E293B] text-xs">
        <div>
          <span className="block text-[11px] font-medium text-slate-600 dark:text-slate-400">Total Duration</span>
          <span className="font-mono text-sm font-bold text-[#0F2544] dark:text-white tnum">
            {formatDuration(totalDurMin)}
          </span>
        </div>

        {isDirect ? (
          <div>
            <span className="block text-[11px] text-slate-500 dark:text-slate-400">Transfers</span>
            <span className="text-sm font-semibold text-emerald-700 dark:text-emerald-400">
              Direct · 0 transfers
            </span>
          </div>
        ) : (
          <div>
            <span className="block text-[11px] text-slate-500 dark:text-slate-400">
              {isNum(waitMin) ? 'Transfer Wait' : 'Platform Transfer'}
            </span>
            <span className="font-mono text-sm font-semibold text-slate-800 dark:text-slate-200 tnum">
              {isNum(waitMin)
                ? formatDuration(waitMin)
                : isNum(transferMin)
                  ? formatDuration(transferMin)
                  : 'Not available'}
            </span>
          </div>
        )}

        {isDirect ? (
          <div>
            <span className="block text-[11px] text-slate-500 dark:text-slate-400">Connection Risk</span>
            <span className="text-sm font-semibold text-emerald-700 dark:text-emerald-400">
              No transfer needed
            </span>
          </div>
        ) : (
          <div>
            <span className="block text-[11px] text-slate-500 dark:text-slate-400">Projected Buffer</span>
            <span className={`font-mono text-sm font-bold tnum ${bufferColorCls(bufferMin, item.risk)}`}>
              {isNum(bufferMin) ? formatSignedDuration(bufferMin) : 'Not available'}
            </span>
          </div>
        )}

        <div>
          <span className="block text-[11px] text-slate-500 dark:text-slate-400">Expected Delay</span>
          <span className={`font-mono text-sm font-bold tnum ${delayColorCls(expectedDelay)}`}>
            {isNum(expectedDelay) ? formatSignedDuration(expectedDelay) : 'Not available'}
          </span>
        </div>
      </div>

      {/* Row 5: Plain-Language Recommendation & Honest Seat Availability */}
      <div className="space-y-2 pt-2 border-t border-[#E9F1FA] dark:border-[#1E293B]">
        {explanation && (
          <p className="text-xs sm:text-[13px] text-slate-700 dark:text-slate-300 leading-relaxed">
            {explanation}
          </p>
        )}
        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500 dark:text-slate-400">
          <span>{availability?.message || 'Live seat availability unavailable'}</span>
          <a
            href={bookingUrl}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 text-[#0077A8] dark:text-[#38BDF8] hover:underline font-medium"
          >
            Check live availability on IRCTC
            <ExternalLink className="w-3 h-3" />
          </a>
        </div>
      </div>
    </article>
  )
}
