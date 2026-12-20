import { WifiOff, FlaskConical, RefreshCw, X } from 'lucide-react'
import { useApp } from '../context/AppContext'

export default function OfflineBanner({ dark = false }) {
  const { backend, demo, openDemo, clear, checkHealth } = useApp()

  if (demo) {
    return (
      <div
        role="status"
        data-testid="demo-mode-banner"
        className={
          dark
            ? 'border-b border-amber-500/40 bg-amber-500/15'
            : 'border-b border-amber-200 bg-amber-50'
        }
      >
        <div className="max-w-[1280px] mx-auto px-4 sm:px-6 lg:px-8 py-2.5 flex flex-wrap items-center justify-between gap-3 text-xs sm:text-sm">
          <div className={`flex items-center gap-2 ${dark ? 'text-amber-200' : 'text-amber-900'}`}>
            <FlaskConical className={`w-4 h-4 shrink-0 ${dark ? 'text-amber-300' : 'text-amber-600'}`} />
            <span className="font-mono font-semibold">DEMO FIXTURE — OFFLINE MODE</span>
            <span className={dark ? 'text-amber-100/85' : 'text-amber-800'}>
              Showing sample illustrative journey data, not live predictions.
            </span>
          </div>
          <div className="flex items-center gap-2">
            <button type="button" onClick={checkHealth} className="btn btn-ghost !py-1.5 !px-3 text-xs">
              <RefreshCw className="w-3.5 h-3.5" />
              Retry Backend
            </button>
            <button type="button" onClick={clear} className="btn btn-ghost !py-1.5 !px-3 text-xs">
              <X className="w-3.5 h-3.5" />
              Exit Demo
            </button>
          </div>
        </div>
      </div>
    )
  }

  if (backend !== 'offline') return null

  return (
    <div
      role="alert"
      data-testid="offline-banner"
      className={
        dark
          ? 'border-b border-rose-500/35 bg-rose-500/15'
          : 'border-b border-rose-200 bg-rose-50'
      }
    >
      <div className="max-w-[1280px] mx-auto px-4 sm:px-6 lg:px-8 py-3 flex flex-wrap items-center justify-between gap-3 text-xs sm:text-sm">
        <div className={`flex items-center gap-2.5 ${dark ? 'text-rose-200' : 'text-rose-900'}`}>
          <WifiOff className={`w-4 h-4 shrink-0 ${dark ? 'text-rose-400' : 'text-rose-600'}`} />
          <div>
            <span className="font-semibold">Prediction service is currently offline.</span>
            <span className={`ml-2 ${dark ? 'text-rose-200/85' : 'text-rose-700'}`}>
              Cannot reach <code className="font-mono">/api/health</code> on port 8000. Sample data is never substituted automatically.
            </span>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={openDemo}
            className="btn btn-primary !py-1.5 !px-3.5 text-xs"
          >
            <FlaskConical className="w-3.5 h-3.5" />
            Open Offline Demo
          </button>
          <button
            type="button"
            onClick={checkHealth}
            className="btn btn-ghost !py-1.5 !px-3 text-xs"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Retry
          </button>
        </div>
      </div>
    </div>
  )
}
