import { useState } from 'react'
import { Train, Loader2, AlertCircle, Sparkles, ArrowRight } from 'lucide-react'
import { api, errorMessage } from '../../services/api'
import { useApp } from '../../context/AppContext'
import StationAutocomplete from './StationAutocomplete'
import ProvenanceBadge from '../ProvenanceBadge'

function todayIso() {
  const d = new Date()
  return d.toISOString().slice(0, 10)
}

export default function ManualJourneyForm({ samples = [], onSuccess }) {
  const { setAssessment, setReplay } = useApp()

  const [form, setForm] = useState({
    train_a: '',
    train_b: '',
    boarding: '',
    interchange: '',
    destination: '',
    journey_date: todayIso(),
    transfer_min: 15,
  })
  const [errors, setErrors] = useState({})
  const [apiErr, setApiErr] = useState(null)
  const [submitting, setSubmitting] = useState(false)

  const [trainAInfo, setTrainAInfo] = useState(null)
  const [trainBInfo, setTrainBInfo] = useState(null)
  const [trainAStops, setTrainAStops] = useState([])
  const [trainBStops, setTrainBStops] = useState([])
  const [lookupErr, setLookupErr] = useState({ a: null, b: null })

  function setField(k, v) {
    setForm((prev) => ({ ...prev, [k]: v }))
    setErrors((prev) => ({ ...prev, [k]: null }))
    setApiErr(null)
  }

  async function lookupTrain(which, num) {
    const clean = (num || '').trim()
    if (!clean) {
      if (which === 'a') {
        setTrainAInfo(null)
        setTrainAStops([])
        setLookupErr((e) => ({ ...e, a: null }))
      } else {
        setTrainBInfo(null)
        setTrainBStops([])
        setLookupErr((e) => ({ ...e, b: null }))
      }
      return
    }
    try {
      const [info, route] = await Promise.all([
        api.train(clean),
        api.trainRoute(clean).catch(() => null),
      ])
      const stops = Array.isArray(route?.stops) ? route.stops : []
      if (which === 'a') {
        setTrainAInfo(info)
        setTrainAStops(stops)
        setLookupErr((e) => ({ ...e, a: null }))
      } else {
        setTrainBInfo(info)
        setTrainBStops(stops)
        setLookupErr((e) => ({ ...e, b: null }))
      }
    } catch (err) {
      const msg = errorMessage(err)
      if (which === 'a') {
        setTrainAInfo(null)
        setTrainAStops([])
        setLookupErr((e) => ({ ...e, a: msg }))
      } else {
        setTrainBInfo(null)
        setTrainBStops([])
        setLookupErr((e) => ({ ...e, b: msg }))
      }
    }
  }

  function applySample(sample) {
    const r = sample?.request
    if (!r) return
    setForm({
      train_a: r.train_a || '',
      train_b: r.train_b || '',
      boarding: r.boarding || '',
      interchange: r.interchange || '',
      destination: r.destination || '',
      journey_date: r.journey_date || todayIso(),
      transfer_min: r.transfer_min ?? 15,
    })
    setErrors({})
    setApiErr(null)
    if (r.train_a) lookupTrain('a', r.train_a)
    if (r.train_b) lookupTrain('b', r.train_b)
  }

  function validate() {
    const e = {}
    if (!form.train_a.trim()) e.train_a = 'Incoming Train A number is required.'
    if (!form.boarding.trim()) e.boarding = 'Boarding station code is required.'
    if (!form.destination.trim()) e.destination = 'Final destination station code is required.'
    if (form.train_b.trim() && !form.interchange.trim()) {
      e.interchange = 'Interchange station is required when Connecting Train B is set.'
    }
    if (!form.journey_date) e.journey_date = 'Journey date is required.'
    const t = Number(form.transfer_min)
    if (Number.isNaN(t) || t < 0 || t > 240) {
      e.transfer_min = 'Transfer time must be between 0 and 240 minutes.'
    }
    setErrors(e)
    return Object.keys(e).length === 0
  }

  async function handleSubmit(ev) {
    ev.preventDefault()
    setApiErr(null)
    if (!validate()) return

    const payload = {
      train_a: form.train_a.trim(),
      train_b: form.train_b.trim() || null,
      boarding: form.boarding.trim().toUpperCase(),
      interchange: form.interchange.trim() ? form.interchange.trim().toUpperCase() : null,
      destination: form.destination.trim().toUpperCase(),
      journey_date: form.journey_date,
      transfer_min: Number(form.transfer_min) || 15,
    }

    setSubmitting(true)
    try {
      const data = await api.assess(payload)
      setReplay(null)
      setAssessment(data, { isDemo: false })
      onSuccess?.(data)
    } catch (err) {
      setApiErr(errorMessage(err))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-5">
      {/* Sample journey chips */}
      {samples.length > 0 && (
        <div className="space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-medium text-slate-600">
            <Sparkles className="w-3.5 h-3.5 text-[#0066cc]" />
            <span>Try a sample journey (pre-fills form):</span>
          </div>
          <div className="flex flex-wrap gap-2">
            {samples.map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => applySample(s)}
                className="text-xs px-3 py-1.5 rounded-full bg-slate-100 border border-slate-200 hover:border-[#0066cc] hover:bg-blue-50/70 text-slate-800 transition-colors text-left font-medium"
                title={s.description}
              >
                {s.label}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Train numbers row */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <label htmlFor="train_a" className="label">
            Incoming Train A <span className="text-rose-600">*</span>
          </label>
          <div className="relative">
            <input
              id="train_a"
              type="text"
              value={form.train_a}
              onChange={(e) => setField('train_a', e.target.value)}
              onBlur={() => lookupTrain('a', form.train_a)}
              placeholder="e.g. 12004"
              aria-invalid={Boolean(errors.train_a)}
              className={`input font-mono pr-8 ${errors.train_a ? '!border-rose-500' : ''}`}
            />
            <Train className="w-4 h-4 text-slate-400 absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
          </div>
          {errors.train_a && <p className="mt-1 text-xs text-rose-600">{errors.train_a}</p>}
          {trainAInfo && (
            <div className="mt-1.5 text-xs text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-lg px-2.5 py-1.5 flex items-center justify-between gap-2">
              <span className="truncate font-medium">{trainAInfo.train_name}</span>
              <span className="font-mono text-[11px] shrink-0">
                {trainAInfo.origin?.code} → {trainAInfo.destination?.code}
              </span>
            </div>
          )}
          {lookupErr.a && <p className="mt-1 text-xs text-amber-700">{lookupErr.a}</p>}
        </div>

        <div>
          <label htmlFor="train_b" className="label">
            Connecting Train B <span className="text-slate-400 font-normal">(optional for single train)</span>
          </label>
          <div className="relative">
            <input
              id="train_b"
              type="text"
              value={form.train_b}
              onChange={(e) => setField('train_b', e.target.value)}
              onBlur={() => lookupTrain('b', form.train_b)}
              placeholder="e.g. 12179"
              className="input font-mono pr-8"
            />
            <Train className="w-4 h-4 text-slate-400 absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
          </div>
          {trainBInfo && (
            <div className="mt-1.5 text-xs text-blue-800 bg-blue-50 border border-blue-200 rounded-lg px-2.5 py-1.5 flex items-center justify-between gap-2">
              <span className="truncate font-medium">{trainBInfo.train_name}</span>
              <span className="font-mono text-[11px] shrink-0">
                {trainBInfo.origin?.code} → {trainBInfo.destination?.code}
              </span>
            </div>
          )}
          {lookupErr.b && <p className="mt-1 text-xs text-amber-700">{lookupErr.b}</p>}
        </div>
      </div>

      {/* Stations row */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <StationAutocomplete
          id="boarding"
          label="Boarding Station"
          value={form.boarding}
          onChange={(v) => setField('boarding', v)}
          placeholder="e.g. NDLS"
          required
          quickPicks={trainAStops}
          error={errors.boarding}
        />
        <StationAutocomplete
          id="interchange"
          label="Interchange Station"
          value={form.interchange}
          onChange={(v) => setField('interchange', v)}
          placeholder={form.train_b ? 'e.g. CNB' : 'Optional'}
          required={Boolean(form.train_b.trim())}
          quickPicks={trainAStops}
          error={errors.interchange}
        />
        <StationAutocomplete
          id="destination"
          label="Final Destination"
          value={form.destination}
          onChange={(v) => setField('destination', v)}
          placeholder="e.g. LKO"
          required
          quickPicks={trainBStops.length ? trainBStops : trainAStops}
          error={errors.destination}
        />
      </div>

      {/* Date & Transfer row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label htmlFor="journey_date" className="label">
            Journey Date <span className="text-rose-600">*</span>
          </label>
          <input
            id="journey_date"
            type="date"
            value={form.journey_date}
            onChange={(e) => setField('journey_date', e.target.value)}
            aria-invalid={Boolean(errors.journey_date)}
            className={`input font-mono ${errors.journey_date ? '!border-rose-500' : ''}`}
          />
          {errors.journey_date && <p className="mt-1 text-xs text-rose-600">{errors.journey_date}</p>}
        </div>

        <div>
          <label htmlFor="transfer_min" className="label">
            Platform Transfer Time (minutes)
          </label>
          <input
            id="transfer_min"
            type="number"
            min={0}
            max={240}
            value={form.transfer_min}
            onChange={(e) => setField('transfer_min', e.target.value)}
            aria-invalid={Boolean(errors.transfer_min)}
            className={`input font-mono ${errors.transfer_min ? '!border-rose-500' : ''}`}
          />
          {errors.transfer_min && <p className="mt-1 text-xs text-rose-600">{errors.transfer_min}</p>}
        </div>
      </div>

      {apiErr && (
        <div role="alert" className="rounded-xl bg-rose-50 border border-rose-200 p-3.5 text-xs text-rose-800 flex items-start gap-2">
          <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
          <span>{apiErr}</span>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        <ProvenanceBadge source="TIMETABLE/DATASET ESTIMATE ONLY" />
        <button type="submit" disabled={submitting} className="btn btn-primary">
          {submitting ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              Checking Connection...
            </>
          ) : (
            <>
              Assess Connection Risk
              <ArrowRight className="w-4 h-4" />
            </>
          )}
        </button>
      </div>
    </form>
  )
}
