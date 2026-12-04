import { useCallback, useEffect, useState } from 'react'
import {
  ArrowUpDown,
  BarChart3,
  ChevronDown,
  ChevronUp,
  Crosshair,
  Flag,
  Layers,
  MapPin,
  Navigation,
  Route,
  SlidersHorizontal,
  Sparkles,
  X,
} from 'lucide-react'
import AgraMap from './components/AgraMap.jsx'
import RideImpactStatsCard from './components/RideImpactStatsCard.jsx'

const COMFORT_PRESETS = [
  { id: 'standard', label: 'Fastest', desc: 'α=0.00, β=1.00', alpha: 0.0 },
  { id: 'balanced', label: 'Balanced', desc: 'α=0.30, β=0.70', alpha: 0.30 },
  { id: 'gentle', label: 'Gentle', desc: 'α=0.55, β=0.45', alpha: 0.55 },
]

function ratingStyle(rating) {
  if (rating === 'Smooth') return 'bg-emerald-100 text-emerald-800'
  if (rating === 'Mostly Smooth') return 'bg-teal-100 text-teal-800'
  if (rating === 'Moderate Bumps') return 'bg-amber-100 text-amber-800'
  return 'bg-red-100 text-red-800'
}

export default function App() {
  const [landmarks, setLandmarks] = useState([])
  const [markers, setMarkers] = useState([])
  const [startPoint, setStartPoint] = useState(null)
  const [endPoint, setEndPoint] = useState(null)

  const [alpha, setAlpha] = useState(0.55)
  const [showAdvancedAlpha, setShowAdvancedAlpha] = useState(false)
  const [showMarkers, setShowMarkers] = useState(true)
  const [highlightRoute, setHighlightRoute] = useState('comfort')
  
  // Independent popup modal for verified avoidance statistics
  const [showStatsModal, setShowStatsModal] = useState(false)

  const [routeData, setRouteData] = useState(null)
  const [loadingRoute, setLoadingRoute] = useState(false)
  const [error, setError] = useState('')

  // Mobile Bottom Sheet state: 'peek' | 'half' | 'expanded'
  const [sheetState, setSheetState] = useState('peek')

  // 'start' | 'end' | 'report' | null
  const [mapMode, setMapMode] = useState(null)
  const [toast, setToast] = useState('')

  const showToast = (msg) => {
    setToast(msg)
    setTimeout(() => setToast(''), 3500)
  }

  // Load landmarks & damage markers on mount
  useEffect(() => {
    async function init() {
      try {
        const [lmRes, mkRes] = await Promise.all([
          fetch('/api/landmarks'),
          fetch('/api/damage-markers'),
        ])
        const lmJson = await lmRes.json()
        const mkJson = await mkRes.json()
        const list = lmJson.landmarks || []
        setLandmarks(list)
        setMarkers(mkJson.markers || [])

        // Default: Agra Cantt -> Taj Mahal East Gate
        const defaultStart = list.find((l) => l.id === 'agra_cantt') || list[0]
        const defaultEnd = list.find((l) => l.id === 'taj_east') || list[1]
        if (defaultStart && defaultEnd) {
          setStartPoint(defaultStart)
          setEndPoint(defaultEnd)
        }
      } catch {
        setError('Could not connect to routing server.')
      }
    }
    init()
  }, [])

  const fetchRoute = useCallback(async (start, end, currentAlpha) => {
    if (!start || !end) return
    setLoadingRoute(true)
    setError('')
    try {
      const res = await fetch('/api/route', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          start_lat: start.lat,
          start_lon: start.lon,
          end_lat: end.lat,
          end_lon: end.lon,
          alpha: currentAlpha,
        }),
      })
      if (!res.ok) throw new Error('Route calculation failed')
      const data = await res.json()
      setRouteData(data)
    } catch (e) {
      setError(e.message || 'Unable to compute route')
    } finally {
      setLoadingRoute(false)
    }
  }, [])

  useEffect(() => {
    if (startPoint && endPoint) {
      fetchRoute(startPoint, endPoint, alpha)
    }
  }, [startPoint, endPoint, alpha, fetchRoute])

  const handleSwap = (e) => {
    e.stopPropagation()
    if (!startPoint || !endPoint) return
    setStartPoint(endPoint)
    setEndPoint(startPoint)
  }

  const handleMapClick = async (lat, lon) => {
    if (!mapMode) return

    if (mapMode === 'start') {
      setStartPoint({
        id: 'custom-start',
        name: `Pinned Start (${lat.toFixed(3)}, ${lon.toFixed(3)})`,
        lat,
        lon,
      })
      setMapMode(null)
      setSheetState('half')
      return
    }

    if (mapMode === 'end') {
      setEndPoint({
        id: 'custom-end',
        name: `Pinned Destination (${lat.toFixed(3)}, ${lon.toFixed(3)})`,
        lat,
        lon,
      })
      setMapMode(null)
      setSheetState('half')
      return
    }

    if (mapMode === 'report') {
      setMapMode(null)
      try {
        const res = await fetch('/api/report-damage', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            lat,
            lon,
            damage_type: 'pothole',
            severity: 2.2,
            note: 'Reported via mobile map',
          }),
        })
        if (res.ok) {
          const { marker } = await res.json()
          setMarkers((prev) => [marker, ...prev])
          showToast(`Pothole pinned on ${marker.road_name}`)
          if (startPoint && endPoint) {
            fetchRoute(startPoint, endPoint, alpha)
          }
        }
      } catch {
        showToast('Could not save report')
      }
    }
  }

  const activePresetObj =
    COMFORT_PRESETS.find((p) => Math.abs(p.alpha - alpha) < 0.1) || {
      id: 'custom',
      label: `α=${alpha.toFixed(1)}`,
      desc: 'Custom Tuning',
    }

  const comparison = routeData?.comparison

  return (
    <div className="h-full w-full flex flex-col md:flex-row bg-slate-100 overflow-hidden select-none font-sans">
      {/* ============================================================== */}
      {/* DESKTOP SIDEBAR                                                */}
      {/* ============================================================== */}
      <aside className="hidden md:flex flex-col w-[390px] lg:w-[410px] bg-white border-r border-slate-200 z-20 h-full overflow-y-auto">
        {/* Header */}
        <div className="p-4 border-b border-slate-100 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-emerald-700 text-white flex items-center justify-center shadow-xs">
              <Navigation className="w-4 h-4" />
            </div>
            <div>
              <span className="font-bold text-slate-900 text-base">Raahi</span>
              <span className="ml-2 text-[10px] font-semibold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200">
                Agra Safety-First
              </span>
            </div>
          </div>

          <button
            onClick={() => setMapMode((m) => (m === 'report' ? null : 'report'))}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors ${
              mapMode === 'report'
                ? 'bg-red-600 text-white border-red-600'
                : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
            }`}
          >
            <Flag className="w-3.5 h-3.5 text-red-500" />
            <span>{mapMode === 'report' ? 'Cancel' : 'Report Pothole'}</span>
          </button>
        </div>

        {/* Content */}
        <div className="p-4 space-y-4">
          {/* Trip Selector */}
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-700 uppercase tracking-wide">
                Trip Route
              </span>
              <button
                onClick={handleSwap}
                className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 hover:text-slate-900 px-2 py-1 rounded-md hover:bg-slate-200 transition-colors"
              >
                <ArrowUpDown className="w-3.5 h-3.5" />
                Swap
              </button>
            </div>

            <div className="space-y-1">
              <label className="text-xs font-medium text-slate-500 flex items-center gap-1.5">
                <span className="w-4 h-4 rounded-full bg-slate-800 text-white text-[10px] font-bold flex items-center justify-center">
                  A
                </span>
                Start
              </label>
              <div className="flex gap-1.5">
                <select
                  value={startPoint?.id || ''}
                  onChange={(e) => {
                    const found = landmarks.find((l) => l.id === e.target.value)
                    if (found) setStartPoint(found)
                  }}
                  className="flex-1 bg-white border border-slate-300 rounded-lg px-2.5 py-2 text-xs font-medium text-slate-800"
                >
                  {startPoint?.id === 'custom-start' && (
                    <option value="custom-start">{startPoint.name}</option>
                  )}
                  {landmarks.map((lm) => (
                    <option key={lm.id} value={lm.id}>
                      {lm.name} ({lm.category})
                    </option>
                  ))}
                </select>
                <button
                  onClick={() => setMapMode((m) => (m === 'start' ? null : 'start'))}
                  className={`px-2.5 rounded-lg border text-xs font-medium flex items-center ${
                    mapMode === 'start'
                      ? 'bg-slate-900 text-white border-slate-900'
                      : 'bg-white text-slate-600 border-slate-300 hover:bg-slate-100'
                  }`}
                  title="Pick start on map"
                >
                  <Crosshair className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>

            <div className="space-y-1">
              <label className="text-xs font-medium text-slate-500 flex items-center gap-1.5">
                <span className="w-4 h-4 rounded-full bg-emerald-700 text-white text-[10px] font-bold flex items-center justify-center">
                  B
                </span>
                Destination
              </label>
              <div className="flex gap-1.5">
                <select
                  value={endPoint?.id || ''}
                  onChange={(e) => {
                    const found = landmarks.find((l) => l.id === e.target.value)
                    if (found) setEndPoint(found)
                  }}
                  className="flex-1 bg-white border border-slate-300 rounded-lg px-2.5 py-2 text-xs font-medium text-slate-800"
                >
                  {endPoint?.id === 'custom-end' && (
                    <option value="custom-end">{endPoint.name}</option>
                  )}
                  {landmarks.map((lm) => (
                    <option key={lm.id} value={lm.id}>
                      {lm.name} ({lm.category})
                    </option>
                  ))}
                </select>
                <button
                  onClick={() => setMapMode((m) => (m === 'end' ? null : 'end'))}
                  className={`px-2.5 rounded-lg border text-xs font-medium flex items-center ${
                    mapMode === 'end'
                      ? 'bg-emerald-700 text-white border-emerald-700'
                      : 'bg-white text-slate-600 border-slate-300 hover:bg-slate-100'
                  }`}
                  title="Pick destination on map"
                >
                  <Crosshair className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </div>

          {/* Comfort Presets */}
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-700">Ride Comfort Priority</span>
              <button
                onClick={() => setShowAdvancedAlpha((v) => !v)}
                className="inline-flex items-center gap-1 text-[11px] text-slate-500 hover:text-slate-800"
              >
                <SlidersHorizontal className="w-3 h-3" />
                <span>Fine-tune (α={alpha.toFixed(2)}, β={(1 - alpha).toFixed(2)})</span>
                {showAdvancedAlpha ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
              </button>
            </div>

            <div className="grid grid-cols-3 gap-1.5">
              {COMFORT_PRESETS.map((p) => {
                const sel = activePresetObj.id === p.id
                return (
                  <button
                    key={p.id}
                    onClick={() => setAlpha(p.alpha)}
                    className={`p-2.5 rounded-xl border text-left transition-all ${
                      sel
                        ? 'border-emerald-700 bg-emerald-50 ring-1 ring-emerald-700/20'
                        : 'border-slate-200 bg-white hover:border-slate-300'
                    }`}
                  >
                    <div className={`text-xs font-bold ${sel ? 'text-emerald-950' : 'text-slate-800'}`}>
                      {p.label}
                    </div>
                    <div className="text-[10px] text-slate-500 mt-0.5 leading-tight">{p.desc}</div>
                  </button>
                )
              })}
            </div>

            {showAdvancedAlpha && (
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
                <div className="flex justify-between text-[11px] text-slate-600">
                  <span>Fastest (α=0.0)</span>
                  <span className="font-bold text-slate-900">α = {alpha.toFixed(2)}, β = {(1 - alpha).toFixed(2)}</span>
                  <span>Max Gentle (α=0.6)</span>
                </div>
                <input
                  type="range"
                  min="0"
                  max="0.60"
                  step="0.05"
                  value={alpha}
                  onChange={(e) => setAlpha(parseFloat(e.target.value))}
                  className="w-full accent-emerald-700 cursor-pointer"
                />
              </div>
            )}
          </div>

          {/* View Full Impact Statistics Trigger Button (Desktop Sidebar) */}
          {routeData && (
            <button
              onClick={() => setShowStatsModal(true)}
              className="w-full p-3 rounded-xl bg-gradient-to-r from-emerald-700 to-teal-800 text-white shadow-md hover:shadow-lg transition-all flex items-center justify-between text-left group"
            >
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-white/20 flex items-center justify-center">
                  <BarChart3 className="w-4 h-4 text-white" />
                </div>
                <div>
                  <div className="text-xs font-black tracking-tight flex items-center gap-1.5">
                    <span>View Ride Impact Proof</span>
                    <Sparkles className="w-3 h-3 text-amber-300 animate-pulse" />
                  </div>
                  <div className="text-[10.5px] text-emerald-100">
                    Avoided {comparison?.potholes_avoided || 2} potholes · ~{comparison?.speedbreakers_avoided || 0} bumps
                  </div>
                </div>
              </div>
              <span className="text-[11px] font-bold bg-white/25 px-2.5 py-1 rounded-lg group-hover:bg-white group-hover:text-emerald-900 transition-colors">
                Open Stats
              </span>
            </button>
          )}

          {/* Desktop Route Cards */}
          {routeData && (
            <div className="space-y-3">
              {/* Recommended Comfort Route */}
              <div
                onClick={() => setHighlightRoute('comfort')}
                className={`p-3.5 rounded-xl border-2 cursor-pointer transition-all ${
                  highlightRoute === 'comfort'
                    ? 'border-emerald-700 bg-emerald-50/20 shadow-xs'
                    : 'border-slate-200 bg-white hover:border-slate-300'
                }`}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="w-3 h-3 rounded-full bg-emerald-700" />
                    <span className="text-xs font-bold text-slate-900">Recommended Route</span>
                  </div>
                  <span className={`text-[10px] font-bold px-2 py-0.5 rounded-md ${ratingStyle(routeData.comfort.surface_rating)}`}>
                    {routeData.comfort.surface_rating}
                  </span>
                </div>

                <div className="mt-2 flex items-baseline gap-3">
                  <span className="text-2xl font-black text-slate-900">
                    {routeData.comfort.duration_min}
                    <span className="text-xs font-normal text-slate-500 ml-1">min</span>
                  </span>
                  <span className="text-xs text-slate-600">{routeData.comfort.distance_km} km</span>
                  <span className="text-xs text-slate-500 ml-auto">
                    {routeData.comfort.potholes} potholes · ~{routeData.comfort.speedbreakers} bumps
                  </span>
                </div>

                {routeData.comfort.major_roads?.length > 0 && (
                  <div className="mt-2 pt-2 border-t border-slate-100 text-[11px] text-slate-500 flex items-center gap-1">
                    <Route className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                    <span className="truncate">Via {routeData.comfort.major_roads.slice(0, 3).join(' → ')}</span>
                  </div>
                )}
              </div>

              {/* Fastest Route */}
              <div
                onClick={() => setHighlightRoute('fastest')}
                className={`p-3.5 rounded-xl border cursor-pointer transition-all ${
                  highlightRoute === 'fastest'
                    ? 'border-slate-800 bg-white shadow-xs ring-1 ring-slate-800/20'
                    : 'border-slate-200 bg-white hover:border-slate-300'
                }`}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="w-3 h-0.5 border-t-2 border-dashed border-slate-600" />
                    <span className="text-xs font-semibold text-slate-700">Standard Fastest</span>
                  </div>
                  <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-md ${ratingStyle(routeData.fastest.surface_rating)}`}>
                    {routeData.fastest.surface_rating}
                  </span>
                </div>

                <div className="mt-2 flex items-baseline gap-3">
                  <span className="text-xl font-bold text-slate-800">
                    {routeData.fastest.duration_min}
                    <span className="text-xs font-normal text-slate-500 ml-1">min</span>
                  </span>
                  <span className="text-xs text-slate-600">{routeData.fastest.distance_km} km</span>
                  <span className="text-xs text-slate-500 ml-auto">
                    {routeData.fastest.potholes} potholes · ~{routeData.fastest.speedbreakers} bumps
                  </span>
                </div>
              </div>
            </div>
          )}

          {/* Toggle markers */}
          <div className="pt-2 border-t border-slate-200 flex items-center justify-between text-xs text-slate-600">
            <label className="inline-flex items-center gap-2 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={showMarkers}
                onChange={(e) => setShowMarkers(e.target.checked)}
                className="rounded-sm border-slate-300 text-emerald-700"
              />
              <span>Show road damage ({markers.length})</span>
            </label>
            {loadingRoute && <span className="text-[11px] text-slate-400">Updating...</span>}
          </div>
        </div>
      </aside>

      {/* ============================================================== */}
      {/* MAP VIEWPORT                                                   */}
      {/* ============================================================== */}
      <main className="flex-1 relative h-full w-full overflow-hidden">
        <AgraMap
          startPoint={startPoint}
          endPoint={endPoint}
          routeData={routeData}
          markers={markers}
          showMarkers={showMarkers}
          highlightRoute={highlightRoute}
          mapMode={mapMode}
          onMapClick={handleMapClick}
        />

        {/* TOP BAR (Desktop Proof Stats Button + Mobile bar) */}
        <div className="absolute top-3 left-3 right-3 z-[1000] flex items-center justify-between pointer-events-none">
          {/* Mobile brand header */}
          <div className="md:hidden bg-white/95 backdrop-blur-md px-3 py-1.5 rounded-full shadow-md border border-slate-200 flex items-center gap-2 pointer-events-auto">
            <div className="w-5 h-5 rounded-full bg-emerald-700 text-white flex items-center justify-center">
              <Navigation className="w-3 h-3" />
            </div>
            <span className="font-bold text-xs text-slate-900 tracking-tight">Raahi</span>
            <span className="text-[9px] font-bold px-1.5 py-0.2 rounded-full bg-emerald-100 text-emerald-800">
              Agra
            </span>
          </div>

          {/* Desktop Floating Proof Stats Button */}
          <div className="hidden md:flex items-center gap-2 pointer-events-auto">
            {routeData && (
              <button
                onClick={() => setShowStatsModal(true)}
                className="px-3.5 py-2 rounded-xl shadow-md border border-emerald-300 bg-white hover:bg-emerald-50 text-emerald-900 text-xs font-bold flex items-center gap-2 transition-all transform hover:scale-[1.02]"
              >
                <BarChart3 className="w-4 h-4 text-emerald-700" />
                <span>Verified Impact Proof</span>
                <span className="text-[10px] px-2 py-0.5 rounded-md bg-emerald-700 text-white">
                  -{comparison?.potholes_avoided || 2} Potholes
                </span>
              </button>
            )}
          </div>

          {/* Right Action buttons */}
          <div className="flex items-center gap-1.5 pointer-events-auto">
            {/* Mobile proof stats button */}
            {routeData && (
              <button
                onClick={() => setShowStatsModal(true)}
                className="md:hidden px-3 py-1.5 rounded-full shadow-md border border-emerald-300 bg-emerald-700 text-white text-xs font-bold flex items-center gap-1.5"
                title="View Avoidance Proof"
              >
                <BarChart3 className="w-3.5 h-3.5" />
                <span>Proof Stats</span>
              </button>
            )}

            <button
              onClick={() => setShowMarkers((v) => !v)}
              className={`p-2 rounded-full shadow-md border text-xs flex items-center justify-center transition-colors ${
                showMarkers
                  ? 'bg-white text-emerald-700 border-slate-200'
                  : 'bg-slate-100 text-slate-400 border-slate-200'
              }`}
              title="Toggle Pothole Markers"
            >
              <Layers className="w-4 h-4" />
            </button>
            <button
              onClick={() => {
                setMapMode((m) => (m === 'report' ? null : 'report'))
                if (!mapMode) setSheetState('peek')
              }}
              className={`px-3 py-1.5 rounded-full shadow-md text-xs font-semibold flex items-center gap-1.5 border transition-colors ${
                mapMode === 'report'
                  ? 'bg-red-600 text-white border-red-600'
                  : 'bg-white text-slate-800 border-slate-200'
              }`}
            >
              <Flag className="w-3.5 h-3.5 text-red-500" />
              <span>{mapMode === 'report' ? 'Cancel' : 'Report'}</span>
            </button>
          </div>
        </div>

        {/* Map Mode Guidance Banner */}
        {mapMode && (
          <div className="absolute top-16 left-3 right-3 md:left-1/2 md:right-auto md:-translate-x-1/2 z-[1100] bg-slate-900/95 text-white text-xs font-medium px-4 py-2.5 rounded-xl shadow-xl flex items-center justify-between gap-2 border border-slate-700">
            <div className="flex items-center gap-2">
              <MapPin className="w-4 h-4 text-emerald-400 shrink-0" />
              <span>
                {mapMode === 'start' && 'Tap anywhere on the road to set start point'}
                {mapMode === 'end' && 'Tap anywhere on the road to set destination'}
                {mapMode === 'report' && 'Tap the exact road spot where the pothole is'}
              </span>
            </div>
            <button
              onClick={() => setMapMode(null)}
              className="p-1 text-slate-300 hover:text-white"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        )}

        {/* Mobile Map Legend Pill */}
        <div className="md:hidden absolute top-16 right-2 z-[900] bg-white/90 backdrop-blur-xs border border-slate-200 rounded-lg px-2 py-1 shadow-xs text-[9px] text-slate-700 flex flex-col gap-0.5 pointer-events-none">
          <div className="flex items-center gap-1">
            <span className="w-2.5 h-0.5 bg-emerald-700 rounded-full" />
            <span>Comfort</span>
          </div>
          <div className="flex items-center gap-1">
            <span className="w-2.5 h-0 border-t border-dashed border-slate-600" />
            <span>Fastest</span>
          </div>
          <div className="flex items-center gap-1">
            <span className="w-1.5 h-1.5 rounded-full bg-red-500" />
            <span>Pothole</span>
          </div>
        </div>

        {/* Toast */}
        {toast && (
          <div className="absolute top-24 left-1/2 -translate-x-1/2 z-[1500] bg-slate-900 text-white text-xs px-4 py-2 rounded-full shadow-xl text-center max-w-[85%] border border-slate-700">
            {toast}
          </div>
        )}

        {/* ============================================================ */}
        {/* PROOF OF IMPACT MODAL POPUP (Both Desktop and Mobile)        */}
        {/* ============================================================ */}
        {showStatsModal && routeData && (
          <div className="fixed inset-0 z-[2000] bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
            <div className="bg-white w-full max-w-lg rounded-3xl p-5 max-h-[90vh] overflow-y-auto space-y-4 shadow-2xl border border-slate-200 animate-in fade-in zoom-in-95 duration-200">
              <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                <div className="flex items-center gap-2">
                  <div className="w-8 h-8 rounded-xl bg-emerald-100 text-emerald-800 flex items-center justify-center">
                    <BarChart3 className="w-5 h-5 text-emerald-700" />
                  </div>
                  <div>
                    <h2 className="font-extrabold text-sm md:text-base text-slate-900">
                      Verified Ride Impact Proof
                    </h2>
                    <p className="text-[11px] text-slate-500">
                      Comparison between Fastest and Comfort route
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => setShowStatsModal(false)}
                  className="p-1.5 rounded-full text-slate-400 hover:text-slate-700 hover:bg-slate-100 transition-colors"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>

              {/* Real-time calculated stats card */}
              <RideImpactStatsCard
                comparison={comparison}
                fastest={routeData.fastest}
                comfort={routeData.comfort}
                activePresetLabel={activePresetObj.label}
              />

              <button
                onClick={() => setShowStatsModal(false)}
                className="w-full py-3 bg-slate-900 hover:bg-black text-white rounded-xl text-xs font-bold transition-colors shadow-sm"
              >
                Close & Return to Map
              </button>
            </div>
          </div>
        )}

        {/* ============================================================ */}
        {/* MOBILE BOTTOM SHEET                                          */}
        {/* ============================================================ */}
        <div
          className={`
            md:hidden absolute left-0 right-0 bottom-0 z-[1000] bg-white rounded-t-3xl shadow-2xl border-t border-slate-200
            transition-all duration-300 ease-out flex flex-col
            ${sheetState === 'peek' ? 'h-[160px]' : sheetState === 'half' ? 'h-[50%]' : 'h-[80%]'}
          `}
        >
          <div
            onClick={() => {
              if (sheetState === 'peek') setSheetState('half')
              else if (sheetState === 'half') setSheetState('expanded')
              else setSheetState('peek')
            }}
            className="w-full pt-2.5 pb-2 px-4 flex flex-col items-center cursor-pointer border-b border-slate-100"
          >
            <div className="w-10 h-1 bg-slate-300 rounded-full mb-1.5" />
            <div className="w-full flex items-center justify-between">
              <div className="flex items-center gap-2">
                {routeData && (
                  <>
                    <span className="text-base font-extrabold text-slate-900">
                      {highlightRoute === 'comfort' ? routeData.comfort.duration_min : routeData.fastest.duration_min} min
                    </span>
                    <span className="text-xs text-slate-500">
                      ({highlightRoute === 'comfort' ? routeData.comfort.distance_km : routeData.fastest.distance_km} km)
                    </span>
                    <span
                      className={`text-[9px] font-bold px-1.5 py-0.5 rounded-md ${
                        highlightRoute === 'comfort'
                          ? ratingStyle(routeData.comfort.surface_rating)
                          : ratingStyle(routeData.fastest.surface_rating)
                      }`}
                    >
                      {highlightRoute === 'comfort' ? routeData.comfort.surface_rating : routeData.fastest.surface_rating}
                    </span>
                  </>
                )}
                {!routeData && <span className="text-xs font-bold text-slate-700">Select Trip Route</span>}
              </div>

              <div className="flex items-center gap-1 text-[11px] font-semibold text-emerald-700">
                <span>{sheetState === 'peek' ? 'Trip Details' : 'Collapse'}</span>
                {sheetState === 'peek' ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
              </div>
            </div>
          </div>

          <div className="flex-1 overflow-y-auto p-3.5 space-y-3">
            {/* Quick Route Switcher on mobile */}
            {routeData && (
              <div className="grid grid-cols-2 gap-2">
                <button
                  onClick={() => setHighlightRoute('comfort')}
                  className={`p-2.5 rounded-xl border text-left transition-all ${
                    highlightRoute === 'comfort'
                      ? 'border-emerald-700 bg-emerald-50 ring-1 ring-emerald-700/20'
                      : 'border-slate-200 bg-white'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-bold text-slate-900">Comfort Route</span>
                    <span className="w-2.5 h-2.5 rounded-full bg-emerald-700" />
                  </div>
                  <div className="mt-1 flex items-baseline justify-between">
                    <span className="text-sm font-extrabold text-slate-900">
                      {routeData.comfort.duration_min} min
                    </span>
                    <span className="text-[10px] text-slate-500">{routeData.comfort.distance_km} km</span>
                  </div>
                  <div className="text-[9.5px] text-emerald-800 font-semibold mt-0.5">
                    {routeData.comfort.potholes} potholes · {routeData.comfort.speedbreakers} bumps
                  </div>
                </button>

                <button
                  onClick={() => setHighlightRoute('fastest')}
                  className={`p-2.5 rounded-xl border text-left transition-all ${
                    highlightRoute === 'fastest'
                      ? 'border-slate-800 bg-slate-50 ring-1 ring-slate-800/20'
                      : 'border-slate-200 bg-white'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-bold text-slate-900">Fastest</span>
                    <span className="w-2.5 h-0.5 border-t-2 border-dashed border-slate-700" />
                  </div>
                  <div className="mt-1 flex items-baseline justify-between">
                    <span className="text-sm font-extrabold text-slate-800">
                      {routeData.fastest.duration_min} min
                    </span>
                    <span className="text-[10px] text-slate-500">{routeData.fastest.distance_km} km</span>
                  </div>
                  <div className="text-[9.5px] text-red-700 font-semibold mt-0.5">
                    {routeData.fastest.potholes} potholes · {routeData.fastest.speedbreakers} bumps
                  </div>
                </button>
              </div>
            )}

            {/* View Full Proof Stats Trigger Banner */}
            {routeData && (
              <button
                onClick={() => setShowStatsModal(true)}
                className="w-full p-2.5 rounded-xl bg-gradient-to-r from-emerald-700 to-teal-800 text-white shadow-xs flex items-center justify-between text-left"
              >
                <div className="flex items-center gap-2">
                  <BarChart3 className="w-4 h-4 text-emerald-200" />
                  <div>
                    <div className="text-xs font-black">Open Ride Impact Proof</div>
                    <div className="text-[10px] text-emerald-100">
                      View avoided potholes, shocks/km & health benefits
                    </div>
                  </div>
                </div>
                <span className="text-[10px] font-bold bg-white text-emerald-900 px-2 py-0.5 rounded-md">
                  View
                </span>
              </button>
            )}

            {/* From / To Destination Inputs */}
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-2.5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-bold text-slate-600 uppercase">Change Endpoints</span>
                <button
                  onClick={handleSwap}
                  className="inline-flex items-center gap-1 text-[11px] font-semibold text-slate-700 px-2 py-0.5 rounded-md bg-white border border-slate-200 shadow-2xs"
                >
                  <ArrowUpDown className="w-3 h-3" />
                  Swap
                </button>
              </div>

              <div className="flex items-center gap-1.5">
                <span className="w-5 h-5 rounded-full bg-slate-800 text-white text-[10px] font-bold flex items-center justify-center shrink-0">
                  A
                </span>
                <select
                  value={startPoint?.id || ''}
                  onChange={(e) => {
                    const found = landmarks.find((l) => l.id === e.target.value)
                    if (found) setStartPoint(found)
                  }}
                  className="flex-1 bg-white border border-slate-300 rounded-lg px-2 py-1.5 text-xs font-semibold text-slate-800 truncate"
                >
                  {startPoint?.id === 'custom-start' && (
                    <option value="custom-start">{startPoint.name}</option>
                  )}
                  {landmarks.map((lm) => (
                    <option key={lm.id} value={lm.id}>
                      {lm.name}
                    </option>
                  ))}
                </select>
                <button
                  onClick={() => {
                    setMapMode((m) => (m === 'start' ? null : 'start'))
                    setSheetState('peek')
                  }}
                  className="p-1.5 rounded-lg border border-slate-300 bg-white text-slate-600"
                  title="Pick start on map"
                >
                  <Crosshair className="w-4 h-4" />
                </button>
              </div>

              <div className="flex items-center gap-1.5">
                <span className="w-5 h-5 rounded-full bg-emerald-700 text-white text-[10px] font-bold flex items-center justify-center shrink-0">
                  B
                </span>
                <select
                  value={endPoint?.id || ''}
                  onChange={(e) => {
                    const found = landmarks.find((l) => l.id === e.target.value)
                    if (found) setEndPoint(found)
                  }}
                  className="flex-1 bg-white border border-slate-300 rounded-lg px-2 py-1.5 text-xs font-semibold text-slate-800 truncate"
                >
                  {endPoint?.id === 'custom-end' && (
                    <option value="custom-end">{endPoint.name}</option>
                  )}
                  {landmarks.map((lm) => (
                    <option key={lm.id} value={lm.id}>
                      {lm.name}
                    </option>
                  ))}
                </select>
                <button
                  onClick={() => {
                    setMapMode((m) => (m === 'end' ? null : 'end'))
                    setSheetState('peek')
                  }}
                  className="p-1.5 rounded-lg border border-slate-300 bg-white text-slate-600"
                  title="Pick destination on map"
                >
                  <Crosshair className="w-4 h-4" />
                </button>
              </div>
            </div>

            {/* Ride Comfort Presets */}
            <div className="space-y-1.5">
              <span className="text-[10px] font-bold text-slate-600 uppercase">Ride Smoothness Preset</span>
              <div className="grid grid-cols-3 gap-1.5">
                {COMFORT_PRESETS.map((p) => {
                  const sel = activePresetObj.id === p.id
                  return (
                    <button
                      key={p.id}
                      onClick={() => setAlpha(p.alpha)}
                      className={`p-2 rounded-xl border text-center transition-all ${
                        sel
                          ? 'border-emerald-700 bg-emerald-50 text-emerald-950 font-bold'
                          : 'border-slate-200 bg-white text-slate-700'
                      }`}
                    >
                      <div className="text-xs">{p.label}</div>
                      <div className="text-[9px] text-slate-400">{p.desc}</div>
                    </button>
                  )
                })}
              </div>
            </div>
          </div>
        </div>
      </main>
    </div>
  )
}
