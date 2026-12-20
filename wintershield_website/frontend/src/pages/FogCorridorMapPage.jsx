import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { MapContainer, TileLayer, Polyline, CircleMarker, Circle, Popup, Tooltip, ZoomControl, useMap } from 'react-leaflet'
import { Compass, FlaskConical, MapPin, PanelLeftClose, PanelLeftOpen } from 'lucide-react'
import { useApp } from '../context/AppContext'
import ProvenanceBadge from '../components/ProvenanceBadge'
import RiskBadge from '../components/RiskBadge'
import { arr, DASH, fogColor, hhmm, isNum, num, pct, signed, vis } from '../utils/format'

function FitBounds({ coords }) {
  const map = useMap()
  useEffect(() => {
    if (coords.length >= 2) {
      map.fitBounds(coords, { padding: [50, 50], maxZoom: 9 })
    } else if (coords.length === 1) {
      map.setView(coords[0], 8)
    }
  }, [coords, map])
  return null
}

function segmentPolylines(train) {
  const segs = arr(train?.geometry)
  const lines = []
  for (const s of segs) {
    const pts = arr(s?.points).filter((p) => Array.isArray(p) && isNum(p[0]) && isNum(p[1]))
    if (pts.length >= 2) lines.push({ from: s.from, to: s.to, method: s.method, pts })
  }
  if (lines.length > 0) return lines
  const stops = arr(train?.stops).filter((s) => isNum(s?.lat) && isNum(s?.lon))
  if (stops.length >= 2) {
    return [
      {
        from: stops[0].code,
        to: stops[stops.length - 1].code,
        method: 'great_circle',
        pts: stops.map((s) => [s.lat, s.lon]),
      },
    ]
  }
  return []
}

function currentTrainMarker(train) {
  const stops = arr(train?.stops).filter((s) => isNum(s?.lat) && isNum(s?.lon))
  if (stops.length === 0) return null
  const idx = typeof train?.current_index === 'number' ? Math.min(Math.max(train.current_index, 0), stops.length - 1) : 0
  return stops[idx]
}

export default function FogCorridorMapPage() {
  const { assessment, backend, openDemo } = useApp()
  const [railOpen, setRailOpen] = useState(() => (typeof window !== 'undefined' ? window.innerWidth >= 768 : true))
  const [layers, setLayers] = useState({
    trainA: true,
    trainB: true,
    weatherPoints: true,
    fogZones: true,
  })

  const trainA = assessment?.train_a
  const trainB = assessment?.train_b
  const conn = assessment?.connection || {}
  const ws = assessment?.weather_summary || {}
  const interchangeCode = assessment?.request?.interchange
  const weatherPoints = arr(assessment?.weather_points).filter((w) => isNum(w?.lat) && isNum(w?.lon))

  const linesA = useMemo(() => segmentPolylines(trainA), [trainA])
  const linesB = useMemo(() => segmentPolylines(trainB), [trainB])

  const stopsA = useMemo(() => arr(trainA?.stops).filter((s) => isNum(s?.lat) && isNum(s?.lon)), [trainA])
  const stopsB = useMemo(() => arr(trainB?.stops).filter((s) => isNum(s?.lat) && isNum(s?.lon)), [trainB])

  const allCoords = useMemo(() => {
    const pts = []
    stopsA.forEach((s) => pts.push([s.lat, s.lon]))
    stopsB.forEach((s) => pts.push([s.lat, s.lon]))
    return pts
  }, [stopsA, stopsB])

  const curA = useMemo(() => currentTrainMarker(trainA), [trainA])
  const curB = useMemo(() => currentTrainMarker(trainB), [trainB])
  const fogPoints = useMemo(
    () => weatherPoints.filter((w) => w.fog_risk === 'HIGH' || w.fog_risk === 'MEDIUM'),
    [weatherPoints],
  )

  if (!assessment) {
    return (
      <div className="h-[calc(100vh-56px)] flex items-center justify-center p-6">
        <div className="panel p-8 text-center space-y-4 max-w-md w-full">
          <MapPin className="w-7 h-7 text-[#e5a93c] mx-auto" />
          <h1 className="text-base font-semibold text-white">No Active Corridor Loaded</h1>
          <p className="text-xs text-slate-400 leading-relaxed">
            Assess a journey or start a replay scenario on Journey Command to plot the railway corridor, 20-minute weather telemetry, and estimated train positions.
          </p>
          <div className="flex flex-wrap items-center justify-center gap-2.5 pt-2">
            <Link to="/" className="btn btn-primary text-xs">
              <Compass className="w-3.5 h-3.5" />
              Open Journey Command
            </Link>
            {backend === 'offline' && (
              <button type="button" onClick={openDemo} className="btn btn-ghost text-xs">
                <FlaskConical className="w-3.5 h-3.5" />
                Open Offline Demo
              </button>
            )}
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="relative h-[calc(100vh-56px)] w-full overflow-hidden">
      {/* Full-Bleed Map Canvas */}
      <MapContainer
        center={[25.5, 80.5]}
        zoom={6}
        zoomControl={false}
        className="h-full w-full z-0"
      >
        <TileLayer
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
          attribution="&copy; OpenStreetMap contributors · Weather: Open-Meteo.com"
          className="ws-dark-tiles"
        />
        <ZoomControl position="bottomright" />
        <FitBounds coords={allCoords} />

        {/* Fog Zones */}
        {layers.fogZones &&
          fogPoints.map((w, i) => (
            <Circle
              key={`fog-${i}`}
              center={[w.lat, w.lon]}
              radius={w.fog_risk === 'HIGH' ? 22000 : 14000}
              pathOptions={{
                color: fogColor(w.fog_risk),
                fillColor: fogColor(w.fog_risk),
                fillOpacity: w.fog_risk === 'HIGH' ? 0.22 : 0.12,
                weight: 1,
                opacity: 0.5,
              }}
            />
          ))}

        {/* Train A Route */}
        {layers.trainA &&
          linesA.map((seg, i) => (
            <Polyline
              key={`la-${i}`}
              positions={seg.pts}
              pathOptions={{
                color: '#38bdf8',
                weight: 3,
                opacity: 0.9,
                dashArray: seg.method === 'great_circle' ? '5 6' : undefined,
              }}
            />
          ))}

        {/* Train B Route */}
        {layers.trainB &&
          linesB.map((seg, i) => (
            <Polyline
              key={`lb-${i}`}
              positions={seg.pts}
              pathOptions={{
                color: '#34d399',
                weight: 3,
                opacity: 0.9,
                dashArray: seg.method === 'great_circle' ? '5 6' : undefined,
              }}
            />
          ))}

        {/* 20-Min Weather Points */}
        {layers.weatherPoints &&
          weatherPoints.map((w, i) => (
            <CircleMarker
              key={`wx-${i}`}
              center={[w.lat, w.lon]}
              radius={4}
              pathOptions={{
                color: '#0a0c10',
                weight: 1,
                fillColor: fogColor(w.fog_risk),
                fillOpacity: 0.92,
              }}
            >
              <Popup>
                <div className="text-xs space-y-1 min-w-[180px]">
                  <div className="font-mono font-semibold text-white">
                    Train {w.train || 'A'} · {w.segment || DASH}
                  </div>
                  <div className="text-[11px] text-slate-400 font-mono">
                    ETA {hhmm(w.eta || w.time)} · Fog: <strong className="text-white">{w.fog_risk}</strong>
                  </div>
                  <div className="grid grid-cols-2 gap-x-3 gap-y-0.5 pt-1 text-[11px] font-mono text-slate-300">
                    <span>Temp: {num(w.temperature, 1, '°C')}</span>
                    <span>RH: {num(w.humidity, 0, '%')}</span>
                    <span>Dew: {num(w.dew_point, 1, '°C')}</span>
                    <span>Wind: {num(w.wind_speed, 1, ' km/h')}</span>
                    <span className="col-span-2">Visibility: {vis(w.visibility_m)}</span>
                  </div>
                  <div className="text-[10px] text-slate-500 pt-1 border-t border-slate-800">
                    {w.source} · GPS-ESTIMATED
                  </div>
                </div>
              </Popup>
            </CircleMarker>
          ))}

        {/* Station Markers */}
        {layers.trainA &&
          stopsA.map((s) => {
            const isX = s.code === interchangeCode
            return (
              <CircleMarker
                key={`sa-${s.seq}-${s.code}`}
                center={[s.lat, s.lon]}
                radius={isX ? 7 : 4.5}
                pathOptions={{
                  color: isX ? '#e5a93c' : '#38bdf8',
                  weight: isX ? 2.5 : 1.5,
                  fillColor: isX ? '#e5a93c' : '#0a0c10',
                  fillOpacity: 1,
                }}
              >
                {isX && (
                  <Tooltip direction="top" offset={[0, -8]} opacity={0.95} permanent>
                    <span className="font-mono text-[11px] font-semibold">
                      {s.code} · Interchange
                    </span>
                  </Tooltip>
                )}
                <Popup>
                  <div className="text-xs space-y-1">
                    <div className="font-semibold text-white">
                      {s.name} <span className="font-mono text-sky-300">({s.code})</span>
                    </div>
                    <div className="font-mono text-[11px] text-slate-300">
                      Train A · Sched {hhmm(s.scheduled_arrival)} · Pred {hhmm(s.predicted_arrival)}
                    </div>
                    <div className="font-mono text-[11px] text-amber-300">
                      Delay: {isNum(s.predicted_delay_min) ? signed(s.predicted_delay_min) : DASH}
                    </div>
                  </div>
                </Popup>
              </CircleMarker>
            )
          })}

        {layers.trainB &&
          stopsB.map((s) => {
            if (s.code === interchangeCode) return null
            return (
              <CircleMarker
                key={`sb-${s.seq}-${s.code}`}
                center={[s.lat, s.lon]}
                radius={4.5}
                pathOptions={{
                  color: '#34d399',
                  weight: 1.5,
                  fillColor: '#0a0c10',
                  fillOpacity: 1,
                }}
              >
                <Popup>
                  <div className="text-xs space-y-1">
                    <div className="font-semibold text-white">
                      {s.name} <span className="font-mono text-emerald-300">({s.code})</span>
                    </div>
                    <div className="font-mono text-[11px] text-slate-300">
                      Train B · Sched {hhmm(s.scheduled_departure)} · Pred {hhmm(s.predicted_departure)}
                    </div>
                    <div className="font-mono text-[11px] text-amber-300">
                      Delay: {isNum(s.predicted_delay_min) ? signed(s.predicted_delay_min) : DASH}
                    </div>
                  </div>
                </Popup>
              </CircleMarker>
            )
          })}

        {/* Current Estimated Train Positions */}
        {layers.trainA && curA && (
          <CircleMarker
            center={[curA.lat, curA.lon]}
            radius={8}
            pathOptions={{ color: '#ffffff', weight: 2, fillColor: '#38bdf8', fillOpacity: 0.95 }}
          />
        )}
        {layers.trainB && curB && (
          <CircleMarker
            center={[curB.lat, curB.lon]}
            radius={8}
            pathOptions={{ color: '#ffffff', weight: 2, fillColor: '#34d399', fillOpacity: 0.95 }}
          />
        )}
      </MapContainer>

      {/* Floating Toggle Button when Rail Collapsed */}
      {!railOpen && (
        <button
          type="button"
          onClick={() => setRailOpen(true)}
          className="absolute top-4 left-4 z-[500] btn btn-ghost bg-[#10131a]/95 text-xs shadow-lg"
        >
          <PanelLeftOpen className="w-3.5 h-3.5" />
          Corridor Telemetry
        </button>
      )}

      {/* Floating Left Telemetry Rail */}
      {railOpen && (
        <aside className="absolute top-4 left-4 bottom-4 z-[500] w-[310px] max-w-[calc(100vw-2rem)] panel bg-[#10131a]/95 backdrop-blur-md flex flex-col overflow-hidden shadow-2xl">
          <div className="px-4 py-3 border-b border-[#1e2430] flex items-center justify-between">
            <div>
              <h1 className="text-xs font-semibold text-white">Fog Corridor Telemetry</h1>
              <div className="text-[11px] font-mono text-slate-400 mt-0.5">
                {trainA?.train_number} {trainB ? `→ ${trainB.train_number}` : ''} · {interchangeCode || assessment.request?.destination}
              </div>
            </div>
            <button
              type="button"
              onClick={() => setRailOpen(false)}
              aria-label="Collapse telemetry panel"
              className="p-1 rounded text-slate-400 hover:text-white hover:bg-[#161b26]"
            >
              <PanelLeftClose className="w-4 h-4" />
            </button>
          </div>

          <div className="flex-1 overflow-y-auto divide-y divide-[#1e2430]">
            {/* Connection Status */}
            <div className="p-4 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-[11px] text-slate-400">Connection Verdict</span>
                <RiskBadge risk={conn.risk} size="sm" dark />
              </div>
              <div className="grid grid-cols-2 gap-2 font-mono text-xs tnum">
                <div className="panel-recessed px-2.5 py-2">
                  <div className="text-[10px] text-slate-500 font-sans">Margin</div>
                  <div className="text-slate-100 font-semibold mt-0.5">
                    {isNum(conn.margin_min) ? `${signed(conn.margin_min)} min` : DASH}
                  </div>
                </div>
                <div className="panel-recessed px-2.5 py-2">
                  <div className="text-[10px] text-slate-500 font-sans">Fog Points</div>
                  <div className="text-[#e5a93c] font-semibold mt-0.5">
                    {pct(ws.fog_point_ratio, 0)}
                  </div>
                </div>
              </div>
            </div>

            {/* Layer Toggles */}
            <div className="p-4 space-y-2">
              <div className="text-[11px] font-medium text-slate-300">Map Layers</div>
              {[
                ['trainA', `Train A (${trainA?.train_number || 'A'})`, 'bg-sky-400'],
                ['trainB', trainB ? `Train B (${trainB.train_number})` : 'Train B (None)', 'bg-emerald-400'],
                ['weatherPoints', `20-Min Weather (${weatherPoints.length})`, 'bg-[#e5a93c]'],
                ['fogZones', `Fog Zones (${fogPoints.length})`, 'bg-orange-400'],
              ].map(([key, label, swatch]) => (
                <label
                  key={key}
                  className="flex items-center justify-between gap-2 py-1 text-xs text-slate-300 cursor-pointer hover:text-white"
                >
                  <span className="flex items-center gap-2 truncate">
                    <span className={`w-2 h-2 rounded-full shrink-0 ${swatch}`} />
                    <span className="truncate">{label}</span>
                  </span>
                  <input
                    type="checkbox"
                    checked={layers[key]}
                    onChange={(e) => setLayers((prev) => ({ ...prev, [key]: e.target.checked }))}
                    className="accent-[#e5a93c] rounded"
                  />
                </label>
              ))}
            </div>

            {/* Legend */}
            <div className="p-4 space-y-2 text-[11px] text-slate-400">
              <div className="font-medium text-slate-300">Severity &amp; Markers</div>
              <div className="grid grid-cols-2 gap-1.5 font-mono text-[10.5px]">
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-rose-500" /> HIGH Fog</span>
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-amber-400" /> MEDIUM Fog</span>
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-emerald-400" /> LOW Fog</span>
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-[#e5a93c] ring-1 ring-white/50" /> Interchange</span>
              </div>
              <p className="text-[11px] text-slate-500 pt-1 leading-relaxed">
                Solid lines indicate OSM track-routed geometry; dashed lines indicate great-circle fallback. Click any station or weather point for telemetry.
              </p>
            </div>
          </div>

          <div className="px-4 py-2.5 border-t border-[#1e2430] bg-[#0d1016] flex flex-wrap items-center justify-between gap-1.5">
            <ProvenanceBadge source="GPS-ESTIMATED" dark />
            <span className="text-[10px] font-mono text-slate-500">Not live GPS</span>
          </div>
        </aside>
      )}
    </div>
  )
}
