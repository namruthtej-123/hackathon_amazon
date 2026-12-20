import {
  ResponsiveContainer,
  AreaChart,
  Area,
  LineChart,
  Line,
  BarChart,
  Bar,
  ComposedChart,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  Cell,
  ReferenceLine,
} from 'recharts'
import ProvenanceBadge from '../ProvenanceBadge'
import { arr, DASH, fogColor, isNum, num, pct, vis } from '../../utils/format'

const TOOLTIP_STYLE = {
  backgroundColor: '#ffffff',
  border: '1px solid #cbd5e1',
  borderRadius: '8px',
  fontSize: '12px',
  color: '#0f172a',
  boxShadow: '0 8px 20px rgba(15, 23, 42, 0.08)',
}

const FOG_SCORE = { LOW: 1, MEDIUM: 2, HIGH: 3, UNKNOWN: 0 }

function ChartPanel({ title, subtitle, children }) {
  return (
    <div className="panel-recessed p-4 space-y-2.5">
      <div>
        <h3 className="text-xs sm:text-sm font-semibold text-slate-900">{title}</h3>
        {subtitle && <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>}
      </div>
      <div className="h-52 w-full">{children}</div>
    </div>
  )
}

export default function WeatherDelayAnalytics({ assessment, embedded = false }) {
  if (!assessment) return null
  const ws = assessment.weather_summary || {}
  const allStopsA = arr(assessment.train_a?.stops)
  const allStopsB = arr(assessment.train_b?.stops)
  const stopsA = allStopsA.some((s) => s.in_journey) ? allStopsA.filter((s) => s.in_journey) : allStopsA
  const stopsB = allStopsB.some((s) => s.in_journey) ? allStopsB.filter((s) => s.in_journey) : allStopsB
  const wps = arr(assessment.weather_points)

  const alightA =
    stopsA.find((s) => s.code === assessment.train_a?.alight_code) ||
    stopsA[stopsA.length - 1]
  const interchangeDelay = alightA?.predicted_delay_min ?? alightA?.actual_delay_min ?? null

  const stopDataA = stopsA.map((s) => ({
    station: s.code,
    name: s.name,
    visibility_m: s.weather?.visibility_m ?? null,
    fog_risk: s.fog_risk || s.weather?.fog_risk || 'UNKNOWN',
    fog_score: FOG_SCORE[s.fog_risk || s.weather?.fog_risk || 'UNKNOWN'] ?? 0,
    delay: s.actual_delay_min ?? s.predicted_delay_min ?? null,
    p90: s.p90_delay_min ?? s.predicted_delay_min ?? null,
    humidity: s.weather?.humidity ?? null,
    dew_depression: s.weather?.dew_depression ?? null,
  }))

  const corridorWeather =
    wps.length > 0
      ? wps.map((p, i) => ({
          label: `${p.train || 'A'}:${p.elapsed_min ?? i * 20}m`,
          segment: p.segment || DASH,
          visibility_m: p.visibility_m ?? null,
          fog_risk: p.fog_risk || 'UNKNOWN',
          fog_score: FOG_SCORE[p.fog_risk || 'UNKNOWN'] ?? 0,
        }))
      : stopDataA.map((s) => ({
          label: s.station,
          segment: s.name,
          visibility_m: s.visibility_m,
          fog_risk: s.fog_risk,
          fog_score: s.fog_score,
        }))

  const maxStops = Math.max(stopsA.length, stopsB.length)
  const compareData = Array.from({ length: maxStops }, (_, i) => ({
    step: `Leg ${i + 1}`,
    trainA: stopsA[i] ? (stopsA[i].actual_delay_min ?? stopsA[i].predicted_delay_min ?? null) : null,
    trainB: stopsB[i] ? (stopsB[i].actual_delay_min ?? stopsB[i].predicted_delay_min ?? null) : null,
    labelA: stopsA[i]?.code || '',
    labelB: stopsB[i]?.code || '',
  }))

  const kpis = [
    { label: 'Min Visibility', value: vis(ws.min_visibility_m), accent: 'text-[#0066cc]' },
    { label: 'Max Humidity', value: num(ws.max_humidity, 0, '%'), accent: 'text-slate-900' },
    { label: 'Min Dew Depression', value: num(ws.min_dew_depression, 1, '°C'), accent: 'text-slate-900' },
    { label: 'Fog-Point Ratio', value: pct(ws.fog_point_ratio, 0), accent: 'text-amber-700' },
    { label: 'Max Wind Speed', value: num(ws.max_wind_speed, 1, ' km/h'), accent: 'text-slate-900' },
    {
      label: 'Pred Delay @ Interchange',
      value: isNum(interchangeDelay) ? `${interchangeDelay >= 0 ? '+' : ''}${Math.round(interchangeDelay)} min` : DASH,
      accent: 'text-orange-700',
    },
  ]

  const content = (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="text-xs text-slate-600">
          20-minute corridor weather forecast &amp; station-by-station delay trajectory
        </div>
        <div className="flex items-center gap-2">
          <ProvenanceBadge source={ws.source || 'OPEN-METEO FORECAST'} />
          <span className="text-[11px] text-slate-500">Weather by Open-Meteo.com</span>
        </div>
      </div>

      {/* 6-column KPI strip */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 divide-y sm:divide-y-0 sm:divide-x divide-slate-200 border border-slate-200 rounded-xl bg-slate-50">
        {kpis.map((k) => (
          <div key={k.label} className="px-3.5 py-3">
            <div className="text-[11px] text-slate-500 truncate">{k.label}</div>
            <div className={`font-mono text-base font-semibold mt-0.5 tnum ${k.accent}`}>{k.value}</div>
          </div>
        ))}
      </div>

      {/* 6 Recharts Panels */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <ChartPanel title="1. Visibility Along Corridor" subtitle="Forecast visibility in meters at 20-minute route intervals.">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={corridorWeather}>
              <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
              <XAxis dataKey="label" tick={{ fill: '#64748b', fontSize: 10 }} minTickGap={22} />
              <YAxis tick={{ fill: '#64748b', fontSize: 10 }} />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <ReferenceLine
                y={1000}
                ifOverflow="extendDomain"
                stroke="#d97706"
                strokeDasharray="3 3"
                label={{ value: 'Fog 1000m', position: 'insideTopRight', fill: '#b45309', fontSize: 10 }}
              />
              <ReferenceLine
                y={200}
                ifOverflow="extendDomain"
                stroke="#e11d48"
                strokeDasharray="4 4"
                label={{ value: 'Dense Fog 200m', position: 'insideTopRight', fill: '#be123c', fontSize: 10 }}
              />
              <Area type="monotone" dataKey="visibility_m" name="Visibility (m)" stroke="#0066cc" fill="#0066cc" fillOpacity={0.12} connectNulls />
            </AreaChart>
          </ResponsiveContainer>
        </ChartPanel>

        <ChartPanel title="2. Fog Risk Severity Along Route" subtitle="1 = Low · 2 = Medium · 3 = High fog risk along estimated track points.">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={corridorWeather}>
              <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
              <XAxis dataKey="label" tick={{ fill: '#64748b', fontSize: 10 }} minTickGap={22} />
              <YAxis domain={[0, 3]} ticks={[0, 1, 2, 3]} tick={{ fill: '#64748b', fontSize: 10 }} />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Bar dataKey="fog_score" name="Fog Severity" radius={[3, 3, 0, 0]}>
                {corridorWeather.map((d, i) => (
                  <Cell key={i} fill={fogColor(d.fog_risk)} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartPanel>

        <ChartPanel title="3. Predicted Cumulative Delay (Train A)" subtitle="Projected minutes of delay accumulating across each stop.">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={stopDataA}>
              <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
              <XAxis dataKey="station" tick={{ fill: '#64748b', fontSize: 10 }} />
              <YAxis tick={{ fill: '#64748b', fontSize: 10 }} />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Line type="monotone" dataKey="delay" name="Pred Delay (min)" stroke="#d97706" strokeWidth={2.5} dot={{ r: 3 }} connectNulls />
            </LineChart>
          </ResponsiveContainer>
        </ChartPanel>

        <ChartPanel title="4. Delay Uncertainty Band (Expected vs P90)" subtitle="Compares expected delay against the 90th-percentile worst-case delay.">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={stopDataA}>
              <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
              <XAxis dataKey="station" tick={{ fill: '#64748b', fontSize: 10 }} />
              <YAxis tick={{ fill: '#64748b', fontSize: 10 }} />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Area type="monotone" dataKey="p90" name="P90 Worst-Case (min)" stroke="#ea580c" fill="#ea580c" fillOpacity={0.12} connectNulls />
              <Area type="monotone" dataKey="delay" name="Ensemble Mean (min)" stroke="#0066cc" fill="#0066cc" fillOpacity={0.14} connectNulls />
            </AreaChart>
          </ResponsiveContainer>
        </ChartPanel>

        <ChartPanel title="5. Weather Drivers vs Predicted Delay" subtitle="Relative humidity (%) plotted against projected arrival delay (min).">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={stopDataA}>
              <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
              <XAxis dataKey="station" tick={{ fill: '#64748b', fontSize: 10 }} />
              <YAxis yAxisId="left" tick={{ fill: '#64748b', fontSize: 10 }} />
              <YAxis yAxisId="right" orientation="right" tick={{ fill: '#64748b', fontSize: 10 }} />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar yAxisId="left" dataKey="humidity" name="Humidity (%)" fill="#0066cc" fillOpacity={0.28} radius={[3, 3, 0, 0]} />
              <Line yAxisId="right" type="monotone" dataKey="delay" name="Pred Delay (min)" stroke="#d97706" strokeWidth={2.5} dot={{ r: 3 }} connectNulls />
            </ComposedChart>
          </ResponsiveContainer>
        </ChartPanel>

        <ChartPanel title="6. Train A vs Train B Delay Comparison" subtitle="Side-by-side delay progression for your incoming and connecting trains.">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={compareData}>
              <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
              <XAxis dataKey="step" tick={{ fill: '#64748b', fontSize: 10 }} />
              <YAxis tick={{ fill: '#64748b', fontSize: 10 }} />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar dataKey="trainA" name={`Train A (${assessment.train_a?.train_number || 'A'})`} fill="#0066cc" radius={[3, 3, 0, 0]} />
              {stopsB.length > 0 && (
                <Bar dataKey="trainB" name={`Train B (${assessment.train_b?.train_number || 'B'})`} fill="#059669" radius={[3, 3, 0, 0]} />
              )}
            </BarChart>
          </ResponsiveContainer>
        </ChartPanel>
      </div>
    </div>
  )

  if (embedded) return content
  return <section className="panel p-5">{content}</section>
}
