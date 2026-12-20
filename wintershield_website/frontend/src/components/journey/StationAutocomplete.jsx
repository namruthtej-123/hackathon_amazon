import { useEffect, useRef, useState } from 'react'
import { MapPin, Loader2 } from 'lucide-react'
import { api } from '../../services/api'

export default function StationAutocomplete({
  id,
  label,
  value,
  onChange,
  placeholder = 'e.g. NDLS or New Delhi',
  required = false,
  quickPicks = [],
  error = null,
  statusCls = '',
}) {
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(false)
  const [results, setResults] = useState([])
  const wrapRef = useRef(null)
  const skipNextFetch = useRef(false)

  useEffect(() => {
    function onDocClick(e) {
      if (wrapRef.current && !wrapRef.current.contains(e.target)) setOpen(false)
    }
    document.addEventListener('mousedown', onDocClick)
    return () => document.removeEventListener('mousedown', onDocClick)
  }, [])

  useEffect(() => {
    const q = (value || '').trim()
    if (skipNextFetch.current) {
      skipNextFetch.current = false
      return undefined
    }
    if (q.length < 2) {
      setResults([])
      return undefined
    }
    const timer = setTimeout(async () => {
      setLoading(true)
      try {
        const data = await api.stations(q, 8)
        setResults(Array.isArray(data) ? data : [])
      } catch {
        setResults([])
      } finally {
        setLoading(false)
      }
    }, 250)
    return () => clearTimeout(timer)
  }, [value])

  function selectStation(code) {
    skipNextFetch.current = true
    onChange(code.toUpperCase())
    setOpen(false)
  }

  return (
    <div ref={wrapRef} className="relative">
      {label && (
        <label htmlFor={id} className="label">
          {label}
          {required && <span className="text-rose-600 ml-0.5">*</span>}
        </label>
      )}
      <div className="relative">
        <input
          id={id}
          type="text"
          value={value || ''}
          onChange={(e) => {
            onChange(e.target.value.toUpperCase())
            setOpen(true)
          }}
          onFocus={() => setOpen(true)}
          placeholder={placeholder}
          autoComplete="off"
          aria-invalid={Boolean(error)}
          className={`input font-mono uppercase pr-8 ${error ? '!border-rose-500' : ''} ${statusCls}`}
        />
        <div className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none">
          {loading ? <Loader2 className="w-4 h-4 animate-spin text-[#0066cc]" /> : <MapPin className="w-3.5 h-3.5" />}
        </div>
      </div>

      {/* Quick picks from train route */}
      {quickPicks.length > 0 && (
        <div className="mt-1.5 flex flex-wrap gap-1">
          {quickPicks.slice(0, 6).map((s) => (
            <button
              key={s.code}
              type="button"
              onClick={() => selectStation(s.code)}
              className={`text-[11px] font-mono px-2 py-0.5 rounded-md border transition-colors ${
                value === s.code
                  ? 'bg-blue-50 border-[#0066cc] text-[#0066cc] font-semibold'
                  : 'bg-slate-50 border-slate-200 text-slate-600 hover:text-slate-900 hover:border-slate-300'
              }`}
              title={s.name}
            >
              {s.code}
            </button>
          ))}
        </div>
      )}

      {/* Autocomplete dropdown */}
      {open && results.length > 0 && (
        <ul
          role="listbox"
          className="absolute z-30 mt-1 w-full max-h-56 overflow-y-auto rounded-xl bg-white border border-slate-200 shadow-lg py-1"
        >
          {results.map((st) => (
            <li key={st.code}>
              <button
                type="button"
                onClick={() => selectStation(st.code)}
                className="w-full text-left px-3 py-2 text-xs hover:bg-slate-50 flex items-center justify-between gap-2"
              >
                <div className="min-w-0">
                  <span className="font-mono font-semibold text-[#0066cc] mr-2">{st.code}</span>
                  <span className="text-slate-800 truncate">{st.name}</span>
                </div>
                {st.zone && <span className="font-mono text-[10px] text-slate-400 shrink-0">{st.zone}</span>}
              </button>
            </li>
          ))}
        </ul>
      )}

      {error && <p className="mt-1 text-xs text-rose-600">{error}</p>}
    </div>
  )
}
