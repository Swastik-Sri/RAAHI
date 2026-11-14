import { useRef, useState } from 'react'
import { Camera, Upload, X, AlertTriangle, CheckCircle2 } from 'lucide-react'

export default function PhotoInspectorModal({ open, onClose }) {
  const inputRef = useRef(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)

  if (!open) return null

  async function handleFile(file) {
    if (!file) return
    setLoading(true)
    setError('')
    try {
      const form = new FormData()
      form.append('file', file)
      const res = await fetch('/api/inspect-photo', {
        method: 'POST',
        body: form,
      })
      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        throw new Error(err.detail || 'Could not analyze this photo')
      }
      const data = await res.json()
      setResult(data)
    } catch (e) {
      setError(e.message || 'Upload failed')
    } finally {
      setLoading(false)
    }
  }

  const ratingBadgeClass = (rating) => {
    if (rating === 'Smooth') return 'bg-emerald-50 text-emerald-700 border-emerald-200'
    if (rating === 'Minor wear') return 'bg-amber-50 text-amber-700 border-amber-200'
    return 'bg-red-50 text-red-700 border-red-200'
  }

  return (
    <div className="fixed inset-0 z-[2000] bg-slate-900/45 backdrop-blur-[1px] flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-xl border border-slate-200 w-full max-w-2xl overflow-hidden flex flex-col max-h-[90vh]">
        <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-slate-100 flex items-center justify-center text-slate-700">
              <Camera className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-slate-900">Check a Road Photo</h2>
              <p className="text-xs text-slate-500">
                Upload a street photo to spot potholes and cracks and estimate ride smoothness
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 transition-colors"
            aria-label="Close"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-5 overflow-y-auto space-y-4">
          <div
            onClick={() => inputRef.current?.click()}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault()
              const f = e.dataTransfer.files?.[0]
              if (f) handleFile(f)
            }}
            className="border-2 border-dashed border-slate-300 hover:border-slate-400 rounded-xl p-6 text-center cursor-pointer transition-colors bg-slate-50/70"
          >
            <input
              ref={inputRef}
              type="file"
              accept="image/*"
              className="hidden"
              onChange={(e) => handleFile(e.target.files?.[0])}
            />
            <Upload className="w-6 h-6 text-slate-500 mx-auto mb-2" />
            <p className="text-sm font-medium text-slate-800">
              {loading ? 'Scanning road surface...' : 'Click or drop a road photo here'}
            </p>
            <p className="text-xs text-slate-500 mt-1">
              Supports JPG, PNG, or WebP images taken from a car, bike, or phone
            </p>
          </div>

          {error && (
            <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700 flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {result && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                <div className="p-3 rounded-xl border border-slate-200 bg-slate-50">
                  <div className="text-[11px] text-slate-500">Surface Condition</div>
                  <div
                    className={`mt-1 inline-block text-xs font-semibold px-2 py-0.5 rounded-md border ${ratingBadgeClass(
                      result.surface_rating
                    )}`}
                  >
                    {result.surface_rating}
                  </div>
                </div>
                <div className="p-3 rounded-xl border border-slate-200 bg-slate-50">
                  <div className="text-[11px] text-slate-500">Potholes Found</div>
                  <div className="text-lg font-bold text-slate-900 mt-0.5">
                    {result.counts?.potholes ?? 0}
                  </div>
                </div>
                <div className="p-3 rounded-xl border border-slate-200 bg-slate-50">
                  <div className="text-[11px] text-slate-500">Cracks Found</div>
                  <div className="text-lg font-bold text-slate-900 mt-0.5">
                    {result.counts?.cracks ?? 0}
                  </div>
                </div>
                <div className="p-3 rounded-xl border border-slate-200 bg-slate-50">
                  <div className="text-[11px] text-slate-500">Damage Score</div>
                  <div className="text-lg font-bold text-slate-900 mt-0.5">
                    {result.badness_score}
                  </div>
                </div>
              </div>

              {result.annotated_image && (
                <div className="rounded-xl overflow-hidden border border-slate-200 bg-slate-100">
                  <img
                    src={result.annotated_image}
                    alt="Scanned road surface"
                    className="w-full max-h-[340px] object-contain mx-auto"
                  />
                </div>
              )}

              {result.detections?.length === 0 ? (
                <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 shrink-0" />
                  <span>No significant potholes or cracks detected on this stretch.</span>
                </div>
              ) : (
                <div className="text-xs text-slate-600">
                  Detected {result.detections.length} surface issue
                  {result.detections.length > 1 ? 's' : ''}:{' '}
                  {result.detections.map((d) => d.label).join(', ')}.
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
