// Explorer: the investor's own tool, beside Dalila. National figures, a search with filters (region, surface, price, a port or a
// highway nearby, ZDR), « trouver mon lot » (the zones whose cahier accepts the activity, the best lot in each, with reasons), and
// the regions side by side. Every figure comes from the service's tools, the same ones Dalila calls.
import { useEffect, useMemo, useRef, useState } from 'react'
import { ArrowUpRight, Factory, LandPlot, MapPinned, RotateCcw, Search, Sparkles, Wallet } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Switch } from '@/components/ui/switch'
import { NativeSelect, Soft } from '@/components/bits.jsx'
import { ACCESS, LotCard } from '@/components/lots.jsx'
import { explore } from './api.js'
import { RecommendationCard } from './Advice.jsx'
import { ex, fmt, ha } from './i18n-explore.js'
import { cn } from '@/lib/utils'

const Chip = ({ on, className, ...p }) => (
  <button type="button" aria-pressed={on} className={cn('inline-flex h-8 items-center gap-1.5 rounded-full border bg-card px-3 text-[13px] font-medium text-muted-foreground transition-colors hover:border-primary/50 hover:text-foreground',
    on && 'border-primary bg-primary text-primary-foreground hover:text-primary-foreground', className)} {...p} />
)
const Label = ({ children }) => <p className="mb-1.5 text-xs font-semibold text-muted-foreground">{children}</p>

// The topographic lines behind the hero: drawn, light, never an image of a real place.
const TOPO = `url("data:image/svg+xml,${encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="320" height="200" viewBox="0 0 320 200" fill="none" stroke="white" stroke-opacity=".13" stroke-width="1.2"><path d="M-10 160c40-30 80-10 120-30s60-60 110-50 70 40 110 20"/><path d="M-10 180c50-30 90-5 130-25s70-55 115-45 65 35 95 25"/><path d="M-10 140c35-28 75-15 110-34s55-62 108-56 72 42 122 18"/><path d="M-10 120c32-25 70-20 100-38s50-60 104-62 76 40 136 12"/><path d="M40 -10c20 40 70 50 90 90s-10 80 30 120"/><path d="M70 -10c20 40 70 50 90 90s-10 80 30 120"/></svg>')}")`

function Hero({ s, stats, lang }) {
  const tiles = [
    [fmt(stats?.zones, lang), s.kZones, Factory],
    [fmt(stats?.lots_disponibles, lang), s.kLots, LandPlot],
    [stats ? ha(stats.surface_disponible_m2, lang) : '—', s.kSurface, MapPinned],
    [stats?.prix_m2_min != null ? `${fmt(stats.prix_m2_min, lang)} ${s.perM2}` : '—', s.kPrice, Wallet],
  ]
  return (
    <section className="relative overflow-hidden rounded-2xl bg-[linear-gradient(140deg,#1d6aa3_0%,#17598b_45%,#0d3a5e_100%)] p-5 text-white shadow-float">
      <div className="pointer-events-none absolute inset-0 bg-cover opacity-90" style={{ backgroundImage: TOPO }} aria-hidden />
      <div className="pointer-events-none absolute -end-10 -top-10 size-40 rounded-full bg-action/25 blur-2xl" aria-hidden />
      <div className="relative">
        <p className="mb-1 inline-flex items-center gap-1.5 rounded-full bg-white/12 px-2.5 py-0.5 text-[11.5px] font-medium ring-1 ring-white/20"><Sparkles className="size-3" />Agence Foncière Industrielle</p>
        <h2 className="text-[22px] leading-tight font-semibold tracking-tight">{s.heroTitle}</h2>
        <p className="mt-1.5 max-w-[46ch] text-[13.5px] text-white/80">{s.heroSub}</p>
        <dl className="mt-4 grid grid-cols-2 gap-2">
          {tiles.map(([v, l, I]) => (
            <div key={l} className="rounded-xl bg-white/10 px-3 py-2.5 ring-1 ring-white/15 backdrop-blur-sm">
              <dd className="num text-xl font-semibold tracking-tight"><bdi dir="ltr">{v}</bdi></dd>
              <dt className="flex items-center gap-1.5 text-[11.5px] text-white/75"><I className="size-3" />{l}</dt>
            </div>))}
        </dl>
      </div>
    </section>
  )
}

const EMPTY = { gouvernorat: '', size: 0, prix_max_m2: '', near: '', near_km: '30', zdr: false, sort: 'prix_m2_asc' }

function SearchPane({ s, lang, zones, compare, onLot, onZone, onResults, preset }) {
  const [f, setF] = useState(() => ({ ...EMPTY, ...preset }))
  const [limit, setLimit] = useState(30)
  const [data, setData] = useState(null)
  const [state, setState] = useState('loading')  // loading | ok | error
  const fitNext = useRef(!!preset?.gouvernorat)
  const gouvs = useMemo(() => [...new Set(zones.map((z) => z.gouvernorat).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'fr')), [zones])
  const [mn, mx] = s.sizes[f.size]
  const active = f.gouvernorat || f.size || f.prix_max_m2 || f.near || f.zdr
  useEffect(() => { setLimit(30) }, [f])
  useEffect(() => {
    setState('loading')
    const id = setTimeout(() => {
      explore.search({ gouvernorat: f.gouvernorat, surface_min: mn, surface_max: mx, prix_max_m2: f.prix_max_m2, near: f.near, near_km: f.near ? f.near_km : '',
        zdr: f.zdr, sort: f.near && f.sort === 'distance_asc' ? 'distance_asc' : f.sort === 'distance_asc' ? 'prix_m2_asc' : f.sort, limit })
        .then((d) => { setData(d); setState('ok'); onResults({ lots: active || fitNext.current ? d.lots : [], key: Date.now(), fit: fitNext.current }); fitNext.current = false })  // the whole country unfiltered stays clusters only
        .catch(() => setState('error'))
    }, 250)
    return () => clearTimeout(id)
  }, [f, limit])
  useEffect(() => () => onResults(null), [])
  const set = (k, v) => setF((x) => ({ ...x, [k]: v }))
  const top = useMemo(() => [...zones].sort((a, b) => (b.lots_disponibles || 0) - (a.lots_disponibles || 0)).slice(0, 8), [zones])

  return (
    <div className="grid gap-4">
      <div className="grid gap-4 rounded-2xl border bg-card p-4 shadow-xs">
        <div className="grid grid-cols-2 gap-3">
          <label className="grid gap-1.5 text-xs font-semibold text-muted-foreground">{s.region}
            <NativeSelect value={f.gouvernorat} onChange={(e) => set('gouvernorat', e.target.value)}><option value="">{s.anyRegion}</option>{gouvs.map((g) => <option key={g}>{g}</option>)}</NativeSelect></label>
          <label className="grid gap-1.5 text-xs font-semibold text-muted-foreground">{s.sort}
            <NativeSelect value={f.sort} onChange={(e) => set('sort', e.target.value)}>{Object.entries(s.sorts).filter(([k]) => k !== 'distance_asc' || f.near).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</NativeSelect></label>
        </div>
        <div>
          <Label>{s.surface}</Label>
          <div className="flex flex-wrap gap-1.5">{s.sizes.map(([, , l], i) => <Chip key={i} on={f.size === i} onClick={() => set('size', i)}>{l}</Chip>)}</div>
        </div>
        <div>
          <Label>{s.near}</Label>
          <div className="flex flex-wrap items-center gap-1.5">
            {ACCESS.map(([k, I]) => <Chip key={k} on={f.near === k} onClick={() => set('near', f.near === k ? '' : k)}><I className="size-3.5" />{s.nearOpts[k]}</Chip>)}
            {f.near && <NativeSelect aria-label={s.within} className="h-8 w-auto rounded-full" value={f.near_km} onChange={(e) => set('near_km', e.target.value)}>
              {['10', '20', '30', '50', '80'].map((k) => <option key={k} value={k}>{s.within} {k} {s.km}</option>)}</NativeSelect>}
          </div>
        </div>
        <div className="grid grid-cols-[1fr_auto] items-end gap-3">
          <label className="grid gap-1.5 text-xs font-semibold text-muted-foreground">{s.priceMax}
            <div className="relative"><Input type="number" inputMode="numeric" min="0" placeholder="—" value={f.prix_max_m2} onChange={(e) => set('prix_max_m2', e.target.value)} className="pe-14" />
              <span className="pointer-events-none absolute inset-y-0 end-3 flex items-center text-xs text-muted-foreground">{s.perM2}</span></div></label>
          {active ? <Button type="button" variant="ghost" size="sm" className="h-9 text-muted-foreground" onClick={() => { setF(EMPTY); fitNext.current = true }}><RotateCcw />{s.reset}</Button> : <span />}
        </div>
        <label className="flex items-start gap-3 rounded-xl bg-action-tint/60 px-3 py-2.5">
          <Switch checked={f.zdr} onCheckedChange={(v) => set('zdr', v)} className="mt-0.5 data-[state=checked]:bg-action" />
          <span className="grid gap-0.5"><span className="text-[13px] font-semibold">{s.zdrOnly}</span><span className="text-xs text-muted-foreground">{s.zdrHint}</span></span>
        </label>
      </div>

      {!active && (
        <section className="grid gap-2">
          <h3 className="text-[13px] font-semibold text-muted-foreground">{s.topZones}</h3>
          <div className="-mx-4 flex snap-x gap-2 overflow-x-auto px-4 pb-1 sm:-mx-5 sm:px-5">
            {top.map((z) => (
              <button key={z.zone_id} type="button" onClick={() => onZone(z.zone_id)}
                className="group grid w-40 shrink-0 snap-start gap-1 rounded-xl border bg-card p-3 text-start transition-all hover:-translate-y-px hover:border-primary/40 hover:shadow-float">
                <span className="flex items-center justify-between gap-1"><b className="truncate text-sm font-semibold"><bdi>{z.nom}</bdi></b><ArrowUpRight className="flip size-3.5 shrink-0 text-muted-foreground group-hover:text-primary" /></span>
                <span className="truncate text-xs text-muted-foreground">{z.gouvernorat}{z.zdr ? ' · ZDR' : ''}</span>
                <span className="mt-1 flex items-baseline gap-1"><b className="num text-lg font-semibold text-ok">{fmt(z.lots_disponibles, lang)}</b><span className="text-xs text-muted-foreground">{s.free}</span></span>
                <span className="h-1 overflow-hidden rounded-full bg-muted"><span className="block h-full rounded-full bg-lot-free" style={{ width: `${Math.round(100 * (z.lots_disponibles || 0) / Math.max(1, z.lots_total || 1))}%` }} /></span>
              </button>))}
          </div>
        </section>
      )}

      <section className="grid gap-2.5" aria-live="polite">
        <div className="flex items-center gap-2">
          <h3 className="text-[15px] font-semibold">{state === 'loading' && !data ? s.loading : data ? s.results(data.total) : ''}</h3>
          {state === 'loading' && data && <span className="size-2 animate-blink rounded-full bg-cyan" aria-hidden />}
          {data?.lots.length > 0 && <Button type="button" variant="outline" size="sm" className="ms-auto h-8" onClick={() => onResults({ lots: data.lots, key: Date.now(), fit: true })}><MapPinned />{s.showOnMap}</Button>}
        </div>
        {state === 'error' && <Soft role="alert">{s.error}</Soft>}
        {!data && state === 'loading' && [0, 1, 2].map((i) => <div key={i} className="h-[70px] animate-pulse rounded-xl bg-muted" />)}
        {data && data.lots.length === 0 && <p className="rounded-xl border border-dashed px-4 py-8 text-center text-sm text-muted-foreground">{s.none}</p>}
        {data?.lots.map((l) => <LotCard key={l.lot_id} lot={l} lang={lang} compare={compare} onOpen={onLot} />)}
        {data && data.lots.length < data.total && <Button type="button" variant="outline" className="justify-self-center" onClick={() => setLimit((n) => n + 30)}>{s.more}</Button>}
      </section>
    </div>
  )
}

function Wizard({ s, lang, zones, compare, onLot, onResults, onAsk, onCompare }) {
  const [f, setF] = useState({ activite: '', surface_m2: '', gouvernorat: '', near: [], prix_max_m2: '' })
  const [res, setRes] = useState(null)
  const [state, setState] = useState(null)
  const gouvs = useMemo(() => [...new Set(zones.map((z) => z.gouvernorat).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'fr')), [zones])
  const set = (k, v) => setF((x) => ({ ...x, [k]: v }))
  useEffect(() => () => onResults(null), [])
  const go = (e) => {
    e.preventDefault(); setState('loading')
    explore.recommander({ ...f, near: f.near.join(','), limit: 5 }).then((d) => { setRes(d); setState('ok'); onResults({ lots: d.lots, key: Date.now(), fit: true }) }).catch(() => setState('error'))
  }
  const sentence = [f.activite && `${f.activite}`, f.surface_m2 && `${f.surface_m2} m²`, f.gouvernorat, ...f.near.map((n) => s.nearOpts[n])].filter(Boolean).join(', ')
  return (
    <div className="grid gap-4">
      <form onSubmit={go} className="grid gap-4 rounded-2xl border bg-card p-4 shadow-xs">
        <div><h3 className="text-[15px] font-semibold">{s.wizardTitle}</h3><p className="mt-0.5 text-[13px] text-muted-foreground">{s.wizardSub}</p></div>
        <label className="grid gap-1.5 text-xs font-semibold text-muted-foreground">{s.activity}
          <Input dir="auto" value={f.activite} onChange={(e) => set('activite', e.target.value)} placeholder={s.activityPh} /></label>
        <div className="flex flex-wrap gap-1.5">{s.activities.map((a) => <Chip key={a} on={f.activite === a} onClick={() => set('activite', f.activite === a ? '' : a)}>{a}</Chip>)}</div>
        <div className="grid grid-cols-2 gap-3">
          <label className="grid gap-1.5 text-xs font-semibold text-muted-foreground">{s.need}<Input type="number" min="0" step="100" inputMode="numeric" value={f.surface_m2} onChange={(e) => set('surface_m2', e.target.value)} placeholder="3000" /></label>
          <label className="grid gap-1.5 text-xs font-semibold text-muted-foreground">{s.budget}<Input type="number" min="0" inputMode="numeric" value={f.prix_max_m2} onChange={(e) => set('prix_max_m2', e.target.value)} placeholder="—" /></label>
        </div>
        <label className="grid gap-1.5 text-xs font-semibold text-muted-foreground">{s.region}
          <NativeSelect value={f.gouvernorat} onChange={(e) => set('gouvernorat', e.target.value)}><option value="">{s.anyRegion}</option>{gouvs.map((g) => <option key={g}>{g}</option>)}</NativeSelect></label>
        <div><Label>{s.nearMany}</Label>
          <div className="flex flex-wrap gap-1.5">{ACCESS.map(([k, I]) => <Chip key={k} on={f.near.includes(k)} onClick={() => set('near', f.near.includes(k) ? f.near.filter((x) => x !== k) : [...f.near, k])}><I className="size-3.5" />{s.nearOpts[k]}</Chip>)}</div></div>
        <Button type="submit" size="lg" disabled={state === 'loading'} className="w-full">{state === 'loading' ? <><span className="size-2 animate-blink rounded-full bg-cyan" />{s.finding}</> : <><Sparkles />{s.find}</>}</Button>
      </form>
      {state === 'error' && <Soft role="alert">{s.error}</Soft>}
      {res && (res.lots.length ? (
        <div className="grid gap-3">
          {res.zones_interdites_ecartees > 0 && <p className="rounded-lg bg-muted/70 px-3 py-2 text-xs text-muted-foreground">{s.excluded(res.zones_interdites_ecartees)}</p>}
          <RecommendationCard card={{ type: 'recommandation', ...res }} lang={lang} onLot={onLot} />
          <div className="flex flex-wrap gap-2">
            {res.lots.length > 1 && <Button type="button" onClick={() => onCompare(res.lots)}>{s.compareN(Math.min(4, res.lots.length))}</Button>}
            <Button type="button" variant="outline" onClick={() => onAsk(sentence ? `${s.find} : ${sentence}` : s.find)}>{s.askDalilaAbout}</Button>
          </div>
        </div>
      ) : <p className="rounded-xl border border-dashed px-4 py-8 text-center text-sm text-muted-foreground">{s.wizardNone}</p>)}
    </div>
  )
}

function Regions({ s, lang, onPick }) {
  const [d, setD] = useState(null)
  const [err, setErr] = useState(false)
  useEffect(() => { explore.regions().then(setD).catch(() => setErr(true)) }, [])
  if (err) return <Soft role="alert">{s.error}</Soft>
  if (!d) return <div className="grid gap-2">{[0, 1, 2, 3].map((i) => <div key={i} className="h-20 animate-pulse rounded-xl bg-muted" />)}</div>
  const max = Math.max(1, ...d.regions.map((r) => r.lots_disponibles))
  return (
    <div className="grid gap-3">
      <div><h3 className="text-[15px] font-semibold">{s.regionsTitle}</h3><p className="mt-0.5 text-[13px] text-muted-foreground">{s.regionsSub}</p></div>
      <ol className="grid gap-2">
        {d.regions.map((r, i) => (
          <li key={r.gouvernorat}>
            <button type="button" onClick={() => onPick(r.gouvernorat)} className="group grid w-full gap-2 rounded-xl border bg-card p-3 text-start transition-all hover:-translate-y-px hover:border-primary/40 hover:shadow-float">
              <span className="flex items-center gap-2">
                <span className="num grid size-6 shrink-0 place-items-center rounded-full bg-muted text-[11px] font-bold text-muted-foreground">{i + 1}</span>
                <b className="min-w-0 flex-1 truncate text-sm font-semibold"><bdi>{r.gouvernorat}</bdi></b>
                {r.zdr && <span className="shrink-0 rounded-full border border-action/35 bg-action-tint px-1.5 text-[10.5px] font-semibold text-action-fg">{s.zdrZones(r.zones_zdr, r.zones)}</span>}
                <span className="inline-flex shrink-0 items-center gap-1 text-xs font-medium text-primary opacity-0 transition-opacity group-hover:opacity-100 dark:text-accent-foreground"><Search className="size-3" />{s.searchHere}</span>
              </span>
              <span className="grid grid-cols-[1fr_auto] items-center gap-3">
                <span className="h-2 overflow-hidden rounded-full bg-muted"><span className="block h-full rounded-full bg-gradient-to-r from-lot-free to-cyan" style={{ width: `${(100 * r.lots_disponibles) / max}%` }} /></span>
                <b className="num text-sm font-semibold">{fmt(r.lots_disponibles, lang)} <span className="text-xs font-normal text-muted-foreground">{s.free}</span></b>
              </span>
              <span className="flex flex-wrap gap-x-3 gap-y-0.5 text-xs text-muted-foreground">
                <span dir="ltr">{r.prix_m2_min == null ? '—' : r.prix_m2_min === r.prix_m2_max ? `${fmt(r.prix_m2_min, lang)} ${s.perM2}` : `${fmt(r.prix_m2_min, lang)}–${fmt(r.prix_m2_max, lang)} ${s.perM2}`}</span>
                {r.plus_grand_lot_m2 ? <span>{s.biggest} <bdi dir="ltr">{ha(r.plus_grand_lot_m2, lang)} {s.ha}</bdi></span> : null}
              </span>
            </button>
          </li>))}
      </ol>
      <p className="text-xs text-muted-foreground">{d.aide_zdr}</p>
    </div>
  )
}

export default function Explorer({ lang, zones, compare, onLot, onZone, onResults, onAsk, onCompare }) {
  const s = ex(lang)
  const [stats, setStats] = useState(null)
  const [mode, setMode] = useState('search')
  const [preset, setPreset] = useState(null)
  useEffect(() => { explore.stats().then(setStats).catch(() => {}) }, [])
  const modes = [['search', s.modeSearch, Search], ['wizard', s.modeWizard, Sparkles], ['regions', s.modeRegions, MapPinned]]
  return (
    <div className="grid gap-4 p-4 sm:p-5">
      <Hero s={s} stats={stats} lang={lang} />
      <div role="tablist" className="sticky top-0 z-10 -mx-4 grid grid-cols-3 gap-1 border-b bg-card/95 px-4 py-2 backdrop-blur sm:-mx-5 sm:px-5">
        {modes.map(([k, l, I]) => (
          <button key={k} type="button" role="tab" aria-selected={mode === k} onClick={() => setMode(k)}
            className={cn('flex h-9 items-center justify-center gap-1.5 rounded-lg text-[13px] font-medium text-muted-foreground transition-colors hover:bg-muted hover:text-foreground', mode === k && 'bg-accent text-primary hover:bg-accent dark:text-accent-foreground')}>
            <I className="size-4" /><span className="truncate">{l}</span></button>))}
      </div>
      {mode === 'search' && <SearchPane key={preset?.key || 'search'} s={s} lang={lang} zones={zones} compare={compare} onLot={onLot} onZone={onZone} onResults={onResults} preset={preset} />}
      {mode === 'wizard' && <Wizard s={s} lang={lang} zones={zones} compare={compare} onLot={onLot} onResults={onResults} onAsk={onAsk} onCompare={onCompare} />}
      {mode === 'regions' && <Regions s={s} lang={lang} onPick={(g) => { setPreset({ gouvernorat: g, key: Date.now() }); setMode('search') }} />}
    </div>
  )
}
