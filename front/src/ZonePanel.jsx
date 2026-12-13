// A zone, as an investor reads it: its figures (free lots, free surface, lowest price), the mix of statuses, the sizes on offer,
// the distances to a port, a highway, an airport and a station, its documents, then its lots. A lot opens its full sheet.
import { useMemo, useState } from 'react'
import { FileText, LandPlot, Map as MapIc, MessageCircle, Ruler, Wallet } from 'lucide-react'
import { Star } from './PromoteurPanel.jsx'
import LotSheet from './LotSheet.jsx'
import { Pin } from './icons.jsx'
import { t } from './i18n.js'
import { ex, fmt, ha } from './i18n-explore.js'
import { safeUrl } from './tags.js'
import { Button } from '@/components/ui/button'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { Block, Fold, LOT_DOT, LotStatus, NativeSelect } from '@/components/bits.jsx'
import { AccessBars, CompareToggle, ShareButton, StatTile } from '@/components/lots.jsx'
import { cn } from '@/lib/utils'

const num = (v) => Number(String(v ?? '').replace(/\D/g, '')) || 0
const BUCKETS = [[0, 1000, '< 1k'], [1000, 2500, '1–2,5k'], [2500, 5000, '2,5–5k'], [5000, 10000, '5–10k'], [10000, 20000, '10–20k'], [20000, Infinity, '> 2 ha']]

function ZoneOverview({ zone, s, x, lang, lotId, onLot, onAsk, contact, favoris, onFavori, compare }) {
  const free = zone.lots.filter((l) => l.statut === 'disponible')
  const [only, setOnly] = useState(free.length > 0)
  const [sort, setSort] = useState('num')
  const list = useMemo(() => {
    const l = (only ? free : zone.lots).slice()
    const by = { num: (a, b) => num(a.numero) - num(b.numero), surface: (a, b) => b.surface_m2 - a.surface_m2, price: (a, b) => (a.prix_m2 || 0) - (b.prix_m2 || 0) }
    return l.sort(by[sort])
  }, [zone, only, sort])
  const counts = useMemo(() => zone.lots.reduce((m, l) => ({ ...m, [l.statut]: (m[l.statut] || 0) + 1 }), {}), [zone])
  const sizes = useMemo(() => BUCKETS.map(([a, b, l]) => [l, free.filter((x) => x.surface_m2 >= a && x.surface_m2 < b).length]), [zone])
  const maxB = Math.max(1, ...sizes.map(([, n]) => n))
  const freeSurface = free.reduce((a, l) => a + (l.surface_m2 || 0), 0)
  const prices = free.map((l) => l.prix_m2).filter(Boolean)
  const dist = useMemo(() => Object.fromEntries(['port', 'autoroute', 'aeroport', 'gare'].map((k) => [k, zone.commodites.filter((c) => c.type === k && c.distance_km != null).reduce((m, c) => (m == null || c.distance_km < m ? c.distance_km : m), null)]).filter(([, v]) => v != null)), [zone])
  const plan = safeUrl(zone.plan_de_lotissement), cahier = safeUrl(zone.cahier_des_charges)

  return (
    <div className="grid gap-5 p-4 sm:p-5">
      <header className="grid gap-3">
        <div className="flex items-start gap-2">
          <div className="min-w-0 flex-1">
            <h2 className="text-2xl leading-tight font-semibold tracking-tight text-primary dark:text-foreground"><bdi>{zone.nom}</bdi></h2>
            <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-muted-foreground"><Pin className="size-3.5" />{zone.gouvernorat}
              {zone.zdr ? <span className="inline-flex h-5 items-center rounded-full border border-action/35 bg-action-tint px-2 text-[11.5px] font-medium text-action-fg">{s.zdr}</span> : null}</p>
          </div>
          <Star lang={lang} favoris={favoris} f={{ type: 'zone', id: zone.zone_id, label: zone.nom }} onFavori={onFavori} />
          <ShareButton hash={`#/zone/${encodeURIComponent(zone.zone_id)}`} lang={lang} />
        </div>
        <div className="grid grid-cols-3 gap-2">
          <StatTile icon={LandPlot} label={x.free} value={`${fmt(free.length, lang)}/${fmt(zone.lots.length, lang)}`} tone="text-ok" />
          <StatTile icon={Ruler} label={x.freeSurface} value={`${ha(freeSurface, lang)} ${x.ha}`} />
          <StatTile icon={Wallet} label={x.priceFrom} value={prices.length ? `${fmt(Math.min(...prices), lang)}` : '—'} sub={prices.length ? x.perM2 : null} />
        </div>
        <div className="grid grid-cols-2 gap-2">
          <Button type="button" className="col-span-2" onClick={() => onAsk(s.aboutZone(zone.nom), { zone_id: zone.zone_id })}><MessageCircle />{s.askDalila}</Button>
          {cahier && <Button asChild variant="outline"><a href={cahier} target="_blank" rel="noreferrer"><FileText />{s.cahier}</a></Button>}
          {plan && <Button asChild variant="outline"><a href={plan} target="_blank" rel="noreferrer"><MapIc />{x.plan}</a></Button>}
        </div>
      </header>

      <section className="grid gap-4 rounded-2xl border bg-card p-4">
        <div className="grid gap-2">
          <h3 className="text-[13px] font-semibold text-muted-foreground">{x.statusMix}</h3>
          <div className="flex h-3 overflow-hidden rounded-full bg-muted" aria-hidden>
            {Object.entries(counts).map(([k, n]) => <span key={k} className={cn(LOT_DOT[k] || 'bg-lot-taken')} style={{ width: `${(100 * n) / zone.lots.length}%` }} />)}
          </div>
          <ul className="flex flex-wrap gap-x-3 gap-y-1">{Object.entries(counts).map(([k, n]) => <li key={k}><LotStatus statut={k} label={<span>{s.status[k] || k} <b className="num">{n}</b></span>} className="text-xs text-muted-foreground" /></li>)}</ul>
        </div>
        {free.length > 0 && (
          <div className="grid gap-2">
            <h3 className="text-[13px] font-semibold text-muted-foreground">{x.sizeMix} <span className="font-normal">(m²)</span></h3>
            <div className="grid h-24 grid-cols-6 items-end gap-1.5">
              {sizes.map(([l, n]) => (
                <div key={l} className="grid h-full grid-rows-[1fr_auto] gap-1 text-center" title={`${l} m² · ${n}`}>
                  <div className="flex items-end"><div className="w-full rounded-t-md bg-gradient-to-t from-primary to-cyan transition-all" style={{ height: `${n ? Math.max(8, (100 * n) / maxB) : 2}%`, opacity: n ? 1 : 0.25 }}><span className="sr-only">{n}</span></div></div>
                  <span className="num text-[10px] leading-tight text-muted-foreground">{l}<br /><b className="text-foreground">{n}</b></span>
                </div>))}
            </div>
          </div>
        )}
        <div className="grid gap-2">
          <h3 className="text-[13px] font-semibold text-muted-foreground">{x.access}</h3>
          <AccessBars distances={dist} lang={lang} labels={s.commodite} />
        </div>
      </section>

      <Block title={s.lotsTitle} count={list.length} action={
        <ToggleGroup type="single" variant="outline" size="sm" value={only ? 'free' : 'all'} onValueChange={(v) => v && setOnly(v === 'free')} aria-label={s.lotsTitle}>
          <ToggleGroupItem value="free" className="h-8 px-3 text-xs">{s.freeOnly}</ToggleGroupItem>
          <ToggleGroupItem value="all" className="h-8 px-3 text-xs">{s.allLots}</ToggleGroupItem>
        </ToggleGroup>}>
        <label className="flex items-center gap-2 text-[13px] text-muted-foreground">{s.sortBy}
          <NativeSelect className="h-8 w-auto" value={sort} onChange={(e) => setSort(e.target.value)}>
            <option value="num">{s.sortNum}</option><option value="surface">{s.sortSurface}</option><option value="price">{s.sortPrice}</option>
          </NativeSelect>
        </label>
        {list.length === 0 ? (
          <p className="rounded-xl border border-dashed px-4 py-6 text-center text-sm text-muted-foreground">{s.noFree} {contact && <a className="font-medium text-primary hover:underline dark:text-accent-foreground" href={contact.url} target="_blank" rel="noreferrer">{s.contact}</a>}</p>
        ) : (
          <ul className="divide-y overflow-hidden rounded-xl border bg-card">
            {list.map((l) => (
              <li key={l.lot_id} className={cn('flex items-center gap-2 pe-2 transition-colors hover:bg-accent/60', l.lot_id === lotId && 'bg-accent')}>
                <button type="button" aria-current={l.lot_id === lotId || undefined} onClick={() => onLot(l.lot_id)} className="flex min-h-12 min-w-0 flex-1 items-center gap-3 ps-3.5 text-start text-sm">
                  <LotStatus statut={l.statut} label={<span className="sr-only">{s.status[l.statut] || l.statut}</span>} />
                  <span className="min-w-0 flex-1 font-medium">{s.lot} {l.numero}{l.sous_zone ? <span className="ms-1.5 text-xs font-normal text-muted-foreground">{l.sous_zone}</span> : null}</span>
                  <span dir="ltr" className="num text-end text-[13px] text-muted-foreground">{fmt(l.surface_m2, lang)} m²{l.prix_m2 ? <><br /><span className="text-xs">{fmt(l.prix_m2, lang)} {x.perM2}</span></> : null}</span>
                </button>
                {l.statut === 'disponible' && <CompareToggle lot={{ ...l, zone: zone.nom }} compare={compare} lang={lang} />}
              </li>
            ))}
          </ul>
        )}
      </Block>

      {(zone.commodites.length > 0 || zone.services.length > 0) && (
        <div className="grid divide-y rounded-2xl border bg-card px-4">
          {zone.commodites.length > 0 && (
            <Fold title={s.commodites} count={zone.commodites.length} className="py-1">
              <ul className="grid gap-1 pb-2 text-[13px]">{zone.commodites.map((c, i) => {
                const label = s.commodite?.[c.type] || c.type
                return <li key={i} className="flex items-baseline gap-2"><span className="font-medium">{label}</span><bdi className="min-w-0 flex-1 truncate text-muted-foreground">{c.nom && c.nom !== label && c.nom !== c.type ? c.nom : ''}</bdi>{c.distance_km ? <span dir="ltr" className="num text-muted-foreground">{c.distance_km} km</span> : null}</li>
              })}</ul>
            </Fold>
          )}
          {zone.services.length > 0 && (
            <Fold title={s.services} count={zone.services.length} className="py-1">
              <ul className="grid gap-1 pb-2 text-[13px]">{zone.services.map((v, i) => <li key={i} className="flex items-baseline gap-2"><bdi className="min-w-0 flex-1">{v.nom}</bdi>{v.distance_km != null && <span dir="ltr" className="num text-muted-foreground">{v.distance_km} km</span>}</li>)}</ul>
            </Fold>
          )}
        </div>
      )}
    </div>
  )
}

export default function ZonePanel({ zone, lotId, lang, onLot, onBack, onAsk, contact, favoris = null, onFavori, compare }) {
  const s = t(lang), x = ex(lang)
  if (lotId) return <LotSheet lotId={lotId} zone={zone} lang={lang} compare={compare} favoris={favoris} onFavori={onFavori} onAsk={onAsk} onBack={onBack} onLot={onLot} />
  return <ZoneOverview zone={zone} s={s} x={x} lang={lang} lotId={lotId} onLot={onLot} onAsk={onAsk} contact={contact} favoris={favoris} onFavori={onFavori} compare={compare} />
}
