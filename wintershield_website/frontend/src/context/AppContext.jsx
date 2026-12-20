import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { api } from '../services/api'
import demoAssessment from '../assets/demo/demoAssessment.json'

const AppCtx = createContext(null)
const STORAGE_KEY = 'ws_active_assessment_v1'

function loadStored() {
  try {
    const raw = typeof sessionStorage !== 'undefined' ? sessionStorage.getItem(STORAGE_KEY) : null
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

export function AppProvider({ children, initialHealth = 'checking', pollMs = 30000 }) {
  const initial = useMemo(() => loadStored(), [])
  const [assessment, setAssessmentRaw] = useState(() => initial?.assessment || null)
  const [lastRequest, setLastRequest] = useState(() => initial?.assessment?.request || null)
  const [replay, setReplay] = useState(() => initial?.replay || null)
  const [demo, setDemo] = useState(() => Boolean(initial?.demo))
  const [backend, setBackend] = useState(initialHealth)
  const [healthInfo, setHealthInfo] = useState(null)
  const [updatedAt, setUpdatedAt] = useState(() => (initial?.updatedAt ? new Date(initial.updatedAt) : null))
  const [refreshTick, setRefreshTick] = useState(0)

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

  const persist = useCallback((nextAssessment, nextReplay, isDemo, ts) => {
    try {
      if (typeof sessionStorage === 'undefined') return
      if (!nextAssessment) {
        sessionStorage.removeItem(STORAGE_KEY)
      } else {
        sessionStorage.setItem(
          STORAGE_KEY,
          JSON.stringify({ assessment: nextAssessment, replay: nextReplay, demo: isDemo, updatedAt: ts?.toISOString() }),
        )
      }
    } catch {
      // Ignore quota errors
    }
  }, [])

  const setAssessment = useCallback(
    (a, { isDemo = false } = {}) => {
      const now = new Date()
      setAssessmentRaw(a)
      setDemo(isDemo)
      setUpdatedAt(now)
      if (a?.request) setLastRequest(a.request)
      persist(a, null, isDemo, now)
    },
    [persist],
  )

  const setReplayAndPersist = useCallback(
    (nextReplay) => {
      setReplay(nextReplay)
      if (nextReplay?.assessment) {
        persist(nextReplay.assessment, nextReplay, false, new Date())
      }
    },
    [persist],
  )

  const openDemo = useCallback(() => {
    setReplay(null)
    setAssessment(demoAssessment, { isDemo: true })
  }, [setAssessment])

  const clear = useCallback(() => {
    setAssessmentRaw(null)
    setReplay(null)
    setDemo(false)
    persist(null, null, false, null)
  }, [persist])

  const triggerRefresh = useCallback(async () => {
    setRefreshTick((t) => t + 1)
    await checkHealth()
    setUpdatedAt(new Date())
  }, [checkHealth])

  const mode = demo ? 'OFFLINE DEMO' : assessment?.mode === 'REPLAY' ? 'REPLAY' : 'LIVE'

  const value = useMemo(
    () => ({
      assessment,
      setAssessment,
      lastRequest,
      setLastRequest,
      replay,
      setReplay: setReplayAndPersist,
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
      triggerRefresh,
    }),
    [
      assessment,
      setAssessment,
      lastRequest,
      replay,
      setReplayAndPersist,
      demo,
      openDemo,
      clear,
      backend,
      healthInfo,
      checkHealth,
      updatedAt,
      mode,
      refreshTick,
      triggerRefresh,
    ],
  )

  return <AppCtx.Provider value={value}>{children}</AppCtx.Provider>
}

export function useApp() {
  const v = useContext(AppCtx)
  if (!v) throw new Error('useApp must be used inside AppProvider')
  return v
}
