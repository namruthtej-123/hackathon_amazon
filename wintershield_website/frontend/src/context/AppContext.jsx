import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { api, errorMessage } from '../services/api'
import demoAssessment from '../assets/demo/demoAssessment.json'

const AppCtx = createContext(null)
const LEGACY_STORAGE_KEY = 'ws_active_assessment_v1'
const THEME_STORAGE_KEY = 'ws_theme_v1'

function getInitialTheme() {
  try {
    if (typeof localStorage !== 'undefined') {
      const saved = localStorage.getItem(THEME_STORAGE_KEY)
      if (saved === 'light' || saved === 'dark') return saved
    }
    if (typeof window !== 'undefined' && typeof window.matchMedia === 'function') {
      return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
    }
  } catch {
    // Ignore storage/matchMedia errors
  }
  return 'light'
}

export function AppProvider({ children, initialHealth = 'checking', pollMs = 30000 }) {
  // Always start a new session with a clean journey state — never restore a previous passenger's journey.
  const [assessment, setAssessmentRaw] = useState(null)
  const [lastRequest, setLastRequest] = useState(null)
  const [replay, setReplayRaw] = useState(null)
  const [demo, setDemo] = useState(false)
  const [backend, setBackend] = useState(initialHealth)
  const [healthInfo, setHealthInfo] = useState(null)
  const [updatedAt, setUpdatedAt] = useState(null)
  const [refreshTick, setRefreshTick] = useState(0)
  const [refreshing, setRefreshing] = useState(false)
  const [refreshError, setRefreshError] = useState(null)
  const [theme, setTheme] = useState(getInitialTheme)

  const toggleTheme = useCallback(() => {
    setTheme((prev) => {
      const next = prev === 'dark' ? 'light' : 'dark'
      try {
        if (typeof localStorage !== 'undefined') localStorage.setItem(THEME_STORAGE_KEY, next)
      } catch {
        // Ignore storage errors
      }
      return next
    })
  }, [])

  useEffect(() => {
    if (typeof document !== 'undefined') {
      document.documentElement.classList.toggle('dark', theme === 'dark')
      document.documentElement.dataset.theme = theme
    }
  }, [theme])

  const refreshingRef = useRef(false)

  // Clear any legacy persisted journey key so old data never reappears
  useEffect(() => {
    try {
      if (typeof sessionStorage !== 'undefined') sessionStorage.removeItem(LEGACY_STORAGE_KEY)
      if (typeof localStorage !== 'undefined') localStorage.removeItem(LEGACY_STORAGE_KEY)
    } catch {
      // Ignore storage access errors
    }
  }, [])

  const checkHealth = useCallback(async () => {
    try {
      const h = await api.health()
      setHealthInfo(h)
      setBackend(h?.status === 'ok' ? 'online' : 'degraded')
      return true
    } catch {
      setBackend('offline')
      return false
    }
  }, [])

  useEffect(() => {
    if (!pollMs) return undefined
    checkHealth()
    const id = setInterval(checkHealth, pollMs)
    return () => clearInterval(id)
  }, [checkHealth, pollMs])

  const setAssessment = useCallback((a, { isDemo = false } = {}) => {
    const now = new Date()
    setAssessmentRaw(a)
    setDemo(isDemo)
    setUpdatedAt(a ? now : null)
    setRefreshError(null)
    if (a?.request) setLastRequest(a.request)
  }, [])

  const setReplay = useCallback((nextReplay) => {
    setReplayRaw(nextReplay)
    setRefreshError(null)
  }, [])

  const openDemo = useCallback(() => {
    setReplayRaw(null)
    setAssessment(demoAssessment, { isDemo: true })
  }, [setAssessment])

  const clear = useCallback(() => {
    setAssessmentRaw(null)
    setLastRequest(null)
    setReplayRaw(null)
    setDemo(false)
    setUpdatedAt(null)
    setRefreshError(null)
  }, [])

  const clearRefreshError = useCallback(() => setRefreshError(null), [])

  const triggerRefresh = useCallback(async () => {
    if (refreshingRef.current) return { ok: false, skipped: true }
    refreshingRef.current = true
    setRefreshing(true)
    setRefreshError(null)

    try {
      const healthy = await checkHealth()
      if (!healthy) {
        setRefreshError('Unable to refresh right now — the prediction service is offline.')
        return { ok: false }
      }

      // If a live passenger journey is active, re-fetch fresh predictions & weather from the backend
      if (assessment && !demo && assessment.mode !== 'REPLAY' && assessment.request) {
        const fresh = await api.assess(assessment.request)
        setAssessmentRaw(fresh)
        setUpdatedAt(new Date())
      } else {
        setUpdatedAt(new Date())
      }

      setRefreshTick((t) => t + 1)
      return { ok: true }
    } catch (err) {
      setRefreshError(`Refresh failed: ${errorMessage(err)}`)
      return { ok: false }
    } finally {
      refreshingRef.current = false
      setRefreshing(false)
    }
  }, [assessment, demo, checkHealth])

  const mode = demo ? 'OFFLINE DEMO' : assessment?.mode === 'REPLAY' ? 'REPLAY' : 'LIVE'

  const value = useMemo(
    () => ({
      assessment,
      setAssessment,
      lastRequest,
      setLastRequest,
      replay,
      setReplay,
      demo,
      openDemo,
      clear,
      backend,
      healthInfo,
      checkHealth,
      updatedAt,
      setUpdatedAt,
      mode,
      refreshTick,
      refreshing,
      refreshError,
      clearRefreshError,
      triggerRefresh,
      theme,
      toggleTheme,
    }),
    [
      assessment,
      setAssessment,
      lastRequest,
      replay,
      setReplay,
      demo,
      openDemo,
      clear,
      backend,
      healthInfo,
      checkHealth,
      updatedAt,
      mode,
      refreshTick,
      refreshing,
      refreshError,
      clearRefreshError,
      triggerRefresh,
      theme,
      toggleTheme,
    ],
  )

  return <AppCtx.Provider value={value}>{children}</AppCtx.Provider>
}

export function useApp() {
  const v = useContext(AppCtx)
  if (!v) throw new Error('useApp must be used inside AppProvider')
  return v
}
