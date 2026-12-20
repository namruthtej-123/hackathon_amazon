import { useEffect } from 'react'
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom'
import ErrorBoundary from './components/ErrorBoundary'
import { AppProvider } from './context/AppContext'
import Header from './components/Header'
import OfflineBanner from './components/OfflineBanner'
import JourneyCommandPage from './pages/JourneyCommandPage'
import FogCorridorMapPage from './pages/FogCorridorMapPage'
import ModelIntelligencePage from './pages/ModelIntelligencePage'
import AboutPage from './pages/AboutPage'

function AppShell() {
  const { pathname } = useLocation()
  const isMap = pathname === '/map'
  const isOps = pathname === '/map' || pathname === '/models'

  useEffect(() => {
    window.scrollTo(0, 0)
  }, [pathname])

  return (
    <div
      className={
        isOps
          ? 'theme-ops min-h-screen flex flex-col bg-[#0b1120] text-slate-100'
          : 'min-h-screen flex flex-col bg-[#f5f5f7] text-[#0f172a]'
      }
    >
      <Header dark={isOps} />
      <OfflineBanner dark={isOps} />
      <main
        className={
          isMap
            ? 'flex-1 w-full relative'
            : 'flex-1 max-w-[1280px] w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8'
        }
      >
        <Routes>
          <Route path="/" element={<JourneyCommandPage />} />
          <Route path="/map" element={<FogCorridorMapPage />} />
          <Route path="/models" element={<ModelIntelligencePage />} />
          <Route path="/about" element={<AboutPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      {!isMap && (
        <footer
          className={
            isOps
              ? 'border-t border-[#1e293b] py-5 px-4 sm:px-6 lg:px-8 text-xs text-slate-400'
              : 'border-t border-slate-200/90 bg-white/70 py-5 px-4 sm:px-6 lg:px-8 text-xs text-slate-500'
          }
        >
          <div className="max-w-[1280px] mx-auto flex flex-wrap items-center justify-between gap-3">
            <span className="font-medium">
              WinterShield AI · Predict the Delay. Protect Your Connection. Travel Smarter.
            </span>
            <span className="font-mono text-[11px]">
              Weather by Open-Meteo.com · DataMeet · OpenStreetMap · NTES
            </span>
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
