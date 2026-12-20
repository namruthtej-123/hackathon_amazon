import { useState } from 'react'
import { Play, FastForward, Loader2, AlertCircle, RotateCcw } from 'lucide-react'
import { api, errorMessage } from '../../services/api'
import { useApp } from '../../context/AppContext'
import ProvenanceBadge from '../ProvenanceBadge'
import RiskBadge from '../RiskBadge'
import { signed } from '../../utils/format'

export default function ReplayPanel({ scenarios = [] }) {
  const { replay, setReplay, setAssessment } = useApp()
  const [selectedId, setSelectedId] = useState('')
  const [busy, setBusy] = useState(null)
  const [err, setErr] = useState(null)

  const activeScenarioId = selectedId || scenarios[0]?.id || ''
  const isSameScenarioRunning = Boolean(replay && replay.scenario?.id === activeScenarioId)

  async function handleStart() {
    if (!activeScenarioId) return
    setBusy('start')
    setErr(null)
    try {
      const res = await api.replayStart(activeScenarioId)
      setReplay({
        session_id: res.session_id,
        step: res.step,
        scenario: res.scenario,
        what_changed: res.what_changed,
        finished: res.finished || { A: false, B: false },
        assessment: res.assessment,
      })
      if (res.assessment) {
        setAssessment(res.assessment, { isDemo: false })
      }
    } catch (e) {
      setErr(errorMessage(e))
    } finally {
      setBusy(null)
    }
  }

  async function handleStep(trainRole) {
    if (!replay?.session_id) return
    setBusy(trainRole)
    setErr(null)
    try {
      const res = await api.replayStep(replay.session_id, trainRole)
      setReplay({
        session_id: res.session_id,
        step: res.step,
        scenario: res.scenario,
        what_changed: res.what_changed,
        finished: res.finished || { A: false, B: false },
        assessment: res.assessment,
      })
      if (res.assessment) {
        setAssessment(res.assessment, { isDemo: false })
      }
    } catch (e) {
      setErr(errorMessage(e))
    } finally {
      setBusy(null)
    }
  }

  const wc = replay?.what_changed

  return (
    <section className="panel px-4 sm:px-5 py-4 space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex items-center gap-2">
          <span className="text-sm font-semibold text-slate-900 whitespace-nowrap">
            Interactive Replay
          </span>
          <ProvenanceBadge source="REPLAY / SIMULATED" />
        </div>

        <div className="flex-1 min-w-[210px]">
          <select
            id="replay_scenario"
            aria-label="Historical Fog Scenario"
            value={activeScenarioId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="input !py-2 text-xs"
            disabled={scenarios.length === 0}
          >
            {scenarios.length === 0 ? (
              <option value="">No replay scenarios loaded</option>
            ) : (
              scenarios.map((sc) => (
                <option key={sc.id} value={sc.id}>
                  {sc.name} ({sc.historical_date})
                </option>
              ))
            )}
          </select>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleStart}
            disabled={!activeScenarioId || busy !== null}
            className="btn btn-primary text-xs !py-2"
          >
            {busy === 'start' ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : isSameScenarioRunning ? (
              <RotateCcw className="w-3.5 h-3.5" />
            ) : (
              <Play className="w-3.5 h-3.5" />
            )}
            {isSameScenarioRunning ? 'Restart' : 'Start Replay'}
          </button>

          <button
            type="button"
            onClick={() => handleStep('A')}
            disabled={!isSameScenarioRunning || replay?.finished?.A || busy !== null}
            title={
              !isSameScenarioRunning
                ? 'Start the selected scenario first'
                : replay?.finished?.A
                  ? 'Train A has reached its final simulated stop'
                  : 'Advance Train A by one station'
            }
            className="btn btn-ghost text-xs !py-2"
          >
            {busy === 'A' ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <FastForward className="w-3.5 h-3.5 text-[#0066cc]" />
            )}
            Advance Train A
          </button>

          <button
            type="button"
            onClick={() => handleStep('B')}
            disabled={!isSameScenarioRunning || replay?.finished?.B || busy !== null}
            title={
              !isSameScenarioRunning
                ? 'Start the selected scenario first'
                : replay?.finished?.B
                  ? 'Train B has reached its final simulated stop'
                  : 'Advance Train B by one station'
            }
            className="btn btn-ghost text-xs !py-2"
          >
            {busy === 'B' ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <FastForward className="w-3.5 h-3.5 text-emerald-600" />
            )}
            Advance Train B
          </button>
        </div>
      </div>

      {replay && (
        <div className="flex flex-wrap items-center justify-between gap-2 pt-2.5 border-t border-slate-200 text-xs font-mono text-slate-600 tnum">
          <span>
            Scenario: <strong className="text-slate-900">{replay.scenario?.name}</strong> · Step {replay.step}
            {!isSameScenarioRunning && (
              <span className="ml-2 text-[#0066cc] font-sans">(Click Start Replay to switch scenario)</span>
            )}
          </span>
          {wc && (
            <span className="inline-flex items-center gap-2">
              <span>
                Margin: {signed(wc.previous_margin_min)} → <strong className="text-slate-900">{signed(wc.new_margin_min)} min</strong>
              </span>
              <RiskBadge risk={wc.new_risk} size="sm" />
            </span>
          )}
        </div>
      )}

      {err && (
        <div role="alert" className="flex items-center gap-2 text-xs text-rose-700 pt-1">
          <AlertCircle className="w-3.5 h-3.5 shrink-0" />
          <span>{err}</span>
        </div>
      )}
    </section>
  )
}
