// The comparison tray: the lots the visitor picked (up to 4), floating over the map; « Comparer » opens them side by side
// (the same comparison card Dalila shows, from the same tool), with a link and QR code to take it on a phone.
import { useEffect, useState } from 'react'
import { GitCompareArrows, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Soft } from '@/components/bits.jsx'
import { getComparison } from './api.js'
import { ComparisonCard } from './Cards.jsx'
import { ex } from './i18n-explore.js'
import { cn } from '@/lib/utils'

export default function CompareTray({ compare, lang, onLot, open, setOpen, className }) {
  const s = ex(lang)
  const [card, setCard] = useState(null)
  const [err, setErr] = useState(false)
  const ids = compare.items.map((x) => x.lot_id)
  useEffect(() => {
    if (!open || ids.length < 2) return
    setCard(null); setErr(false)
    getComparison(ids).then((d) => setCard({ type: 'comparaison', ...d })).catch(() => setErr(true))
  }, [open, ids.join(',')])
  if (!compare.items.length) return null
  return (
    <>
      <div className={cn('pointer-events-auto flex max-w-[calc(100%-1.5rem)] animate-rise items-center gap-2 rounded-2xl border bg-card/95 p-1.5 ps-3 shadow-float backdrop-blur-md', className)}>
        <GitCompareArrows className="size-4 shrink-0 text-action" />
        <ul className="flex min-w-0 gap-1 overflow-x-auto">
          {compare.items.map((x) => (
            <li key={x.lot_id} className="flex shrink-0 items-center gap-1 rounded-full border bg-muted/60 py-0.5 ps-2.5 pe-0.5 text-xs">
              <button type="button" className="max-w-[9rem] truncate font-medium hover:underline" onClick={() => onLot(x.lot_id)}>{s.lot} {x.numero} · <bdi>{x.zone}</bdi></button>
              <button type="button" className="grid size-5 place-items-center rounded-full text-muted-foreground hover:bg-background hover:text-foreground" onClick={() => compare.remove(x.lot_id)} aria-label={s.compareDel}><X className="size-3" /></button>
            </li>))}
        </ul>
        <Button type="button" size="sm" className="h-8 shrink-0 rounded-xl bg-action hover:bg-action/90" disabled={ids.length < 2} onClick={() => setOpen(true)} title={ids.length < 2 ? s.compareHint : undefined}>
          {ids.length < 2 ? s.compareHint : s.compareN(ids.length)}</Button>
        <Button type="button" variant="ghost" size="icon" className="size-8 shrink-0 rounded-xl text-muted-foreground" onClick={compare.clear} aria-label={s.clear} title={s.clear}><X className="size-4" /></Button>
      </div>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-3xl">
          <DialogHeader className="text-start"><DialogTitle className="flex items-center gap-2"><GitCompareArrows className="size-5 text-action" />{s.compareN(ids.length)}</DialogTitle>
            <DialogDescription>{s.compareHint}</DialogDescription></DialogHeader>
          {err && <Soft role="alert">{s.error}</Soft>}
          {!card && !err && <div className="h-72 animate-pulse rounded-xl bg-muted" />}
          {card && <ComparisonCard card={card} lang={lang} onLot={(id) => { setOpen(false); onLot(id) }} />}
        </DialogContent>
      </Dialog>
    </>
  )
}
