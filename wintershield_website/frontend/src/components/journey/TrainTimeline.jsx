import { Train, CloudFog, Thermometer, Droplets } from 'lucide-react'
import ProvenanceBadge from '../ProvenanceBadge'
import { arr, DASH, hhmm, num, signed } from '../../utils/format'

const FOG_CHIP = {
  HIGH: 'bg-rose-50 text-rose-800 border-rose-200',
  MEDIUM: 'bg-amber-50 text-amber-800 border-amber-200',
  LOW: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  UNKNOWN: 'bg-slate-100 text-slate-600 border-slate-200',
}

function StatusChip({ status }) {
  if (status === 'ACTUAL') {
    return (
      <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-300 text-[10px] font-mono font-semibold">
        ACTUAL
      </span>
    )
  }
  if (status === 'ORIGIN') {
    return (
      <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-blue-50 text-[#0066cc] border border-blue-200 text-[10px] font-mono font-medium">
        ORIGIN
      </span>
    )
  }
  if (status === 'PREDICTED') {
    return (
      <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-white text-[#0066cc] border border-dashed border-[#0066cc]/60 text-[10px] font-mono">
        PREDICTED
      </span>
    )
  }
  return (
    <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 border border-slate-200 text-[10px] font-mono">
      {status || 'UNAVAILABLE'}
    </span>
  )
}

export default function TrainTimeline({
  train,
  boardingCode,
  interchangeCode,
  destinationCode,
}) {
  if (!train) return null
  const stops = arr(train.stops)
  const isA = train.role === 'A'

  return (
    <section
      aria-label={`Train ${train.role || ''} Timeline`}
      className="space-y-3"
    >
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-slate-200">
        <div className="flex items-center gap-3 min-w-0">
          <div
            className={`w-9 h-9 rounded-xl flex items-center justify-center border shrink-0 ${
              isA
                ? 'bg-blue-50 border-blue-200 text-[#0066cc]'
                : 'bg-emerald-50 border-emerald-200 text-emerald-700'
            }`}
          >
            <Train className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs font-semibold text-slate-900">
                Train {train.role || DASH} · {train.train_number || DASH}
              </span>
              {train.category && (
                <span className="text-[10.5px] font-mono px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 border border-slate-200">
                  {train.category}
                </span>
              )}
            </div>
            <p className="text-xs text-slate-500 truncate mt-0.5">
              {train.train_name || 'Unnamed Train'} ({train.board_code || DASH} → {train.alight_code || DASH})
            </p>
          </div>
        </div>
        <ProvenanceBadge source={train.provenance} />
      </div>

      {/* Table */}
      {stops.length === 0 ? (
        <p className="text-xs text-slate-500 py-4 text-center">No stop forecasts available.</p>
      ) : (
        <div className="overflow-x-auto -mx-1 px-1">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-[11px] font-mono text-slate-500">
                <th className="py-2 pr-2">#</th>
                <th className="py-2 px-2">Station</th>
                <th className="py-2 px-2">Scheduled</th>
                <th className="py-2 px-2">Predicted</th>
                <th className="py-2 px-2">Actual</th>
                <th className="py-2 px-2">Delay</th>
                <th className="py-2 px-2">Weather</th>
                <th className="py-2 px-2">Fog</th>
                <th className="py-2 pl-2 text-right">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {stops.map((st, idx) => {
                const code = st?.code || DASH
                const isBoard = boardingCode && code === boardingCode
                const isInter = interchangeCode && code === interchangeCode
                const isDest = destinationCode && code === destinationCode
                const highlight = isInter
                  ? 'bg-amber-50/70'
                  : isBoard
                    ? 'bg-blue-50/50'
                    : isDest
                      ? 'bg-emerald-50/50'
                      : ''
                const fog = st?.fog_risk || st?.weather?.fog_risk || 'UNKNOWN'
                const delayVal = st?.actual_delay_min ?? st?.predicted_delay_min

                return (
                  <tr
                    key={`${code}-${st?.seq ?? idx}`}
                    className={`hover:bg-slate-50 transition-colors ${highlight}`}
                  >
                    <td className="py-2.5 pr-2 font-mono text-slate-400 tnum">
                      {st?.seq ?? idx + 1}
                    </td>
                    <td className="py-2.5 px-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="font-mono font-semibold text-slate-900">{code}</span>
                        <span className="text-slate-700">{st?.name || DASH}</span>
                        {isBoard && (
                          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded-full bg-blue-50 text-[#0066cc] border border-blue-200">
                            BOARD
                          </span>
                        )}
                        {isInter && (
                          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded-full bg-amber-50 text-amber-800 border border-amber-300">
                            INTERCHANGE
                          </span>
                        )}
                        {isDest && (
                          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200">
                            DEST
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="py-2.5 px-2 font-mono text-slate-500 tnum">
                      {hhmm(st?.scheduled_arrival || st?.scheduled_departure)}
                    </td>
                    <td className="py-2.5 px-2 font-mono font-medium text-slate-900 tnum">
                      {hhmm(st?.predicted_arrival || st?.predicted_departure)}
                    </td>
                    <td className="py-2.5 px-2 font-mono font-semibold text-emerald-700 tnum">
                      {hhmm(st?.actual_arrival)}
                    </td>
                    <td className="py-2.5 px-2 font-mono tnum whitespace-nowrap">
                      <span
                        className={
                          typeof delayVal === 'number' && delayVal >= 20
                            ? 'text-orange-700 font-semibold'
                            : typeof delayVal === 'number' && delayVal > 5
                              ? 'text-amber-700 font-medium'
                              : 'text-slate-800'
                        }
                      >
                        {signed(delayVal, 0, 'm')}
                      </span>
                      <span className="text-slate-400 ml-1">
                        ±{num(st?.sigma_min, 0)}m
                      </span>
                    </td>
                    <td className="py-2.5 px-2 font-mono text-[11px] text-slate-600 tnum whitespace-nowrap">
                      <span className="inline-flex items-center gap-0.5 mr-2">
                        <Thermometer className="w-3 h-3 text-slate-400" />
                        {num(st?.weather?.temperature, 1, '°')}
                      </span>
                      <span className="inline-flex items-center gap-0.5">
                        <Droplets className="w-3 h-3 text-slate-400" />
                        {num(st?.weather?.humidity, 0, '%')}
                      </span>
                    </td>
                    <td className="py-2.5 px-2">
                      <span
                        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full border text-[10px] font-mono ${
                          FOG_CHIP[fog] || FOG_CHIP.UNKNOWN
                        }`}
                      >
                        <CloudFog className="w-3 h-3" aria-hidden="true" />
                        {fog}
                      </span>
                    </td>
                    <td className="py-2.5 pl-2 text-right">
                      <StatusChip status={st?.status} />
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
