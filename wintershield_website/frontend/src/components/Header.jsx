import { useState } from 'react'
import { NavLink } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { RefreshCw, Menu, X, PlayCircle, AlertCircle, Sun, Moon, Globe } from 'lucide-react'
import { useApp } from '../context/AppContext'
import { SUPPORTED_LANGUAGES } from '../i18n/languages'

const STATUS_DOT = {
  online: { dot: 'bg-emerald-500', label: 'Service Online' },
  degraded: { dot: 'bg-amber-500', label: 'Service Degraded' },
  offline: { dot: 'bg-rose-500', label: 'Offline' },
  checking: { dot: 'bg-slate-400 animate-pulse', label: 'Checking...' },
}

export default function Header({ dark = false, onReplayIntro }) {
  const { t, i18n } = useTranslation()
  const {
    backend,
    mode,
    updatedAt,
    refreshing,
    refreshError,
    clearRefreshError,
    triggerRefresh,
    theme,
    toggleTheme,
  } = useApp()
  const [mobileOpen, setMobileOpen] = useState(false)

  const navItems = [
    { to: '/', label: t('nav.journey'), end: true },
    { to: '/map', label: t('nav.map') },
    { to: '/about', label: t('nav.about') },
  ]

  const st = STATUS_DOT[backend] || STATUS_DOT.checking
  const timeStr = updatedAt
    ? updatedAt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false })
    : ''

  const modeBadgeCls =
    mode === 'LIVE'
      ? dark
        ? 'text-emerald-300 bg-emerald-500/15 border-emerald-500/30'
        : 'text-emerald-800 bg-emerald-50 border-emerald-200'
      : dark
        ? 'text-amber-300 bg-amber-500/15 border-amber-500/30'
        : 'text-amber-800 bg-amber-50 border-amber-200'

  return (
    <>
      <header
        className={`sticky top-0 z-40 h-16 border-b transition-colors ${
          dark
            ? 'ws-frosted-dark border-[#1e293b]'
            : 'ws-frosted-light border-[#D4E2F1]'
        }`}
      >
        <div className="h-full max-w-[1200px] mx-auto px-3 sm:px-6 lg:px-8 flex items-center justify-between gap-2 sm:gap-4">
          {/* Enlarged, transparent WinterShield AI logo + bold brand wordmark */}
          <div className="flex items-center gap-5 lg:gap-8 h-full min-w-0">
            <NavLink to="/" className="flex items-center gap-3 shrink-0 whitespace-nowrap group">
              <img
                src="/assets/wintershield-logo.png"
                alt="WinterShield AI"
                className="w-10 h-10 sm:w-12 sm:h-12 object-contain shrink-0"
              />
              <span
                className={`font-bold text-lg sm:text-xl tracking-[-0.025em] ${
                  dark ? 'text-white' : 'text-[#0F2544]'
                }`}
              >
                WinterShield<span className="hidden min-[380px]:inline text-[#008EC2] dark:text-[#38BDF8]"> AI</span>
              </span>
            </NavLink>

            {/* Simplified Passenger Navigation (3 items) */}
            <nav aria-label="Primary navigation" className="hidden md:flex items-center h-full gap-1">
              {navItems.map(({ to, label, end }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={end}
                  className={({ isActive }) =>
                    `h-full inline-flex items-center px-3.5 text-[13.5px] font-medium whitespace-nowrap border-b-2 transition-colors ${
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

          {/* Status, Language Selector, Theme Toggle & Controls */}
          <div className="flex items-center gap-1.5 sm:gap-2 shrink-0 whitespace-nowrap">
            <div
              className={`hidden xl:flex items-center gap-1.5 text-xs ${
                dark ? 'text-slate-300' : 'text-slate-600'
              }`}
              title={st.label}
            >
              <span className={`w-2 h-2 rounded-full ${st.dot}`} aria-hidden="true" />
              <span>{st.label}</span>
            </div>

            <span
              data-testid="mode-badge"
              className={`hidden sm:inline-flex text-[10px] font-mono font-semibold tracking-wider uppercase px-2 py-0.5 rounded-full border ${modeBadgeCls}`}
            >
              {mode}
            </span>

            {updatedAt && (
              <span
                className={`hidden lg:inline font-mono text-[11px] tnum ${
                  dark ? 'text-slate-400' : 'text-slate-500'
                }`}
                title="Last updated"
              >
                {timeStr}
              </span>
            )}

            {/* 22 Indian Languages + English Selector */}
            <label className="relative inline-flex items-center" title={t('nav.language')}>
              <Globe
                className={`w-3.5 h-3.5 absolute left-2 pointer-events-none ${
                  dark ? 'text-slate-400' : 'text-slate-500'
                }`}
                aria-hidden="true"
              />
              <select
                aria-label={t('nav.language')}
                data-testid="language-selector"
                value={i18n.language}
                onChange={(e) => i18n.changeLanguage(e.target.value)}
                className={`text-xs rounded-lg border pl-7 pr-2 py-1.5 max-w-[110px] sm:max-w-[138px] truncate cursor-pointer transition-colors ${
                  dark
                    ? 'bg-[#111a2e] border-[#334155] text-slate-200 hover:border-slate-500'
                    : 'bg-white border-slate-200 text-slate-700 hover:border-slate-300'
                }`}
              >
                {SUPPORTED_LANGUAGES.map((lang) => (
                  <option key={lang.code} value={lang.code}>
                    {lang.nativeName} ({lang.name})
                  </option>
                ))}
              </select>
            </label>

            {/* Light / Dark Mode Toggle */}
            <button
              type="button"
              onClick={toggleTheme}
              data-testid="theme-toggle"
              aria-label={theme === 'dark' ? t('nav.lightMode') : t('nav.darkMode')}
              title={theme === 'dark' ? t('nav.lightMode') : t('nav.darkMode')}
              className={`p-2 rounded-lg transition-colors cursor-pointer ${
                dark
                  ? 'text-amber-300 hover:bg-[#17223a]'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`}
            >
              {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>

            {onReplayIntro && (
              <button
                type="button"
                onClick={onReplayIntro}
                aria-label={t('nav.replayIntro')}
                title={t('nav.replayIntro')}
                className={`hidden sm:inline-flex items-center p-2 rounded-lg transition-colors cursor-pointer ${
                  dark
                    ? 'text-slate-400 hover:text-white hover:bg-[#17223a]'
                    : 'text-slate-500 hover:text-slate-900 hover:bg-slate-100'
                }`}
              >
                <PlayCircle className="w-4 h-4" />
              </button>
            )}

            <button
              type="button"
              onClick={triggerRefresh}
              disabled={refreshing}
              aria-label={t('nav.refresh')}
              title={refreshing ? 'Refreshing...' : t('nav.refresh')}
              className={`p-2 rounded-lg transition-colors cursor-pointer disabled:opacity-50 ${
                dark
                  ? 'text-slate-400 hover:text-white hover:bg-[#17223a]'
                  : 'text-slate-500 hover:text-slate-900 hover:bg-slate-100'
              }`}
            >
              <RefreshCw className={`w-4 h-4 ${refreshing ? 'animate-spin text-[#0066cc]' : ''}`} />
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
            {navItems.map(({ to, label, end }) => (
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
            {onReplayIntro && (
              <button
                type="button"
                onClick={() => {
                  setMobileOpen(false)
                  onReplayIntro()
                }}
                className={`px-3.5 py-2.5 rounded-lg text-sm font-medium text-left flex items-center gap-2 ${
                  dark ? 'text-slate-300 hover:bg-[#17223a]' : 'text-slate-700 hover:bg-slate-100'
                }`}
              >
                <PlayCircle className="w-4 h-4 text-[#0066cc]" />
                {t('nav.replayIntro')}
              </button>
            )}
          </nav>
        )}
      </header>

      {/* Honest Refresh Error Feedback */}
      {refreshError && (
        <div
          role="alert"
          className="border-b border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-800"
        >
          <div className="max-w-[1200px] mx-auto flex items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
              <span>{refreshError}</span>
            </div>
            <button
              type="button"
              onClick={clearRefreshError}
              aria-label="Dismiss refresh error"
              className="p-1 rounded hover:bg-rose-100 text-rose-700 cursor-pointer"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      )}
    </>
  )
}
