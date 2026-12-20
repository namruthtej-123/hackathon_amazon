import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import { Map, ShieldCheck, CloudFog, Repeat } from 'lucide-react'
import { api } from '../services/api'
import { useApp } from '../context/AppContext'
import TicketUploadSection from '../components/journey/TicketUploadSection'
import ReplayPanel from '../components/journey/ReplayPanel'
import ConnectionProtectionHero from '../components/journey/ConnectionProtectionHero'
import TrainTimeline from '../components/journey/TrainTimeline'
import AlternativesPanel from '../components/journey/AlternativesPanel'
import WeatherDelayAnalytics from '../components/journey/WeatherDelayAnalytics'

const TABS = [
  { id: 'timelines', label: 'Station Timelines' },
  { id: 'analytics', label: 'Weather & Delay Charts' },
  { id: 'alternatives', label: 'Backup Trains' },
]

function ConnectionConceptDiagram() {
  return (
    <div className="panel p-5 sm:p-6 bg-white">
      <div className="flex items-center justify-between gap-2 mb-4">
        <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
          How WinterShield Protects Your Transfer
        </span>
        <span className="text-[11px] font-mono text-slate-400">2-Train Connection Model</span>
      </div>
      <svg
        viewBox="0 0 680 144"
        fill="none"
        role="img"
        aria-label="Diagram showing Incoming Train A, Interchange Platform Transfer Window, and Connecting Train B"
        className="w-full h-auto"
      >
        {/* Rail track baseline */}
        <line x1="36" y1="68" x2="644" y2="68" stroke="#e2e8f0" strokeWidth="3" strokeLinecap="round" />

        {/* Train A segment */}
        <line x1="36" y1="68" x2="270" y2="68" stroke="#0066cc" strokeWidth="4" strokeLinecap="round" />
        {/* Transfer window */}
        <rect x="278" y="52" width="124" height="32" rx="8" fill="#fef3c7" stroke="#f59e0b" strokeWidth="1.5" />
        <text x="340" y="72" textAnchor="middle" fill="#92400e" fontSize="11.5" fontWeight="600" fontFamily="Inter, sans-serif">
          Transfer Window
        </text>
        {/* Train B segment */}
        <line x1="410" y1="68" x2="644" y2="68" stroke="#059669" strokeWidth="4" strokeLinecap="round" />

        {/* Nodes */}
        <circle cx="36" cy="68" r="7" fill="#ffffff" stroke="#0066cc" strokeWidth="3" />
        <circle cx="270" cy="68" r="7" fill="#0066cc" />
        <circle cx="410" cy="68" r="7" fill="#059669" />
        <circle cx="644" cy="68" r="7" fill="#ffffff" stroke="#059669" strokeWidth="3" />

        {/* Top labels — spaced cleanly with zero overlap */}
        <text x="153" y="34" textAnchor="middle" fill="#0066cc" fontSize="12" fontWeight="600" fontFamily="Inter, sans-serif">
          Train A (+ Fog Delay)
        </text>
        <text x="340" y="34" textAnchor="middle" fill="#b45309" fontSize="12" fontWeight="600" fontFamily="Inter, sans-serif">
          Interchange
        </text>
        <text x="527" y="34" textAnchor="middle" fill="#059669" fontSize="12" fontWeight="600" fontFamily="Inter, sans-serif">
          Train B (+ Delay)
        </text>

        {/* Endpoint station labels below outer nodes */}
        <text x="36" y="96" textAnchor="start" fill="#0f172a" fontSize="11.5" fontWeight="600" fontFamily="Inter, sans-serif">
          Boarding
        </text>
        <text x="644" y="96" textAnchor="end" fill="#0f172a" fontSize="11.5" fontWeight="600" fontFamily="Inter, sans-serif">
          Destination
        </text>

        {/* Bottom captions */}
        <text x="153" y="124" textAnchor="middle" fill="#64748b" fontSize="11" fontFamily="Inter, sans-serif">
          Fog sampled every 20 min
        </text>
        <text x="340" y="124" textAnchor="middle" fill="#64748b" fontSize="11" fontFamily="Inter, sans-serif">
          Dep B − Arr A − Walk Time
        </text>
        <text x="527" y="124" textAnchor="middle" fill="#64748b" fontSize="11" fontFamily="Inter, sans-serif">
          Backup trains if risky
        </text>
      </svg>
    </div>
  )
}

export default function JourneyCommandPage() {
  const { assessment, replay, demo, refreshTick } = useApp()
  const [samples, setSamples] = useState({ sample_journeys: [], scenarios: [] })
  const [activeTab, setActiveTab] = useState('timelines')
  const reduceMotion = useReducedMotion()

  useEffect(() => {
    let active = true
    api
      .samples()
      .then((res) => {
        if (active && res) {
          setSamples({
            sample_journeys: Array.isArray(res.sample_journeys) ? res.sample_journeys : [],
            scenarios: Array.isArray(res.scenarios) ? res.scenarios : [],
          })
        }
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [refreshTick])

  const risk = assessment?.connection?.risk
  const isRisky = risk === 'TIGHT' || risk === 'HIGH_RISK' || risk === 'MISSED'

  return (
    <div className="space-y-6">
      {/* First-Use Opening (shown cleanly before first assessment) */}
      {!assessment && (
        <section className="max-w-4xl mx-auto space-y-6">
          <div className="text-center space-y-3 pt-2 sm:pt-4">
            <h1 className="display-heading text-3xl sm:text-4xl lg:text-[42px] font-bold text-slate-900">
              Will you catch your connecting train?
            </h1>
            <p className="text-base sm:text-lg text-slate-600 max-w-2xl mx-auto leading-relaxed">
              WinterShield AI predicts winter fog delays for both of your trains independently and tells you whether your transfer is safe — with backup trains ready if it gets tight.
            </p>
            <div className="flex flex-wrap items-center justify-center gap-x-6 gap-y-2 pt-1 text-xs sm:text-sm text-slate-500">
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4 text-[#0066cc]" />
                Plain-language connection verdict
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CloudFog className="w-4 h-4 text-[#0066cc]" />
                Corridor fog &amp; visibility forecasts
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Repeat className="w-4 h-4 text-[#0066cc]" />
                Live station-by-station replay
              </span>
            </div>
          </div>

          <ConnectionConceptDiagram />
        </section>
      )}

      {/* Main Workspace */}
      <div
        className={
          assessment
            ? 'grid grid-cols-1 xl:grid-cols-[360px_1fr] gap-6 items-start'
            : 'max-w-4xl mx-auto space-y-5'
        }
      >
        {/* Setup Rail (moves below Verdict on mobile so passengers see their result first!) */}
        <aside
          className={
            assessment
              ? 'order-2 xl:order-1 xl:sticky xl:top-20 space-y-4'
              : 'space-y-5'
          }
        >
          <TicketUploadSection samples={samples.sample_journeys} compact={Boolean(assessment)} />
          {!assessment && <ReplayPanel scenarios={samples.scenarios} />}
        </aside>

        {/* Primary Verdict & Journey Stage (appears first on mobile!) */}
        {assessment && (
          <div className="order-1 xl:order-2 min-w-0 space-y-5">
            <ConnectionProtectionHero
              assessment={assessment}
              replay={replay}
              onJumpToAlternatives={() => setActiveTab('alternatives')}
            />

            {/* Quick link to Fog Corridor Map + Replay */}
            <div className="flex flex-wrap items-center justify-between gap-3 px-1">
              <p className="text-xs text-slate-500">
                Want to inspect the fog corridor and estimated train positions on a map?
              </p>
              <Link to="/map" className="btn btn-ghost !py-1.5 !px-3 text-xs">
                <Map className="w-3.5 h-3.5 text-[#0066cc]" />
                Open Fog Corridor Map
              </Link>
            </div>

            <ReplayPanel scenarios={samples.scenarios} />

            {/* Tabbed Deep-Dive Workspace */}
            <div className="panel overflow-hidden">
              <div
                role="tablist"
                aria-label="Journey detail views"
                className="flex items-center gap-1 border-b border-slate-200 bg-slate-50/80 px-4 overflow-x-auto"
              >
                {TABS.map((t) => {
                  const active = activeTab === t.id
                  return (
                    <button
                      key={t.id}
                      type="button"
                      role="tab"
                      aria-selected={active}
                      onClick={() => setActiveTab(t.id)}
                      className={`relative px-4 py-3 text-sm font-medium whitespace-nowrap border-b-2 transition-colors ${
                        active
                          ? 'border-[#0066cc] text-[#0066cc]'
                          : 'border-transparent text-slate-600 hover:text-slate-900'
                      }`}
                    >
                      {t.label}
                      {t.id === 'alternatives' && isRisky && (
                        <span
                          className="ml-2 inline-block w-2 h-2 rounded-full bg-rose-500 align-middle"
                          title="Backup trains recommended"
                        />
                      )}
                    </button>
                  )
                })}
              </div>

              <div className="p-4 sm:p-6">
                <AnimatePresence mode="wait" initial={false}>
                  <motion.div
                    key={activeTab}
                    initial={reduceMotion ? { opacity: 1 } : { opacity: 0, y: 4 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={reduceMotion ? { opacity: 1 } : { opacity: 0, y: -4 }}
                    transition={
                      reduceMotion
                        ? { duration: 0.01 }
                        : { type: 'spring', bounce: 0, duration: 0.28 }
                    }
                  >
                    {activeTab === 'timelines' && (
                      <div className="space-y-6">
                        <TrainTimeline
                          train={assessment.train_a}
                          boardingCode={assessment.request?.boarding}
                          interchangeCode={assessment.request?.interchange}
                          destinationCode={assessment.request?.destination}
                        />
                        {assessment.train_b && (
                          <TrainTimeline
                            train={assessment.train_b}
                            boardingCode={assessment.request?.boarding}
                            interchangeCode={assessment.request?.interchange}
                            destinationCode={assessment.request?.destination}
                          />
                        )}
                      </div>
                    )}

                    {activeTab === 'analytics' && (
                      <WeatherDelayAnalytics assessment={assessment} embedded />
                    )}

                    {activeTab === 'alternatives' && (
                      <AlternativesPanel assessment={assessment} isDemo={demo} embedded />
                    )}
                  </motion.div>
                </AnimatePresence>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
