import { useEffect, useState } from 'react'
import {
  Train,
  CloudFog,
  Thermometer,
  Droplets,
  MapPin,
  Flag,
  ArrowLeftRight,
  Radio,
  X,
} from 'lucide-react'
import ProvenanceBadge from '../ProvenanceBadge'
import {
  arr,
  DASH,
  delayColorCls,
  formatSignedDuration,
  hhmm,
  isNum,
  num,
  vis,
} from '../../utils/format'

const FOG_CHIP = {
  HIGH: 'bg-rose-50 text-rose-800 border-rose-200',
  MEDIUM: 'bg-amber-50 text-amber-800 border-amber-200',
  LOW: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  UNKNOWN: 'bg-slate-100 text-slate-600 border-slate-200',
}

function na(v) {
  return v === null || v === undefined || v === '' || v === DASH ? 'Not available' : v
}

function getCurrentStopIndex(train, stops) {
  if (!stops.length) return -1
  // Prefer last ACTUAL observed stop if present (e.g. Replay / Live observed)
  let lastActual = -1
  stops.forEach((s, i) => {
    if (s?.status === 'ACTUAL') lastActual = i
  })
  if (lastActual >= 0) return lastActual
  if (typeof train?.current_index === 'number' && train.current_index >= 0 && train.current_index < stops.length) {
    return train.current_index
  }
  return -1
}

function formatDelayShort(delayVal) {
  if (!isNum(delayVal)) return null
  const r = Math.round(delayVal)
  if (r === 0) return 'On time'
  return formatSignedDuration(r)
}

export default function TrainTimeline({
  train,
  boardingCode,
  interchangeCode,
  destinationCode,
}) {
  const stops = arr(train?.stops)
  const currentIdx = getCurrentStopIndex(train, stops)
  const currentIsObserved = currentIdx >= 0 && stops[currentIdx]?.status === 'ACTUAL'

  // Default selected station: interchange -> boarding -> current -> first stop
  const defaultIdx = (() => {
    if (!stops.length) return -1
    const iIdx = interchangeCode ? stops.findIndex((s) => s?.code === interchangeCode) : -1
    if (iIdx >= 0) return iIdx
    const bIdx = boardingCode ? stops.findIndex((s) => s?.code === boardingCode) : -1
    if (bIdx >= 0) return bIdx
    return currentIdx >= 0 ? currentIdx : 0
  })()

  const [selectedIdx, setSelectedIdx] = useState(defaultIdx)

  useEffect(() => {
    setSelectedIdx(defaultIdx)
  }, [train?.train_number, stops.length, defaultIdx])

  if (!train) return null
  const isA = train.role === 'A'
  const selectedStop = selectedIdx >= 0 && selectedIdx < stops.length ? stops[selectedIdx] : null

  return (
    <section
      aria-label={`Train ${train.role || ''} Timeline`}
      className="space-y-4"
    >
      {/* Train Header */}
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
              <span className="font-mono text-xs sm:text-sm font-semibold text-slate-900">
                Train {train.role || DASH} · {train.train_number || DASH}
              </span>
              {train.category && (
                <span className="text-[10.5px] font-mono px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 border border-slate-200">
                  {train.category}
                </span>
              )}
            </div>
            <p className="text-xs text-slate-500 truncate mt-0.5">
              {train.train_name || 'Train'} ({train.board_code || DASH} → {train.alight_code || DASH}) · Click any station dot for full details
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {currentIdx >= 0 && (
            <span className="inline-flex items-center gap-1.5 text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-sky-50 text-sky-800 border border-sky-200">
              <Radio className="w-3 h-3 text-sky-600" />
              {currentIsObserved ? 'Position: Observed' : 'Position: Estimated'}
            </span>
          )}
          <ProvenanceBadge source={train.provenance} />
        </div>
      </div>

      {/* Legend */}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[11px] text-slate-500">
        <span className="inline-flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full border-2 border-slate-500 bg-white" />
          Origin
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-[#0066cc]" />
          Boarding
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-sky-500 ring-2 ring-sky-200" />
          Current Train Position
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-amber-500" />
          Interchange
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-emerald-600" />
          Destination
        </span>
      </div>

      {stops.length === 0 ? (
        <p className="text-xs text-slate-500 py-6 text-center">No station timeline available.</p>
      ) : (
        <>
          {/* Interactive Connected-Dots Timeline (Horizontal scroll on desktop, vertical stack on mobile) */}
          <div
            role="list"
            aria-label={`Stations for Train ${train.role || ''}`}
            className="overflow-x-auto pb-2"
          >
            <div className="flex flex-col md:flex-row md:items-start gap-0 md:min-w-max px-1 py-2">
              {stops.map((st, idx) => {
                const code = st?.code || DASH
                const isOrigin = idx === 0
                const isBoard = Boolean(boardingCode && code === boardingCode)
                const isInter = Boolean(interchangeCode && code === interchangeCode)
                const isDest = Boolean(destinationCode && code === destinationCode) || idx === stops.length - 1
                const isCurrent = idx === currentIdx
                const isSelected = idx === selectedIdx
                const isPassed = currentIdx >= 0 && idx < currentIdx

                const schedTime = hhmm(st?.scheduled_arrival || st?.scheduled_departure)
                const predTime = hhmm(st?.actual_arrival || st?.predicted_arrival || st?.predicted_departure)
                const delayVal = st?.actual_delay_min ?? st?.predicted_delay_min
                const delayShort = formatDelayShort(delayVal)

                const dotColor = isInter
                  ? 'bg-amber-500 border-amber-600 text-white'
                  : isBoard
                    ? 'bg-[#0066cc] border-[#0052a3] text-white'
                    : isDest
                      ? 'bg-emerald-600 border-emerald-700 text-white'
                      : isCurrent
                        ? 'bg-sky-500 border-sky-600 text-white'
                        : isOrigin
                          ? 'bg-white border-slate-500 text-slate-700'
                          : isPassed
                            ? 'bg-slate-400 border-slate-500 text-white'
                            : 'bg-white border-slate-300 text-slate-500'

                const lineColor = isPassed ? 'bg-[#0066cc]/60' : 'bg-slate-200'

                return (
                  <div
                    key={`${code}-${st?.seq ?? idx}`}
                    role="listitem"
                    className="relative flex md:flex-col items-start md:items-center md:w-[138px] shrink-0"
                  >
                    {/* Connecting line: vertical on mobile, horizontal on desktop */}
                    {idx < stops.length - 1 && (
                      <>
                        <div
                          aria-hidden="true"
                          className={`md:hidden absolute left-[17px] top-9 bottom-0 w-0.5 ${lineColor}`}
                        />
                        <div
                          aria-hidden="true"
                          className={`hidden md:block absolute top-[18px] left-1/2 w-full h-0.5 ${lineColor}`}
                        />
                      </>
                    )}

                    {/* Clickable Station Node */}
                    <button
                      type="button"
                      onClick={() => setSelectedIdx(idx)}
                      aria-pressed={isSelected}
                      aria-label={`${st?.name || code} (${code})`}
                      className={`group relative z-10 flex md:flex-col items-center gap-3 md:gap-2 w-full md:w-auto text-left md:text-center px-2 py-2.5 md:py-1 rounded-xl transition-colors cursor-pointer ${
                        isSelected
                          ? 'bg-blue-50/80 ring-1 ring-[#0066cc]/40'
                          : 'hover:bg-slate-50'
                      }`}
                    >
                      {/* Dot / Marker */}
                      <div className="relative flex items-center justify-center shrink-0">
                        {isCurrent && (
                          <span
                            aria-hidden="true"
                            className="absolute inset-0 rounded-full bg-sky-400/40 animate-ping"
                          />
                        )}
                        <span
                          className={`relative w-7 h-7 rounded-full border-2 flex items-center justify-center transition-transform group-hover:scale-110 ${dotColor} ${
                            isSelected ? 'ring-4 ring-[#0066cc]/20 scale-110' : ''
                          }`}
                        >
                          {isInter ? (
                            <ArrowLeftRight className="w-3.5 h-3.5" />
                          ) : isBoard ? (
                            <MapPin className="w-3.5 h-3.5" />
                          ) : isDest ? (
                            <Flag className="w-3 h-3" />
                          ) : isCurrent ? (
                            <Train className="w-3.5 h-3.5" />
                          ) : (
                            <span className="w-2 h-2 rounded-full bg-current" />
                          )}
                        </span>
                      </div>

                      {/* Station Summary Text */}
                      <div className="min-w-0 flex-1 md:w-[126px] space-y-0.5">
                        <div className="flex flex-wrap md:justify-center items-center gap-1">
                          {isBoard && (
                            <span className="text-[9.5px] font-mono font-semibold px-1.5 py-0.5 rounded-full bg-blue-100 text-[#0066cc]">
                              BOARD
                            </span>
                          )}
                          {isInter && (
                            <span className="text-[9.5px] font-mono font-semibold px-1.5 py-0.5 rounded-full bg-amber-100 text-amber-800">
                              INTERCHANGE
                            </span>
                          )}
                          {isDest && (
                            <span className="text-[9.5px] font-mono font-semibold px-1.5 py-0.5 rounded-full bg-emerald-100 text-emerald-800">
                              DEST
                            </span>
                          )}
                          {isCurrent && (
                            <span className="text-[9.5px] font-mono font-semibold px-1.5 py-0.5 rounded-full bg-sky-100 text-sky-800">
                              TRAIN HERE
                            </span>
                          )}
                        </div>

                        <div className="text-xs font-semibold text-slate-900 truncate" title={st?.name || code}>
                          {st?.name || code}
                        </div>

                        <div className="text-[11px] font-mono text-slate-500 tnum">
                          <span>{schedTime}</span>
                          {predTime !== DASH && predTime !== schedTime && (
                            <span className="text-slate-900 font-semibold"> → {predTime}</span>
                          )}
                        </div>

                        <div className="flex md:justify-center items-center gap-1.5 text-[10.5px]">
                          {delayShort ? (
                            <span
                              className={`font-mono font-semibold tnum ${
                                delayVal >= 20
                                  ? 'text-orange-700'
                                  : delayVal > 5
                                    ? 'text-amber-700'
                                    : 'text-emerald-700'
                              }`}
                            >
                              {delayShort}
                            </span>
                          ) : (
                            <span className="font-mono text-slate-400">{DASH}</span>
                          )}
                          {st?.status && (
                            <span className="text-[9.5px] font-mono text-slate-400 uppercase">
                              {st.status}
                            </span>
                          )}
                        </div>
                      </div>
                    </button>
                  </div>
                )
              })}
            </div>
          </div>

          {/* Interactive Selected Station Detail Panel */}
          {selectedStop && (
            <div
              data-testid="station-detail-panel"
              className="rounded-2xl bg-slate-50 border border-slate-200 p-4 sm:p-5 space-y-4"
            >
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 pb-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-sm sm:text-base font-semibold text-slate-900">
                      {selectedStop.name || selectedStop.code || 'Station'}
                    </h3>
                    <span className="font-mono text-xs px-2 py-0.5 rounded-full bg-white border border-slate-200 text-slate-700">
                      {selectedStop.code || DASH}
                    </span>
                    {selectedStop.status && (
                      <span className="font-mono text-[10.5px] px-2 py-0.5 rounded-full bg-blue-50 border border-blue-200 text-[#0066cc]">
                        {selectedStop.status}
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Stop #{selectedStop.seq ?? selectedIdx + 1} along Train {train.train_number}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setSelectedIdx(-1)}
                  aria-label="Close station details"
                  className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200/70 cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
                <div>
                  <div className="text-slate-500">Scheduled Arrival</div>
                  <div className="font-mono font-semibold text-slate-900 mt-0.5 tnum">
                    {na(hhmm(selectedStop.scheduled_arrival))}
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">Scheduled Departure</div>
                  <div className="font-mono font-semibold text-slate-900 mt-0.5 tnum">
                    {na(hhmm(selectedStop.scheduled_departure))}
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">Predicted Arrival</div>
                  <div className="font-mono font-semibold text-[#0066cc] mt-0.5 tnum">
                    {na(hhmm(selectedStop.predicted_arrival))}
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">Predicted Departure</div>
                  <div className="font-mono font-semibold text-[#0066cc] mt-0.5 tnum">
                    {na(hhmm(selectedStop.predicted_departure))}
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">Actual Arrival</div>
                  <div className="font-mono font-semibold text-emerald-700 mt-0.5 tnum">
                    {na(hhmm(selectedStop.actual_arrival))}
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">Expected Delay</div>
                  <div className={`font-mono font-semibold mt-0.5 tnum ${delayColorCls(selectedStop.actual_delay_min ?? selectedStop.predicted_delay_min)}`}>
                    {isNum(selectedStop.actual_delay_min ?? selectedStop.predicted_delay_min)
                      ? formatSignedDuration(selectedStop.actual_delay_min ?? selectedStop.predicted_delay_min)
                      : 'Not available'}
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">Weather</div>
                  <div className="font-mono text-slate-800 mt-0.5 tnum flex flex-wrap items-center gap-2">
                    {isNum(selectedStop.weather?.temperature) || isNum(selectedStop.weather?.humidity) ? (
                      <>
                        <span className="inline-flex items-center gap-0.5">
                          <Thermometer className="w-3 h-3 text-slate-400" />
                          {isNum(selectedStop.weather?.temperature)
                            ? num(selectedStop.weather.temperature, 1, '°C')
                            : 'N/A'}
                        </span>
                        <span className="inline-flex items-center gap-0.5">
                          <Droplets className="w-3 h-3 text-slate-400" />
                          {isNum(selectedStop.weather?.humidity)
                            ? num(selectedStop.weather.humidity, 0, '%')
                            : 'N/A'}
                        </span>
                        {isNum(selectedStop.weather?.visibility_m) && (
                          <span className="text-slate-500">
                            · {vis(selectedStop.weather.visibility_m)}
                          </span>
                        )}
                      </>
                    ) : (
                      <span>Not available</span>
                    )}
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">Fog Risk &amp; Uncertainty</div>
                  <div className="mt-1 flex flex-wrap items-center gap-1.5">
                    <span
                      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full border text-[10.5px] font-mono ${
                        FOG_CHIP[selectedStop.fog_risk || selectedStop.weather?.fog_risk || 'UNKNOWN'] ||
                        FOG_CHIP.UNKNOWN
                      }`}
                    >
                      <CloudFog className="w-3 h-3" />
                      {selectedStop.fog_risk || selectedStop.weather?.fog_risk || 'Not available'}
                    </span>
                    <span className="font-mono text-[11px] text-slate-500 tnum">
                      {isNum(selectedStop.sigma_min) ? `±${num(selectedStop.sigma_min, 0)}m` : '± Not available'}
                    </span>
                  </div>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </section>
  )
}
