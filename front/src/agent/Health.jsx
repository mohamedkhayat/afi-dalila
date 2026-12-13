// « État de Dalila »: is everything working, and if not, what to do. Checked now and every minute; every alert says what happens to
// visitors and has one button to the page that fixes it. Written for someone who is not a technician.
import { useEffect, useState } from 'react'
import { AlertTriangle, ArrowRight, CheckCircle2, ChevronDown, LoaderCircle, RefreshCw, XCircle } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { agent } from '../api.js'
import { cn } from '@/lib/utils'

const HEAD = {
  ok: { icon: CheckCircle2, title: 'Tout fonctionne', sub: 'Dalila répond normalement aux visiteurs.', tone: 'border-ok/30 bg-ok-tint text-ok' },
  attention: { icon: AlertTriangle, title: (n) => `${n} point${n > 1 ? 's' : ''} à vérifier`, sub: 'Dalila répond, mais quelque chose mérite votre attention.', tone: 'border-action/35 bg-action-tint text-action-fg' },
  panne: { icon: XCircle, title: 'Dalila ne répond plus normalement', sub: 'Les visiteurs reçoivent des réponses simplifiées ou aucune. À régler en premier.', tone: 'border-destructive/40 bg-destructive/10 text-destructive' },
}
const DOT = { ok: 'bg-ok', attention: 'bg-action', panne: 'bg-destructive' }

export default function Health({ go }) {
  const [h, setH] = useState(null)
  const [busy, setBusy] = useState(false)
  const [open, setOpen] = useState(false)
  const load = () => { setBusy(true); agent.health().then(setH).catch(() => setH({ etat: 'attention', alertes: [{ cle: 'x', niveau: 'attention', titre: 'Vérification impossible', detail: 'Le service ne répond pas à la vérification.' }], checks: [] })).finally(() => setBusy(false)) }
  useEffect(() => { load(); const id = setInterval(load, 60000); return () => clearInterval(id) }, [])
  if (!h) return <div className="h-28 animate-pulse rounded-2xl bg-muted" />
  const head = HEAD[h.etat] || HEAD.attention
  const I = head.icon
  const d = h.verifie_le ? new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(h.verifie_le) ? h.verifie_le : h.verifie_le.replace(' ', 'T') + 'Z') : null
  const when = d && !Number.isNaN(d.getTime()) ? d.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' }) : ''
  return (
    <section className="overflow-hidden rounded-2xl border bg-card" aria-labelledby="sante-t">
      <div className={cn('flex flex-wrap items-center gap-4 border-b px-5 py-4', head.tone)}>
        <I className="size-9 shrink-0" />
        <div className="min-w-0 flex-1">
          <h2 id="sante-t" className="text-lg font-semibold text-foreground">{typeof head.title === 'function' ? head.title(h.alertes.length) : head.title}</h2>
          <p className="text-sm text-foreground/80">{head.sub}</p>
        </div>
        <div className="flex items-center gap-2 text-[13px] text-foreground/70">{when && <span>Vérifié à {when}</span>}
          <Button type="button" variant="outline" size="sm" className="h-9 bg-card" onClick={load} disabled={busy}>{busy ? <LoaderCircle className="animate-spin" /> : <RefreshCw />}Vérifier</Button></div>
      </div>
      {h.alertes.length > 0 && (
        <ul className="divide-y">{h.alertes.map((a) => (
          <li key={a.cle} className="flex flex-wrap items-center gap-3 px-5 py-3.5">
            <span className={cn('grid size-8 shrink-0 place-items-center rounded-full', a.niveau === 'critique' ? 'bg-destructive/10 text-destructive' : 'bg-action-tint text-action-fg')}>
              {a.niveau === 'critique' ? <XCircle className="size-4" /> : <AlertTriangle className="size-4" />}</span>
            <div className="min-w-0 flex-1"><p className="font-semibold">{a.titre}</p><p className="text-sm text-muted-foreground">{a.detail}</p></div>
            {a.onglet && <Button type="button" variant={a.niveau === 'critique' ? 'default' : 'outline'} onClick={() => go(a.onglet)}>{a.action || 'Voir'}<ArrowRight className="flip" /></Button>}
          </li>))}</ul>
      )}
      <details className="group/chk" open={open} onToggle={(e) => setOpen(e.currentTarget.open)}>
        <summary className="flex items-center gap-2 px-5 py-2.5 text-[13px] font-medium text-muted-foreground hover:text-foreground">
          Détail des vérifications<ChevronDown className="size-4 transition-transform group-open/chk:rotate-180" /></summary>
        <ul className="grid gap-2 px-5 pb-4 sm:grid-cols-2">{h.checks.map((c) => (
          <li key={c.cle} className="flex items-start gap-2.5 rounded-lg bg-muted/50 px-3 py-2 text-sm">
            <span className={cn('mt-1.5 size-2.5 shrink-0 rounded-full', DOT[c.etat] || DOT.attention)} aria-hidden />
            <span className="min-w-0"><b className="font-semibold">{c.titre}</b><span className="block text-[13px] text-muted-foreground">{c.detail}</span></span>
          </li>))}</ul>
      </details>
    </section>
  )
}
