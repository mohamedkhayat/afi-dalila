// The overview's activity: visitors' questions per day (the not-understood share in orange), the languages they wrote in, and how
// they rated the answers. From the learning store's own log, anonymised.
import { useEffect, useState } from 'react'
import { ThumbsDown, ThumbsUp } from 'lucide-react'
import { agent } from '../api.js'
import { LANG_NAMES } from '../agentData.js'

const COLORS = ['bg-primary', 'bg-cyan', 'bg-action', 'bg-lot-free', 'bg-lot-reserved', 'bg-muted-foreground/60']

export default function Activity() {
  const [d, setD] = useState(null)
  useEffect(() => { agent.activity().then(setD).catch(() => setD(false)) }, [])
  if (d === false) return null
  if (!d) return <div className="h-56 animate-pulse rounded-xl bg-muted" />
  const max = Math.max(1, ...d.jours.map((j) => j.questions))
  const t = d.total
  const rated = (t.up || 0) + (t.down || 0)
  const langTotal = d.langues.reduce((a, l) => a + l.n, 0) || 1
  return (
    <section className="grid gap-5 rounded-xl border bg-card p-5 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
      <div className="grid gap-3">
        <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
          <h2 className="text-[15px] font-semibold">Activité des visiteurs</h2>
          <span className="text-[13px] text-muted-foreground"><b className="num text-foreground">{t.q}</b> questions · <b className="num text-foreground">{t.s}</b> conversations · <b className="num text-action-fg">{t.nc}</b> non comprises</span>
        </div>
        {d.jours.length ? (
          <div className="flex h-36 items-end gap-1.5" role="img" aria-label="Questions par jour">
            {d.jours.map((j) => (
              <div key={j.jour} className="group relative flex h-full min-w-0 flex-1 flex-col justify-end" title={`${j.jour} · ${j.questions} questions, ${j.non_comprises} non comprises`}>
                <div className="flex w-full flex-col overflow-hidden rounded-t-md" style={{ height: `${Math.max(4, (100 * j.questions) / max)}%` }}>
                  <div className="bg-action/80" style={{ height: `${(100 * j.non_comprises) / Math.max(1, j.questions)}%` }} />
                  <div className="flex-1 bg-primary/85 transition-colors group-hover:bg-primary" />
                </div>
                <span className="num mt-1 truncate text-center text-[10px] text-muted-foreground">{j.jour.slice(8, 10)}/{j.jour.slice(5, 7)}</span>
              </div>))}
          </div>
        ) : <p className="py-10 text-center text-sm text-muted-foreground">Aucune question pour le moment.</p>}
        <p className="flex gap-4 text-[13px] text-muted-foreground"><span className="flex items-center gap-1.5"><i className="size-2.5 rounded-sm bg-primary" />comprises</span><span className="flex items-center gap-1.5"><i className="size-2.5 rounded-sm bg-action" />non comprises</span></p>
      </div>
      <div className="grid content-start gap-5">
        <div className="grid gap-2">
          <h3 className="text-[13px] font-semibold text-muted-foreground">Langues</h3>
          <div className="flex h-3 overflow-hidden rounded-full bg-muted">{d.langues.map((l, i) => <span key={l.lang || i} className={COLORS[i % COLORS.length]} style={{ width: `${(100 * l.n) / langTotal}%` }} />)}</div>
          <ul className="flex flex-wrap gap-x-3 gap-y-1 text-[13px]">{d.langues.map((l, i) => <li key={l.lang || i} className="flex items-center gap-1.5"><i className={`size-2.5 rounded-sm ${COLORS[i % COLORS.length]}`} />{LANG_NAMES[l.lang] || l.lang || '?'} <b className="num">{l.n}</b></li>)}</ul>
        </div>
        <div className="grid gap-2">
          <h3 className="text-[13px] font-semibold text-muted-foreground">Avis des visiteurs</h3>
          {rated ? (<>
            <div className="flex h-3 overflow-hidden rounded-full bg-muted"><span className="bg-ok" style={{ width: `${(100 * t.up) / rated}%` }} /><span className="bg-action" style={{ width: `${(100 * t.down) / rated}%` }} /></div>
            <p className="flex gap-4 text-sm"><span className="flex items-center gap-1.5 text-ok"><ThumbsUp className="size-4" /><b className="num">{t.up}</b> utiles</span><span className="flex items-center gap-1.5 text-action-fg"><ThumbsDown className="size-4" /><b className="num">{t.down}</b> pas utiles</span>
              <span className="ms-auto text-[13px] text-muted-foreground">{Math.round((100 * t.up) / rated)} % satisfaits</span></p>
          </>) : <p className="text-sm text-muted-foreground">Aucun avis pour le moment.</p>}
        </div>
      </div>
    </section>
  )
}
