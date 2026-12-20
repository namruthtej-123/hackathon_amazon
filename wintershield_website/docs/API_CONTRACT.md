# WinterShield AI — API Contract (v1)

Base URL: `http://localhost:8000` (Vite proxies `/api` → backend). All timestamps are ISO-8601 with `+05:30` (IST). Durations in minutes.

## Provenance values (`provenance` / `source` fields)
`LIVE-CONFIRMED` · `OPEN-METEO FORECAST` · `OPEN-METEO HISTORICAL` · `HISTORICAL DATA` · `MODEL PREDICTION` · `GPS-ESTIMATED` · `TIMETABLE/DATASET ESTIMATE ONLY` · `REPLAY / SIMULATED` · `CACHED` · `UNAVAILABLE`

## Risk values
`SAFE` · `TIGHT` · `HIGH_RISK` · `MISSED` · `UNKNOWN`

---

### GET /api/health
`{status:"ok"|"degraded", models_loaded:bool, datasets:{timetable:bool, stations:bool, history:bool, geometry:bool}, server_time}`

### GET /api/system/status
`{mode:"LIVE", live_railway_feed:false, ocr:{pdf_text:bool, image_ocr:bool}, weather_api:{reachable:bool|null}, counts:{stations, timetable_trains, history_trains, geometry_segments}, db:{journeys, replay_sessions}, version}`

### GET /api/stations?q=del&limit=10
`[{code, name, state, zone, lat, lon}]` (coordinates only from DataMeet; never invented)

### GET /api/trains/samples
```
{ sample_journeys: [{id, label, description, request: JourneyRequest, provenance}],
  scenarios: [{id, name, description, request: JourneyRequest, historical_date, provenance:"REPLAY / SIMULATED"}] }
```

### GET /api/trains/{train_number}
`{train_number, train_name, category, origin:{code,name}, destination:{code,name}, running_days, stops_count, source, history:{runs, first_date, last_date, mean_final_delay_min} | null}` — 404 if unknown.

### GET /api/trains/{train_number}/route
`{train_number, train_name, stops:[RouteStop], geometry:[Segment], provenance}`
- `RouteStop = {seq, code, name, lat|null, lon|null, sched_arr:"HH:MM"|null, sched_dep:"HH:MM"|null, day, distance_km, halt_min}`
- `Segment = {from, to, points:[[lat,lon],...], method:"osm_track"|"great_circle"|"unavailable", provenance:"GPS-ESTIMATED"}`

### GET /api/trains/{train_number}/status
`{train_number, live_available:false, provenance:"TIMETABLE/DATASET ESTIMATE ONLY", message, historical:[{code, runs, mean_arrival_delay_min, median_arrival_delay_min, p90_arrival_delay_min}]}`

### POST /api/weather/segment
Request `{points:[{lat, lon, time}]}` → `{points:[WeatherPoint], attribution:"Weather data by Open-Meteo.com"}`
`WeatherPoint = {lat, lon, time, temperature, humidity, dew_point, pressure, wind_speed, visibility_m, precipitation, weather_code, dew_depression, fog_risk:"LOW"|"MEDIUM"|"HIGH"|"UNKNOWN", source}` (numbers may be null)

### POST /api/predict/station
Request `{train_number, from_station, to_station, departure_time, scheduled_run_min, current_delay_min, prev_1_delay_min=0, prev_2_delay_min=0, seq=1, category?}` → `StopPrediction = {predicted_delay_min, p90_delay_min, sigma_min, predicted_arrival, model_breakdown:{lightgbm, xgboost, causal_gru, ensemble, p90}, weather:WeatherPoint|null, model:{name, version}, predicted_at, degraded:bool, notes:[]}` — 503 if models unavailable.

### JourneyRequest
`{train_a, train_b|null, boarding, interchange|null, destination, journey_date:"YYYY-MM-DD", transfer_min:15}` (station codes)

### POST /api/journeys/assess → JourneyAssessment
```
{ journey_id, created_at, mode:"LIVE"|"REPLAY", request,
  train_a: TrainForecast, train_b: TrainForecast|null,
  connection: Connection,
  weather_summary: {min_visibility_m, max_humidity, min_dew_depression, fog_point_ratio, max_wind_speed, points, source},
  weather_points: [WeatherPoint & {train:"A"|"B", segment:"X->Y", elapsed_min, eta, gps_method, provenance:"GPS-ESTIMATED"}],
  explanation: [string], warnings: [string],
  model: {name:"Stacked Ensemble", version:"wintershield_fog_delay_v1", status} }
```
`TrainForecast = {role:"A"|"B", train_number, train_name, category, start_date, board_code, alight_code, current_index, stops:[StopForecast], geometry:[Segment], provenance}`

`StopForecast = {seq, code, name, lat, lon, in_journey:bool, day, scheduled_arrival|null, scheduled_departure|null, predicted_arrival|null, predicted_departure|null, predicted_delay_min|null, p90_delay_min|null, sigma_min|null, actual_arrival|null, actual_delay_min|null, status:"ACTUAL"|"PREDICTED"|"ORIGIN"|"UNAVAILABLE", provenance, weather:WeatherPoint|null, fog_risk, model_breakdown|null}`

`Connection = {risk, margin_min|null, scheduled_margin_min|null, transfer_min, sigma_a_min, sigma_b_min, combined_sigma_min, miss_probability|null, predicted_arrival_a, predicted_departure_b, scheduled_arrival_a, scheduled_departure_b, formula, thresholds:{tight_prob, high_risk_prob, missed_prob}, inputs:{...provenance of each input}, single_train:bool}`

### POST /api/replay/start `{scenario_id}` / POST /api/replay/step `{session_id, train:"A"|"B"}`
→ `{session_id, step, scenario:{id,name,historical_date}, assessment: JourneyAssessment (mode "REPLAY"), what_changed:{previous_margin_min, new_margin_min, previous_risk, new_risk, advanced_train, station, messages:[string]}|null, finished:{A:bool, B:bool}}`

### POST /api/journeys/alternatives
Request `JourneyRequest` (+ optional `earliest_departure`) → `{alternatives:[Alternative], criteria:[string], message|null}`
`Alternative = {rank, legs:[{train_number, train_name, from, from_name, to, to_name, departure, arrival}], interchange|null, departure, arrival, duration_min, transfer_min|null, margin_min|null, expected_delay_min|null, risk, miss_probability|null, provenance:"TIMETABLE/DATASET ESTIMATE ONLY", score_explanation}`

### GET /api/journeys/history → `[{journey_id, created_at, request, risk, margin_min, mode}]`

### GET /api/models/metrics
`{metrics:[{model, MAE_all, RMSE_all, R2_all, within_10min_pct, within_15min_pct, MAE_high_fog, MAE_no_fog}], ensemble_weights, features:[...], test_window:{start,end}, artifacts:{shap_bar, shap_beeswarm, actual_vs_predicted} (URLs), transparency:{training_data, split, leakage, target, weather_contribution, limitations:[...]}, note:"Test-set metrics, not live accuracy"}`

### GET /api/models/artifacts/{name}  → PNG
### GET /api/models/health → `{status:"loaded"|"unavailable", version, models:{lightgbm, lightgbm_p90, xgboost, causal_gru, ensemble}, feature_count, error|null}`

### POST /api/tickets/upload (multipart, field `files`, 1–5 files; pdf/jpg/jpeg/png; ≤10 MB each)
```
{ ticket_id, status:"extraction_completed"|"extraction_failed"|"ocr_unavailable", document_type, pages, ocr_engine,
  extracted_data:{ pnr_masked, journey_date, booking_status, travel_class, quota,
     legs:[{train_number, train_name, boarding_station_code, boarding_station, destination_station_code, destination_station, scheduled_departure, scheduled_arrival}] },
  proposed_journey: JourneyRequest-like (fields may be null),
  confidence:{field:0..1}, field_status:{field:"extracted"|"uncertain"|"missing"|"conflict"},
  missing_fields:[], warnings:[], requires_confirmation:true }
```
### POST /api/tickets/confirm `{ticket_id, ...JourneyRequest}` → `{valid, errors:[], warnings:[], journey_request}`
### GET /api/tickets/{ticket_id}/status → `{ticket_id, status, created_at}`
