import { useCallback, useEffect, useRef, useState } from 'react'
import AfiImg from './AfiImg.jsx'
import AgentPage from './AgentPage.jsx'
import SharedComparison from './SharedComparison.jsx'
import ChatWidget from './ChatWidget.jsx'
import MapView from './MapView.jsx'
import PromoteurPanel, { pt } from './PromoteurPanel.jsx'
import ZonePanel from './ZonePanel.jsx'
import { getContact, getLangs, getLot, getZone, getZones, promoteur } from './api.js'
import { LANGS, RTL, questionFromHash, t } from './i18n.js'
import { marksFor } from './mapmarks.js'
import { Chat, Pin, User } from './icons.jsx'

const useHash = () => {
  const [h, setH] = useState(window.location.hash)
  useEffect(() => { const f = () => setH(window.location.hash); window.addEventListener('hashchange', f); return () => window.removeEventListener('hashchange', f) }, [])
  return h
}
const savedLang = () => { try { return sessionStorage.getItem('dalila.lang') || 'fr' } catch { return 'fr' } }
const isPhone = () => window.matchMedia('(max-width: 599px)').matches

export default function App() {
  const hash = useHash()
  const [lang, setLangState] = useState(savedLang())
  const setLang = (l) => { setLangState(l); try { sessionStorage.setItem('dalila.lang', l) } catch { /* private mode */ } }
  useEffect(() => { document.documentElement.lang = lang; document.documentElement.dir = RTL.has(lang) ? 'rtl' : 'ltr' }, [lang])
  if (hash.startsWith('#/comparer')) return <SharedComparison lang={lang} />
  return hash.startsWith('#/agent') ? <AgentPage /> : <MapPage lang={lang} setLang={setLang} />
}

const SHEET = ['peek', 'half', 'full']   // phone: the agent column is a sheet over the map at one of three heights

function MapPage({ lang, setLang }) {
  const s = t(lang)
  const [zones, setZones] = useState([])
  const [zone, setZone] = useState(null)
  const [lotId, setLotId] = useState(null)
  const [focus, setFocus] = useState(null)
  const [tab, setTab] = useState('dalila')        // dalila | zone | space
  const [sheet, setSheet] = useState('half')
  const [unread, setUnread] = useState({})        // a tab that changed while the visitor looked elsewhere gets a dot
  const [outbox, setOutbox] = useState(null)
  const [loadError, setLoadError] = useState(false)
  const [contact, setContact] = useState(null)
  const [activeLangs, setActiveLangs] = useState(null)   // the administrator's choice (settings page); all until it loads
  const [about, setAbout] = useState(true)        // the open zone/lot is sent to Dalila as context until the visitor drops it
  useEffect(() => { getLangs().then(setActiveLangs).catch(() => {}) }, [])
  const [me, setMe] = useState(null)              // the signed-in promoteur's opaque id
  const [favoris, setFavoris] = useState([])
  const [draft, setDraft] = useState(null)        // a demande Dalila prepared, waiting for the promoteur's own confirm
  const reloadFavoris = useCallback(() => promoteur.favoris().then(setFavoris).catch(() => setFavoris([])), [])
  useEffect(() => { promoteur.me().then((r) => { setMe(r.promoteur_id); reloadFavoris() }).catch(() => {}) }, [reloadFavoris])
  const toggleFavori = (f) => {
    const on = favoris.some((x) => x.type === f.type && x.id === f.id)
    ;(on ? promoteur.delFavori(f) : promoteur.addFavori(f)).then(reloadFavoris).catch(() => {})
  }
  const tabRef = useRef(tab)
  tabRef.current = tab
  const show = (next, height) => {
    setTab(next); setUnread((u) => ({ ...u, [next]: false }))
    if (isPhone() && height) setSheet(height)
  }
  const mark = (name) => { if (tabRef.current !== name) setUnread((u) => ({ ...u, [name]: true })) }

  useEffect(() => { getZones().then(setZones).catch(() => setLoadError(true)); getContact().then(setContact).catch(() => {}) }, [])

  const openZone = useCallback(async (id, fly = true) => {
    try {
      const z = await getZone(id)
      setZone(z); setLotId(null); setAbout(true)
      if (fly && z.lat) setFocus({ lat: z.lat, lon: z.lon, zoom: 15, key: `${id}-${Date.now()}` })
      return z
    } catch { return null }
  }, [])

  const openLot = useCallback(async (id) => {
    try {
      const l = await getLot(id)
      const z = zone?.zone_id === l.zone_id ? zone : await openZone(l.zone_id, false)
      setLotId(l.lot_id); setAbout(true)
      const poly = z?.lots.find((x) => x.lot_id === l.lot_id)?.polygon || l.polygon
      if (poly) {
        const lat = poly.reduce((a, p) => a + p[0], 0) / poly.length, lon = poly.reduce((a, p) => a + p[1], 0) / poly.length
        setFocus({ lat, lon, zoom: 17, key: `${id}-${Date.now()}` })
      }
    } catch { /* unknown lot: nothing to open */ }
  }, [zone, openZone])

  // From the map: the zone's sheet opens. From Dalila's answer: the map moves and the conversation stays; the Zone tab is marked.
  // (the sheet's height is set first: the map flight then centres the place in what the sheet leaves visible)
  const sheetTo = (h) => { if (isPhone()) setSheet(h) }
  const zoneFromMap = (id) => { sheetTo('half'); return openZone(id).then((z) => z && show('zone')) }
  const lotFromMap = (id) => { sheetTo('half'); return openLot(id).then(() => show('zone')) }
  const zoneFromChat = (id) => { sheetTo('peek'); return openZone(id).then((z) => z && mark('zone')) }
  const lotFromChat = (id) => { sheetTo('peek'); return openLot(id).then(() => mark('zone')) }

  // the action the service returns with an answer, whatever its exact shape: a zone or lot to show, or a demande to confirm
  const [marks, setMarks] = useState(null)        // the lots of Dalila's last recommendation or comparison, numbered on the map
  const onAction = useCallback((a) => {
    if (a.type === 'demande') { setDraft(a); mark('space'); return }
    const list = marksFor(a, zones)
    if (list) { setMarks(list.length ? { list, key: Date.now() } : null); return }
    const lot = a.lot_id || (a.type === 'lot' && a.id)
    const z = a.zone_id || (a.type === 'zone' && a.id)
    if (lot) lotFromChat(lot); else if (z) zoneFromChat(z)
  }, [openLot, openZone, zones])

  const ask = (text, extra) => { show('dalila', 'half'); setOutbox({ text, contexte: extra, key: Date.now() }) }
  // a question carried by the address (« essayer sur la carte » in the agent de l'AFI's guide) is asked once, then dropped from the address
  useEffect(() => {
    const q = questionFromHash(window.location.hash)
    if (q) { history.replaceState(null, '', '#/'); ask(q) }
  }, [])  // eslint-disable-line react-hooks/exhaustive-deps
  const lot = zone?.lots.find((l) => l.lot_id === lotId)
  const contexte = { zone_id: about ? zone?.zone_id ?? null : null, lot_id: about ? lotId : null, ui_lang: lang }
  const contextLabel = about && zone ? (lot ? `${s.lot} ${lot.numero} · ${zone.nom}` : zone.nom) : null
  const P = pt(lang)
  const tabs = [
    { id: 'dalila', label: 'Dalila', icon: <Chat size={17} />, fixed: true },
    zone && { id: 'zone', label: zone.nom, icon: <Pin size={17} /> },
    { id: 'space', label: me ? P.spaceShort : P.signIn, icon: <User size={17} /> },
  ].filter(Boolean)
  // the part of the map the phone sheet hides, at the height it is going to (heights from app.css)
  const stageH = window.innerHeight - 56
  const cover = isPhone() ? { peek: 188, half: 0.58 * stageH, full: stageH }[sheet] : 0
  const cycleSheet = () => setSheet((h) => SHEET[(SHEET.indexOf(h) + 1) % SHEET.length])
  const drag = useRef(null)

  return (
    <div className="app">
      <header className="banner">
        <span className="logo-box"><AfiImg src="logo.png" fallback="/logo.svg" alt="Agence Foncière Industrielle" height="40" /></span>
        <h1>{s.title}</h1>
        <select aria-label="Langue" value={lang} onChange={(e) => setLang(e.target.value)}>{Object.entries(LANGS).filter(([k]) => !activeLangs || activeLangs.includes(k)).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
        <a className="link" href="#/agent">{s.agentLink}</a>
      </header>
      <main className="stage">
        <aside className={`agent sheet-${sheet}`} aria-label="Dalila">
          <button type="button" className="sheet-handle" onClick={cycleSheet} aria-label={sheet === 'full' ? s.collapse : s.expand}
            onPointerDown={(e) => { drag.current = e.clientY }}
            onPointerUp={(e) => {
              const dy = drag.current == null ? 0 : e.clientY - drag.current
              drag.current = null
              if (Math.abs(dy) < 24) return
              e.preventDefault()
              setSheet((h) => SHEET[Math.max(0, Math.min(2, SHEET.indexOf(h) + (dy < 0 ? 1 : -1)))])
            }}><i /></button>
          <nav className="agent-tabs" role="tablist" aria-label="Dalila">
            {tabs.map((x) => (
              <button key={x.id} type="button" role="tab" id={`tab-${x.id}`} aria-selected={tab === x.id} aria-controls={`pane-${x.id}`}
                className={`tab${tab === x.id ? ' on' : ''}${x.fixed ? ' fixed' : ''}`} title={x.label} onClick={() => show(x.id, sheet === 'peek' ? 'half' : null)}>
                {x.icon}<span className="tab-label">{x.label}</span>{unread[x.id] && <span className="unread" aria-hidden />}
              </button>
            ))}
          </nav>
          {/* the conversation stays mounted on every tab: switching never loses a recording or an answer on its way */}
          <section id="pane-dalila" role="tabpanel" aria-labelledby="tab-dalila" className="pane" hidden={tab !== 'dalila'}>
            <ChatWidget lang={lang} zones={zones} contexte={contexte} contextLabel={contextLabel} onClearContext={() => setAbout(false)}
              onZone={zoneFromChat} onLot={lotFromChat} onAction={onAction} onOpenDemande={() => show('space', 'full')} outbox={outbox} contact={contact}
              onAnswer={() => mark('dalila')} active={tab === 'dalila'} me={me} />
          </section>
          {tab === 'zone' && zone && (
            <section id="pane-zone" role="tabpanel" aria-labelledby="tab-zone" className="pane scroll">
              <ZonePanel zone={zone} lotId={lotId} lang={lang} contact={contact} onLot={(id) => openLot(id)} onBack={() => setLotId(null)}
                onAsk={ask} favoris={me ? favoris : null} onFavori={toggleFavori} />
            </section>
          )}
          {tab === 'space' && (
            <section id="pane-space" role="tabpanel" aria-labelledby="tab-space" className="pane scroll">
              <PromoteurPanel lang={lang} me={me} setMe={setMe} favoris={favoris} reloadFavoris={reloadFavoris} draft={draft} setDraft={setDraft}
                contact={contact} onZone={zoneFromMap} onLot={lotFromMap} gouvernorats={[...new Set(zones.map((z) => z.gouvernorat).filter(Boolean))].sort()} />
            </section>
          )}
        </aside>
        <MapView zones={zones} zone={zone} lotId={lotId} focus={focus} onZone={zoneFromMap} onLot={lotFromMap} coverBottom={cover} marks={marks} />
        {loadError && <p className="softcard floating" role="alert">{s.network}</p>}
      </main>
    </div>
  )
}
