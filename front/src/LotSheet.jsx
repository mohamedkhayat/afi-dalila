// A lot's full sheet: its figures (from the AFI's database), the distances that matter to a factory, a budget simulator (the AFI's
// land price + the visitor's own construction hypotheses, said as such), comparable lots in the region, the pièces to file, and
// the ways to act: ask Dalila, prepare the demande, compare, share.
import { useEffect, useState } from 'react'
import { Calculator, ChevronLeft, FileText, LandPlot, MessageCircle, Ruler, Wallet } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Fold, LotStatus, Soft } from '@/components/bits.jsx'
import { AccessBars, CompareToggle, LotCard, ShareButton, StatTile } from '@/components/lots.jsx'
import { explore } from './api.js'
import { Depot } from './Advice.jsx'
import { Star, pt } from './PromoteurPanel.jsx'
import { t } from './i18n.js'
import { ex, fmt, ha, money } from './i18n-explore.js'

const Section = ({ icon: I, title, sub, children }) => (
  <section className="grid gap-3 rounded-2xl border bg-card p-4">
    <div><h3 className="flex items-center gap-2 text-[15px] font-semibold">{I && <I className="size-4 text-primary dark:text-accent-foreground" />}{title}</h3>{sub && <p className="mt-0.5 text-xs text-muted-foreground">{sub}</p>}</div>
    {children}
  </section>
)

function Simulator({ lot, s, lang }) {
  const [built, setBuilt] = useState(50)
  const [cost, setCost] = useState('')
  const land = lot.prix_total
  const area = Math.round((lot.surface_m2 || 0) * built / 100)
  const build = cost ? area * Number(cost) : null
  const total = (land || 0) + (build || 0)
  const pl = total ? Math.round(100 * (land || 0) / total) : 100
  return (
    <Section icon={Calculator} title={s.sim} sub={s.simSub}>
      <label className="grid gap-2 text-xs font-semibold text-muted-foreground">
        <span className="flex items-center justify-between">{s.simBuilt}<b className="num text-sm text-foreground">{built} % · <bdi dir="ltr">{fmt(area, lang)} m²</bdi></b></span>
        <input type="range" min="10" max="80" step="5" value={built} onChange={(e) => setBuilt(Number(e.target.value))} className="w-full accent-[var(--primary)]" />
      </label>
      <label className="grid gap-1.5 text-xs font-semibold text-muted-foreground">{s.simCost}
        <Input type="number" min="0" step="50" inputMode="numeric" value={cost} onChange={(e) => setCost(e.target.value)} placeholder={s.simCostPh} /></label>
      <div className="grid gap-2 rounded-xl bg-muted/60 p-3 text-sm">
        <div className="flex h-2.5 overflow-hidden rounded-full bg-muted" aria-hidden>
          <span className="bg-primary" style={{ width: `${pl}%` }} /><span className="bg-cyan" style={{ width: `${100 - pl}%` }} />
        </div>
        <p className="flex items-center justify-between gap-2"><span className="flex items-center gap-2"><i className="size-2.5 rounded-sm bg-primary" />{s.simLand}</span><b dir="ltr" className="num font-semibold">{land ? money(land, lang) : '—'}</b></p>
        <p className="flex items-center justify-between gap-2"><span className="flex items-center gap-2"><i className="size-2.5 rounded-sm bg-cyan" />{s.simBuild}</span><b dir="ltr" className="num font-semibold">{build ? money(build, lang) : '—'}</b></p>
        <p className="flex items-center justify-between gap-2 border-t pt-2"><span className="font-semibold">{s.simTotal}</span><b dir="ltr" className="num text-lg font-semibold text-primary dark:text-accent-foreground">{total ? money(total, lang) : '—'}</b></p>
      </div>
      <p className="text-xs text-muted-foreground">{s.simNote}</p>
    </Section>
  )
}

export default function LotSheet({ lotId, zone, lang, compare, favoris, onFavori, onAsk, onBack, onLot }) {
  const s = ex(lang), T = t(lang)
  const [d, setD] = useState(null)
  const [err, setErr] = useState(false)
  useEffect(() => { setD(null); setErr(false); explore.fiche(lotId).then(setD).catch(() => setErr(true)) }, [lotId])
  const ctx = { zone_id: zone?.zone_id ?? d?.zone_id, lot_id: lotId }
  if (err) return <div className="p-5"><Soft role="alert">{s.error}</Soft></div>
  if (!d) return <div className="grid gap-3 p-5" aria-busy="true">{[40, 120, 160, 200].map((h, i) => <div key={i} className="animate-pulse rounded-xl bg-muted" style={{ height: h }} />)}</div>
  const zoneName = d.zone || zone?.nom
  return (
    <div className="grid animate-rise gap-4 p-4 sm:p-5">
      <div className="flex items-center gap-1">
        <Button type="button" variant="ghost" size="sm" className="-ms-2 h-8 gap-1 px-2 text-muted-foreground" onClick={onBack}><ChevronLeft className="flip" />{s.back}</Button>
        <span className="flex-1" />
        <Star lang={lang} favoris={favoris} f={{ type: 'lot', id: d.lot_id, label: `${d.numero} · ${zoneName}` }} onFavori={onFavori} />
        <ShareButton hash={`#/lot/${encodeURIComponent(d.lot_id)}`} lang={lang} />
      </div>

      <header className="grid gap-1">
        <p className="flex flex-wrap items-center gap-x-2 text-[13px] text-muted-foreground"><bdi className="font-medium text-foreground">{zoneName}</bdi> · {d.gouvernorat}{d.sous_zone ? ` · ${s.sousZone} ${d.sous_zone}` : ''}</p>
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="text-[28px] leading-none font-semibold tracking-tight">{s.lot} {d.numero}</h2>
          <LotStatus statut={d.statut} label={T.status[d.statut] || d.statut} className="rounded-full border bg-card px-2.5 py-1 text-xs font-medium" />
          {d.zdr && <span className="rounded-full border border-action/35 bg-action-tint px-2 py-0.5 text-[11.5px] font-semibold text-action-fg">ZDR</span>}
        </div>
      </header>

      {/* the price, then the figures it comes from */}
      <section className="relative overflow-hidden rounded-2xl bg-[linear-gradient(140deg,#1d6aa3,#17598b_50%,#0d3a5e)] p-4 text-white shadow-float">
        <p className="text-xs text-white/75">{s.priceTotal}</p>
        <p className="num mt-0.5 text-3xl font-semibold tracking-tight"><bdi dir="ltr">{d.prix_total ? money(d.prix_total, lang) : '—'}</bdi></p>
        <p className="mt-1 text-[13px] text-white/80">{d.prix_m2 ? <bdi dir="ltr">{fmt(d.surface_m2, lang)} m² × {fmt(d.prix_m2, lang)} {s.perM2}</bdi> : s.noPrice}</p>
        <div className="mt-3 grid grid-cols-2 gap-2">
          <StatTile className="border-white/15 bg-white/10 text-white [&_p:first-child]:text-white/75" icon={Ruler} label={s.surfaceL} value={`${fmt(d.surface_m2, lang)} m²`} sub={<span className="text-white/70">{ha(d.surface_m2, lang)} {s.ha}</span>} />
          <StatTile className="border-white/15 bg-white/10 text-white [&_p:first-child]:text-white/75" icon={Wallet} label={s.priceM2} value={d.prix_m2 ? `${fmt(d.prix_m2, lang)} ${s.perM2}` : '—'} />
        </div>
      </section>
      {d.zdr && <p className="rounded-xl border border-action/30 bg-action-tint/70 px-3 py-2 text-xs">{s.zdrLot}</p>}

      <div className="grid grid-cols-2 gap-2">
        <Button type="button" onClick={() => onAsk(T.aboutLot(d.numero), ctx)}><MessageCircle />{s.ask}</Button>
        {d.statut === 'disponible'
          ? <Button type="button" variant="outline" className="border-action/40 text-action-fg hover:bg-action-tint hover:text-action-fg" onClick={() => onAsk(T.prepareMsg(d.numero, zoneName), ctx)}><FileText />{s.prepare}</Button>
          : <span />}
        <CompareToggle lot={{ ...d, zone: zoneName }} compare={compare} lang={lang} size="sm" className="col-span-2 h-9" />
      </div>

      <Section icon={LandPlot} title={s.accessL}><AccessBars distances={d.distances_km} lang={lang} labels={T.commodite} /></Section>
      <Simulator lot={d} s={s} lang={lang} />

      <section className="grid gap-2.5">
        <h3 className="text-[15px] font-semibold">{s.similar}</h3>
        {d.similaires.length ? d.similaires.map((l) => <LotCard key={l.lot_id} lot={l} lang={lang} compare={compare} onOpen={onLot} />)
          : <p className="text-sm text-muted-foreground">{s.noSimilar}</p>}
      </section>

      {d.statut === 'disponible' && (
        <div className="rounded-2xl border bg-card px-4 py-1"><Fold title={pt(lang).howToFile} icon={FileText} className="py-1"><div className="pb-3"><Depot q={{ lot_id: d.lot_id }} lang={lang} /></div></Fold></div>
      )}
    </div>
  )
}
