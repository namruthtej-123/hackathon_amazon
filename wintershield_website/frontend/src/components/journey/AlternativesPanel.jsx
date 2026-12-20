import { useCallback, useEffect, useState } from 'react'
import { RefreshCw, Route, Loader2, Info } from 'lucide-react'
import { api, errorMessage } from '../../services/api'
import ProvenanceBadge from '../ProvenanceBadge'
import AlternativeJourneyCard from './AlternativeJourneyCard'
import { arr } from '../../utils/format'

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
          <h2 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
            <Route className="w-4 h-4 text-[#00ABE4]" />
            Alternative Journey Recommendations
          </h2>
          <p className="text-xs text-slate-600 mt-0.5">
            Automatically evaluated when your connection is TIGHT, HIGH RISK, or MISSED. Derived from verified timetable schedules — live seat availability is never fabricated.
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
          <Loader2 className="w-4 h-4 animate-spin text-[#00ABE4]" />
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
        <div className="space-y-4">
          {alts.map((alt, idx) => (
            <AlternativeJourneyCard
              key={`${alt.rank ?? idx}-${idx}`}
              item={alt}
              rank={alt.rank ?? idx + 1}
              isTopRecommendation={idx === 0}
            />
          ))}
        </div>
      )}
    </section>
  )
}
