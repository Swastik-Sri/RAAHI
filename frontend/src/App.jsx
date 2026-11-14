import { useCallback, useEffect, useState } from 'react'
import {
  ArrowUpDown,
  ChevronDown,
  ChevronUp,
  Crosshair,
  Flag,
  Layers,
  MapPin,
  Navigation,
  Route,
  ShieldCheck,
  SlidersHorizontal,
  X,
} from 'lucide-react'
import AgraMap from './components/AgraMap.jsx'

const COMFORT_PRESETS = [
  { id: 'standard', label: 'Fastest', desc: 'Direct route', alpha: 0.0 },
  { id: 'balanced', label: 'Balanced', desc: 'Avoid potholes', alpha: 1.5 },
  { id: 'gentle', label: 'Gentle', desc: 'Smoothest', alpha: 3.5 },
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

  const [alpha, setAlpha] = useState(3.5)
  const [showAdvancedAlpha, setShowAdvancedAlpha] = useState(false)
  const [showMarkers, setShowMarkers] = useState(true)
  const [highlightRoute, setHighlightRoute] = useState('comfort')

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

  const activePreset =
    COMFORT_PRESETS.find((p) => Math.abs(p.alpha - alpha) < 0.05)?.id || 'custom'

  const comparison = routeData?.comparison

  return (
    <div className="h-full w-full flex flex-col md:flex-row bg-slate-100 overflow-hidden select-none font-sans">
      {/* DESKTOP SIDEBAR */}
      <aside className="hidden md:flex flex-col w-[390px] lg:w-[420px] bg-white border-r border-slate-200 z-20 h-full overflow-y-auto">
        <div className="p-4 border-b border-slate-100 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-emerald-700 text-white flex items-center justify-center shadow-xs">
              <Navigation className="w-4 h-4" />
            </div>
            <div>
              <span className="font-bold text-slate-900 text-base">Raahi</span>
              <span className="ml-2 text-[10px] font-semibold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200">
                Agra Smooth Routes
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

        <div className="p-4 space-y-4">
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

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-700">Ride Comfort</span>
              <button
                onClick={() => setShowAdvancedAlpha((v) => !v)}
                className="inline-flex items-center gap-1 text-[11px] text-slate-500 hover:text-slate-800"
              >
                <SlidersHorizontal className="w-3 h-3" />
                <span>Fine-tune (α = {alpha.toFixed(1)})</span>
                {showAdvancedAlpha ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
              </button>
            </div>

            <div className="grid grid-cols-3 gap-1.5">
              {COMFORT_PRESETS.map((p) => {
                const sel = activePreset === p.id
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
                    <div className="text-[10px] text-slate-500 mt-0.5">{p.desc}</div>
                  </button>
                )
              })}
            </div>

            {showAdvancedAlpha && (
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
                <div className="flex justify-between text-[11px] text-slate-600">
                  <span>Fastest (α=0)</span>
                  <span className="font-bold text-slate-900">α = {alpha.toFixed(1)}</span>
                  <span>Maximum Smooth (α=6)</span>
                </div>
                <input
                  type="range"
                  min="0"
                  max="6"
                  step="0.5"
                  value={alpha}
                  onChange={(e) => setAlpha(parseFloat(e.target.value))}
                  className="w-full accent-emerald-700 cursor-pointer"
                />
              </div>
            )}
          </div>

          {routeData && (
            <div className="space-y-3">
              {!comparison.routes_identical ? (
                <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 flex items-start gap-2.5">
                  <ShieldCheck className="w-4 h-4 text-emerald-700 shrink-0 mt-0.5" />
                  <div className="text-xs text-emerald-950 leading-relaxed">
                    <span className="font-bold">Smoother ride found.</span>{' '}
                    {comparison.rough_segments_avoided > 0 ? (
                      <>
                        Avoids <strong>{comparison.rough_segments_avoided}</strong> bad road stretch
                        {comparison.potholes_avoided > 0 ? ` (${comparison.potholes_avoided} fewer potholes)` : ''}
                      </>
                    ) : (
                      <>Follows better paved road</>
                    )}
                    {comparison.extra_minutes > 0 ? ` for +${comparison.extra_minutes} min.` : '.'}
                  </div>
                </div>
              ) : null}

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
                    {routeData.comfort.rough_segments} rough stretch{routeData.comfort.rough_segments === 1 ? '' : 'es'}
                  </span>
                </div>

                {routeData.comfort.major_roads?.length > 0 && (
                  <div className="mt-2 pt-2 border-t border-slate-100 text-[11px] text-slate-500 flex items-center gap-1">
                    <Route className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                    <span className="truncate">Via {routeData.comfort.major_roads.slice(0, 3).join(' → ')}</span>
                  </div>
                )}
              </div>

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
                    {routeData.fastest.rough_segments} rough stretch{routeData.fastest.rough_segments === 1 ? '' : 'es'}
                  </span>
                </div>
              </div>
            </div>
          )}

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

      {/* MAP VIEWPORT (Full viewport on phone) */}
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

        {/* MOBILE FLOATING BAR */}
        <div className="md:hidden absolute top-2 left-2 right-2 z-[1000] flex items-center justify-between pointer-events-none">
          <div className="bg-white/95 backdrop-blur-md px-3 py-1.5 rounded-full shadow-md border border-slate-200 flex items-center gap-2 pointer-events-auto">
            <div className="w-5 h-5 rounded-full bg-emerald-700 text-white flex items-center justify-center">
              <Navigation className="w-3 h-3" />
            </div>
            <span className="font-bold text-xs text-slate-900 tracking-tight">Raahi</span>
            <span className="text-[9px] font-bold px-1.5 py-0.2 rounded-full bg-emerald-100 text-emerald-800">
              Agra
            </span>
          </div>

          <div className="flex items-center gap-1.5 pointer-events-auto">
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
          <div className="absolute top-14 left-3 right-3 md:left-1/2 md:right-auto md:-translate-x-1/2 z-[1100] bg-slate-900/95 text-white text-xs font-medium px-4 py-2.5 rounded-xl shadow-xl flex items-center justify-between gap-2 border border-slate-700">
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
        <div className="md:hidden absolute top-14 right-2 z-[900] bg-white/90 backdrop-blur-xs border border-slate-200 rounded-lg px-2 py-1 shadow-xs text-[9px] text-slate-700 flex flex-col gap-0.5 pointer-events-none">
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
          <div className="absolute top-20 left-1/2 -translate-x-1/2 z-[1500] bg-slate-900 text-white text-xs px-4 py-2 rounded-full shadow-xl text-center max-w-[85%] border border-slate-700">
            {toast}
          </div>
        )}

        {/* MOBILE BOTTOM SHEET */}
        <div
          className={`
            md:hidden absolute left-0 right-0 bottom-0 z-[1000] bg-white rounded-t-3xl shadow-2xl border-t border-slate-200
            transition-all duration-300 ease-out flex flex-col
            ${sheetState === 'peek' ? 'h-[148px]' : sheetState === 'half' ? 'h-[50%]' : 'h-[85%]'}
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
                <span>{sheetState === 'peek' ? 'More' : 'Collapse'}</span>
                {sheetState === 'peek' ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
              </div>
            </div>
          </div>

          <div className="flex-1 overflow-y-auto p-3.5 space-y-3">
            {routeData && (
              <div className="grid grid-cols-2 gap-2">
                <button
                  onClick={() => setHighlightRoute('comfort')}
                  className={`p-2 rounded-xl border text-left transition-all ${
                    highlightRoute === 'comfort'
                      ? 'border-emerald-700 bg-emerald-50 ring-1 ring-emerald-700/20'
                      : 'border-slate-200 bg-white'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-bold text-slate-900">Smooth Route</span>
                    <span className="w-2 h-2 rounded-full bg-emerald-700" />
                  </div>
                  <div className="mt-1 flex items-baseline justify-between">
                    <span className="text-sm font-extrabold text-slate-900">
                      {routeData.comfort.duration_min} min
                    </span>
                    <span className="text-[10px] text-slate-500">{routeData.comfort.distance_km} km</span>
                  </div>
                </button>

                <button
                  onClick={() => setHighlightRoute('fastest')}
                  className={`p-2 rounded-xl border text-left transition-all ${
                    highlightRoute === 'fastest'
                      ? 'border-slate-800 bg-slate-50 ring-1 ring-slate-800/20'
                      : 'border-slate-200 bg-white'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-bold text-slate-900">Fastest</span>
                    <span className="w-2 h-0.5 border-t border-dashed border-slate-700" />
                  </div>
                  <div className="mt-1 flex items-baseline justify-between">
                    <span className="text-sm font-extrabold text-slate-800">
                      {routeData.fastest.duration_min} min
                    </span>
                    <span className="text-[10px] text-slate-500">{routeData.fastest.distance_km} km</span>
                  </div>
                </button>
              </div>
            )}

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

            <div className="space-y-1.5">
              <span className="text-[10px] font-bold text-slate-600 uppercase">Ride Smoothness</span>
              <div className="grid grid-cols-3 gap-1.5">
                {COMFORT_PRESETS.map((p) => {
                  const sel = activePreset === p.id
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

            {comparison && !comparison.routes_identical && (
              <div className="p-2.5 rounded-xl bg-emerald-50 border border-emerald-200 flex items-start gap-2">
                <ShieldCheck className="w-4 h-4 text-emerald-700 shrink-0 mt-0.5" />
                <div className="text-[11px] text-emerald-950 leading-tight">
                  <span className="font-bold">Avoids {comparison.rough_segments_avoided} bad stretch(es)</span>
                  {comparison.potholes_avoided > 0 ? ` with ${comparison.potholes_avoided} fewer potholes` : ''}.
                </div>
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  )
}
