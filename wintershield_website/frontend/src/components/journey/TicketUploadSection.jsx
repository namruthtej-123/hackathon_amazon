import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import {
  Upload,
  Camera,
  FileText,
  X,
  Loader2,
  CheckCircle2,
  AlertTriangle,
  ShieldAlert,
  Ticket,
  Keyboard,
  Lock,
  Search,
} from 'lucide-react'
import { api, errorMessage } from '../../services/api'
import { useApp } from '../../context/AppContext'
import JourneyDiscoveryPlanner from './JourneyDiscoveryPlanner'
import ManualJourneyForm from './ManualJourneyForm'
import StationAutocomplete from './StationAutocomplete'
import ProvenanceBadge from '../ProvenanceBadge'

const FIELD_STATUS_CLS = {
  extracted: '!border-emerald-400 !bg-emerald-50/40',
  uncertain: '!border-amber-400 !bg-amber-50/50',
  missing: '!border-rose-400 !bg-rose-50/40',
  conflict: '!border-orange-400 !bg-orange-50/40',
}

const FIELD_STATUS_TAG = {
  extracted: { label: 'Extracted', cls: 'text-emerald-800 bg-emerald-50 border-emerald-200' },
  uncertain: { label: 'Uncertain', cls: 'text-amber-800 bg-amber-50 border-amber-200' },
  missing: { label: 'Missing', cls: 'text-rose-800 bg-rose-50 border-rose-200' },
  conflict: { label: 'Conflict', cls: 'text-orange-800 bg-orange-50 border-orange-200' },
}

export default function TicketUploadSection({ samples = [] }) {
  const { t } = useTranslation()
  const { setAssessment, setReplay } = useApp()
  const [tab, setTab] = useState('discover') // 'discover' | 'upload' | 'manual'
  const [files, setFiles] = useState([])
  const [dragOver, setDragOver] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [uploadPct, setUploadPct] = useState(0)
  const [uploadErr, setUploadErr] = useState(null)

  const [extraction, setExtraction] = useState(null)
  const [verifyForm, setVerifyForm] = useState(null)
  const [confirming, setConfirming] = useState(false)
  const [confirmErrors, setConfirmErrors] = useState([])
  const [confirmWarnings, setConfirmWarnings] = useState([])

  const fileInputRef = useRef(null)
  const cameraInputRef = useRef(null)

  useEffect(() => {
    return () => {
      files.forEach((f) => {
        if (f.previewUrl) URL.revokeObjectURL(f.previewUrl)
      })
    }
  }, [files])

  function addFiles(fileList) {
    setUploadErr(null)
    const incoming = Array.from(fileList || [])
    const valid = []
    for (const f of incoming) {
      const ext = f.name.split('.').pop()?.toLowerCase()
      if (!['pdf', 'jpg', 'jpeg', 'png'].includes(ext)) {
        setUploadErr(`Unsupported file type: ${f.name}. Only PDF, JPG, JPEG, and PNG files are accepted.`)
        continue
      }
      if (f.size > 10 * 1024 * 1024) {
        setUploadErr(`File ${f.name} exceeds the 10 MB size limit.`)
        continue
      }
      const previewUrl = f.type.startsWith('image/') ? URL.createObjectURL(f) : null
      valid.push({ file: f, previewUrl })
    }
    setFiles((prev) => [...prev, ...valid].slice(0, 5))
  }

  function removeFile(idx) {
    setFiles((prev) => {
      const next = [...prev]
      const [removed] = next.splice(idx, 1)
      if (removed?.previewUrl) URL.revokeObjectURL(removed.previewUrl)
      return next
    })
  }

  async function handleExtract() {
    if (!files.length) return
    setUploading(true)
    setUploadPct(0)
    setUploadErr(null)
    setConfirmErrors([])
    setConfirmWarnings([])

    try {
      const res = await api.uploadTickets(
        files.map((x) => x.file),
        (evt) => {
          if (evt.total) setUploadPct(Math.round((evt.loaded / evt.total) * 100))
        },
      )
      setExtraction(res)
      const pj = res?.proposed_journey || {}
      setVerifyForm({
        train_a: pj.train_a || '',
        train_b: pj.train_b || '',
        boarding: pj.boarding || '',
        interchange: pj.interchange || '',
        destination: pj.destination || '',
        journey_date: pj.journey_date || new Date().toISOString().slice(0, 10),
        transfer_min: pj.transfer_min ?? 15,
      })
    } catch (err) {
      setUploadErr(errorMessage(err))
    } finally {
      setUploading(false)
    }
  }

  async function handleConfirmAndAssess(ev) {
    ev.preventDefault()
    if (!verifyForm || !extraction) return
    setConfirming(true)
    setConfirmErrors([])
    setConfirmWarnings([])
    setUploadErr(null)

    try {
      const body = {
        ticket_id: extraction.ticket_id,
        train_a: verifyForm.train_a.trim(),
        train_b: verifyForm.train_b.trim() || null,
        boarding: verifyForm.boarding.trim().toUpperCase(),
        interchange: verifyForm.interchange.trim()
          ? verifyForm.interchange.trim().toUpperCase()
          : null,
        destination: verifyForm.destination.trim().toUpperCase(),
        journey_date: verifyForm.journey_date,
        transfer_min: Number(verifyForm.transfer_min) || 15,
      }
      const conf = await api.confirmTicket(body)
      setConfirmWarnings(Array.isArray(conf?.warnings) ? conf.warnings : [])
      if (!conf?.valid) {
        setConfirmErrors(
          Array.isArray(conf?.errors) && conf.errors.length
            ? conf.errors
            : ['Ticket details did not pass validation. Please review highlighted fields.'],
        )
        return
      }
      const assessed = await api.assess(conf.journey_request || body)
      setReplay(null)
      setAssessment(assessed, { isDemo: false })
    } catch (err) {
      setUploadErr(errorMessage(err))
    } finally {
      setConfirming(false)
    }
  }

  function renderStatusBadge(fieldName) {
    const st = extraction?.field_status?.[fieldName]
    if (!st || !FIELD_STATUS_TAG[st]) return null
    const meta = FIELD_STATUS_TAG[st]
    return (
      <span className={`ml-1.5 inline-flex items-center px-1.5 py-0.5 rounded-full border text-[10px] font-mono ${meta.cls}`}>
        {meta.label}
      </span>
    )
  }

  return (
    <section className="panel p-5 sm:p-6 space-y-5">
      {/* Header + 3-Mode Segmented Control (Find Trains | Upload Ticket | Manual Entry) */}
      <div className="space-y-4 border-b border-slate-200 pb-4 text-center sm:text-left">
        <div>
          <h2 className="text-xl font-bold text-slate-900 tracking-[-0.02em]">
            {t('planner.title')}
          </h2>
          <p className="text-sm text-slate-600 mt-1 leading-relaxed">
            {t('planner.subtitle')}
          </p>
        </div>

        <div
          role="tablist"
          aria-label="Journey input mode"
          className="grid grid-cols-3 gap-1 rounded-xl bg-slate-100 p-1 border border-slate-200/80"
        >
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'discover'}
            onClick={() => setTab('discover')}
            className={`flex items-center justify-center gap-1.5 px-2 py-2.5 rounded-lg text-xs sm:text-sm font-medium min-w-0 transition-all cursor-pointer ${
              tab === 'discover'
                ? 'bg-white text-slate-900 shadow-xs border border-slate-200/80'
                : 'text-slate-600 hover:text-slate-900 border border-transparent'
            }`}
          >
            <Search className="w-3.5 h-3.5 shrink-0 text-[#0066cc]" />
            <span className="truncate">{t('planner.tabDiscover')}</span>
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'upload'}
            onClick={() => setTab('upload')}
            className={`flex items-center justify-center gap-1.5 px-2 py-2.5 rounded-lg text-xs sm:text-sm font-medium min-w-0 transition-all cursor-pointer ${
              tab === 'upload'
                ? 'bg-white text-slate-900 shadow-xs border border-slate-200/80'
                : 'text-slate-600 hover:text-slate-900 border border-transparent'
            }`}
          >
            <Ticket className="w-3.5 h-3.5 shrink-0 text-[#0066cc]" />
            <span className="truncate">{t('planner.tabUpload')}</span>
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'manual'}
            onClick={() => setTab('manual')}
            className={`flex items-center justify-center gap-1.5 px-2 py-2.5 rounded-lg text-xs sm:text-sm font-medium min-w-0 transition-all cursor-pointer ${
              tab === 'manual'
                ? 'bg-white text-slate-900 shadow-xs border border-slate-200/80'
                : 'text-slate-600 hover:text-slate-900 border border-transparent'
            }`}
          >
            <Keyboard className="w-3.5 h-3.5 shrink-0 text-[#0066cc]" />
            <span className="truncate">{t('planner.tabManual')}</span>
          </button>
        </div>
      </div>

      {tab === 'discover' ? (
        <JourneyDiscoveryPlanner />
      ) : tab === 'manual' ? (
        <ManualJourneyForm samples={samples} />
      ) : (
        <div className="space-y-5">
          {/* Dropzone */}
          <div
            onDragOver={(e) => {
              e.preventDefault()
              setDragOver(true)
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(e) => {
              e.preventDefault()
              setDragOver(false)
              addFiles(e.dataTransfer.files)
            }}
            className={`rounded-2xl border-2 border-dashed p-6 sm:p-7 text-center transition-colors ${
              dragOver
                ? 'border-[#0066cc] bg-blue-50/70'
                : 'border-slate-300 bg-slate-50/70 hover:border-slate-400'
            }`}
          >
            <div className="w-11 h-11 rounded-full bg-blue-50 border border-blue-100 flex items-center justify-center mx-auto mb-3">
              <Upload className="w-5 h-5 text-[#0066cc]" />
            </div>
            <p className="text-sm font-semibold text-slate-900">
              Drop your IRCTC / ERS PDF or ticket screenshot here
            </p>
            <p className="text-xs text-slate-500 mt-1">
              Supports <span className="font-mono text-slate-700">.pdf, .jpg, .jpeg, .png</span> · up to 5 files (10 MB max each)
            </p>
            <div className="mt-4 flex flex-wrap items-center justify-center gap-2.5">
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="btn btn-primary text-xs"
              >
                <Upload className="w-3.5 h-3.5" />
                Browse Files
              </button>
              <button
                type="button"
                onClick={() => cameraInputRef.current?.click()}
                className="btn btn-ghost text-xs"
              >
                <Camera className="w-3.5 h-3.5" />
                Take Photo
              </button>
            </div>
            <p className="mt-4 inline-flex items-center justify-center gap-1.5 text-[11px] text-slate-500">
              <Lock className="w-3 h-3 text-slate-400 shrink-0" />
              Processed temporarily and deleted right after extraction. You review and confirm every detail before analysis.
            </p>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.jpg,.jpeg,.png"
              multiple
              className="hidden"
              onChange={(e) => {
                addFiles(e.target.files)
                e.target.value = ''
              }}
            />
            <input
              ref={cameraInputRef}
              type="file"
              accept="image/*"
              capture="environment"
              className="hidden"
              onChange={(e) => {
                addFiles(e.target.files)
                e.target.value = ''
              }}
            />
          </div>

          {/* File Previews */}
          {files.length > 0 && (
            <div className="space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {files.map((item, idx) => (
                  <div
                    key={`${item.file.name}-${idx}`}
                    className="flex items-center gap-3 p-2.5 rounded-xl bg-slate-50 border border-slate-200"
                  >
                    {item.previewUrl ? (
                      <img
                        src={item.previewUrl}
                        alt={item.file.name}
                        className="w-11 h-11 rounded-lg object-cover border border-slate-200 shrink-0"
                      />
                    ) : (
                      <div className="w-11 h-11 rounded-lg bg-blue-50 border border-blue-200 flex items-center justify-center text-[#0066cc] shrink-0">
                        <FileText className="w-5 h-5" />
                      </div>
                    )}
                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-medium text-slate-900 truncate">{item.file.name}</p>
                      <p className="text-[11px] font-mono text-slate-500">
                        {(item.file.size / 1024).toFixed(0)} KB
                        {extraction?.pages && item.file.name.toLowerCase().endsWith('.pdf')
                          ? ` · ${extraction.pages} pg`
                          : ''}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => removeFile(idx)}
                      aria-label={`Remove ${item.file.name}`}
                      className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  </div>
                ))}
              </div>

              {uploading && (
                <div className="space-y-1.5 rounded-xl bg-blue-50/70 border border-blue-200/80 p-3">
                  <div className="flex items-center justify-between text-xs text-slate-800">
                    <span className="flex items-center gap-1.5 font-medium">
                      <Loader2 className="w-3.5 h-3.5 animate-spin text-[#0066cc]" />
                      {uploadPct < 100
                        ? `Uploading ticket (${uploadPct}%)...`
                        : 'Reading ticket & extracting journey details...'}
                    </span>
                    <span className="font-mono text-[#0066cc]">{uploadPct}%</span>
                  </div>
                  <div className="h-1.5 w-full rounded-full bg-blue-100 overflow-hidden">
                    <div
                      className="h-full bg-[#0066cc] transition-all duration-150"
                      style={{ width: `${Math.max(uploadPct, 12)}%` }}
                    />
                  </div>
                </div>
              )}

              <div className="flex items-center justify-end gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setFiles([])
                    setExtraction(null)
                    setVerifyForm(null)
                  }}
                  className="btn btn-ghost text-xs"
                >
                  Clear Files
                </button>
                <button
                  type="button"
                  onClick={handleExtract}
                  disabled={uploading}
                  className="btn btn-primary text-xs"
                >
                  {uploading ? (
                    <>
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      Reading Ticket...
                    </>
                  ) : (
                    'Extract Ticket Details'
                  )}
                </button>
              </div>
            </div>
          )}

          {uploadErr && (
            <div role="alert" className="rounded-xl bg-rose-50 border border-rose-200 p-3.5 text-xs text-rose-800 flex items-start gap-2">
              <ShieldAlert className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
              <span>{uploadErr}</span>
            </div>
          )}

          {/* OCR Unavailable state */}
          {extraction?.status === 'ocr_unavailable' && (
            <div className="rounded-xl bg-amber-50 border border-amber-200 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-start gap-2.5 text-xs text-amber-900">
                <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                <div>
                  <p className="font-semibold">Image OCR Unavailable on This Server</p>
                  <p className="mt-0.5 text-amber-800">
                    Upload a text-selectable IRCTC PDF ticket or enter your journey manually instead.
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setTab('manual')}
                className="btn btn-primary text-xs shrink-0"
              >
                Enter Manually
              </button>
            </div>
          )}

          {/* Extraction Verification Screen */}
          {extraction && extraction.status !== 'ocr_unavailable' && verifyForm && (
            <form
              onSubmit={handleConfirmAndAssess}
              className="rounded-2xl bg-slate-50 border border-slate-200 p-4 sm:p-5 space-y-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3">
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                  <h3 className="text-sm font-semibold text-slate-900">
                    Review &amp; Confirm Extracted Journey
                  </h3>
                  {extraction.extracted_data?.pnr_masked && (
                    <span className="font-mono text-xs px-2 py-0.5 rounded-full bg-white text-slate-700 border border-slate-200">
                      PNR: {extraction.extracted_data.pnr_masked}
                    </span>
                  )}
                </div>
                <ProvenanceBadge
                  source="TIMETABLE/DATASET ESTIMATE ONLY"
                  label={extraction.ocr_engine || 'Ticket OCR'}
                />
              </div>

              {Array.isArray(extraction.warnings) && extraction.warnings.length > 0 && (
                <div className="rounded-xl bg-amber-50 border border-amber-200 p-3 space-y-1 text-xs text-amber-900">
                  {extraction.warnings.map((w, i) => (
                    <div key={i} className="flex items-start gap-2">
                      <AlertTriangle className="w-3.5 h-3.5 text-amber-600 shrink-0 mt-0.5" />
                      <span>{w}</span>
                    </div>
                  ))}
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label htmlFor="v_train_a" className="label">
                    Incoming Train A {renderStatusBadge('train_a')}
                  </label>
                  <input
                    id="v_train_a"
                    value={verifyForm.train_a}
                    onChange={(e) => setVerifyForm({ ...verifyForm, train_a: e.target.value })}
                    className={`input font-mono ${FIELD_STATUS_CLS[extraction.field_status?.train_a] || ''}`}
                  />
                </div>
                <div>
                  <label htmlFor="v_train_b" className="label">
                    Connecting Train B {renderStatusBadge('train_b')}
                  </label>
                  <input
                    id="v_train_b"
                    value={verifyForm.train_b}
                    onChange={(e) => setVerifyForm({ ...verifyForm, train_b: e.target.value })}
                    placeholder="Optional"
                    className={`input font-mono ${FIELD_STATUS_CLS[extraction.field_status?.train_b] || ''}`}
                  />
                </div>
                <StationAutocomplete
                  id="v_boarding"
                  label={<>Boarding Station {renderStatusBadge('boarding')}</>}
                  value={verifyForm.boarding}
                  onChange={(v) => setVerifyForm({ ...verifyForm, boarding: v })}
                  statusCls={FIELD_STATUS_CLS[extraction.field_status?.boarding] || ''}
                />
                <StationAutocomplete
                  id="v_interchange"
                  label={<>Interchange Station {renderStatusBadge('interchange')}</>}
                  value={verifyForm.interchange}
                  onChange={(v) => setVerifyForm({ ...verifyForm, interchange: v })}
                  statusCls={FIELD_STATUS_CLS[extraction.field_status?.interchange] || ''}
                />
                <StationAutocomplete
                  id="v_destination"
                  label={<>Final Destination {renderStatusBadge('destination')}</>}
                  value={verifyForm.destination}
                  onChange={(v) => setVerifyForm({ ...verifyForm, destination: v })}
                  statusCls={FIELD_STATUS_CLS[extraction.field_status?.destination] || ''}
                />
                <div>
                  <label htmlFor="v_date" className="label">
                    Journey Date {renderStatusBadge('journey_date')}
                  </label>
                  <input
                    id="v_date"
                    type="date"
                    value={verifyForm.journey_date}
                    onChange={(e) => setVerifyForm({ ...verifyForm, journey_date: e.target.value })}
                    className={`input font-mono ${FIELD_STATUS_CLS[extraction.field_status?.journey_date] || ''}`}
                  />
                </div>
              </div>

              <div className="max-w-xs">
                <label htmlFor="v_transfer" className="label">
                  Platform Transfer Time (minutes)
                </label>
                <input
                  id="v_transfer"
                  type="number"
                  min={0}
                  max={240}
                  value={verifyForm.transfer_min}
                  onChange={(e) => setVerifyForm({ ...verifyForm, transfer_min: e.target.value })}
                  className="input font-mono"
                />
              </div>

              {confirmErrors.length > 0 && (
                <div role="alert" className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-rose-800 space-y-1">
                  {confirmErrors.map((err, i) => (
                    <div key={i}>• {err}</div>
                  ))}
                </div>
              )}

              {confirmWarnings.length > 0 && (
                <div className="rounded-xl bg-amber-50 border border-amber-200 p-3 text-xs text-amber-900 space-y-1">
                  {confirmWarnings.map((w, i) => (
                    <div key={i}>• {w}</div>
                  ))}
                </div>
              )}

              <div className="flex flex-wrap items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setTab('manual')}
                  className="btn btn-ghost text-xs"
                >
                  Edit Manually
                </button>
                <button type="submit" disabled={confirming} className="btn btn-primary text-xs">
                  {confirming ? (
                    <>
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      Checking Connection...
                    </>
                  ) : (
                    'Confirm & Check Connection'
                  )}
                </button>
              </div>
            </form>
          )}
        </div>
      )}
    </section>
  )
}
