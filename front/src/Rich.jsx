import { useEffect, useState } from 'react'
import katex from 'katex'
import 'katex/dist/katex.min.css'
import { getLot } from './api.js'
import { File, Pin, Plot } from './icons.jsx'
import { LotStatus } from '@/components/bits.jsx'

const MENTION = 'inline-flex items-baseline gap-1 rounded-sm font-medium text-primary underline decoration-primary/35 decoration-1 underline-offset-[3px] transition-colors hover:decoration-primary dark:text-accent-foreground [&>svg]:size-3.5 [&>svg]:shrink-0 [&>svg]:translate-y-[2px]'
import { parseAnswer, safeHref } from './markdown.js'

const nf = new Intl.NumberFormat('fr-FR')

// KaTeX escapes what it reads and, with trust off, never emits a link or a style it was not asked for: its HTML is the
// only markup injected anywhere in the widget. A formula it cannot read is shown as its source, never as an error box.
function Formula({ v, display }) {
  let html = null
  try { html = katex.renderToString(v, { displayMode: !!display, throwOnError: false, trust: false, strict: 'ignore', maxSize: 20, maxExpand: 200, output: 'htmlAndMathml' }) } catch { /* shown as source below */ }
  const Tag = display ? 'div' : 'span'
  return html ? <Tag className={display ? 'math math-block' : 'math'} dir="ltr" dangerouslySetInnerHTML={{ __html: html }} /> : <code dir="ltr">{v}</code>
}

// The id in [[LOT:id]] is the database's; the visitor knows the lot by its number and zone: fetched once per lot.
const lots = new Map()
export function useLot(id) {
  const [lot, setLot] = useState(lots.get(id) || null)
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    if (lot) return
    let live = true
    getLot(id).then((l) => { lots.set(id, l); if (live) setLot(l) }).catch(() => live && setFailed(true))
    return () => { live = false }
  }, [id])
  return { lot, failed }
}

function LotMention({ id, label, ctx }) {
  const { lot, failed } = useLot(id)
  const name = lot ? `${ctx.s.lot} ${lot.numero} · ${lot.zone}` : label || `${ctx.s.lot} ${id}`
  if (failed) return <span>{name}</span>  // an id the service no longer knows is plain text, never a dead button
  return <button type="button" data-mention className={MENTION} onClick={() => ctx.onLot(id)}><Plot />{name}</button>
}
function ZoneMention({ id, label, ctx }) {
  const z = ctx.zones.find((x) => x.zone_id === id)
  const name = z?.nom || label
  if (!name) return <span>{id}</span>
  return <button type="button" data-mention className={MENTION} onClick={() => ctx.onZone(id)}><Pin />{name}</button>
}

export function Inline({ parts, ctx }) {
  return parts.map((p, i) => {
    switch (p.t) {
      case 'text': return <span key={i}>{p.v}</span>
      case 'b': return <strong key={i}><Inline parts={p.children} ctx={ctx} /></strong>
      case 'i': return <em key={i}><Inline parts={p.children} ctx={ctx} /></em>
      case 'code': return <code key={i} dir="ltr">{p.v}</code>
      case 'link': return <a key={i} href={p.href} target="_blank" rel="noreferrer">{p.v}</a>
      case 'math': return <Formula key={i} v={p.v} display={p.display} />
      case 'zone': return <ZoneMention key={i} id={p.value} label={p.label} ctx={ctx} />
      case 'lot': return <LotMention key={i} id={p.value} label={p.label} ctx={ctx} />
      case 'pdf': {
        // a study PDF is served by this same service: open it here whatever public address the tool wrote
        const href = /\/etudes\/[0-9a-f]{16}\.pdf$/.test(p.value) ? p.value.slice(p.value.indexOf('/etudes/')) : safeHref(p.value)
        return href ? <a key={i} data-mention className={MENTION} href={href} target="_blank" rel="noreferrer"><File />{p.label || ctx.s.pdf}</a> : null
      }
      default: return null
    }
  })
}

function collect(blocks, type) {
  const out = []
  const walk = (parts) => parts?.forEach((p) => { if (p.t === type && !out.some((x) => x.value === p.value)) out.push(p); walk(p.children) })
  for (const b of blocks) {
    walk(b.inline); b.items?.forEach(walk); b.rows?.forEach((r) => r.forEach(walk)); b.head?.forEach(walk)
  }
  return out
}

// A lot Dalila names gets a card with the database's own figures and a way to the map.
function Entity({ icon: Icon, title, facts, go, onClick }) {
  return (
    <button type="button" onClick={onClick}
      className="group flex w-full items-center gap-3 rounded-xl border bg-card p-2.5 text-start shadow-xs transition-colors hover:border-primary/50 hover:bg-accent/50">
      <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-accent text-primary dark:text-accent-foreground"><Icon className="size-[18px]" /></span>
      <span className="grid min-w-0 flex-1 gap-0.5"><b className="truncate text-sm font-semibold">{title}</b><span className="flex flex-wrap items-center gap-x-1.5 text-xs text-muted-foreground">{facts}</span></span>
      <span className="shrink-0 text-xs font-semibold text-primary group-hover:underline dark:text-accent-foreground">{go}</span>
    </button>
  )
}
function LotCard({ id, ctx }) {
  const { lot, failed } = useLot(id)
  if (failed || !lot) return null
  return <Entity icon={Plot} onClick={() => ctx.onLot(id)} go={ctx.s.openMap} title={<>{ctx.s.lot} {lot.numero} · <bdi>{lot.zone}</bdi></>}
    facts={<><LotStatus statut={lot.statut} label={ctx.s.status[lot.statut] || lot.statut} className="text-xs" />
      {lot.surface_m2 ? <span dir="ltr" className="num">· {nf.format(lot.surface_m2)} m²</span> : null}
      {lot.prix_m2 ? <span dir="ltr" className="num">· {nf.format(lot.prix_m2)} DT/m²</span> : null}</>} />
}
function ZoneCard({ id, ctx }) {
  const z = ctx.zones.find((x) => x.zone_id === id)
  if (!z) return null
  return <Entity icon={Pin} onClick={() => ctx.onZone(id)} go={ctx.s.openMap} title={<bdi>{z.nom}</bdi>}
    facts={<>{z.gouvernorat} · <span className="num">{z.lots_disponibles}</span> {ctx.s.lots} {ctx.s.free}</>} />
}

export default function Answer({ text, ctx, live }) {
  const { blocks, choix } = parseAnswer(text)
  const cards = [...collect(blocks, 'lot').map((p) => ({ k: 'l' + p.value, el: <LotCard id={p.value} ctx={ctx} /> })),
    ...collect(blocks, 'zone').map((p) => ({ k: 'z' + p.value, el: <ZoneCard id={p.value} ctx={ctx} /> }))].slice(0, 3)
  return (
    <>
      <div className="answer">
        {blocks.map((b, i) => {
          if (b.type === 'heading') { const H = b.level <= 2 ? 'h3' : 'h4'; return <H key={i}><Inline parts={b.inline} ctx={ctx} /></H> }
          if (b.type === 'math') return <Formula key={i} v={b.v} display />
          if (b.type === 'table') {
            const cls = (k) => (b.numeric[k] ? 'num' : undefined)
            return (
              <div className="tablewrap" key={i} tabIndex={0}><table>
                {b.head && <thead><tr>{b.head.map((c, k) => <th key={k} className={cls(k)}><Inline parts={c} ctx={ctx} /></th>)}</tr></thead>}
                <tbody>{b.rows.map((r, j) => <tr key={j}>{r.map((c, k) => <td key={k} className={cls(k)}><Inline parts={c} ctx={ctx} /></td>)}</tr>)}</tbody>
              </table></div>
            )
          }
          if (b.type === 'ul' || b.type === 'ol') { const L = b.type; return <L key={i}>{b.items.map((it, j) => <li key={j}><Inline parts={it} ctx={ctx} /></li>)}</L> }
          return <p key={i}><Inline parts={b.inline} ctx={ctx} /></p>
        })}
      </div>
      {cards.length > 0 && <div className="grid gap-2">{cards.map((c) => <div key={c.k}>{c.el}</div>)}</div>}
      {choix.length > 0 && (
        <div className="flex flex-wrap gap-1.5" role="group" aria-label={ctx.s.replies}>
          {choix.map((c) => <button key={c} type="button" dir="auto" disabled={!live || ctx.busy} onClick={() => ctx.send(c)} className="min-h-9 rounded-full border border-primary/40 bg-card px-3.5 py-1.5 text-sm font-medium text-primary transition-colors hover:bg-accent disabled:opacity-50 dark:text-accent-foreground">{c}</button>)}
        </div>
      )}
    </>
  )
}
