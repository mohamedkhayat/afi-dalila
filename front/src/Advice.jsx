import { useEffect, useRef, useState } from 'react'
import { demanderRappel, depot, verifierDossier } from './api.js'
import { a, n, reasonText } from './advice.js'
import { Alert, Check, Close, File, MapIcon, Phone, Plot, Steps, Users } from './icons.jsx'

// The advice cards of DALILA.pptx: lots recommended with their reasons (slides 7, 10), regions compared (slide 5), the call-back to
// an AFI adviser (slide 12), and « comment la déposer » with the dossier check (slides 4, 13). Every figure is a tool's.

const TONE = { autorisee: 'ok', sous_conditions: 'warn', ok: 'ok', partiel: 'warn', inconnu: 'off' }
const ReasonIcon = ({ etat }) => (TONE[etat] === 'ok' ? <Check size={14} /> : TONE[etat] === 'warn' ? <Alert size={14} /> : <span className="dot-off" aria-hidden />)

export function RecommendationCard({ card, lang, onLot, onAsk }) {
  const s = a(lang)
  return (
    <section className="card reco" aria-label={s.reco}>
      <header className="card-head"><Steps size={16} className="row-icon" /><b>{s.reco}</b>{card.secteur && <span className="muted small"><bdi>{s.recoFor(card.secteur)}</bdi></span>}</header>
      {card.hors_gouvernorat && <p className="muted small">{s.outside}</p>}
      <ol className="reco-list">{card.lots.map((l, i) => (
        <li key={l.lot_id}>
          <div className="reco-head">
            <span className="reco-rank">{i + 1}</span>
            <div className="reco-title"><b><bdi>{l.zone}</bdi></b><span className="muted small"><bdi>{l.gouvernorat}</bdi> · {s.lot} {l.numero}{l.sous_zone ? ` · ${l.sous_zone}` : ''}</span></div>
            <span className="reco-figures"><b>{n(l.surface_m2)} m²</b><span className="muted small">{n(l.prix_m2)} DT/m²</span></span>
          </div>
          <ul className="reasons">{l.raisons.map((r, j) => (
            <li key={j} className={`r-${TONE[r.etat] || 'off'}`}><ReasonIcon etat={r.etat} /><span>{reasonText(r, lang)}</span></li>))}
          </ul>
          <div className="row-actions start">
            {onLot && <button type="button" className="ghost small" onClick={() => onLot(l.lot_id)}><MapIcon size={14} />{s.open}</button>}
            {onAsk && <button type="button" className="ghost small" onClick={() => onAsk(s.askText(l.numero, l.zone))}><File size={14} />{s.ask}</button>}
          </div>
        </li>))}
      </ol>
      <p className="muted small card-src">{s.src}</p>
    </section>
  )
}

export function RegionsCard({ card, lang }) {
  const s = a(lang)
  const allow = card.regions.some((r) => r.zones_autorisant != null)
  return (
    <section className="card compare regions" aria-label={s.regions}>
      <header className="card-head"><Users size={16} className="row-icon" /><b>{s.regions}</b></header>
      <div className="table-scroll"><table>
        <thead><tr><th scope="col">{s.gouv}</th><th scope="col">{s.zdrCol}</th><th scope="col">{s.lots}</th><th scope="col">{s.prixCol}</th><th scope="col">{s.biggest}</th>{allow && <th scope="col">{s.allow}</th>}</tr></thead>
        <tbody>{card.regions.map((r) => (
          <tr key={r.gouvernorat}>
            <th scope="row"><bdi>{r.gouvernorat}</bdi></th>
            <td>{r.zdr ? <span className="tag good">{s.yes} · {r.zones_zdr}/{r.zones}</span> : s.no}</td>
            <td>{n(r.lots_disponibles)}</td>
            <td>{r.prix_m2_min == null ? '—' : r.prix_m2_min === r.prix_m2_max ? `${n(r.prix_m2_min)} DT` : `${n(r.prix_m2_min)}–${n(r.prix_m2_max)} DT`}</td>
            <td>{r.plus_grand_lot_m2 ? `${n(r.plus_grand_lot_m2)} m²` : '—'}</td>
            {allow && <td>{r.zones_autorisant ?? '—'}</td>}
          </tr>))}
        </tbody>
      </table></div>
      {card.regions.some((r) => r.zdr) && <p className="muted small">{s.zdrNote}</p>}
      <p className="muted small card-src">{s.srcRegions}</p>
    </section>
  )
}

// the visitor reads Dalila's summary, may correct it, says how to reach them, consents, and sends it: Dalila never sends it
export function RappelForm({ lang, resume = '', questions = [], compact = false }) {
  const s = a(lang)
  const [text, setText] = useState(resume)
  const [contact, setContact] = useState('')
  const [consent, setConsent] = useState(false)
  const [state, setState] = useState(null)  // null | sending | sent | consent | error
  const send = (e) => {
    e.preventDefault()
    if (!consent) { setState('consent'); return }
    setState('sending')
    demanderRappel({ resume: text.trim(), contact: contact.trim(), consentement: true, questions }).then(() => setState('sent')).catch(() => setState('error'))
  }
  if (state === 'sent') return <p className="ok sent-line"><Check size={16} />{s.sent}</p>
  return (
    <form className={`rappel-form${compact ? ' compact' : ''}`} onSubmit={send}>
      <label><span>{s.resume}</span><textarea dir="auto" rows={compact ? 3 : 4} required maxLength={1500} value={text} onChange={(e) => setText(e.target.value)} /></label>
      {questions.length > 0 && <div className="small"><b>{s.questions}</b><ul>{questions.map((q, i) => <li key={i} dir="auto">{q}</li>)}</ul></div>}
      <label><span>{s.contact}</span><input required minLength={3} maxLength={120} value={contact} onChange={(e) => setContact(e.target.value)} autoComplete="tel" /></label>
      <label className="consent"><input type="checkbox" checked={consent} onChange={(e) => { setConsent(e.target.checked); setState(null) }} /><span>{s.consent}</span></label>
      {state === 'consent' && <p className="softcard small" role="alert">{s.needConsent}</p>}
      {state === 'error' && <p className="softcard small" role="alert">{s.sendError}</p>}
      <button type="submit" className="primary" disabled={state === 'sending'}><Phone size={16} />{s.send}</button>
    </form>
  )
}

export function RappelCard({ card, lang }) {
  const s = a(lang)
  return (
    <section className="card rappel" aria-label={s.rappel}>
      <header className="card-head"><Phone size={16} className="row-icon" /><b>{s.rappel}</b></header>
      <p className="muted small">{s.rappelIntro}</p>
      <RappelForm lang={lang} resume={card.resume} questions={card.questions || []} compact />
    </section>
  )
}

// « Comment la déposer »: AFI's acquisition fiche for the lot's case, verbatim, its pièces as a checklist the dossier check fills in
export function Depot({ q, lang }) {
  const s = a(lang)
  const [fiche, setFiche] = useState(null)
  const [err, setErr] = useState(false)
  const [check, setCheck] = useState(null)
  const [busy, setBusy] = useState(false)
  const [checkErr, setCheckErr] = useState(false)
  const [rappel, setRappel] = useState(false)
  const input = useRef(null)
  useEffect(() => { setFiche(null); setCheck(null); depot(q).then(setFiche).catch(() => setErr(true)) }, [q.zone_id, q.lot_id, q.variante])
  const run = (files) => {
    if (!files?.length) return
    setBusy(true); setCheckErr(false)
    verifierDossier(q, [...files].slice(0, 6)).then(setCheck).catch(() => setCheckErr(true)).finally(() => setBusy(false))
  }
  if (err) return <p className="softcard small">{s.checkError}</p>
  if (!fiche) return <p className="muted small">…</p>
  const items = check?.pieces || fiche.pieces.map((p) => ({ ...p, etat: p.type === 'paiement' ? 'a_payer' : null }))
  const docs = items.filter((p) => p.etat !== 'a_payer')
  const paid = items.filter((p) => p.etat === 'a_payer')
  const phases = [...new Set(docs.map((p) => p.phase || ''))]
  const nCond = (fiche.conditions || '').match(/^\s*\d+\)/gm)?.length || 0
  return (
    <div className="depot">
      <div className="depot-top">
        {check ? <p className={check.manquants ? 'accent-line' : 'ok'}>{check.manquants ? <Alert size={15} /> : <Check size={15} />}{s.summary(check.fournis, check.manquants)}</p>
          : <p className="depot-count">{s.count(docs.length, paid.length)}</p>}
        <input ref={input} type="file" multiple hidden accept="application/pdf,image/jpeg,image/png,image/webp,text/plain" onChange={(e) => { run(e.target.files); e.target.value = '' }} />
        <button type="button" className="primary small" disabled={busy} onClick={() => input.current?.click()}><File size={15} />{busy ? s.checking : s.checkShort}</button>
      </div>
      <p className="muted small depot-hint">{s.hintShort}</p>
      {checkErr && <p className="softcard small" role="alert">{s.checkError}</p>}
      {phases.map((ph) => (
        <div key={ph} className="phase">
          {ph && <p className="phase-name">{ph}</p>}
          <ul className="checklist">{docs.filter((p) => (p.phase || '') === ph).map((p, i) => (
            <li key={i} className={p.etat || ''}>
              {p.etat === 'fourni' ? <Check size={14} /> : p.etat === 'manquant' ? <Close size={14} /> : <span className="dot-off" aria-hidden />}
              <span>{p.texte}{p.document && <span className="muted"> · {p.document}</span>}</span>
            </li>))}
          </ul>
        </div>))}
      {paid.length > 0 && <p className="pay-line"><b>{s.a_payer} :</b> {paid.map((p) => p.texte).join(' · ')}</p>}
      {(check?.illisibles?.length > 0 || check?.non_reconnus?.length > 0) && (
        <p className="muted small">{[check.illisibles?.length && `${s.unread} : ${check.illisibles.join(', ')}`, check.non_reconnus?.length && `${s.unmatched} : ${check.non_reconnus.join(', ')}`].filter(Boolean).join(' · ')}</p>)}
      {(fiche.conditions || fiche.etapes || fiche.lieu || fiche.frais) && (
        <details className="fiche-more">
          <summary>{s.conditionsN(nCond)}</summary>
          {[fiche.conditions, fiche.etapes, fiche.lieu, fiche.frais].filter(Boolean).map((t, i) => <p key={i} className="fiche-text">{t}</p>)}
          <p className="muted small">{fiche.verifie ? s.verbatim : s.unverified}</p>
        </details>)}
      <div className="depot-foot">
        {fiche.lien && <a className="link" href={fiche.lien} target="_blank" rel="noreferrer">{s.fiche}</a>}
        {!rappel && <button type="button" className="link" onClick={() => setRappel(true)}><Phone size={14} />{s.rappelShort}</button>}
      </div>
      {rappel && <RappelForm lang={lang} />}
    </div>
  )
}
