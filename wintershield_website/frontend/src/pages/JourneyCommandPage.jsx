import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import { Map, ShieldCheck, CloudFog, Repeat, ChevronDown, ChevronUp, PlusCircle } from 'lucide-react'
import { api } from '../services/api'
import { useApp } from '../context/AppContext'
import TicketUploadSection from '../components/journey/TicketUploadSection'
import ReplayPanel from '../components/journey/ReplayPanel'
import ConnectionProtectionHero from '../components/journey/ConnectionProtectionHero'
import TrainTimeline from '../components/journey/TrainTimeline'
import AlternativesPanel from '../components/journey/AlternativesPanel'
import WeatherDelayAnalytics from '../components/journey/WeatherDelayAnalytics'

const TABS = [
  { id: 'timelines', label: 'Journey Timeline' },
  { id: 'analytics', label: 'Weather & Delay' },
  { id: 'alternatives', label: 'Alternative Trains' },
]

export default function JourneyCommandPage() {
  const { t } = useTranslation()
  const { assessment, replay, demo, refreshTick, clear } = useApp()
  const [samples, setSamples] = useState({ sample_journeys: [], scenarios: [] })
  const [activeTab, setActiveTab] = useState('timelines')
  const [plannerOpen, setPlannerOpen] = useState(true)
  const [altHighlight, setAltHighlight] = useState(false)
  const altSectionRef = useRef(null)
  const reduceMotion = useReducedMotion()

  const tabs = [
    { id: 'timelines', label: t('tabs.timeline') },
    { id: 'analytics', label: t('tabs.analytics') },
    { id: 'alternatives', label: t('tabs.alternatives') },
  ]

  function handleJumpToAlternatives() {
    setActiveTab('alternatives')
    requestAnimationFrame(() => {
      const el = altSectionRef.current || document.getElementById('alternative-trains')
      if (el && typeof el.scrollIntoView === 'function') {
        el.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' })
      }
      setAltHighlight(true)
      setTimeout(() => setAltHighlight(false), 1800)
    })
  }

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

  // Auto-collapse planner smoothly when a new journey result arrives so the verdict is immediately visible
  useEffect(() => {
    if (assessment) {
      setPlannerOpen(false)
    } else {
      setPlannerOpen(true)
    }
  }, [assessment?.journey_id, assessment])

  const risk = assessment?.connection?.risk
  const isRisky = risk === 'TIGHT' || risk === 'HIGH_RISK' || risk === 'MISSED'

  return (
    <div className="space-y-6">
      {/* Clean Passenger Opening Hero (shown when no journey is active) */}
      {!assessment && (
        <section className="max-w-3xl mx-auto text-center space-y-3.5 pt-2 sm:pt-4">
          <h1 className="display-heading text-3xl sm:text-4xl lg:text-[42px] font-bold text-[#0F2544] dark:text-white">
            {t('hero.headline')}
          </h1>
          <p className="text-base sm:text-lg text-slate-600 dark:text-slate-300 max-w-2xl mx-auto leading-relaxed">
            {t('hero.subtitle')}
          </p>
          <div className="flex flex-wrap items-center justify-center gap-x-6 gap-y-2 pt-1 text-xs sm:text-sm text-slate-600 dark:text-slate-300">
            <span className="inline-flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 text-[#00ABE4]" />
              {t('hero.cap1')}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <CloudFog className="w-4 h-4 text-[#00ABE4]" />
              {t('hero.cap2')}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Repeat className="w-4 h-4 text-[#00ABE4]" />
              {t('hero.cap3')}
            </span>
          </div>
        </section>
      )}

      {/* TOP CENTER: Plan Your Journey (Ticket Upload & Manual Entry) */}
      <section className="max-w-3xl mx-auto w-full">
        {assessment && !plannerOpen ? (
          <div className="panel px-4 sm:px-5 py-3 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5 text-sm">
              <PlusCircle className="w-4 h-4 text-[#0066cc] shrink-0" />
              <span className="font-medium text-slate-900">Plan another journey</span>
              <span className="text-xs text-slate-500 hidden sm:inline">
                Upload a new ticket or enter different train details
              </span>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setPlannerOpen(true)}
                className="btn btn-ghost !py-1.5 !px-3 text-xs"
              >
                <ChevronDown className="w-3.5 h-3.5" />
                Upload Ticket / Edit
              </button>
              <button
                type="button"
                onClick={clear}
                className="btn btn-ghost !py-1.5 !px-3 text-xs text-slate-600"
              >
                New Journey
              </button>
            </div>
          </div>
        ) : (
          <div className="space-y-2">
            {assessment && (
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => setPlannerOpen(false)}
                  className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-slate-900 cursor-pointer"
                >
                  <ChevronUp className="w-3.5 h-3.5" />
                  Hide journey form
                </button>
              </div>
            )}
            <TicketUploadSection samples={samples.sample_journeys} />
          </div>
        )}
      </section>

      {/* Primary Connection Result & Interactive Timeline (shown after journey submission) */}
      {assessment && (
        <div className="space-y-5">
          <ConnectionProtectionHero
            assessment={assessment}
            replay={replay}
            onJumpToAlternatives={handleJumpToAlternatives}
          />

          {/* Quick link to Fog Corridor Map */}
          <div className="flex flex-wrap items-center justify-between gap-3 px-1">
            <p className="text-xs text-slate-500">
              See your route, fog zones, and estimated train position on the live map.
            </p>
            <Link to="/map" className="btn btn-ghost !py-1.5 !px-3.5 text-xs">
              <Map className="w-3.5 h-3.5 text-[#0066cc]" />
              Open Fog Corridor Map
            </Link>
          </div>

          {/* Tabbed Journey Details (scroll target for View Alternative Trains button) */}
          <div
            id="alternative-trains"
            ref={altSectionRef}
            className={`panel overflow-hidden scroll-mt-20 transition-shadow duration-300 ${
              altHighlight ? 'ring-2 ring-[#0066cc] ring-offset-2' : ''
            }`}
          >
            <div
              role="tablist"
              aria-label="Journey detail views"
              className="flex items-center gap-1 border-b border-slate-200 bg-slate-50/80 px-4 overflow-x-auto"
            >
              {tabs.map((tItem) => {
                const active = activeTab === tItem.id
                return (
                  <button
                    key={tItem.id}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    onClick={() => setActiveTab(tItem.id)}
                    className={`relative px-4 py-3 text-sm font-medium whitespace-nowrap border-b-2 transition-colors cursor-pointer ${
                      active
                        ? 'border-[#0066cc] text-[#0066cc]'
                        : 'border-transparent text-slate-600 hover:text-slate-900'
                    }`}
                  >
                    {tItem.label}
                    {tItem.id === 'alternatives' && isRisky && (
                      <span
                        className="ml-2 inline-block w-2 h-2 rounded-full bg-rose-500 align-middle"
                        title="Alternative trains recommended"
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
                    <div className="space-y-8">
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

      {/* Interactive Historical Fog Replay Simulator (centered cleanly below planner / results) */}
      <div className={assessment ? 'w-full' : 'max-w-3xl mx-auto w-full'}>
        <ReplayPanel scenarios={samples.scenarios} />
      </div>
    </div>
  )
}
