import { useEffect, useState } from 'react'
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom'
import { AnimatePresence } from 'framer-motion'
import ErrorBoundary from './components/ErrorBoundary'
import { AppProvider, useApp } from './context/AppContext'
import Header from './components/Header'
import OfflineBanner from './components/OfflineBanner'
import IntroAnimation, { INTRO_STORAGE_KEY } from './components/IntroAnimation'
import JourneyCommandPage from './pages/JourneyCommandPage'
import FogCorridorMapPage from './pages/FogCorridorMapPage'
import ModelIntelligencePage from './pages/ModelIntelligencePage'
import AboutPage from './pages/AboutPage'

function shouldShowIntroInitially() {
  try {
    if (typeof window === 'undefined' || typeof sessionStorage === 'undefined') return false
    // Skip auto-intro in jsdom / automated unit tests
    if (typeof navigator !== 'undefined' && /jsdom/i.test(navigator.userAgent || '')) return false
    return !sessionStorage.getItem(INTRO_STORAGE_KEY)
  } catch {
    return false
  }
}

function AppShell() {
  const { pathname } = useLocation()
  const { theme } = useApp()
  const isMap = pathname === '/map'
  const isOps = pathname === '/map' || pathname === '/models'
  const isDark = isOps || theme === 'dark'
  const [showIntro, setShowIntro] = useState(shouldShowIntroInitially)

  useEffect(() => {
    window.scrollTo(0, 0)
  }, [pathname])

  function handleReplayIntro() {
    try {
      if (typeof sessionStorage !== 'undefined') sessionStorage.removeItem(INTRO_STORAGE_KEY)
    } catch {
      // Ignore storage errors
    }
    setShowIntro(true)
  }

  return (
    <div
      className={
        isOps
          ? 'theme-ops min-h-screen flex flex-col bg-[#0b1120] text-slate-100'
          : isDark
            ? 'theme-dark min-h-screen flex flex-col bg-[#0b1120] text-slate-100'
            : 'ws-light-canvas min-h-screen flex flex-col text-[#0f172a]'
      }
    >
      <AnimatePresence>
        {showIntro && <IntroAnimation onComplete={() => setShowIntro(false)} />}
      </AnimatePresence>

      <Header dark={isDark} onReplayIntro={handleReplayIntro} />
      <OfflineBanner dark={isDark} />
      <main
        className={
          isMap
            ? 'flex-1 w-full relative'
            : 'flex-1 max-w-[1200px] w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8'
        }
      >
        <Routes>
          <Route path="/" element={<JourneyCommandPage />} />
          <Route path="/map" element={<FogCorridorMapPage />} />
          {/* Internal developer route kept intact, intentionally omitted from passenger navigation */}
          <Route path="/models" element={<ModelIntelligencePage />} />
          <Route path="/about" element={<AboutPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      {!isMap && (
        <footer
          className={
            isDark
              ? 'border-t border-[#1e293b] bg-[#0b1120] py-5 px-4 sm:px-6 lg:px-8 text-xs text-slate-400'
              : 'border-t border-slate-200/90 bg-white/70 py-5 px-4 sm:px-6 lg:px-8 text-xs text-slate-500'
          }
        >
          <div className="max-w-[1200px] mx-auto flex flex-wrap items-center justify-between gap-3">
            <span className="font-medium">
              WinterShield AI · Predict the Delay. Protect Your Connection. Travel Smarter.
            </span>
            <div className="flex flex-wrap items-center gap-4">
              <button
                type="button"
                onClick={handleReplayIntro}
                className="text-xs font-medium text-[#0066cc] hover:underline cursor-pointer"
              >
                Replay Intro
              </button>
              <span className="font-mono text-[11px]">
                Weather by Open-Meteo.com · DataMeet · OpenStreetMap
              </span>
            </div>
          </div>
        </footer>
      )}
    </div>
  )
}

export default function App() {
  return (
    <ErrorBoundary>
      <AppProvider>
        <BrowserRouter>
          <AppShell />
        </BrowserRouter>
      </AppProvider>
    </ErrorBoundary>
  )
}
