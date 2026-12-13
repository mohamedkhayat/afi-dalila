// Pieces the explorer, the zone and the lot sheet share: a lot as a result card, the compare toggle, sharing (link + QR),
// the distances to a port / highway / airport / station, and the stat tile.
import { useState } from 'react'
import { Anchor, Check, Copy, GitCompareArrows, Plane, QrCode, Route, Share2, TrainFront } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { ex, fmt, money } from '@/i18n-explore.js'
import { cn } from '@/lib/utils'

export const ACCESS = [['port', Anchor], ['autoroute', Route], ['aeroport', Plane], ['gare', TrainFront]]

/** Add / remove a lot from the comparison (4 at most). */
export function CompareToggle({ lot, compare, lang, size = 'icon', className }) {
  const s = ex(lang)
  const on = compare.has(lot.lot_id)
  const full = !on && compare.items.length >= 4
  const label = full ? s.compareFull : on ? s.compareDel : s.compareAdd
  return (
    <Tooltip><TooltipTrigger asChild>
      <Button type="button" variant={on ? 'default' : 'outline'} size={size === 'icon' ? 'icon' : 'sm'} aria-pressed={on} aria-label={label} disabled={full}
        onClick={(e) => { e.stopPropagation(); compare.toggle(lot) }}
        className={cn(size === 'icon' ? 'size-8 rounded-full' : 'h-8', on && 'bg-action text-white hover:bg-action/90', className)}>
        {on ? <Check /> : <GitCompareArrows />}{size !== 'icon' && <span>{s.compare}</span>}
      </Button>
    </TooltipTrigger><TooltipContent>{label}</TooltipContent></Tooltip>
  )
}

/** A free lot in a list: zone and number, its figures, its distance when the search asked for one. */
export function LotCard({ lot, lang, compare, onOpen, rank, active }) {
  const s = ex(lang)
  return (
    <div role="button" tabIndex={0} onClick={() => onOpen(lot.lot_id)} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onOpen(lot.lot_id) } }}
      className={cn('group relative grid cursor-pointer grid-cols-[1fr_auto] items-center gap-x-3 gap-y-1 rounded-xl border bg-card p-3 text-start shadow-xs outline-none transition-all hover:-translate-y-px hover:border-primary/40 hover:shadow-float focus-visible:ring-2 focus-visible:ring-ring/50',
        active && 'border-primary ring-1 ring-primary/30')}>
      <div className="flex min-w-0 items-center gap-2">
        {rank != null && <span className="num grid size-6 shrink-0 place-items-center rounded-full bg-primary text-[11px] font-bold text-primary-foreground">{rank}</span>}
        <b className="truncate text-sm font-semibold">{s.lot} {lot.numero} · <bdi>{lot.zone}</bdi></b>
        {lot.zdr && <span className="shrink-0 rounded-full border border-action/35 bg-action-tint px-1.5 text-[10.5px] font-semibold text-action-fg">ZDR</span>}
      </div>
      <div className="row-span-2 flex items-center gap-2">
        <div className="grid text-end">
          <b dir="ltr" className="num text-[15px] font-semibold">{fmt(lot.surface_m2, lang)} m²</b>
          <span dir="ltr" className="num text-xs text-muted-foreground">{lot.prix_m2 ? `${fmt(lot.prix_m2, lang)} ${s.perM2}` : '—'}</span>
        </div>
        {compare && <CompareToggle lot={lot} compare={compare} lang={lang} />}
      </div>
      <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-muted-foreground">
        <span className="truncate"><bdi>{lot.gouvernorat}</bdi>{lot.sous_zone ? ` · ${lot.sous_zone}` : ''}</span>
        {lot.prix_total ? <span dir="ltr" className="num font-medium text-foreground">{money(lot.prix_total, lang)}</span> : null}
        {lot.distance_km != null && <span className="inline-flex items-center gap-1 rounded-full bg-accent px-1.5 py-px font-medium text-accent-foreground">
          {(() => { const I = ACCESS.find(([k]) => k === lot.proximite)?.[1] || Route; return <I className="size-3" /> })()}<span dir="ltr">{fmt(lot.distance_km, lang)} km</span></span>}
      </div>
    </div>
  )
}

/** Share a lot or zone: copy its link, or scan its QR code with a phone. */
export function ShareButton({ hash, lang, className }) {
  const s = ex(lang)
  const [done, setDone] = useState(false)
  const url = `${window.location.origin}${window.location.pathname}${hash}`
  const copy = () => navigator.clipboard?.writeText(url).then(() => { setDone(true); setTimeout(() => setDone(false), 1800) }).catch(() => {})
  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button type="button" variant="ghost" size="icon" className={cn('size-10 rounded-full text-muted-foreground', className)} aria-label={s.share} title={s.share}><Share2 className="size-5" /></Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-64">
        <div className="grid justify-items-center gap-3 text-center">
          <img src={`/api/qr?texte=${encodeURIComponent(url)}`} alt="" width="168" height="168" className="rounded-lg bg-white p-2 ring-1 ring-border" />
          <p className="flex items-center gap-1.5 text-xs text-muted-foreground"><QrCode className="size-3.5" />{s.scan}</p>
          <Button type="button" variant="outline" size="sm" className="w-full" onClick={copy}>{done ? <Check /> : <Copy />}{done ? s.copied : s.copy}</Button>
        </div>
      </PopoverContent>
    </Popover>
  )
}

/** The distances that matter to a factory: port, highway, airport, station, each as a bar (60 km and more fills it). */
export function AccessBars({ distances = {}, lang, labels }) {
  const s = ex(lang)
  const known = ACCESS.filter(([k]) => distances[k] != null)
  if (!known.length) return <p className="text-sm text-muted-foreground">{s.noAccess}</p>
  return (
    <ul className="grid gap-2.5">
      {known.map(([k, I]) => {
        const d = distances[k], pct = Math.max(6, Math.min(100, (d / 60) * 100))
        const tone = d <= 15 ? 'bg-lot-free' : d <= 40 ? 'bg-cyan' : 'bg-muted-foreground/50'
        return (
          <li key={k} className="grid grid-cols-[1.75rem_6.5rem_1fr_auto] items-center gap-2 text-sm">
            <span className="grid size-7 place-items-center rounded-lg bg-accent text-primary dark:text-accent-foreground"><I className="size-3.5" /></span>
            <span className="truncate">{labels?.[k] || s.nearOpts[k]}</span>
            <span className="h-1.5 overflow-hidden rounded-full bg-muted" aria-hidden><span className={cn('block h-full rounded-full', tone)} style={{ width: `${pct}%` }} /></span>
            <b dir="ltr" className="num text-end text-[13px] font-semibold">{fmt(d, lang)} km</b>
          </li>)
      })}
    </ul>
  )
}

/** A figure with its label (and an optional line under it). */
export function StatTile({ label, value, sub, icon: Icon, tone, className }) {
  return (
    <div className={cn('rounded-xl border bg-card p-3', className)}>
      <p className="flex items-center gap-1.5 text-xs text-muted-foreground">{Icon && <Icon className="size-3.5" />}{label}</p>
      <p className={cn('num mt-1 text-xl leading-tight font-semibold tracking-tight', tone)}><bdi dir="ltr">{value}</bdi></p>
      {sub && <p className="mt-0.5 truncate text-xs text-muted-foreground">{sub}</p>}
    </div>
  )
}
