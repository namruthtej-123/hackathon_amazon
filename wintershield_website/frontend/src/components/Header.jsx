import { useState } from 'react'
import { NavLink } from 'react-router-dom'
import { RefreshCw, Menu, X } from 'lucide-react'
import { useApp } from '../context/AppContext'

const NAV_ITEMS = [
  { to: '/', label: 'Journey Command', end: true },
  { to: '/map', label: 'Fog Corridor Map' },
  { to: '/models', label: 'Model Intelligence' },
  { to: '/about', label: 'About' },
]

const STATUS_DOT = {
  online: { dot: 'bg-emerald-500', label: 'Service Online' },
  degraded: { dot: 'bg-amber-500', label: 'Service Degraded' },
  offline: { dot: 'bg-rose-500', label: 'Offline' },
  checking: { dot: 'bg-slate-400 animate-pulse', label: 'Checking...' },
}

export default function Header({ dark = false }) {
  const { backend, mode, updatedAt, triggerRefresh } = useApp()
  const [refreshing, setRefreshing] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)

  const st = STATUS_DOT[backend] || STATUS_DOT.checking
  const timeStr = updatedAt
    ? updatedAt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false })
    : '—'

  async function handleRefresh() {
    setRefreshing(true)
    try {
      await triggerRefresh()
    } finally {
      setTimeout(() => setRefreshing(false), 260)
    }
  }

  const modeBadgeCls =
    mode === 'LIVE'
      ? dark
        ? 'text-emerald-300 bg-emerald-500/15 border-emerald-500/30'
        : 'text-emerald-800 bg-emerald-50 border-emerald-200'
      : dark
        ? 'text-amber-300 bg-amber-500/15 border-amber-500/30'
        : 'text-amber-800 bg-amber-50 border-amber-200'

  return (
    <header
      className={`sticky top-0 z-40 h-14 border-b transition-colors ${
        dark
          ? 'ws-frosted-dark border-[#1e293b]'
          : 'ws-frosted-light border-slate-200/80'
      }`}
    >
      <div className="h-full max-w-[1280px] mx-auto px-3 sm:px-6 lg:px-8 flex items-center justify-between gap-2 sm:gap-4">
        {/* Brand */}
        <div className="flex items-center gap-4 lg:gap-7 h-full min-w-0">
          <NavLink to="/" className="flex items-center gap-2 shrink-0 whitespace-nowrap group">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true" className="shrink-0">
              <rect
                x="1.5"
                y="1.5"
                width="21"
                height="21"
                rx="6"
                fill={dark ? '#111a2e' : '#0066cc'}
                stroke={dark ? '#38bdf8' : '#0066cc'}
                strokeWidth="1.5"
              />
              <path d="M6.5 16.5L10.2 7.5H12.2L8.5 16.5H6.5Z" fill="#ffffff" />
              <path
                d="M12.2 16.5L15.4 7.5H17.4L14.2 16.5H12.2Z"
                fill={dark ? '#38bdf8' : '#bae6fd'}
              />
            </svg>
            <div className="flex items-baseline gap-2">
              <span
                className={`font-semibold text-sm sm:text-[15px] tracking-[-0.02em] ${
                  dark ? 'text-white' : 'text-slate-900'
                }`}
              >
                WinterShield<span className="hidden min-[360px]:inline"> AI</span>
              </span>
              <span
                className={`text-[11px] hidden lg:inline ${
                  dark ? 'text-slate-400' : 'text-slate-500'
                }`}
              >
                AWS Winter Hacks 2026
              </span>
            </div>
          </NavLink>

          {/* Desktop Navigation */}
          <nav aria-label="Primary navigation" className="hidden md:flex items-center h-full gap-1">
            {NAV_ITEMS.map(({ to, label, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  `h-full inline-flex items-center px-3 text-[13.5px] font-medium whitespace-nowrap border-b-2 transition-colors ${
                    isActive
                      ? dark
                        ? 'border-[#38bdf8] text-white'
                        : 'border-[#0066cc] text-[#0066cc]'
                      : dark
                        ? 'border-transparent text-slate-400 hover:text-slate-100'
                        : 'border-transparent text-slate-600 hover:text-slate-900'
                  }`
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>
        </div>

        {/* Status & Controls */}
        <div className="flex items-center gap-1.5 sm:gap-2.5 shrink-0 whitespace-nowrap">
          <div
            className={`flex items-center gap-1.5 text-xs ${
              dark ? 'text-slate-300' : 'text-slate-600'
            }`}
            title={st.label}
          >
            <span className={`w-2 h-2 rounded-full ${st.dot}`} aria-hidden="true" />
            <span className="hidden xl:inline">{st.label}</span>
          </div>

          <span
            data-testid="mode-badge"
            className={`text-[10px] sm:text-[10.5px] font-mono font-semibold tracking-wider uppercase px-1.5 sm:px-2 py-0.5 rounded-full border ${modeBadgeCls}`}
          >
            {mode}
          </span>

          {updatedAt && (
            <span
              className={`hidden sm:inline font-mono text-[11px] tnum ${
                dark ? 'text-slate-400' : 'text-slate-500'
              }`}
              title="Last updated"
            >
              {timeStr}
            </span>
          )}

          <button
            type="button"
            onClick={handleRefresh}
            aria-label="Refresh status"
            title="Refresh status"
            className={`p-2 rounded-lg transition-colors ${
              dark
                ? 'text-slate-400 hover:text-white hover:bg-[#17223a]'
                : 'text-slate-500 hover:text-slate-900 hover:bg-slate-100'
            }`}
          >
            <RefreshCw className={`w-4 h-4 ${refreshing ? 'animate-spin' : ''}`} />
          </button>

          <button
            type="button"
            onClick={() => setMobileOpen((v) => !v)}
            aria-label="Toggle navigation menu"
            aria-expanded={mobileOpen}
            className={`md:hidden p-2 rounded-lg border transition-colors ${
              dark
                ? 'border-[#334155] text-slate-200 hover:bg-[#17223a]'
                : 'border-slate-300 text-slate-700 hover:bg-slate-100'
            }`}
          >
            {mobileOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
          </button>
        </div>
      </div>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <nav
          aria-label="Mobile navigation"
          className={`md:hidden border-b px-4 py-3 flex flex-col gap-1 shadow-lg ${
            dark
              ? 'border-[#1e293b] bg-[#111a2e]'
              : 'border-slate-200 bg-white'
          }`}
        >
          {NAV_ITEMS.map(({ to, label, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `px-3.5 py-2.5 rounded-lg text-sm font-medium ${
                  isActive
                    ? dark
                      ? 'bg-[#17223a] text-[#38bdf8]'
                      : 'bg-blue-50 text-[#0066cc]'
                    : dark
                      ? 'text-slate-300 hover:bg-[#17223a]'
                      : 'text-slate-700 hover:bg-slate-100'
                }`
              }
            >
              {label}
            </NavLink>
          ))}
        </nav>
      )}
    </header>
  )
}
