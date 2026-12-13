// The map: MapLibre GL (WebGL), so zones cluster smoothly, each zone shows its availability as a bubble, and an open zone's lots
// are drawn in their status colours, flat or in 3D relief (height = an available lot's total price). Basemaps: OpenFreeMap vector
// styles (plan and night, labels in the visitor's language, no key), Esri satellite, and OpenStreetMap offline, which still reads
// the demo zones' prefetched tiles first. Our layers are re-laid over whichever basemap is chosen.
import { useEffect, useRef, useState } from 'react'
import maplibregl from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import { Box, Layers, LocateFixed, Map as MapIc, Moon, Satellite } from 'lucide-react'
import { ex, fmt } from './i18n-explore.js'
import { cn } from '@/lib/utils'

export const STATUS_COLOR = { disponible: 'var(--lot-free)', 'non disponible': 'var(--lot-taken)', 'réservé': 'var(--lot-reserved)', 'aux enchères': 'var(--lot-auction)', 'attribué': 'var(--lot-taken)' }
const HEX = { disponible: '#0f9d48', 'non disponible': '#a4b3b9', 'réservé': '#ce651b', 'aux enchères': '#0a6fa9', 'attribué': '#a4b3b9' }  // charte AFI
const NAVY = '#17598b', ORANGE = '#e94e1b', CYAN = '#04b4e3'
const TUNISIA = [[7.5, 30.2], [11.6, 37.55]]
const GLYPHS = 'https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf'
const OSM = 'https://tile.openstreetmap.org/'
const VECTOR = { plan: 'https://tiles.openfreemap.org/styles/positron', sombre: 'https://tiles.openfreemap.org/styles/dark' }
const RASTER = {
  satellite: { tiles: ['https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'], attribution: 'Imagerie © Esri, Maxar, Earthstar Geographics', maxzoom: 19,
    labels: ['https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}'] },
  osm: { tiles: [`${OSM}{z}/{x}/{y}.png`], attribution: '© OpenStreetMap', maxzoom: 19 },
}
const BASE_ICON = { plan: MapIc, sombre: Moon, satellite: Satellite }
const OURS = new Set(['zones', 'lots', 'results', 'marks'])

// Arabic place names need MapLibre's RTL text shaping; loaded only when an Arabic label is drawn
try { if (maplibregl.getRTLTextPluginStatus?.() === 'unavailable') maplibregl.setRTLTextPlugin('https://unpkg.com/@mapbox/mapbox-gl-rtl-text@0.3.0/dist/mapbox-gl-rtl-text.js', true) } catch { /* offline: Latin labels still draw */ }

// prefetched tiles of the demo zones (public/tiles/index.json): the offline basemap reads them before OpenStreetMap
const local = new Set()
const ready = fetch('/tiles/index.json').then((r) => (r.ok ? r.json() : [])).then((keys) => keys.forEach((k) => local.add(k))).catch(() => {})
const transformRequest = (url) => {
  if (!url.startsWith(OSM)) return { url }
  const key = url.slice(OSM.length).replace(/\.png$/, '')
  return { url: local.has(key) ? `/tiles/${key}.png` : url }
}

const isDark = () => document.documentElement.classList.contains('dark')
const reduce = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
const fc = (features) => ({ type: 'FeatureCollection', features })
const pt = (lon, lat, properties) => ({ type: 'Feature', geometry: { type: 'Point', coordinates: [lon, lat] }, properties })
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]))

// place names in the visitor's language, then the Latin name, then whatever the map has
const NAME = {
  fr: ['coalesce', ['get', 'name:fr'], ['get', 'name:latin'], ['get', 'name']],
  en: ['coalesce', ['get', 'name:en'], ['get', 'name:latin'], ['get', 'name']],
  ar: ['coalesce', ['get', 'name:ar'], ['get', 'name:nonlatin'], ['get', 'name']],
}
const vectorCache = {}
async function baseStyle(kind, lang) {
  if (VECTOR[kind]) {
    const st = structuredClone(vectorCache[kind] ||= await fetch(VECTOR[kind]).then((r) => r.json()))
    for (const l of st.layers) if (l.layout?.['text-field'] && JSON.stringify(l.layout['text-field']).includes('name')) l.layout['text-field'] = NAME[lang] || NAME.fr
    return { ...st, projection: { type: 'globe' } }
  }
  const r = RASTER[kind]
  return {
    version: 8, glyphs: GLYPHS, projection: { type: 'globe' },
    sources: { base: { type: 'raster', tiles: r.tiles, tileSize: 256, attribution: r.attribution, maxzoom: r.maxzoom },
      ...(r.labels ? { labels: { type: 'raster', tiles: r.labels, tileSize: 256, maxzoom: 19 } } : {}) },
    layers: [{ id: 'bg', type: 'background', paint: { 'background-color': isDark() ? '#0b1620' : '#e8eef2' } }, { id: 'base', type: 'raster', source: 'base' },
      ...(r.labels ? [{ id: 'labels', type: 'raster', source: 'labels' }] : [])],
  }
}

function addLayers(m) {
  m.addSource('zones', { type: 'geojson', data: fc([]), cluster: true, clusterMaxZoom: 8, clusterRadius: 44, clusterProperties: { free: ['+', ['get', 'free']] } })
  m.addSource('lots', { type: 'geojson', data: fc([]), promoteId: 'id' })
  m.addSource('results', { type: 'geojson', data: fc([]), promoteId: 'id' })
  m.addSource('marks', { type: 'geojson', data: fc([]) })
  const clustered = ['has', 'point_count'], single = ['!', ['has', 'point_count']]
  const size = ['step', ['get', 'point_count'], 17, 4, 21, 10, 26, 20, 31]
  m.addLayer({ id: 'cluster-halo', type: 'circle', source: 'zones', filter: clustered, paint: { 'circle-radius': ['+', size, 7], 'circle-color': CYAN, 'circle-opacity': 0.22, 'circle-blur': 0.4 } })
  m.addLayer({ id: 'clusters', type: 'circle', source: 'zones', filter: clustered, paint: { 'circle-radius': size, 'circle-color': NAVY, 'circle-stroke-color': '#fff', 'circle-stroke-width': 2.5 } })
  m.addLayer({ id: 'cluster-count', type: 'symbol', source: 'zones', filter: clustered,
    layout: { 'text-field': ['get', 'point_count_abbreviated'], 'text-font': ['Noto Sans Bold'], 'text-size': 13, 'text-allow-overlap': true }, paint: { 'text-color': '#fff' } })
  m.addLayer({ id: 'zone-bubble', type: 'circle', source: 'zones', filter: single, paint: {
    'circle-radius': ['interpolate', ['linear'], ['zoom'], 6, ['interpolate', ['linear'], ['get', 'free'], 0, 7, 20, 12, 100, 20, 400, 30], 12, ['interpolate', ['linear'], ['get', 'free'], 0, 12, 20, 22, 100, 38, 400, 56]],
    'circle-color': ['case', ['>', ['get', 'free'], 0], '#0f9d48', '#8a9faf'], 'circle-opacity': 0.16, 'circle-stroke-color': ['case', ['>', ['get', 'free'], 0], '#0f9d48', '#8a9faf'], 'circle-stroke-opacity': 0.45, 'circle-stroke-width': 1 } })
  m.addLayer({ id: 'zone-pt', type: 'circle', source: 'zones', filter: single, paint: {
    'circle-radius': ['interpolate', ['linear'], ['zoom'], 5, 5.5, 12, 9], 'circle-color': NAVY,
    'circle-stroke-color': ['case', ['==', ['get', 'zdr'], 1], ORANGE, '#fff'], 'circle-stroke-width': ['case', ['==', ['get', 'zdr'], 1], 3, 2.5] } })
  m.addLayer({ id: 'zone-active', type: 'circle', source: 'zones', filter: ['==', ['get', 'id'], ''], paint: { 'circle-radius': 15, 'circle-color': 'rgba(0,0,0,0)', 'circle-stroke-color': ORANGE, 'circle-stroke-width': 3 } })
  m.addLayer({ id: 'zone-label', type: 'symbol', source: 'zones', filter: single, minzoom: 7.2, layout: {
    'text-field': ['get', 'nom'], 'text-font': ['Noto Sans Bold'], 'text-size': ['interpolate', ['linear'], ['zoom'], 7, 11, 13, 14], 'text-offset': [0, 1.25], 'text-anchor': 'top', 'text-optional': true, 'text-max-width': 9 },
    paint: { 'text-color': '#0f2a40', 'text-halo-color': 'rgba(255,255,255,0.92)', 'text-halo-width': 1.6 } })
  const color = ['match', ['get', 'statut'], ...Object.entries(HEX).flat(), '#a4b3b9']
  m.addLayer({ id: 'lots-fill', type: 'fill', source: 'lots', paint: { 'fill-color': color, 'fill-opacity': ['case', ['boolean', ['feature-state', 'hover'], false], 0.88, 0.58] } })
  m.addLayer({ id: 'lots-3d', type: 'fill-extrusion', source: 'lots', layout: { visibility: 'none' }, paint: {
    'fill-extrusion-color': ['case', ['boolean', ['feature-state', 'hover'], false], '#ffd166', color], 'fill-extrusion-height': ['get', 'h'], 'fill-extrusion-base': 0, 'fill-extrusion-opacity': 0.92, 'fill-extrusion-vertical-gradient': true } })
  m.addLayer({ id: 'lots-line', type: 'line', source: 'lots', paint: { 'line-color': '#ffffff', 'line-width': ['interpolate', ['linear'], ['zoom'], 13, 0.4, 17, 1.4], 'line-opacity': 0.85 } })
  m.addLayer({ id: 'lot-sel', type: 'line', source: 'lots', filter: ['==', ['get', 'id'], ''], paint: { 'line-color': '#0f2a40', 'line-width': 3.5 } })
  m.addLayer({ id: 'lot-num', type: 'symbol', source: 'lots', minzoom: 15.3, layout: { 'text-field': ['get', 'numero'], 'text-font': ['Noto Sans Bold'], 'text-size': 11, 'text-optional': true },
    paint: { 'text-color': '#0f2a40', 'text-halo-color': 'rgba(255,255,255,0.9)', 'text-halo-width': 1.4 } })
  m.addLayer({ id: 'results-glow', type: 'circle', source: 'results', paint: { 'circle-radius': 11, 'circle-color': ORANGE, 'circle-opacity': 0.18, 'circle-blur': 0.5 } })
  m.addLayer({ id: 'results-pt', type: 'circle', source: 'results', paint: {
    'circle-radius': ['case', ['boolean', ['feature-state', 'hover'], false], 8, 5.5], 'circle-color': ORANGE, 'circle-stroke-color': '#fff', 'circle-stroke-width': 2 } })
  m.addLayer({ id: 'marks-pt', type: 'circle', source: 'marks', paint: { 'circle-radius': 14, 'circle-color': ORANGE, 'circle-stroke-color': '#fff', 'circle-stroke-width': 3 } })
  m.addLayer({ id: 'marks-num', type: 'symbol', source: 'marks', layout: { 'text-field': ['to-string', ['get', 'n']], 'text-font': ['Noto Sans Bold'], 'text-size': 14, 'text-allow-overlap': true }, paint: { 'text-color': '#fff' } })
}

export default function MapView({ zones, zone, lotId, focus, onZone, onLot, coverBottom = 0, marks = null, results = null, lang = 'fr', statusLabels = {} }) {
  const s = ex(lang)
  const el = useRef(null)
  const map = useRef(null)
  const [styled, setStyled] = useState(0)          // bumps each time a basemap finished loading (our layers are on it)
  const [base, setBase] = useState(() => (navigator.onLine === false ? 'osm' : isDark() ? 'sombre' : 'plan'))
  const [relief, setRelief] = useState(false)
  const [legend, setLegend] = useState(true)
  const cb = useRef({})
  cb.current = { onZone, onLot, s, statusLabels, lang }
  const flown = useRef(false)
  // what our layers show, kept here so a basemap switch (a new style) can lay it all again
  const data = useRef({ zones: fc([]), lots: fc([]), results: fc([]), marks: fc([]), active: '', sel: '', relief: false, light: isDark() })
  const put = (name, v) => { data.current[name] = v; map.current?.getSource(name)?.setData(v) }
  const paint = (m) => {
    const d = data.current
    m.setFilter('zone-active', ['==', ['get', 'id'], d.active])
    m.setFilter('lot-sel', ['==', ['get', 'id'], d.sel])
    m.setLayoutProperty('lots-3d', 'visibility', d.relief ? 'visible' : 'none')
    m.setLayoutProperty('lots-fill', 'visibility', d.relief ? 'none' : 'visible')
    for (const l of ['zone-label', 'lot-num']) {
      m.setPaintProperty(l, 'text-color', d.light ? '#f3f7fa' : '#0f2a40')
      m.setPaintProperty(l, 'text-halo-color', d.light ? 'rgba(8,19,28,0.9)' : 'rgba(255,255,255,0.92)')
    }
    m.setPaintProperty('lot-sel', 'line-color', d.light ? '#ffffff' : '#0f2a40')
  }

  useEffect(() => {
    const m = new maplibregl.Map({
      container: el.current, style: { version: 8, glyphs: GLYPHS, sources: {}, layers: [{ id: 'bg', type: 'background', paint: { 'background-color': isDark() ? '#0b1620' : '#e8eef2' } }] },
      ...(reduce() ? { bounds: TUNISIA, fitBoundsOptions: { padding: 24 } } : { center: [9.6, 33.8], zoom: 1.6 }),  // the first view: the globe, then the flight in
      attributionControl: { compact: true }, transformRequest, maxPitch: 70,
    })
    m.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), 'bottom-right')
    m.addControl(new maplibregl.ScaleControl({ maxWidth: 110, unit: 'metric' }), 'bottom-left')
    m.on('style.load', () => {
      if (!m.getSource('zones')) addLayers(m)
      for (const k of OURS) m.getSource(k).setData(data.current[k])
      paint(m)
      setStyled((n) => n + 1)
    })
    // hover cards: a zone's name and free lots, a lot's number, status, surface and price
    const pop = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 12, className: 'dl-pop', maxWidth: '260px' })
    let hovered = null
    const unhover = () => { if (hovered && m.getSource(hovered.source)) m.setFeatureState(hovered, { hover: false }); hovered = null }
    const nf = (v) => fmt(v, cb.current.lang)
    const card = (f, kind) => {
      const p = f.properties, S = cb.current.s
      if (kind === 'zone') return `<b>${esc(p.nom)}</b><span>${esc(p.gouv)}${p.zdr ? ' · ZDR' : ''}</span><em>${esc(S.hoverFree(p.free))}</em>`
      const st = cb.current.statusLabels[p.statut] || p.statut || ''
      return `<b>${esc(S.lot)} ${esc(p.numero)}${p.zone ? ` · ${esc(p.zone)}` : ''}</b><span>${st ? `${esc(st)} · ` : ''}${nf(p.surface)} m²${p.prix ? ` · ${nf(p.prix)} ${esc(S.perM2)}` : ''}</span>${p.total ? `<em>${nf(Math.round(p.total))} ${cb.current.lang === 'en' ? 'TND' : 'DT'}</em>` : ''}`
    }
    for (const [layer, kind, src] of [['zone-pt', 'zone'], ['zone-bubble', 'zone'], ['lots-fill', 'lot', 'lots'], ['lots-3d', 'lot', 'lots'], ['results-pt', 'lot', 'results']]) {
      m.on('mousemove', layer, (e) => {
        const f = e.features[0]
        m.getCanvas().style.cursor = 'pointer'
        if (src && f.id != null) { unhover(); hovered = { source: src, id: f.id }; m.setFeatureState(hovered, { hover: true }) }
        pop.setLngLat(e.lngLat).setHTML(card(f, kind)).addTo(m)
      })
      m.on('mouseleave', layer, () => { m.getCanvas().style.cursor = ''; unhover(); pop.remove() })
    }
    for (const l of ['clusters', 'marks-pt']) {
      m.on('mouseenter', l, () => { m.getCanvas().style.cursor = 'pointer' })
      m.on('mouseleave', l, () => { m.getCanvas().style.cursor = '' })
    }
    m.on('click', 'clusters', async (e) => {
      const f = e.features[0]
      const z = await m.getSource('zones').getClusterExpansionZoom(f.properties.cluster_id)
      m.easeTo({ center: f.geometry.coordinates, zoom: z + 0.3, duration: reduce() ? 0 : 600 })
    })
    const open = (fn) => (e) => { pop.remove(); fn(e.features[0]) }
    m.on('click', 'zone-pt', open((f) => cb.current.onZone(f.properties.id)))
    m.on('click', 'zone-bubble', open((f) => cb.current.onZone(f.properties.id)))
    m.on('click', 'lots-fill', open((f) => cb.current.onLot(f.properties.id)))
    m.on('click', 'lots-3d', open((f) => cb.current.onLot(f.properties.id)))
    m.on('click', 'results-pt', open((f) => cb.current.onLot(f.properties.id)))
    m.on('click', 'marks-pt', open((f) => cb.current.onLot(f.properties.lot_id)))
    map.current = m
    const ro = new ResizeObserver(() => m.resize())
    ro.observe(el.current)
    return () => { ro.disconnect(); pop.remove(); m.remove(); map.current = null }
  }, [])

  // the basemap (and its labels in the visitor's language); our layers are laid again on style.load
  useEffect(() => {
    let live = true
    data.current.light = base === 'sombre' || base === 'satellite'
    baseStyle(base, lang).then((st) => { if (live && map.current) map.current.setStyle(st, { diff: false }) })
      .catch(() => { if (live && base !== 'osm') setBase('osm') })  // the vector style cannot load (offline): the offline basemap
    if (base === 'osm') ready.then(() => map.current?.triggerRepaint())
    return () => { live = false }
  }, [base, lang])
  // the system theme changes: the map follows unless the visitor picked the satellite
  useEffect(() => {
    const mq = window.matchMedia('(prefers-color-scheme: dark)')
    const f = () => setBase((b) => (b === 'satellite' || b === 'osm' ? b : mq.matches ? 'sombre' : 'plan'))
    mq.addEventListener?.('change', f)
    return () => mq.removeEventListener?.('change', f)
  }, [])

  // zones: clustered points, each with its free lots (the bubble) and its ZDR ring; the first time, the map frames them
  useEffect(() => {
    put('zones', fc(zones.filter((z) => z.lat != null).map((z) => pt(z.lon, z.lat, { id: String(z.zone_id), nom: z.nom, gouv: z.gouvernorat, free: z.lots_disponibles || 0, zdr: z.zdr ? 1 : 0 }))))
    const m = map.current
    if (m && zones.length && !zone && !flown.current) {
      flown.current = true
      const b = new maplibregl.LngLatBounds()
      zones.forEach((z) => z.lat != null && b.extend([z.lon, z.lat]))
      m.fitBounds(b, { padding: { top: 60, left: 40, right: 40, bottom: 40 + coverBottom }, maxZoom: 8, duration: reduce() ? 0 : 3200, curve: 1.2, essential: true })
    }
  }, [zones])

  // the open zone: its lots in their status colours; in 3D an available lot rises with its total price (scaled within the zone)
  useEffect(() => {
    data.current.active = zone ? String(zone.zone_id) : ''
    const lots = (zone?.lots || []).filter((l) => l.polygon?.length > 2)
    const tot = (l) => (l.prix_m2 && l.surface_m2 ? l.prix_m2 * l.surface_m2 : null)
    const max = Math.max(1, ...lots.filter((l) => l.statut === 'disponible').map((l) => tot(l) || 0))
    put('lots', fc(lots.map((l) => {
      const total = tot(l)
      return { type: 'Feature', geometry: { type: 'Polygon', coordinates: [l.polygon.map(([la, lo]) => [lo, la])] },
        properties: { id: String(l.lot_id), numero: l.numero ?? '', statut: l.statut, surface: l.surface_m2, prix: l.prix_m2, total, zone: zone.nom,
          h: l.statut === 'disponible' ? 4 + 46 * Math.sqrt((total || 0) / max) : 0.4 } }
    })))
    if (map.current?.getLayer('zone-active')) paint(map.current)
  }, [zone])

  useEffect(() => { data.current.sel = lotId ? String(lotId) : ''; if (map.current?.getLayer('lot-sel')) paint(map.current) }, [lotId])

  useEffect(() => {
    const m = map.current
    if (!focus || !m) return
    flown.current = true
    m.flyTo({ center: [focus.lon, focus.lat], zoom: focus.zoom ?? 15, pitch: relief ? 55 : 0, bearing: relief ? -20 : 0,
      padding: { top: 40, bottom: coverBottom + 40, left: 40, right: 40 }, duration: reduce() ? 0 : 1800, curve: 1.6, essential: true })
  }, [focus?.key])

  // search results: orange points; the map frames them when asked
  useEffect(() => {
    const list = (results?.lots || []).filter((l) => l.lat != null)
    put('results', fc(list.map((l) => pt(l.lon, l.lat, { id: String(l.lot_id), numero: l.numero, zone: l.zone, statut: 'disponible', surface: l.surface_m2, prix: l.prix_m2, total: l.prix_total }))))
    const m = map.current
    if (m && results?.fit && list.length) {
      flown.current = true
      const b = new maplibregl.LngLatBounds(); list.forEach((l) => b.extend([l.lon, l.lat]))
      m.fitBounds(b, { padding: { top: 80, left: 60, right: 60, bottom: 60 + coverBottom }, maxZoom: 13, pitch: 0, bearing: 0, duration: reduce() ? 0 : 1400 })
    }
  }, [results?.key])

  // a recommendation or a comparison from Dalila: numbered marks (the card's numbers), the map framed on them
  useEffect(() => {
    const list = marks?.list || []
    put('marks', fc(list.map((mk) => pt(mk.lon, mk.lat, { n: mk.n, lot_id: mk.lot_id }))))
    const m = map.current
    if (!m || !list.length) return
    flown.current = true
    if (list.length === 1) m.flyTo({ center: [list[0].lon, list[0].lat], zoom: 12, duration: reduce() ? 0 : 1400 })
    else { const b = new maplibregl.LngLatBounds(); list.forEach((x) => b.extend([x.lon, x.lat])); m.fitBounds(b, { padding: { top: 70, left: 60, right: 60, bottom: 60 + coverBottom }, maxZoom: 11, duration: reduce() ? 0 : 1400 }) }
  }, [marks?.key])

  useEffect(() => {
    const m = map.current
    data.current.relief = relief
    if (!m || !m.getLayer('lots-3d')) return
    paint(m)
    m.easeTo({ pitch: relief ? 55 : 0, bearing: relief ? -20 : 0, zoom: relief && zone && m.getZoom() < 15 ? 15.6 : m.getZoom(), duration: reduce() ? 0 : 1100 })
  }, [relief])

  const recenter = () => map.current?.fitBounds(TUNISIA, { padding: { top: 40, left: 30, right: 30, bottom: 30 + coverBottom }, pitch: 0, bearing: 0, duration: reduce() ? 0 : 1400 })

  return (
    <div className="relative h-full min-h-0 min-w-0 flex-1">
      <div ref={el} className="h-full w-full" role="application" aria-label="Carte" />
      {/* map tools: basemap, 3D relief, legend */}
      <div className="pointer-events-none absolute end-3 top-3 z-10 flex flex-col items-end gap-2 max-sm:end-2 max-sm:top-2">
        <div className="pointer-events-auto flex items-center gap-0.5 rounded-xl border bg-card/95 p-1 shadow-float backdrop-blur-md">
          {['plan', 'sombre', 'satellite'].map((k) => {
            const I = BASE_ICON[k]
            return (
              <button key={k} type="button" aria-pressed={base === k} onClick={() => setBase(k)} title={s.base[k]}
                className={cn('flex h-8 items-center gap-1.5 rounded-lg px-2.5 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground', base === k && 'bg-primary text-primary-foreground hover:text-primary-foreground')}>
                <I className="size-3.5" /><span className="max-md:sr-only">{s.base[k]}</span></button>)
          })}
          <span className="mx-0.5 h-5 w-px bg-border" aria-hidden />
          <button type="button" aria-pressed={relief} onClick={() => setRelief((r) => !r)} title={s.view3dHint}
            className={cn('flex h-8 items-center gap-1.5 rounded-lg px-2.5 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground', relief && 'bg-action text-white hover:text-white')}>
            <Box className="size-3.5" /><span className="max-md:sr-only">3D</span></button>
          <button type="button" onClick={recenter} title={s.recenter} aria-label={s.recenter} className="flex size-8 items-center justify-center rounded-lg text-muted-foreground hover:text-foreground"><LocateFixed className="size-3.5" /></button>
          <button type="button" aria-pressed={legend} onClick={() => setLegend((v) => !v)} title={s.legend} aria-label={s.legend}
            className={cn('flex size-8 items-center justify-center rounded-lg text-muted-foreground hover:text-foreground max-md:hidden', legend && 'text-foreground')}><Layers className="size-3.5" /></button>
        </div>
        {legend && (
          <div className="pointer-events-auto w-52 rounded-xl border bg-card/95 p-3 text-xs shadow-float backdrop-blur-md max-md:hidden">
            <p className="mb-2 font-semibold">{s.legend}</p>
            <ul className="grid gap-1.5">
              <li className="flex items-center gap-2"><span className="grid size-4 place-items-center"><span className="size-3 rounded-full bg-primary ring-2 ring-white" /></span>{s.zonePin}</li>
              <li className="flex items-center gap-2"><span className="grid size-4 place-items-center"><span className="size-3 rounded-full bg-primary ring-[2.5px] ring-action" /></span>{s.zdrPin}</li>
              <li className="flex items-center gap-2"><span className="size-4 rounded-full border border-lot-free/60 bg-lot-free/20" />{s.availability}</li>
              <li className="flex items-center gap-2"><span className="grid size-4 place-items-center"><span className="size-2.5 rounded-full bg-action ring-2 ring-white" /></span>{s.resultsPin}</li>
              {zone && <>
                <li className="my-0.5 h-px bg-border" />
                {Object.entries(HEX).filter(([k]) => k !== 'non disponible').map(([k, c]) => <li key={k} className="flex items-center gap-2"><span className="size-3.5 rounded-[3px]" style={{ background: c }} />{statusLabels[k] || k}</li>)}
                {relief && <li className="mt-0.5 text-muted-foreground">{s.view3dHint}</li>}
              </>}
            </ul>
          </div>
        )}
      </div>
    </div>
  )
}
