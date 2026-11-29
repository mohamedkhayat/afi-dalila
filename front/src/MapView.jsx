import { useEffect, useRef } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import 'leaflet.markercluster'
import 'leaflet.markercluster/dist/MarkerCluster.css'

const OSM = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
export const STATUS_COLOR = { disponible: 'var(--lot-disponible)', 'non disponible': 'var(--lot-attribue)', 'réservé': 'var(--lot-reserve)', 'aux enchères': 'var(--lot-enchere)', 'attribué': 'var(--lot-attribue)' }
const hex = { disponible: '#008D36', 'non disponible': '#A4B3B9', 'réservé': '#CE651B', 'aux enchères': '#0A6FA9', 'attribué': '#A4B3B9' }  // charte AFI

// Prefetched tiles (demo zones, listed in /tiles/index.json) are served locally; every other tile comes from
// OpenStreetMap. The service worker caches both, so the demo map never goes blank without a network.
const local = new Set()
const ready = fetch('/tiles/index.json').then((r) => (r.ok ? r.json() : [])).then((keys) => keys.forEach((k) => local.add(k))).catch(() => {})
const TileLayer = L.TileLayer.extend({
  getTileUrl(c) {
    const key = `${c.z}/${c.x}/${c.y}`
    return local.has(key) ? `/tiles/${key}.png` : OSM.replace('{z}', c.z).replace('{x}', c.x).replace('{y}', c.y)
  },
})
function tiles() {
  const layer = new TileLayer(OSM, { maxZoom: 18, attribution: '© OpenStreetMap' })
  ready.then(() => layer.redraw())  // tiles drawn before the manifest arrived switch to the local copy
  return layer
}

const pin = (z, active) => L.divIcon({
  className: '',
  html: `<span class="pin ${z.zdr ? 'zdr' : ''} ${active ? 'active' : ''}"><i></i></span>`,
  iconSize: [34, 34], iconAnchor: [17, 17],
})

// the lots Dalila proposes: a numbered mark (the card's number), above the zone pins
const rank = (mk) => L.divIcon({ className: '', html: `<span class="rank-pin" aria-hidden="true">${mk.n}</span>`, iconSize: [30, 30], iconAnchor: [15, 15] })

export default function MapView({ zones, zone, lotId, focus, onZone, onLot, coverBottom = 0, marks = null }) {
  const el = useRef(null)
  const map = useRef(null)
  const markers = useRef(new Map())
  const lotLayer = useRef(null)
  const cluster = useRef(null)
  const cb = useRef({ onZone, onLot })
  const flown = useRef(false)   // once the map has flown to a place, a late zone list never reframes it
  cb.current = { onZone, onLot }

  useEffect(() => {
    // opens on Tunisia whatever the map's width (a fixed centre and zoom showed Sardinia and Algeria on a laptop)
    const m = L.map(el.current, { zoomControl: false, attributionControl: true }).fitBounds([[30.6, 7.6], [37.4, 11.4]], { padding: [12, 12] })
    tiles().addTo(m)
    L.control.zoom({ position: 'bottomleft' }).addTo(m)
    lotLayer.current = L.layerGroup().addTo(m)
    cluster.current = L.markerClusterGroup({ showCoverageOnHover: false, maxClusterRadius: 45, iconCreateFunction: (c) => L.divIcon({ className: '', html: `<span class="cluster">${c.getChildCount()}</span>`, iconSize: [40, 40] }) }).addTo(m)
    map.current = m
    const ro = new ResizeObserver(() => m.invalidateSize())
    ro.observe(el.current)
    return () => { ro.disconnect(); m.remove(); map.current = null }
  }, [])

  useEffect(() => {
    const m = map.current
    cluster.current.clearLayers()
    markers.current.clear()
    for (const z of zones) {
      const mk = L.marker([z.lat, z.lon], { icon: pin(z, false), title: z.nom, keyboard: true })
      cluster.current.addLayer(mk)
      mk.on('click', () => cb.current.onZone(z.zone_id))
      markers.current.set(z.zone_id, mk)
    }
    m.invalidateSize()
    if (zones.length && !zone && !flown.current) m.fitBounds(L.latLngBounds(zones.map((z) => [z.lat, z.lon])).pad(0.06), { maxZoom: 9 })
  }, [zones])

  useEffect(() => {
    markers.current.forEach((mk, id) => { const z = zones.find((x) => x.zone_id === id); mk.setIcon(pin(z, zone?.zone_id === id)) })
  }, [zone, zones])

  useEffect(() => {
    const g = lotLayer.current
    g.clearLayers()
    if (!zone) return
    for (const l of zone.lots || []) {
      if (!l.polygon) continue
      const sel = l.lot_id === lotId
      const poly = L.polygon(l.polygon, { color: sel ? '#16232b' : hex[l.statut] || '#A4B3B9', weight: sel ? 3 : 1.5, fillColor: hex[l.statut] || '#A4B3B9', fillOpacity: sel ? 0.75 : 0.5 })
      poly.bindTooltip(`${l.numero ? 'Lot ' + l.numero : l.lot_id} · ${l.statut}`, { sticky: true })
      poly.on('click', () => cb.current.onLot(l.lot_id))
      poly.addTo(g)
    }
  }, [zone, lotId])

  useEffect(() => {
    if (!focus || !map.current) return
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    // on a phone the agent sheet covers the bottom of the map: the place lands in the middle of what stays visible
    const z = focus.zoom ?? 15
    const m = map.current
    const target = coverBottom > 0 ? m.unproject(m.project([focus.lat, focus.lon], z).add([0, coverBottom / 2]), z) : [focus.lat, focus.lon]
    flown.current = true
    m.flyTo(target, z, { duration: reduce ? 0 : 0.9 })
  }, [focus?.key])

  // a recommendation or a comparison: its zones numbered on the map, and the map framed on them (above the phone's sheet)
  const markLayer = useRef(null)
  useEffect(() => {
    const m = map.current
    if (!m) return
    markLayer.current?.remove()
    markLayer.current = null
    if (!marks?.list?.length) return
    const layer = L.layerGroup(marks.list.map((mk) => L.marker([mk.lat, mk.lon], { icon: rank(mk), title: mk.label, keyboard: true, zIndexOffset: 1000 })
      .on('click', () => cb.current.onLot?.(mk.lot_id)))).addTo(m)
    markLayer.current = layer
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    flown.current = true
    const pts = marks.list.map((mk) => [mk.lat, mk.lon])
    if (pts.length === 1) m.flyTo(pts[0], 12, { duration: reduce ? 0 : 0.9 })
    else m.flyToBounds(L.latLngBounds(pts), { paddingTopLeft: [48, 48], paddingBottomRight: [48, 48 + coverBottom], maxZoom: 11, duration: reduce ? 0 : 0.9 })
  }, [marks?.key])

  return <div ref={el} className="map" role="application" aria-label="Carte" />
}
