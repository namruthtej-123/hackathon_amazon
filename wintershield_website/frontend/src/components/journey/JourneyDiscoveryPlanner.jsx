import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Search, ArrowRight, Loader2, AlertCircle, Train, Sparkles } from 'lucide-react'
import { api, errorMessage } from '../../services/api'
import { useApp } from '../../context/AppContext'
import StationAutocomplete from './StationAutocomplete'
import ProvenanceBadge from '../ProvenanceBadge'
import AlternativeJourneyCard from './AlternativeJourneyCard'
import { arr } from '../../utils/format'

function todayIso() {
  return new Date().toISOString().slice(0, 10)
}

const QUICK_ROUTES = [
  { label: 'Hyderabad → Lucknow (Connecting)', source: 'HYB', destination: 'LKO' },
  { label: 'Hyderabad → New Delhi (Direct)', source: 'HYB', destination: 'NDLS' },
  { label: 'New Delhi → Kanpur (Direct)', source: 'NDLS', destination: 'CNB' },
]

export default function JourneyDiscoveryPlanner() {
  const { t } = useTranslation()
  const { setAssessment, setReplay } = useApp()

  const [source, setSource] = useState('')
  const [destination, setDestination] = useState('')
  const [journeyDate, setJourneyDate] = useState(todayIso())
  const [preferredDeparture, setPreferredDeparture] = useState('')
  const [transferMin, setTransferMin] = useState(15)

  const [searching, setSearching] = useState(false)
  const [assessingKey, setAssessingKey] = useState(null)
  const [err, setErr] = useState(null)
  const [results, setResults] = useState(null)

  async function runSearch(srcVal, dstVal) {
    const s = (srcVal ?? source).trim()
    const d = (dstVal ?? destination).trim()
    if (!s || !d) {
      setErr('Please enter both a source station and a destination station.')
      return
    }
    setErr(null)
    setSearching(true)
    try {
      const data = await api.discover({
        source: s,
        destination: d,
        journey_date: journeyDate,
        preferred_departure: preferredDeparture || null,
        transfer_min: Number(transferMin) || 15,
        limit: 8,
      })
      setResults(data)
    } catch (e) {
      setErr(errorMessage(e))
      setResults(null)
    } finally {
      setSearching(false)
    }
  }

  function handleSubmit(ev) {
    ev.preventDefault()
    runSearch()
  }

  async function handleInspectForecast(item, key) {
    if (!item?.assess_request) return
    setAssessingKey(key)
    setErr(null)
    try {
      const assessed = await api.assess(item.assess_request)
      setReplay(null)
      setAssessment(assessed, { isDemo: false })
    } catch (e) {
      setErr(errorMessage(e))
    } finally {
      setAssessingKey(null)
    }
  }

  const directTrains = arr(results?.direct_trains)
  const connectingJourneys = arr(results?.connecting_journeys)

  return (
    <div className="space-y-5">
      {/* Quick-try nationwide corridors */}
      <div className="space-y-2">
        <div className="flex items-center gap-1.5 text-xs font-medium text-slate-600">
          <Sparkles className="w-3.5 h-3.5 text-[#00ABE4]" />
          <span>Try a quick route search:</span>
        </div>
        <div className="flex flex-wrap gap-2">
          {QUICK_ROUTES.map((r) => (
            <button
              key={r.label}
              type="button"
              onClick={() => {
                setSource(r.source)
                setDestination(r.destination)
                runSearch(r.source, r.destination)
              }}
              className="text-xs px-3 py-1.5 rounded-full bg-[#E9F1FA] border border-[#B8CEE4] hover:border-[#00ABE4] text-slate-800 transition-colors font-medium cursor-pointer"
            >
              {r.label}
            </button>
          ))}
        </div>
      </div>

      {/* From -> To Form */}
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <StationAutocomplete
            id="discover_source"
            label={t('planner.from')}
            value={source}
            onChange={setSource}
            placeholder="Station name or code (e.g. Hyderabad or HYB)"
            required
          />
          <StationAutocomplete
            id="discover_destination"
            label={t('planner.to')}
            value={destination}
            onChange={setDestination}
            placeholder="Station name or code (e.g. Lucknow or LKO)"
            required
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label htmlFor="discover_date" className="label">
              {t('planner.date')} <span className="text-rose-600">*</span>
            </label>
            <input
              id="discover_date"
              type="date"
              value={journeyDate}
              onChange={(e) => setJourneyDate(e.target.value)}
              className="input font-mono"
            />
          </div>
          <div>
            <label htmlFor="discover_pref_time" className="label">
              {t('planner.preferredTime')}
            </label>
            <input
              id="discover_pref_time"
              type="time"
              value={preferredDeparture}
              onChange={(e) => setPreferredDeparture(e.target.value)}
              className="input font-mono"
            />
          </div>
          <div>
            <label htmlFor="discover_transfer" className="label">
              {t('planner.transferTime')}
            </label>
            <input
              id="discover_transfer"
              type="number"
              min={5}
              max={180}
              value={transferMin}
              onChange={(e) => setTransferMin(e.target.value)}
              className="input font-mono"
            />
          </div>
        </div>

        {err && (
          <div role="alert" className="rounded-xl bg-rose-50 border border-rose-200 p-3.5 text-xs text-rose-800 flex items-start gap-2">
            <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
            <span>{err}</span>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <ProvenanceBadge source="TIMETABLE/DATASET ESTIMATE ONLY" />
          <button type="submit" disabled={searching} className="btn btn-primary">
            {searching ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                {t('planner.searching')}
              </>
            ) : (
              <>
                <Search className="w-4 h-4" />
                {t('planner.searchBtn')}
              </>
            )}
          </button>
        </div>
      </form>

      {/* Discovered Results rendered with the redesigned AlternativeJourneyCard */}
      {results && (
        <div className="space-y-6 border-t border-slate-200 pt-5" data-testid="discovery-results">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
            <span>
              <strong className="text-slate-900">
                {results.source?.name} ({results.source?.code})
              </strong>{' '}
              →{' '}
              <strong className="text-slate-900">
                {results.destination?.name} ({results.destination?.code})
              </strong>{' '}
              · {results.journey_date}
            </span>
            <span className="font-mono text-[11px] text-slate-500">{results.coverage_note}</span>
          </div>

          {results.message && directTrains.length === 0 && connectingJourneys.length === 0 && (
            <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 text-xs text-slate-700">
              {results.message}
            </div>
          )}

          {directTrains.length > 0 && (
            <div className="space-y-3">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <Train className="w-4 h-4 text-[#00ABE4]" />
                {t('planner.directHeading')} ({directTrains.length})
              </h3>
              <div className="space-y-3">
                {directTrains.map((item, idx) => {
                  const key = `dir-${item.legs[0].train_number}`
                  return (
                    <AlternativeJourneyCard
                      key={key}
                      item={item}
                      rank={item.rank ?? idx + 1}
                      isTopRecommendation={idx === 0}
                      onAction={() => handleInspectForecast(item, key)}
                      actionLabel={t('planner.inspectForecast')}
                      actionLoading={assessingKey === key}
                      actionDisabled={assessingKey !== null}
                    />
                  )
                })}
              </div>
            </div>
          )}

          {connectingJourneys.length > 0 && (
            <div className="space-y-3">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <ArrowRight className="w-4 h-4 text-teal-600" />
                {t('planner.connectingHeading')} ({connectingJourneys.length} across {results.hubs_evaluated} hub
                {results.hubs_evaluated === 1 ? '' : 's'})
              </h3>
              <div className="space-y-3">
                {connectingJourneys.map((item, idx) => {
                  const [legA, legB] = item.legs
                  const key = `conn-${legA.train_number}-${item.interchange}-${legB.train_number}`
                  return (
                    <AlternativeJourneyCard
                      key={key}
                      item={item}
                      rank={item.rank ?? idx + 1}
                      isTopRecommendation={idx === 0 && directTrains.length === 0}
                      onAction={() => handleInspectForecast(item, key)}
                      actionLabel={t('planner.inspectForecast')}
                      actionLoading={assessingKey === key}
                      actionDisabled={assessingKey !== null}
                    />
                  )
                })}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
