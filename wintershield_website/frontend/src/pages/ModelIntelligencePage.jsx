import { useEffect, useState } from 'react'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts'
import { Loader2, ShieldAlert } from 'lucide-react'
import { api, artifactUrl, errorMessage } from '../services/api'
import { useApp } from '../context/AppContext'
import ProvenanceBadge from '../components/ProvenanceBadge'
import { arr, DASH, num } from '../utils/format'

const TOOLTIP_STYLE = {
  backgroundColor: '#10131a',
  border: '1px solid #2d3648',
  borderRadius: '4px',
  fontSize: '11.5px',
  color: '#f1f5f9',
}

function FigurePlate({ figNum, title, caption, url }) {
  const [failed, setFailed] = useState(false)
  const resolved = artifactUrl(url)

  return (
    <figure className="panel overflow-hidden flex flex-col">
      <div className="px-3.5 py-2.5 border-b border-[#1e2430] bg-[#0d1016] flex items-center justify-between gap-2">
        <span className="text-xs font-medium text-slate-200">
          <span className="font-mono text-[#e5a93c] mr-1.5">{figNum}</span>
          {title}
        </span>
      </div>
      <div className="p-3 bg-[#f8fafc] flex-1 flex items-center justify-center">
        {!resolved || failed ? (
          <div className="h-52 w-full bg-[#0d1016] border border-dashed border-[#2d3648] rounded flex items-center justify-center text-xs text-slate-500 text-center px-4">
            Evaluation figure unavailable.
          </div>
        ) : (
          <img
            src={resolved}
            alt={title}
            onError={() => setFailed(true)}
            className="w-full h-auto max-h-[320px] object-contain"
          />
        )}
      </div>
      {caption && (
        <figcaption className="px-3.5 py-2 text-[11px] text-slate-400 border-t border-[#1e2430] bg-[#0d1016]">
          {caption}
        </figcaption>
      )}
    </figure>
  )
}

function groupFeatures(features) {
  const groups = {
    'Delay History': [],
    'Schedule & Temporal': [],
    'Weather & Fog': [],
    'Route & Encoders': [],
  }
  for (const f of features) {
    if (f.includes('delay')) groups['Delay History'].push(f)
    else if (f.startsWith('dep_') || f.includes('night') || f.includes('weekend') || f.includes('scheduled') || f.startsWith('seq')) {
      groups['Schedule & Temporal'].push(f)
    } else if (f.includes('temp') || f.includes('hum') || f.includes('dew') || f.includes('press') || f.includes('wind') || f.includes('fog')) {
      groups['Weather & Fog'].push(f)
    } else {
      groups['Route & Encoders'].push(f)
    }
  }
  return groups
}

export default function ModelIntelligencePage() {
  const { refreshTick } = useApp()
  const [metricsData, setMetricsData] = useState(null)
  const [health, setHealth] = useState(null)
  const [selectedModel, setSelectedModel] = useState('')
  const [loading, setLoading] = useState(true)
  const [err, setErr] = useState(null)

  useEffect(() => {
    let active = true
    setLoading(true)
    setErr(null)
    Promise.all([api.modelMetrics(), api.modelHealth()])
      .then(([m, h]) => {
        if (!active) return
        setMetricsData(m)
        setHealth(h)
        const list = arr(m?.metrics)
        const ens = list.find((x) => x.model.toLowerCase().includes('ensemble'))
        if (ens) setSelectedModel(ens.model)
        else if (list.length > 0) setSelectedModel(list[0].model)
      })
      .catch((e) => {
        if (active) setErr(errorMessage(e))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [refreshTick])

  if (loading) {
    return (
      <div className="panel p-10 flex items-center justify-center gap-2 text-xs text-slate-400">
        <Loader2 className="w-4 h-4 animate-spin text-[#e5a93c]" />
        <span>Loading model evaluation telemetry...</span>
      </div>
    )
  }

  if (err) {
    return (
      <div role="alert" className="panel p-6 border-rose-500/40 space-y-2">
        <div className="flex items-center gap-2 text-rose-300 text-sm font-semibold">
          <ShieldAlert className="w-4 h-4" />
          <span>Unable to load Model Intelligence</span>
        </div>
        <p className="text-xs text-slate-300">{err}</p>
      </div>
    )
  }

  const modelsList = arr(metricsData?.metrics)
  const activeMetrics = modelsList.find((m) => m.model === selectedModel) || modelsList[0] || {}
  const weights = metricsData?.ensemble_weights || {}
  const features = arr(metricsData?.features)
  const featureGroups = groupFeatures(features)
  const transparency = metricsData?.transparency || {}
  const artifacts = metricsData?.artifacts || {}
  const weightEntries = Object.entries(weights)
  const maxAbsWeight = Math.max(1, ...weightEntries.map(([, v]) => Math.abs(Number(v) || 0)))

  return (
    <div className="space-y-5">
      {/* Page Header */}
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#1e2430] pb-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-white">Model Intelligence</h1>
          <p className="text-xs text-slate-400 mt-1">
            Held-out winter test evaluation ({metricsData?.test_window?.start || '2026-01-11'} → {metricsData?.test_window?.end || '2026-02-07'}) · Offline benchmark, not live operational accuracy.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <ProvenanceBadge source="HISTORICAL DATA" label="OFFLINE TEST SET" dark />
          <span className="font-mono text-[11px] text-slate-400 px-2 py-0.5 rounded bg-[#10131a] border border-[#1e2430]">
            Bundle: <strong className={health?.status === 'loaded' ? 'text-emerald-400' : 'text-rose-400'}>{health?.status || DASH}</strong> · {health?.feature_count || features.length} features
          </span>
        </div>
      </div>

      {/* Model Selector Tabs + Flat 6-Col Metric Strip */}
      <section className="panel overflow-hidden">
        <div className="flex items-center gap-1 border-b border-[#1e2430] bg-[#0d1016] px-4 overflow-x-auto">
          {modelsList.map((m) => {
            const active = m.model === activeMetrics.model
            return (
              <button
                key={m.model}
                type="button"
                onClick={() => setSelectedModel(m.model)}
                className={`px-3.5 py-2.5 text-xs font-medium whitespace-nowrap border-b-2 transition-colors ${
                  active
                    ? 'border-[#e5a93c] text-white'
                    : 'border-transparent text-slate-400 hover:text-slate-200'
                }`}
              >
                {m.model}
              </button>
            )
          })}
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 divide-y sm:divide-y-0 sm:divide-x divide-[#1e2430]">
          {[
            ['MAE (All)', num(activeMetrics.MAE_all, 3, ' min'), 'text-white'],
            ['RMSE (All)', num(activeMetrics.RMSE_all, 3, ' min'), 'text-white'],
            ['R² Score', num(activeMetrics.R2_all, 4), 'text-emerald-400'],
            ['Within ±10 min', num(activeMetrics.within_10min_pct, 2, '%'), 'text-sky-300'],
            ['Within ±15 min', num(activeMetrics.within_15min_pct, 2, '%'), 'text-sky-300'],
            ['MAE (High Fog)', num(activeMetrics.MAE_high_fog, 3, ' min'), 'text-[#e5a93c]'],
          ].map(([label, val, cls]) => (
            <div key={label} className="p-4">
              <div className="text-[11px] text-slate-500">{label}</div>
              <div className={`font-mono text-lg font-semibold mt-1 tnum ${cls}`}>{val}</div>
            </div>
          ))}
        </div>
      </section>

      {/* Analytical Grid: Model Comparison Chart + Fixed Signed Ensemble Weights */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="panel p-4 lg:col-span-2 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-semibold text-slate-100">Test-Set Error Comparison (Minutes — Lower is Better)</h2>
            <span className="text-[11px] font-mono text-slate-500">MAE All vs High-Fog vs No-Fog</span>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={modelsList} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                <CartesianGrid stroke="#1e2430" strokeDasharray="3 3" />
                <XAxis dataKey="model" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                <YAxis tick={{ fill: '#64748b', fontSize: 11 }} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="MAE_all" name="MAE All (min)" fill="#38bdf8" radius={[2, 2, 0, 0]} />
                <Bar dataKey="MAE_high_fog" name="MAE High Fog (min)" fill="#e5a93c" radius={[2, 2, 0, 0]} />
                <Bar dataKey="MAE_no_fog" name="MAE No Fog (min)" fill="#34d399" radius={[2, 2, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Fixed Signed Blending Weights */}
        <div className="panel p-4 flex flex-col justify-between space-y-4">
          <div className="space-y-3">
            <h2 className="text-xs font-semibold text-slate-100">Ridge Meta-Learner Weights</h2>
            <p className="text-[11px] text-slate-400">
              Linear stacking coefficients blending base regressors; LightGBM P90 provides the independent 90th-percentile upper uncertainty bound.
            </p>
            <div className="space-y-3 pt-1">
              {weightEntries.map(([name, rawVal]) => {
                const val = Number(rawVal) || 0
                const isIntercept = name.toLowerCase() === 'intercept'
                const pctWidth = Math.min(100, (Math.abs(val) / maxAbsWeight) * 100)
                return (
                  <div key={name} className="space-y-1">
                    <div className="flex items-center justify-between text-xs font-mono tnum">
                      <span className="text-slate-300">{name}</span>
                      <span className={val < 0 ? 'text-rose-300' : 'text-slate-100'}>
                        {isIntercept ? `${val >= 0 ? '+' : ''}${val.toFixed(4)} min` : val.toFixed(4)}
                      </span>
                    </div>
                    <div className="h-1.5 bg-[#0a0c10] rounded-full overflow-hidden">
                      <div
                        className={`h-full rounded-full ${val < 0 ? 'bg-rose-400/80' : 'bg-[#e5a93c]'}`}
                        style={{ width: `${Math.max(val === 0 ? 0 : 2, pctWidth)}%` }}
                      />
                    </div>
                  </div>
                )
              })}
            </div>
          </div>

          {/* Loaded Components */}
          {health?.models && (
            <div className="border-t border-[#1e2430] pt-3 space-y-1.5">
              <div className="text-[11px] text-slate-500">Runtime Model Registry</div>
              <div className="grid grid-cols-2 gap-1.5 font-mono text-[11px]">
                {Object.entries(health.models).map(([k, ok]) => (
                  <div key={k} className="flex items-center gap-1.5 text-slate-300">
                    <span className={`w-1.5 h-1.5 rounded-full ${ok ? 'bg-emerald-400' : 'bg-rose-400'}`} />
                    <span>{k}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Scientific Evaluation Figures */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <FigurePlate
          figNum="FIG 01"
          title="SHAP Top 15 Delay Drivers"
          caption="Mean |SHAP| impact in minutes across the unseen test set."
          url={artifacts.shap_bar}
        />
        <FigurePlate
          figNum="FIG 02"
          title="SHAP Directional Impact"
          caption="Feature value direction vs delay contribution (low temp & dew depression increase delay)."
          url={artifacts.shap_beeswarm}
        />
        <FigurePlate
          figNum="FIG 03"
          title="Actual vs Predicted Delay"
          caption="Stacked Ensemble calibration along the y = x reference line (R² = 0.9618)."
          url={artifacts.actual_vs_predicted}
        />
      </div>

      {/* Balanced Bottom Section: Transparency + Grouped Feature Schema */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 items-start">
        <section className="panel p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white">Methodology &amp; Transparency</h2>
          <dl className="divide-y divide-[#1e2430] text-xs">
            {[
              ['Training Corpus', transparency.training_data],
              ['Temporal Split', transparency.split],
              ['Leakage Audit', transparency.leakage],
              ['Prediction Target', transparency.target],
              ['Weather Signal', transparency.weather_contribution],
            ].map(([k, v]) => (
              <div key={k} className="py-2.5 grid grid-cols-[120px_1fr] gap-3">
                <dt className="font-medium text-slate-400">{k}</dt>
                <dd className="text-slate-300 leading-relaxed">{v || DASH}</dd>
              </div>
            ))}
          </dl>
          {arr(transparency.limitations).length > 0 && (
            <div className="pt-2 border-t border-[#1e2430] space-y-1.5">
              <div className="text-xs font-medium text-slate-300">Disclosed Limitations</div>
              <ul className="space-y-1 text-xs text-slate-400">
                {arr(transparency.limitations).map((l, i) => (
                  <li key={i} className="flex gap-2">
                    <span className="font-mono text-slate-600">·</span>
                    <span>{l}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>

        <section className="panel p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Inference Feature Schema</h2>
            <span className="font-mono text-[11px] text-slate-500">{features.length} exact features</span>
          </div>
          <div className="divide-y divide-[#1e2430]">
            {Object.entries(featureGroups).map(([group, cols]) => (
              <div key={group} className="py-2.5 space-y-1.5">
                <div className="text-[11px] font-medium text-slate-400">
                  {group} <span className="font-mono text-slate-600">({cols.length})</span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {cols.map((c) => (
                    <code
                      key={c}
                      className="font-mono text-[11px] text-slate-300 bg-[#0d1016] border border-[#1e2430] px-1.5 py-0.5 rounded-[3px]"
                    >
                      {c}
                    </code>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  )
}
