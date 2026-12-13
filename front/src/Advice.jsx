import { useEffect, useRef, useState } from 'react'
import { demanderRappel, depot, verifierDossier } from './api.js'
import { a, n, reasonText } from './advice.js'
import { Alert, Call, Check, ChevronDown, Close, File, MapIcon, Steps, Users } from './icons.jsx'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Checkbox } from '@/components/ui/checkbox'
import { CardBox, Soft } from '@/components/bits.jsx'
import { TABLE } from './Cards.jsx'
import { cn } from '@/lib/utils'

// The advice cards of DALILA.pptx: lots recommended with their reasons (slides 7, 10), regions compared (slide 5), the call-back to
// an AFI adviser (slide 12), and « comment la déposer » with the dossier check (slides 4, 13). Every figure is a tool's.

const TONE = { autorisee: 'ok', sous_conditions: 'warn', ok: 'ok', partiel: 'warn', inconnu: 'off' }
const ReasonIcon = ({ etat }) => (TONE[etat] === 'ok' ? <Check className="mt-0.5 size-3.5 shrink-0 text-ok" />
  : TONE[etat] === 'warn' ? <Alert className="mt-0.5 size-3.5 shrink-0 text-action-fg" /> : <span className="mx-1 mt-[7px] size-1.5 shrink-0 rounded-full bg-muted-foreground/50" aria-hidden />)
const Small = ({ className, ...p }) => <p className={cn('text-xs text-muted-foreground', className)} {...p} />
const Ok = ({ children }) => <p className="flex items-center gap-1.5 text-sm font-medium text-ok"><Check className="size-4" />{children}</p>

export function RecommendationCard({ card, lang, onLot, onAsk }) {
  const s = a(lang)
  return (
    <CardBox icon={Steps} title={s.reco} aria-label={s.reco} extra={card.secteur && <span className="text-xs text-muted-foreground"><bdi>{s.recoFor(card.secteur)}</bdi></span>}>
      {card.hors_gouvernorat && <Small className="border-b px-3.5 py-2">{s.outside}</Small>}
      <ol className="divide-y">{card.lots.map((l, i) => (
        <li key={l.lot_id} className="grid gap-2.5 px-3.5 py-3">
          <div className="flex items-start gap-3">
            <span className="num grid size-6 shrink-0 place-items-center rounded-full bg-primary text-xs font-bold text-primary-foreground">{i + 1}</span>
            <div className="grid min-w-0 flex-1"><b className="truncate text-sm font-semibold"><bdi>{l.zone}</bdi></b>
              <span className="text-xs text-muted-foreground"><bdi>{l.gouvernorat}</bdi> · {s.lot} {l.numero}{l.sous_zone ? ` · ${l.sous_zone}` : ''}</span></div>
            <span className="grid shrink-0 text-end"><b dir="ltr" className="num text-sm font-semibold">{n(l.surface_m2)} m²</b><span dir="ltr" className="num text-xs text-muted-foreground">{n(l.prix_m2)} DT/m²</span></span>
          </div>
          <ul className="grid gap-1 ps-9 text-[13px]">{l.raisons.map((r, j) => (
            <li key={j} className="flex items-start gap-2"><ReasonIcon etat={r.etat} /><span>{reasonText(r, lang)}</span></li>))}
          </ul>
          <div className="flex flex-wrap gap-1.5 ps-9">
            {onLot && <Button type="button" variant="outline" size="sm" className="h-7 gap-1 px-2.5 text-xs" onClick={() => onLot(l.lot_id)}><MapIcon className="size-3.5" />{s.open}</Button>}
            {onAsk && <Button type="button" variant="outline" size="sm" className="h-7 gap-1 border-action/40 px-2.5 text-xs text-action-fg hover:bg-action-tint hover:text-action-fg" onClick={() => onAsk(s.askText(l.numero, l.zone))}><File className="size-3.5" />{s.ask}</Button>}
          </div>
        </li>))}
      </ol>
      <Small className="border-t px-3.5 py-2">{s.src}</Small>
    </CardBox>
  )
}

export function RegionsCard({ card, lang }) {
  const s = a(lang)
  const allow = card.regions.some((r) => r.zones_autorisant != null)
  return (
    <CardBox icon={Users} title={s.regions} aria-label={s.regions}>
      <div className={TABLE.wrap}><table className={TABLE.table}>
        <thead><tr>{[s.gouv, s.zdrCol, s.lots, s.prixCol, s.biggest, allow && s.allow].filter(Boolean).map((h, i) => <th key={i} scope="col" className={cn(TABLE.head, i === 0 && 'sticky start-0 z-[1]')}>{h}</th>)}</tr></thead>
        <tbody>{card.regions.map((r) => (
          <tr key={r.gouvernorat} className={TABLE.row}>
            <th scope="row" className={cn(TABLE.th, 'font-semibold text-foreground')}><bdi>{r.gouvernorat}</bdi></th>
            <td className={TABLE.td}>{r.zdr ? <span className="inline-flex h-5 items-center rounded-full border border-ok/30 bg-ok-tint px-1.5 text-[11px] font-medium text-ok">{s.yes} · {r.zones_zdr}/{r.zones}</span> : s.no}</td>
            <td className={TABLE.td}>{n(r.lots_disponibles)}</td>
            <td className={TABLE.td}>{r.prix_m2_min == null ? '—' : r.prix_m2_min === r.prix_m2_max ? `${n(r.prix_m2_min)} DT` : `${n(r.prix_m2_min)}–${n(r.prix_m2_max)} DT`}</td>
            <td className={TABLE.td}>{r.plus_grand_lot_m2 ? `${n(r.plus_grand_lot_m2)} m²` : '—'}</td>
            {allow && <td className={TABLE.td}>{r.zones_autorisant ?? '—'}</td>}
          </tr>))}
        </tbody>
      </table></div>
      {card.regions.some((r) => r.zdr) && <Small className="border-t px-3.5 py-2">{s.zdrNote}</Small>}
      <Small className="border-t px-3.5 py-2">{s.srcRegions}</Small>
    </CardBox>
  )
}

const Field = ({ label, children }) => <label className="grid gap-1.5 text-[13px] font-medium"><span>{label}</span>{children}</label>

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
  if (state === 'sent') return <Ok>{s.sent}</Ok>
  return (
    <form className="grid gap-3" onSubmit={send}>
      <Field label={s.resume}><Textarea dir="auto" rows={compact ? 3 : 4} required maxLength={1500} value={text} onChange={(e) => setText(e.target.value)} className="min-h-0 text-sm" /></Field>
      {questions.length > 0 && <div className="text-[13px]"><b className="font-medium">{s.questions}</b><ul className="mt-1 list-disc ps-5 text-muted-foreground">{questions.map((q, i) => <li key={i} dir="auto">{q}</li>)}</ul></div>}
      <Field label={s.contact}><Input required minLength={3} maxLength={120} value={contact} onChange={(e) => setContact(e.target.value)} autoComplete="tel" /></Field>
      <label className="flex items-start gap-2.5 text-[13px] leading-snug">
        <Checkbox checked={consent} onCheckedChange={(v) => { setConsent(!!v); setState(null) }} className="mt-0.5" /><span>{s.consent}</span></label>
      {state === 'consent' && <Soft role="alert">{s.needConsent}</Soft>}
      {state === 'error' && <Soft role="alert">{s.sendError}</Soft>}
      <Button type="submit" disabled={state === 'sending'} className="justify-self-start"><Call />{s.send}</Button>
    </form>
  )
}

export function RappelCard({ card, lang }) {
  const s = a(lang)
  return (
    <CardBox icon={Call} title={s.rappel} aria-label={s.rappel}>
      <div className="grid gap-3 p-3.5">
        <Small>{s.rappelIntro}</Small>
        <RappelForm lang={lang} resume={card.resume} questions={card.questions || []} compact />
      </div>
    </CardBox>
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
  if (err) return <Soft>{s.checkError}</Soft>
  if (!fiche) return <div className="grid gap-2" aria-busy="true"><div className="h-4 w-2/3 animate-pulse rounded bg-muted" /><div className="h-3 w-1/2 animate-pulse rounded bg-muted" /></div>
  const items = check?.pieces || fiche.pieces.map((p) => ({ ...p, etat: p.type === 'paiement' ? 'a_payer' : null }))
  const docs = items.filter((p) => p.etat !== 'a_payer')
  const paid = items.filter((p) => p.etat === 'a_payer')
  const phases = [...new Set(docs.map((p) => p.phase || ''))]
  const nCond = (fiche.conditions || '').match(/^\s*\d+\)/gm)?.length || 0
  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap items-center gap-2">
        {check ? <p className={cn('flex min-w-0 flex-1 items-center gap-1.5 text-sm font-semibold', check.manquants ? 'text-action-fg' : 'text-ok')}>{check.manquants ? <Alert className="size-4" /> : <Check className="size-4" />}{s.summary(check.fournis, check.manquants)}</p>
          : <p className="min-w-0 flex-1 text-sm font-semibold">{s.count(docs.length, paid.length)}</p>}
        <input ref={input} type="file" multiple hidden accept="application/pdf,image/jpeg,image/png,image/webp,text/plain" onChange={(e) => { run(e.target.files); e.target.value = '' }} />
        <Button type="button" size="sm" className="h-8" disabled={busy} onClick={() => input.current?.click()}><File />{busy ? s.checking : s.checkShort}</Button>
      </div>
      <Small>{s.hintShort}</Small>
      {checkErr && <Soft role="alert">{s.checkError}</Soft>}
      {phases.map((ph) => (
        <div key={ph} className="grid gap-1.5">
          {ph && <p className="text-xs font-semibold text-muted-foreground">{ph}</p>}
          <ul className="grid gap-1 text-[13px]">{docs.filter((p) => (p.phase || '') === ph).map((p, i) => (
            <li key={i} className={cn('flex items-start gap-2', p.etat === 'manquant' && 'text-action-fg')}>
              {p.etat === 'fourni' ? <Check className="mt-0.5 size-3.5 shrink-0 text-ok" /> : p.etat === 'manquant' ? <Close className="mt-0.5 size-3.5 shrink-0" /> : <span className="mx-1 mt-[7px] size-1.5 shrink-0 rounded-full bg-muted-foreground/50" aria-hidden />}
              <span>{p.texte}{p.document && <span className="text-muted-foreground"> · {p.document}</span>}</span>
            </li>))}
          </ul>
        </div>))}
      {paid.length > 0 && <p className="rounded-lg bg-muted/60 px-3 py-2 text-[13px]"><b className="font-semibold">{s.a_payer} :</b> {paid.map((p) => p.texte).join(' · ')}</p>}
      {(check?.illisibles?.length > 0 || check?.non_reconnus?.length > 0) && (
        <Small>{[check.illisibles?.length && `${s.unread} : ${check.illisibles.join(', ')}`, check.non_reconnus?.length && `${s.unmatched} : ${check.non_reconnus.join(', ')}`].filter(Boolean).join(' · ')}</Small>)}
      {(fiche.conditions || fiche.etapes || fiche.lieu || fiche.frais) && (
        <details className="group/fiche rounded-lg border">
          <summary className="flex min-h-9 items-center gap-2 px-3 text-[13px] font-medium hover:bg-muted/50">{s.conditionsN(nCond)}<ChevronDown className="ms-auto size-4 text-muted-foreground transition-transform group-open/fiche:rotate-180" /></summary>
          <div className="grid gap-2 border-t px-3 py-2.5">
            {[fiche.conditions, fiche.etapes, fiche.lieu, fiche.frais].filter(Boolean).map((t, i) => <p key={i} className="text-[13px] whitespace-pre-line">{t}</p>)}
            <Small>{fiche.verifie ? s.verbatim : s.unverified}</Small>
          </div>
        </details>)}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[13px]">
        {fiche.lien && <a className="font-medium text-primary underline-offset-4 hover:underline dark:text-accent-foreground" href={fiche.lien} target="_blank" rel="noreferrer">{s.fiche}</a>}
        {!rappel && <button type="button" className="inline-flex items-center gap-1 font-medium text-primary underline-offset-4 hover:underline dark:text-accent-foreground" onClick={() => setRappel(true)}><Call className="size-3.5" />{s.rappelShort}</button>}
      </div>
      {rappel && <RappelForm lang={lang} />}
    </div>
  )
}
