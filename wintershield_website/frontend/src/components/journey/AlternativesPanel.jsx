import { useCallback, useEffect, useState } from 'react'
import { RefreshCw, Route, ArrowRight, Loader2, Info } from 'lucide-react'
import { api, errorMessage } from '../../services/api'
import RiskBadge from '../RiskBadge'
import ProvenanceBadge from '../ProvenanceBadge'
import { arr, DASH, hhmm, num, signed } from '../../utils/format'

const AUTO_FETCH_RISKS = new Set(['TIGHT', 'HIGH_RISK', 'MISSED'])

export default function AlternativesPanel({ assessment, isDemo = false, embedded = false }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [err, setErr] = useState(null)

  const req = assessment?.request
  const risk = assessment?.connection?.risk

  const fetchAlts = useCallback(async () => {
    if (!req || isDemo) return
    setLoading(true)
    setErr(null)
    try {
      const res = await api.alternatives(req)
      setData(res)
    } catch (e) {
      setErr(errorMessage(e))
    } finally {
      setLoading(false)
    }
  }, [req, isDemo])

  useEffect(() => {
    setData(null)
    setErr(null)
    if (!isDemo && req && AUTO_FETCH_RISKS.has(risk)) {
      fetchAlts()
    }
  }, [assessment?.journey_id, risk, isDemo, req, fetchAlts])

  if (!assessment) return null

  const alts = arr(data?.alternatives)

  return (
    <section className={embedded ? 'space-y-4' : 'panel p-5 space-y-4'}>
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3.5">
        <div>
          <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
            <Route className="w-4 h-4 text-[#0066cc]" />
            Alternative Journey Recommendations
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Automatically evaluated when your connection is TIGHT, HIGH RISK, or MISSED. Derived from verified timetable schedules — live seat availability and booking are not fabricated.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <ProvenanceBadge source="TIMETABLE/DATASET ESTIMATE ONLY" />
          <button
            type="button"
            onClick={fetchAlts}
            disabled={loading || isDemo}
            className="btn btn-ghost !py-1.5 !px-3 text-xs"
          >
            {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
            Refresh Alternatives
          </button>
        </div>
      </div>

      {isDemo && (
        <div className="rounded-xl bg-amber-50 border border-amber-200 p-3.5 text-xs text-amber-900 flex items-center gap-2">
          <Info className="w-4 h-4 text-amber-600 shrink-0" />
          <span>
            Offline Demo Mode does not query the timetable search engine. Start the backend API to compute ranked alternative connections.
          </span>
        </div>
      )}

      {err && (
        <div role="alert" className="rounded-xl bg-rose-50 border border-rose-200 p-3.5 text-xs text-rose-800">
          {err}
        </div>
      )}

      {loading && (
        <div className="py-8 flex items-center justify-center gap-2 text-xs text-slate-500">
          <Loader2 className="w-4 h-4 animate-spin text-[#0066cc]" />
          <span>Searching safer connecting itineraries...</span>
        </div>
      )}

      {!loading && !isDemo && data && alts.length === 0 && (
        <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 text-xs text-slate-700">
          {data.message || 'No safer alternative journeys were found in the timetable dataset for this corridor and date.'}
        </div>
      )}

      {!loading && !isDemo && !data && !AUTO_FETCH_RISKS.has(risk) && (
        <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 text-xs text-slate-600">
          Your connection is currently <strong className="text-slate-900">{risk || 'UNKNOWN'}</strong>. Click Refresh Alternatives if you still want to inspect backup routes.
        </div>
      )}

      {alts.length > 0 && (
        <div className="divide-y divide-slate-200 border border-slate-200 rounded-xl overflow-hidden bg-white">
          {alts.map((alt, idx) => (
            <article key={`${alt.rank ?? idx}-${idx}`} className="p-4 sm:p-5 space-y-3.5 hover:bg-slate-50/60 transition-colors">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="w-6 h-6 rounded-full bg-blue-50 border border-blue-200 text-[#0066cc] font-mono text-xs font-semibold flex items-center justify-center">
                    #{alt.rank ?? idx + 1}
                  </span>
                  <RiskBadge risk={alt.risk} size="sm" />
                  {alt.interchange && (
                    <span className="text-xs font-mono text-slate-600">
                      via <strong className="text-slate-900">{alt.interchange}</strong>
                    </span>
                  )}
                </div>
                <ProvenanceBadge source={alt.provenance || 'TIMETABLE/DATASET ESTIMATE ONLY'} />
              </div>

              {/* Legs */}
              <div className="space-y-1.5">
                {arr(alt.legs).map((leg, li) => (
                  <div
                    key={li}
                    className="flex flex-wrap items-center justify-between gap-2 text-xs py-1.5 px-3 rounded-lg bg-slate-50 border border-slate-200/70"
                  >
                    <div className="min-w-0">
                      <span className="font-mono font-semibold text-[#0066cc] mr-1.5">
                        {leg.train_number || DASH}
                      </span>
                      <span className="text-slate-800 font-medium">{leg.train_name || 'Train'}</span>
                    </div>
                    <div className="font-mono text-[11px] text-slate-600 flex items-center gap-1.5 tnum">
                      <span>
                        {leg.from} ({hhmm(leg.departure)})
                      </span>
                      <ArrowRight className="w-3 h-3 text-slate-400" />
                      <span>
                        {leg.to} ({hhmm(leg.arrival)})
                      </span>
                    </div>
                  </div>
                ))}
              </div>

              {/* Flat Hairline Metrics */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono tnum pt-1">
                <div>
                  <span className="text-slate-500 block text-[11px] font-sans">Total Duration</span>
                  <span className="text-slate-900 font-semibold">{num(alt.duration_min, 0, ' min')}</span>
                </div>
                <div>
                  <span className="text-slate-500 block text-[11px] font-sans">Transfer Time</span>
                  <span className="text-slate-900 font-semibold">{num(alt.transfer_min, 0, ' min')}</span>
                </div>
                <div>
                  <span className="text-slate-500 block text-[11px] font-sans">Projected Buffer</span>
                  <span className="text-emerald-700 font-semibold">{signed(alt.margin_min, 0, ' min')}</span>
                </div>
                <div>
                  <span className="text-slate-500 block text-[11px] font-sans">Expected Delay</span>
                  <span className="text-amber-700 font-semibold">{signed(alt.expected_delay_min, 0, ' min')}</span>
                </div>
              </div>

              {alt.score_explanation && (
                <p className="text-xs text-slate-600 border-t border-slate-100 pt-2.5">
                  {alt.score_explanation}
                </p>
              )}
            </article>
          ))}
        </div>
      )}
    </section>
  )
}
