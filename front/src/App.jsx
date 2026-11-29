import { useCallback, useEffect, useState } from 'react'
import AfiImg from './AfiImg.jsx'
import AgentPage from './AgentPage.jsx'
import ChatWidget from './ChatWidget.jsx'
import MapView from './MapView.jsx'
import PromoteurPanel, { pt } from './PromoteurPanel.jsx'
import ZonePanel from './ZonePanel.jsx'
import { getContact, getLangs, getLot, getZone, getZones, promoteur } from './api.js'
import { LANGS, RTL, t } from './i18n.js'

const useHash = () => {
  const [h, setH] = useState(window.location.hash)
  useEffect(() => { const f = () => setH(window.location.hash); window.addEventListener('hashchange', f); return () => window.removeEventListener('hashchange', f) }, [])
  return h
}
const savedLang = () => { try { return sessionStorage.getItem('dalila.lang') || 'fr' } catch { return 'fr' } }

export default function App() {
  const hash = useHash()
  const [lang, setLangState] = useState(savedLang())
  const setLang = (l) => { setLangState(l); try { sessionStorage.setItem('dalila.lang', l) } catch { /* private mode */ } }
  useEffect(() => { document.documentElement.lang = lang; document.documentElement.dir = RTL.has(lang) ? 'rtl' : 'ltr' }, [lang])
  return hash.startsWith('#/agent') ? <AgentPage /> : <MapPage lang={lang} setLang={setLang} />
}

function MapPage({ lang, setLang }) {
  const s = t(lang)
  const [zones, setZones] = useState([])
  const [zone, setZone] = useState(null)
  const [lotId, setLotId] = useState(null)
  const [focus, setFocus] = useState(null)
  const [open, setOpen] = useState(window.matchMedia('(min-width: 960px)').matches)
  const [outbox, setOutbox] = useState(null)
  const [loadError, setLoadError] = useState(false)
  const [contact, setContact] = useState(null)
  const [activeLangs, setActiveLangs] = useState(null)   // the administrator's choice (settings page); all until it loads
  useEffect(() => { getLangs().then(setActiveLangs).catch(() => {}) }, [])
  const [me, setMe] = useState(null)          // the signed-in promoteur's opaque id
  const [favoris, setFavoris] = useState([])
  const [space, setSpace] = useState(false)   // the promoteur panel replaces the zone panel while open
  const [draft, setDraft] = useState(null)    // a demande Dalila prepared, waiting for the promoteur's own confirm
  const reloadFavoris = useCallback(() => promoteur.favoris().then(setFavoris).catch(() => setFavoris([])), [])
  useEffect(() => { promoteur.me().then((r) => { setMe(r.promoteur_id); reloadFavoris() }).catch(() => {}) }, [reloadFavoris])
  const toggleFavori = (f) => {
    const on = favoris.some((x) => x.type === f.type && x.id === f.id)
    ;(on ? promoteur.delFavori(f) : promoteur.addFavori(f)).then(reloadFavoris).catch(() => {})
  }

  useEffect(() => { getZones().then(setZones).catch(() => setLoadError(true)); getContact().then(setContact).catch(() => {}) }, [])

  const openZone = useCallback(async (id, fly = true) => {
    try {
      const z = await getZone(id)
      setZone(z); setLotId(null); setSpace(false)   // the zone panel takes the promoteur space's place, else the click shows nothing
      if (fly && z.lat) setFocus({ lat: z.lat, lon: z.lon, zoom: 15, key: `${id}-${Date.now()}` })
      return z
    } catch { return null }
  }, [])

  const openLot = useCallback(async (id) => {
    try {
      const l = await getLot(id)
      const z = zone?.zone_id === l.zone_id ? zone : await openZone(l.zone_id, false)
      setLotId(l.lot_id); setSpace(false)
      const poly = z?.lots.find((x) => x.lot_id === l.lot_id)?.polygon || l.polygon
      if (poly) {
        const lat = poly.reduce((a, p) => a + p[0], 0) / poly.length, lon = poly.reduce((a, p) => a + p[1], 0) / poly.length
        setFocus({ lat, lon, zoom: 17, key: `${id}-${Date.now()}` })
      }
    } catch { /* unknown lot: nothing to open */ }
  }, [zone, openZone])

  // the action the service returns with an answer, whatever its exact shape: a zone or lot to show
  const onAction = useCallback((a) => {
    if (a.type === 'demande') { setDraft(a); setSpace(true); return }
    const lot = a.lot_id || (a.type === 'lot' && a.id)
    const z = a.zone_id || (a.type === 'zone' && a.id)
    if (lot) openLot(lot); else if (z) openZone(z)
  }, [openLot, openZone])

  const ask = (text, extra) => { setOpen(true); setOutbox({ text, contexte: extra, key: Date.now() }) }
  const contexte = { zone_id: zone?.zone_id ?? null, lot_id: lotId, ui_lang: lang }

  return (
    <div className="app">
      <header className="banner">
        <span className="logo-box"><AfiImg src="logo.png" fallback="/logo.svg" alt="Agence Foncière Industrielle" height="44" /></span>
        <h1>{s.title}</h1>
        <select aria-label="Langue" value={lang} onChange={(e) => setLang(e.target.value)}>{Object.entries(LANGS).filter(([k]) => !activeLangs || activeLangs.includes(k)).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
        <button className={`ghost space-btn${space ? ' on' : ''}${me ? ' signed' : ''}`} aria-expanded={space} aria-label={me ? pt(lang).space : pt(lang).signIn}
          onClick={() => setSpace((v) => !v)}><svg className="space-icon" viewBox="0 0 24 24" width="20" height="20" aria-hidden><circle cx="12" cy="8" r="4" /><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7" /></svg><span className="space-label">{me ? pt(lang).space : pt(lang).signIn}</span></button>
        <a className="link" href="#/agent">{s.agentLink}</a>
      </header>
      <MapView zones={zones} zone={zone} lotId={lotId} focus={focus} onZone={openZone} onLot={openLot} />
      {loadError && <p className="softcard floating" role="alert">{s.network}</p>}
      {space
        ? <PromoteurPanel lang={lang} me={me} setMe={setMe} favoris={favoris} reloadFavoris={reloadFavoris} draft={draft} setDraft={setDraft}
            onZone={(id) => { setSpace(false); openZone(id) }} onLot={(id) => { setSpace(false); openLot(id) }} onClose={() => setSpace(false)} />
        : zone && <ZonePanel zone={zone} lotId={lotId} lang={lang} contact={contact} onClose={() => { setZone(null); setLotId(null) }} onLot={openLot} onAsk={ask}
            favoris={me ? favoris : null} onFavori={toggleFavori} />}
      <button className={`fab ${open ? 'hidden' : ''}`} onClick={() => setOpen(true)} aria-label={s.open}><AfiImg src="dalila-avatar.png" fallback="/mascot.svg" alt="" width="56" height="56" className="avatar" /></button>
      <ChatWidget lang={lang} zones={zones} contexte={contexte} onZone={openZone} onLot={openLot} onAction={onAction} outbox={outbox} open={open} onClose={() => setOpen(false)} contact={contact} />
    </div>
  )
}
