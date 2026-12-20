// Generates the DEMO FIXTURE JourneyAssessment (clearly labelled, not real data)
const fs = require('fs')
const out = process.argv[2]
const D = '2026-01-15'
const iso = (min) => { const base = Date.parse(`${D}T00:00:00+05:30`); const t = new Date(base + min * 60000 + 5.5 * 3600000); return t.toISOString().slice(0, 19) + '+05:30' }
const hm = (min) => { const m = ((min % 1440) + 1440) % 1440; return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(Math.round(m % 60)).padStart(2, '0')}` }
function wp(lat, lon, t, fog, extra = {}) {
  const vis = { HIGH: 180, MEDIUM: 700, LOW: 4500 }[fog]
  const temp = fog === 'HIGH' ? 7.2 : fog === 'MEDIUM' ? 9.1 : 12.4
  const dd = fog === 'HIGH' ? 0.6 : fog === 'MEDIUM' ? 1.8 : 4.9
  return { lat, lon, time: iso(t), temperature: temp, humidity: fog === 'HIGH' ? 97 : fog === 'MEDIUM' ? 90 : 72, dew_point: +(temp - dd).toFixed(1), pressure: 1017, wind_speed: fog === 'HIGH' ? 3.1 : 6.5, visibility_m: vis, precipitation: 0, weather_code: fog === 'HIGH' ? 45 : 3, dew_depression: dd, fog_risk: fog, source: 'DEMO FIXTURE — not real data', ...extra }
}
function train(role, number, name, stops, startMin, cur, boardIdx, alightIdx, delays, sig, fogs) {
  const s = stops.map(([code, nm, lat, lon, off], i) => {
    const sch = startMin + off
    const d = delays[i]
    const actual = i <= cur && i > 0
    return {
      seq: i + 1, code, name: nm, lat, lon, in_journey: i >= boardIdx && i <= alightIdx, day: 1,
      scheduled_arrival: i === 0 ? null : iso(sch), scheduled_departure: i === stops.length - 1 ? null : iso(sch + 2),
      predicted_arrival: i === 0 ? null : iso(sch + d), predicted_departure: i === stops.length - 1 ? null : iso(sch + d + 2),
      predicted_delay_min: i === 0 ? 0 : d, p90_delay_min: i === 0 ? 0 : +(d + 1.28 * sig[i]).toFixed(1), sigma_min: i === 0 ? 0 : sig[i],
      actual_arrival: actual ? iso(sch + d) : null, actual_delay_min: actual ? d : null,
      status: i === 0 ? 'ORIGIN' : actual ? 'ACTUAL' : 'PREDICTED',
      provenance: 'DEMO FIXTURE — not real data', weather: wp(lat, lon, sch + d, fogs[i]), fog_risk: fogs[i],
      model_breakdown: i > cur ? { lightgbm: d - 1, xgboost: d + 1.5, causal_gru: d + 0.4, ensemble: d, p90: +(d + 1.28 * sig[i]).toFixed(1) } : null,
    }
  })
  const geometry = s.slice(1).map((st, i) => ({ from: s[i].code, to: st.code, points: [[s[i].lat, s[i].lon], [(s[i].lat + st.lat) / 2 + 0.03, (s[i].lon + st.lon) / 2], [st.lat, st.lon]], method: 'great_circle', provenance: 'GPS-ESTIMATED' }))
  return { role, train_number: number, train_name: name, category: 'SF', start_date: D, board_code: stops[boardIdx][0], alight_code: stops[alightIdx][0], current_index: cur, stops: s, geometry, provenance: 'DEMO FIXTURE — not real data' }
}
const A = train('A', '12004', 'DEMO SHATABDI (fixture)', [
  ['NDLS', 'New Delhi', 28.6430, 77.2190, 0], ['GZB', 'Ghaziabad', 28.6500, 77.4300, 28], ['ALJN', 'Aligarh Jn', 27.8870, 78.0770, 102],
  ['TDL', 'Tundla Jn', 27.2100, 78.2350, 160], ['ETW', 'Etawah', 26.7840, 79.0230, 215], ['CNB', 'Kanpur Central', 26.4540, 80.3510, 290],
], 6 * 60 + 10, 2, 0, 5, [0, 4, 9, 21, 34, 46], [0, 3, 4, 7, 10, 13], ['LOW', 'MEDIUM', 'MEDIUM', 'HIGH', 'HIGH', 'MEDIUM'])
const B = train('B', '12179', 'DEMO INTERCITY (fixture)', [
  ['CNB', 'Kanpur Central', 26.4540, 80.3510, 0], ['UNN', 'Unnao Jn', 26.5420, 80.4880, 25], ['LKO', 'Lucknow Charbagh', 26.8320, 80.9230, 85],
], 6 * 60 + 10 + 290 + 70, 0, 0, 2, [0, 8, 12], [0, 3, 5], ['MEDIUM', 'MEDIUM', 'LOW'])
const arrA = Date.parse(A.stops[5].predicted_arrival) / 60000
const depB = Date.parse(B.stops[0].predicted_departure) / 60000
const sigB = 4
const margin = Math.round(depB - arrA - 15)
const cs = +Math.sqrt(13 * 13 + sigB * sigB).toFixed(1)
const z = margin / cs
const phi = (x) => 0.5 * (1 + Math.tanh(0.7978845608 * (x + 0.044715 * x ** 3)))
const missP = +(1 - phi(z)).toFixed(3)
const wps = []
for (const T of [A, B]) {
  T.stops.slice(1).forEach((st, i) => {
    const p = T.stops[i]
    for (const f of [0.33, 0.66]) {
      const t = Date.parse(p.predicted_departure) / 60000 + f * (Date.parse(st.predicted_arrival) - Date.parse(p.predicted_departure)) / 60000
      const fog = f < 0.5 ? p.fog_risk : st.fog_risk
      wps.push(wp(+(p.lat + f * (st.lat - p.lat)).toFixed(4), +(p.lon + f * (st.lon - p.lon)).toFixed(4), t - 330 - 0, fog, { time: new Date(t * 60000).toISOString().slice(0, 19) + 'Z', train: T.role, segment: `${p.code}->${st.code}`, elapsed_min: Math.round(t - Date.parse(T.stops[0].scheduled_departure) / 60000), eta: new Date(t * 60000).toISOString(), gps_method: 'great_circle', provenance: 'GPS-ESTIMATED' }))
    }
  })
}
const vs = wps.map((w) => w.visibility_m)
const res = {
  _fixture: 'DEMO FIXTURE — not real data. Generated for offline demonstration only.',
  journey_id: 'demo-fixture-0001', created_at: `${D}T05:40:00+05:30`, mode: 'DEMO',
  request: { train_a: '12004', train_b: '12179', boarding: 'NDLS', interchange: 'CNB', destination: 'LKO', journey_date: D, transfer_min: 15 },
  train_a: A, train_b: B,
  connection: {
    risk: missP >= 0.5 ? 'MISSED' : missP >= 0.3 ? 'HIGH_RISK' : missP >= 0.1 ? 'TIGHT' : 'SAFE',
    margin_min: margin, scheduled_margin_min: 70 - 15, transfer_min: 15, sigma_a_min: 13, sigma_b_min: sigB, combined_sigma_min: cs, miss_probability: missP,
    predicted_arrival_a: A.stops[5].predicted_arrival, predicted_departure_b: B.stops[0].predicted_departure,
    scheduled_arrival_a: A.stops[5].scheduled_arrival, scheduled_departure_b: B.stops[0].scheduled_departure,
    formula: 'margin = (dep_B_pred − arr_A_pred) − transfer; P(miss) = Φ(−margin / √(σA² + σB²))',
    thresholds: { tight_prob: 0.1, high_risk_prob: 0.3, missed_prob: 0.5 },
    inputs: { arrival_a: 'DEMO FIXTURE — not real data', departure_b: 'DEMO FIXTURE — not real data', weather: 'DEMO FIXTURE — not real data' }, single_train: false,
  },
  weather_summary: { min_visibility_m: Math.min(...vs), max_humidity: 97, min_dew_depression: 0.6, fog_point_ratio: +(wps.filter((w) => w.fog_risk === 'HIGH').length / wps.length).toFixed(2), max_wind_speed: 6.5, points: wps.length, source: 'DEMO FIXTURE — not real data' },
  weather_points: wps,
  explanation: [
    'DEMO FIXTURE — illustrative explanation, not real data.',
    'Dense fog (visibility < 200 m) forecast between Tundla and Etawah adds ~25 min to Train A.',
    `Predicted margin at Kanpur Central shrinks from 55 min (scheduled) to ${margin} min.`,
    'Train B departs from origin at Kanpur, so its uncertainty stays low (σ 4 min).',
  ],
  warnings: ['DEMO FIXTURE — not real data. Start the backend for real predictions.'],
  model: { name: 'Stacked Ensemble', version: 'wintershield_fog_delay_v1', status: 'DEMO FIXTURE' },
}
fs.writeFileSync(out, JSON.stringify(res, null, 2))
console.log('margin', margin, 'p', missP, res.connection.risk)
