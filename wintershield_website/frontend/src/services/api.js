import axios from 'axios'

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')
const http = axios.create({ baseURL: `${API_BASE}/api`, timeout: 60000 })

export function errorMessage(err) {
  const d = err?.response?.data
  if (d) {
    if (typeof d.detail === 'string') return d.detail
    if (Array.isArray(d.detail)) return d.detail.map((x) => x.msg || JSON.stringify(x)).join('; ')
    if (typeof d.message === 'string') return d.message
  }
  if (err?.code === 'ECONNABORTED') return 'Request timed out.'
  if (!err?.response) return 'Backend unreachable. Please verify the API server is running.'
  return err?.message || 'Unexpected error'
}

const get = (url, config) => http.get(url, config).then((r) => r.data)
const post = (url, body, config) => http.post(url, body, config).then((r) => r.data)

export const api = {
  health: () => get('/health', { timeout: 5000 }),
  systemStatus: () => get('/system/status'),
  coverage: () => get('/system/coverage'),
  stations: (q, limit = 10) => get('/stations', { params: { q, limit } }),
  samples: () => get('/trains/samples'),
  train: (n) => get(`/trains/${encodeURIComponent(n)}`),
  trainRoute: (n) => get(`/trains/${encodeURIComponent(n)}/route`),
  discover: (req) => post('/journeys/discover', req),
  assess: (req) => post('/journeys/assess', req),
  alternatives: (req) => post('/journeys/alternatives', req),
  history: () => get('/journeys/history'),
  replayStart: (scenario_id) => post('/replay/start', { scenario_id }),
  replayStep: (session_id, train) => post('/replay/step', { session_id, train }),
  modelMetrics: () => get('/models/metrics'),
  modelHealth: () => get('/models/health'),
  uploadTickets: (files, onUploadProgress) => {
    const fd = new FormData()
    files.forEach((f) => fd.append('files', f))
    return post('/tickets/upload', fd, { onUploadProgress, timeout: 180000 })
  },
  confirmTicket: (body) => post('/tickets/confirm', body),
}

/** Resolve artifact URL (backend may return relative /api/... paths). */
export function artifactUrl(u) {
  if (!u) return null
  if (/^https?:\/\//.test(u)) return u
  if (u.startsWith('/')) return `${API_BASE}${u}`
  return `${API_BASE}/api/models/artifacts/${u}`
}
