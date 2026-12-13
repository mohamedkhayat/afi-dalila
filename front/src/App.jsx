import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react'
import SharedComparison from './SharedComparison.jsx'
import ChatWidget from './ChatWidget.jsx'
import MapView from './MapView.jsx'
import PromoteurPanel, { pt } from './PromoteurPanel.jsx'
import ZonePanel from './ZonePanel.jsx'
import Explorer from './Explorer.jsx'
import CompareTray from './CompareTray.jsx'
import { useCompare } from './hooks/use-compare.js'
import { ex } from './i18n-explore.js'
import { getContact, getLangs, getLot, getZone, getZones, promoteur } from './api.js'
import { LANGS, RTL, questionFromHash, t } from './i18n.js'
import { marksFor } from './mapmarks.js'
const AgentPage = lazy(() => import('./AgentPage.jsx'))  // staff only: not in the visitor's bundle
import { Chat, Languages, Pin, ShieldCheck, User } from './icons.jsx'
import { Compass } from 'lucide-react'
import { TooltipProvider } from '@/components/ui/tooltip'
import { Button } from '@/components/ui/button'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Soft } from '@/components/bits.jsx'
import { Banner } from '@/components/banner.jsx'
import { cn } from '@/lib/utils'

const useHash = () => {
  const [h, setH] = useState(window.location.hash)
  useEffect(() => { const f = () => setH(window.location.hash); window.addEventListener('hashchange', f); return () => window.removeEventListener('hashchange', f) }, [])
  return h
}
const savedLang = () => { try { return sessionStorage.getItem('dalila.lang') || 'fr' } catch { return 'fr' } }
const isPhone = () => window.matchMedia('(max-width: 639px)').matches  // Tailwind's sm: the column becomes the phone sheet below it

export default function App() {
  const hash = useHash()
  const [lang, setLangState] = useState(savedLang())
  const setLang = (l) => { setLangState(l); try { sessionStorage.setItem('dalila.lang', l) } catch { /* private mode */ } }
  useEffect(() => { document.documentElement.lang = lang; document.documentElement.dir = RTL.has(lang) ? 'rtl' : 'ltr' }, [lang])
  if (hash.startsWith('#/comparer')) return <SharedComparison lang={lang} />
  return hash.startsWith('#/agent') ? <Suspense fallback={null}><AgentPage /></Suspense> : <MapPage lang={lang} setLang={setLang} />
}

const SHEET = ['peek', 'half', 'full']   // phone: the agent column is a sheet over the map at one of three heights

function MapPage({ lang, setLang }) {
  const s = t(lang)
  const [zones, setZones] = useState([])
  const [zone, setZone] = useState(null)
  const [lotId, setLotId] = useState(null)
  const [focus, setFocus] = useState(null)
  const [tab, setTab] = useState('explore')       // explore | dalila | zone | space
  const [results, setResults] = useState(null)    // the explorer's lots, drawn on the map
  const compare = useCompare()
  const [compareOpen, setCompareOpen] = useState(false)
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
  // a shared link to a lot or a zone (« Partager »: #/lot/ID, #/zone/ID) opens it
  useEffect(() => {
    const go = () => {
      const m = /^#\/(lot|zone)\/([^?]+)/.exec(window.location.hash)
      if (!m) return
      const id = decodeURIComponent(m[2])
      history.replaceState(null, '', '#/')
      if (m[1] === 'lot') lotFromMap(id); else zoneFromMap(id)
    }
    go()
    window.addEventListener('hashchange', go)
    return () => window.removeEventListener('hashchange', go)
  }, [])  // eslint-disable-line react-hooks/exhaustive-deps
  const lot = zone?.lots.find((l) => l.lot_id === lotId)
  const contexte = { zone_id: about ? zone?.zone_id ?? null : null, lot_id: about ? lotId : null, ui_lang: lang }
  const contextLabel = about && zone ? (lot ? `${s.lot} ${lot.numero} · ${zone.nom}` : zone.nom) : null
  const P = pt(lang)
  const tabs = [
    { id: 'explore', label: ex(lang).explore, icon: <Compass />, fixed: true },
    { id: 'dalila', label: 'Dalila', icon: <Chat />, fixed: true },
    zone && { id: 'zone', label: zone.nom, icon: <Pin /> },
    { id: 'space', label: me ? P.spaceShort : P.signIn, icon: <User /> },
  ].filter(Boolean)
  // the part of the map the phone sheet hides, at the height it is going to (heights from app.css)
  const stageH = window.innerHeight - 56
  const cover = isPhone() ? { peek: 188, half: 0.58 * stageH, full: stageH }[sheet] : 0
  const cycleSheet = () => setSheet((h) => SHEET[(SHEET.indexOf(h) + 1) % SHEET.length])
  const drag = useRef(null)

  return (
    <TooltipProvider delayDuration={300}>
    <div className="flex h-dvh flex-col overflow-hidden bg-background">
      <Banner title={s.title}>
        <Select value={lang} onValueChange={setLang}>
          <SelectTrigger size="sm" aria-label="Langue" className="h-9 gap-1.5 bg-card"><Languages className="size-4 text-muted-foreground" /><SelectValue /></SelectTrigger>
          <SelectContent align="end">{Object.entries(LANGS).filter(([k]) => !activeLangs || activeLangs.includes(k)).map(([k, v]) => <SelectItem key={k} value={k}>{v}</SelectItem>)}</SelectContent>
        </Select>
        <Button asChild variant="ghost" size="sm" className="h-9 text-primary dark:text-accent-foreground">
          <a href="#/agent" title={s.agentLink}><ShieldCheck /><span className="max-sm:sr-only">{s.agentLink}</span></a>
        </Button>
      </Banner>
      <main className="relative flex min-h-0 flex-1">
        <aside aria-label="Dalila" className={cn(
          'z-20 flex min-h-0 flex-col bg-card',
          'sm:relative sm:w-[360px] sm:shrink-0 sm:border-e lg:w-[440px]',
          'max-sm:fixed max-sm:inset-x-0 max-sm:bottom-0 max-sm:rounded-t-2xl max-sm:border-t max-sm:shadow-float max-sm:transition-[height] max-sm:duration-300 max-sm:ease-out',
          { peek: 'max-sm:h-[188px]', half: 'max-sm:h-[calc((100dvh-3.5rem)*0.58)]', full: 'max-sm:h-[calc(100dvh-3.5rem)]' }[sheet])}>
          <button type="button" className="flex h-5 w-full shrink-0 touch-none items-center justify-center sm:hidden" onClick={cycleSheet} aria-label={sheet === 'full' ? s.collapse : s.expand}
            onPointerDown={(e) => { drag.current = e.clientY }}
            onPointerUp={(e) => {
              const dy = drag.current == null ? 0 : e.clientY - drag.current
              drag.current = null
              if (Math.abs(dy) < 24) return
              e.preventDefault()
              setSheet((h) => SHEET[Math.max(0, Math.min(2, SHEET.indexOf(h) + (dy < 0 ? 1 : -1)))])
            }}><i className="h-1 w-10 rounded-full bg-border" /></button>
          <nav role="tablist" aria-label="Dalila" className="flex shrink-0 items-stretch gap-1 border-b px-2">
            {tabs.map((x) => (
              <button key={x.id} type="button" role="tab" id={`tab-${x.id}`} aria-selected={tab === x.id} aria-controls={`pane-${x.id}`} title={x.label}
                onClick={() => show(x.id, sheet === 'peek' ? 'half' : null)}
                className={cn('relative flex h-11 min-w-0 items-center gap-2 rounded-t-md px-3 text-sm font-medium text-muted-foreground outline-none transition-colors hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50',
                  'after:absolute after:inset-x-2 after:-bottom-px after:h-0.5 after:rounded-full after:bg-primary after:opacity-0 after:transition-opacity',
                  tab === x.id && 'text-foreground after:opacity-100', x.fixed ? 'shrink-0' : 'flex-1 sm:flex-initial')}>
                <span className={cn('[&>svg]:size-4', tab === x.id && 'text-primary dark:text-accent-foreground')}>{x.icon}</span>
                <span className={cn('truncate', x.id === 'zone' && 'max-w-[11rem]', tab !== x.id && 'max-sm:sr-only')}>{x.label}</span>
                {unread[x.id] && <span className="size-2 shrink-0 rounded-full bg-action ring-2 ring-card" aria-hidden />}
              </button>
            ))}
          </nav>
          {tab === 'explore' && (
            <section id="pane-explore" role="tabpanel" aria-labelledby="tab-explore" className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
              <Explorer lang={lang} zones={zones} compare={compare} onLot={lotFromMap} onZone={zoneFromMap} onResults={setResults} onAsk={(q) => ask(q)}
                onCompare={(lots) => { compare.add(lots); setCompareOpen(true) }} />
            </section>
          )}
          {/* the conversation stays mounted on every tab: switching never loses a recording or an answer on its way */}
          <section id="pane-dalila" role="tabpanel" aria-labelledby="tab-dalila" className="flex min-h-0 flex-1 flex-col" hidden={tab !== 'dalila'}>
            <ChatWidget lang={lang} zones={zones} contexte={contexte} contextLabel={contextLabel} onClearContext={() => setAbout(false)}
              onZone={zoneFromChat} onLot={lotFromChat} onAction={onAction} onOpenDemande={() => show('space', 'full')} outbox={outbox} contact={contact}
              onAnswer={() => mark('dalila')} active={tab === 'dalila'} me={me} />
          </section>
          {tab === 'zone' && zone && (
            <section id="pane-zone" role="tabpanel" aria-labelledby="tab-zone" className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
              <ZonePanel zone={zone} lotId={lotId} lang={lang} contact={contact} onLot={lotFromMap} onBack={() => setLotId(null)}
                onAsk={ask} favoris={me ? favoris : null} onFavori={toggleFavori} compare={compare} />
            </section>
          )}
          {tab === 'space' && (
            <section id="pane-space" role="tabpanel" aria-labelledby="tab-space" className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
              <PromoteurPanel lang={lang} me={me} setMe={setMe} favoris={favoris} reloadFavoris={reloadFavoris} draft={draft} setDraft={setDraft}
                contact={contact} onZone={zoneFromMap} onLot={lotFromMap} gouvernorats={[...new Set(zones.map((z) => z.gouvernorat).filter(Boolean))].sort()} />
            </section>
          )}
        </aside>
        <MapView zones={zones} zone={zone} lotId={lotId} focus={focus} onZone={zoneFromMap} onLot={lotFromMap} coverBottom={cover} marks={marks}
          results={tab === 'explore' ? results : null} lang={lang} statusLabels={s.status} />
        <div className="pointer-events-none absolute inset-x-0 bottom-5 z-10 flex justify-center sm:start-[360px] lg:start-[440px] max-sm:top-14 max-sm:bottom-auto">
          <CompareTray compare={compare} lang={lang} onLot={lotFromMap} open={compareOpen} setOpen={setCompareOpen} />
        </div>
        {loadError && <Soft role="alert" className="absolute start-3 top-3 z-10 max-w-sm shadow-float sm:start-[calc(360px+1rem)] lg:start-[calc(440px+1rem)]">{s.network}</Soft>}
      </main>
    </div>
    </TooltipProvider>
  )
}

