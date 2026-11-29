import { useEffect, useState } from 'react'
import katex from 'katex'
import 'katex/dist/katex.min.css'
import { getLot } from './api.js'
import { STATUS_COLOR } from './MapView.jsx'
import { File, Pin, Plot } from './icons.jsx'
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
  if (failed) return <span className="mention dead">{name}</span>  // an id the service no longer knows is plain text, never a dead button
  return <button type="button" className="mention" onClick={() => ctx.onLot(id)}><Plot size={15} />{name}</button>
}
function ZoneMention({ id, label, ctx }) {
  const z = ctx.zones.find((x) => x.zone_id === id)
  const name = z?.nom || label
  if (!name) return <span>{id}</span>
  return <button type="button" className="mention" onClick={() => ctx.onZone(id)}><Pin size={15} />{name}</button>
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
        return href ? <a key={i} className="mention" href={href} target="_blank" rel="noreferrer"><File size={15} />{p.label || ctx.s.pdf}</a> : null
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
function LotCard({ id, ctx }) {
  const { lot, failed } = useLot(id)
  if (failed || !lot) return null
  return (
    <button type="button" className="entity" onClick={() => ctx.onLot(id)}>
      <span className="entity-icon"><Plot size={18} /></span>
      <span className="entity-body">
        <b>{ctx.s.lot} {lot.numero} · <bdi>{lot.zone}</bdi></b>
        <span className="entity-facts">
          <span className="dot" style={{ background: STATUS_COLOR[lot.statut] }} aria-hidden />{ctx.s.status[lot.statut] || lot.statut}
          {lot.surface_m2 ? <> · {nf.format(lot.surface_m2)} m²</> : null}
          {lot.prix_m2 ? <> · {nf.format(lot.prix_m2)} DT/m²</> : null}
        </span>
      </span>
      <span className="entity-go">{ctx.s.openMap}</span>
    </button>
  )
}
function ZoneCard({ id, ctx }) {
  const z = ctx.zones.find((x) => x.zone_id === id)
  if (!z) return null
  return (
    <button type="button" className="entity" onClick={() => ctx.onZone(id)}>
      <span className="entity-icon"><Pin size={18} /></span>
      <span className="entity-body">
        <b><bdi>{z.nom}</bdi></b>
        <span className="entity-facts">{z.gouvernorat} · {z.lots_disponibles} {ctx.s.lots} {ctx.s.free}</span>
      </span>
      <span className="entity-go">{ctx.s.openMap}</span>
    </button>
  )
}

export default function Answer({ text, ctx, live }) {
  const { blocks, choix } = parseAnswer(text)
  const cards = [...collect(blocks, 'lot').map((p) => ({ k: 'l' + p.value, el: <LotCard id={p.value} ctx={ctx} /> })),
    ...collect(blocks, 'zone').map((p) => ({ k: 'z' + p.value, el: <ZoneCard id={p.value} ctx={ctx} /> }))].slice(0, 3)
  return (
    <>
      <div className="prose">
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
      {cards.length > 0 && <div className="entities">{cards.map((c) => <div key={c.k}>{c.el}</div>)}</div>}
      {choix.length > 0 && (
        <div className="replies" role="group" aria-label={ctx.s.replies}>
          {choix.map((c) => <button key={c} type="button" className="reply" disabled={!live || ctx.busy} onClick={() => ctx.send(c)}>{c}</button>)}
        </div>
      )}
    </>
  )
}
