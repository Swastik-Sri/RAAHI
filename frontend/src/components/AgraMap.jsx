import { useEffect, useRef } from 'react'
import L from 'leaflet'

const AGRA_CENTER = [27.185, 78.008]

function createPinIcon(label, bgColor) {
  return L.divIcon({
    className: 'custom-pin',
    html: `<div style="
      width: 28px;
      height: 28px;
      border-radius: 9999px;
      background: ${bgColor};
      color: #ffffff;
      font-weight: 700;
      font-size: 13px;
      display: flex;
      align-items: center;
      justify-content: center;
      border: 2.5px solid #ffffff;
      box-shadow: 0 3px 10px rgba(15,23,42,0.28);
    ">${label}</div>`,
    iconSize: [28, 28],
    iconAnchor: [14, 14],
  })
}

export default function AgraMap({
  startPoint,
  endPoint,
  routeData,
  markers,
  showMarkers,
  highlightRoute,
  mapMode,
  onMapClick,
}) {
  const containerRef = useRef(null)
  const mapRef = useRef(null)
  const layersRef = useRef({
    routes: null,
    pins: null,
    damage: null,
  })
  const onMapClickRef = useRef(onMapClick)
  onMapClickRef.current = onMapClick

  // Initialize Leaflet map once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return

    const map = L.map(containerRef.current, {
      center: AGRA_CENTER,
      zoom: 13,
      zoomControl: false,
    })

    L.control.zoom({ position: 'bottomright' }).addTo(map)

    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
    }).addTo(map)

    layersRef.current.routes = L.layerGroup().addTo(map)
    layersRef.current.damage = L.layerGroup().addTo(map)
    layersRef.current.pins = L.layerGroup().addTo(map)

    map.on('click', (e) => {
      if (onMapClickRef.current) {
        onMapClickRef.current(e.latlng.lat, e.latlng.lng)
      }
    })

    mapRef.current = map
    return () => {
      map.remove()
      mapRef.current = null
    }
  }, [])

  // Cursor hint when picking on map
  useEffect(() => {
    const el = containerRef.current
    if (!el) return
    el.style.cursor = mapMode ? 'crosshair' : ''
  }, [mapMode])

  // Render Start & End pins
  useEffect(() => {
    const layer = layersRef.current.pins
    if (!layer) return
    layer.clearLayers()

    if (startPoint) {
      L.marker([startPoint.lat, startPoint.lon], {
        icon: createPinIcon('A', '#1e293b'),
      })
        .bindTooltip(`Start: ${startPoint.name}`, { direction: 'top', offset: [0, -10] })
        .addTo(layer)
    }

    if (endPoint) {
      L.marker([endPoint.lat, endPoint.lon], {
        icon: createPinIcon('B', '#15803d'),
      })
        .bindTooltip(`Destination: ${endPoint.name}`, { direction: 'top', offset: [0, -10] })
        .addTo(layer)
    }
  }, [startPoint, endPoint])

  // Render Fastest & Comfort routes
  useEffect(() => {
    const layer = layersRef.current.routes
    const map = mapRef.current
    if (!layer || !map) return
    layer.clearLayers()

    if (!routeData) return

    const fastestCoords = routeData.fastest?.coordinates || []
    const comfortCoords = routeData.comfort?.coordinates || []

    const boundsPoints = []

    if (fastestCoords.length > 1) {
      L.polyline(fastestCoords, {
        color: '#ffffff',
        weight: 8,
        opacity: 0.9,
      }).addTo(layer)

      L.polyline(fastestCoords, {
        color: '#475569',
        weight: highlightRoute === 'fastest' ? 5.5 : 4,
        opacity: highlightRoute === 'comfort' ? 0.65 : 0.95,
        dashArray: '8, 7',
      })
        .bindPopup(
          `<div class="text-xs">
            <div class="font-semibold text-slate-800">Fastest Route</div>
            <div class="text-slate-600 mt-0.5">${routeData.fastest.distance_km} km · ~${routeData.fastest.duration_min} min</div>
            <div class="text-slate-600">Surface: <strong>${routeData.fastest.surface_rating}</strong></div>
          </div>`
        )
        .addTo(layer)

      boundsPoints.push(...fastestCoords)
    }

    if (comfortCoords.length > 1) {
      L.polyline(comfortCoords, {
        color: '#ffffff',
        weight: 9,
        opacity: 0.95,
      }).addTo(layer)

      L.polyline(comfortCoords, {
        color: '#15803d',
        weight: highlightRoute === 'fastest' ? 4 : 6,
        opacity: highlightRoute === 'fastest' ? 0.6 : 0.98,
      })
        .bindPopup(
          `<div class="text-xs">
            <div class="font-semibold text-emerald-800">Recommended Comfort Route</div>
            <div class="text-slate-600 mt-0.5">${routeData.comfort.distance_km} km · ~${routeData.comfort.duration_min} min</div>
            <div class="text-slate-600">Surface: <strong>${routeData.comfort.surface_rating}</strong></div>
          </div>`
        )
        .addTo(layer)

      boundsPoints.push(...comfortCoords)
    }

    if (boundsPoints.length > 1) {
      map.fitBounds(boundsPoints, { padding: [48, 48], maxZoom: 15 })
    }
  }, [routeData, highlightRoute])

  // Render Road Damage markers
  useEffect(() => {
    const layer = layersRef.current.damage
    if (!layer) return
    layer.clearLayers()

    if (!showMarkers || !markers?.length) return

    const fastestMarkerIds = new Set(routeData?.fastest?.marker_ids || [])
    const comfortMarkerIds = new Set(routeData?.comfort?.marker_ids || [])

    markers.forEach((m) => {
      const isSevere = m.badness_score >= 1.35 || m.damage_type === 'pothole'
      
      // Is this pothole bypassed (present on fastest route, avoided on comfort route)?
      const isBypassed = fastestMarkerIds.has(m.id) && !comfortMarkerIds.has(m.id)
      const isHitOnComfort = comfortMarkerIds.has(m.id)

      let radius = isSevere ? 5.5 : 4.5
      let color = isSevere ? '#dc2626' : '#d97706'
      let fill = isSevere ? '#ef4444' : '#f59e0b'
      let fillOpacity = 0.85

      if (isBypassed) {
        radius = 8.5
        color = '#b91c1c'
        fill = '#ef4444'
        fillOpacity = 1.0
      }

      const circle = L.circleMarker([m.lat, m.lon], {
        radius: radius,
        color: '#ffffff',
        weight: isBypassed ? 2.5 : 1.5,
        fillColor: fill,
        fillOpacity: fillOpacity,
      })

      const popupHtml = `
        <div style="min-width: 210px; font-family: 'Plus Jakarta Sans', sans-serif;">
          ${
            isBypassed
              ? `<div style="background:#ecfdf5; border:1px solid #a7f3d0; color:#065f46; font-size:10.5px; font-weight:800; padding:3px 8px; border-radius:6px; margin-bottom:6px; display:flex; align-items:center; gap:4px;">
                  <span style="display:inline-block; width:6px; height:6px; border-radius:99px; background:#059669;"></span>
                  BYPASSED BY COMFORT ROUTE!
                </div>`
              : ''
          }
          ${
            isHitOnComfort
              ? `<div style="background:#fffbeb; border:1px solid #fde68a; color:#92400e; font-size:10.5px; font-weight:700; padding:3px 8px; border-radius:6px; margin-bottom:6px;">
                  ENCOUNTERED ON ROUTE
                </div>`
              : ''
          }
          <div style="display:flex; align-items:center; gap:6px; margin-bottom:4px;">
            <span style="display:inline-block; width:8px; height:8px; border-radius:99px; background:${color};"></span>
            <strong style="font-size:13px; color:#0f172a;">${m.label}</strong>
          </div>
          <div style="font-size:12px; color:#475569; margin-bottom:6px;">${m.road_name}</div>
          <div style="display:grid; grid-template-columns:1fr 1fr; gap:4px; font-size:11px; background:#f8fafc; padding:6px 8px; border-radius:6px; border:1px solid #e2e8f0;">
            <div><span style="color:#64748b;">Potholes:</span> <strong>${m.potholes ?? 0}</strong></div>
            <div><span style="color:#64748b;">Cracks:</span> <strong>${m.cracks ?? 0}</strong></div>
            <div style="grid-column:span 2;"><span style="color:#64748b;">Damage score:</span> <strong>${m.badness_score}</strong></div>
          </div>
          <div style="font-size:10px; color:#64748b; margin-top:5px;">Source: ${m.source}</div>
        </div>
      `
      circle.bindPopup(popupHtml)

      if (isBypassed) {
        circle.bindTooltip('🛡️ Pothole Bypassed by Raahi', {
          direction: 'top',
          offset: [0, -8],
          className: 'bypassed-tooltip',
        })
      }

      circle.addTo(layer)
    })
  }, [markers, showMarkers, routeData])

  return <div ref={containerRef} className="w-full h-full" />
}
