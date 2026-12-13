import { useEffect, useMemo, useRef, useState } from 'react'
import AfiImg from './AfiImg.jsx'
import { ApiError, askStream, getComparison, promoteur, rate, removeDocument, stt, tts, uploadDocument } from './api.js'
import { clearTab, keep, loadTab, saveTab } from './history.js'
import { t } from './i18n.js'
import { ArrowUp, ArrowUpRight, Check, ChevronDown, Close, File, LoaderCircle, Mic, Paperclip, Pencil, Pin, Refresh, Sliders, Sparkles, Speaker, SpeakerOff, Steps, Talk, ThumbDown, ThumbUp } from './icons.jsx'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { CardBox, Soft } from '@/components/bits.jsx'
import { cn } from '@/lib/utils'
import Answer from './Rich.jsx'
import VoiceCalibration from './VoiceCalibration.jsx'
import { ComparisonCard, ReasoningCard } from './Cards.jsx'
import { AlertCard } from './Alerts.jsx'
import { Depot, RappelCard, RecommendationCard, RegionsCard } from './Advice.jsx'
import { nextSteps } from './nextsteps.js'
import { getSpeak, giveConsent, hasConsent, micSupported, playWavBase64, setSpeak, startRecording, stopPlayback } from './voice.js'

const reduceMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
let seq = 0
const mid = () => `m${++seq}`
const clock = (ms) => { const s = Math.max(0, Math.floor(ms / 1000)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}` }
const AUTO_SEND_S = 3

// Nine bars that follow the microphone's loudness: the visitor sees they are heard before any text exists.
function Meter({ rec }) {
  const [lv, setLv] = useState(Array(9).fill(0))
  useEffect(() => {
    if (!rec?.level) return
    const id = setInterval(() => { const v = rec.level(); setLv((p) => [...p.slice(1), v]) }, 90)
    return () => clearInterval(id)
  }, [rec])
  return <span className="meter flex h-7 flex-1 items-center justify-center gap-1" aria-hidden>{lv.map((v, i) => <i key={i} style={{ transform: `scaleY(${0.18 + v * 0.82})` }} />)}</span>
}
function Elapsed({ since }) {
  const [now, setNow] = useState(Date.now())
  useEffect(() => { const id = setInterval(() => setNow(Date.now()), 500); return () => clearInterval(id) }, [])
  return <span className="num text-xs text-muted-foreground">{clock(now - since)}</span>
}

// The steps Dalila took for this answer (the tools it called), in the visitor's words; never their arguments.
function StepList({ etapes, s }) {
  if (!etapes?.length) return null
  return (
    <details className="group/steps ms-auto open:ms-8 open:basis-full">
      <summary className="inline-flex h-6 items-center gap-1.5 rounded-full border px-2.5 text-xs text-muted-foreground transition-colors select-none hover:border-primary hover:text-primary dark:hover:text-accent-foreground">
        <Steps className="size-3.5" />{s.etapes(etapes.length)}<ChevronDown className="size-3 transition-transform group-open/steps:rotate-180" /></summary>
      <ol className="mt-2 grid gap-1.5 rounded-lg bg-muted/70 px-3 py-2.5 text-[13px] text-foreground">
        {etapes.map((e) => <li key={e} className="flex items-center gap-2"><Check className="size-3.5 shrink-0 text-ok" />{s.tool[e] || e}</li>)}
      </ol>
    </details>
  )
}

const Avatar = () => <AfiImg src="dalila-avatar.png" fallback="/mascot.svg" alt="" width="24" height="24" className="size-6 shrink-0 rounded-full bg-white object-cover ring-1 ring-border" />
const IconBtn = ({ className, ...p }) => <Button type="button" variant="ghost" size="icon" className={cn('size-9 rounded-full text-muted-foreground hover:text-foreground pointer-coarse:size-11', className)} {...p} />

export default function ChatWidget({ lang, zones, contexte, contextLabel, onClearContext, onZone, onLot, onAction, onOpenDemande, outbox, contact, onAnswer, active, me }) {
  const s = t(lang)
  // the conversation survives a reload (this tab), and follows a signed-in promoteur to another device (the server)
  const [messages, setMessages] = useState(() => loadTab().map((m) => ({ ...m, id: mid() })))
  const restoredFor = useRef(null)
  useEffect(() => {
    if (!me || restoredFor.current === me) return
    restoredFor.current = me
    promoteur.conversation().then((r) => {
      setMessages((cur) => (cur.length >= (r.messages?.length || 0) ? cur : r.messages.map((m) => ({ ...m, id: mid() }))))
    }).catch(() => {})
  }, [me])
  useEffect(() => {
    saveTab(messages)
    if (!me) return undefined
    const id = setTimeout(() => promoteur.saveConversation(keep(messages)).catch(() => {}), 800)
    return () => clearTimeout(id)
  }, [messages, me])
  // a next step the service answers itself (no model): the comparison of the proposed lots, the documents for a lot
  async function doNext(n) {
    if (n.kind === 'send') { send(n.text); return }
    if (n.kind === 'depot') { setMessages((m) => [...m, { id: mid(), role: 'assistant', text: s.localDepot, card: { type: 'depot', lot_id: n.lot_id } }]); return }
    try {
      const d = await getComparison(n.lots)
      setMessages((m) => [...m, { id: mid(), role: 'assistant', text: s.localCompare, card: { type: 'comparaison', ...d } }])
      onAction?.({ type: 'comparaison', ...d })  // its lots numbered on the map too
    } catch { setVoiceNotice(s.unavailable) }
  }
  function newConversation() {
    stopPlayback()
    setMessages([]); setInput(''); setHeard(false); setCountdown(null); clearTab()
    if (me) promoteur.deleteConversation().catch(() => {})
  }
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(null)              // the time the question left, while Dalila works
  const [live, setLive] = useState([])               // the steps Dalila has taken so far on the current question (tool names)
  const [recording, setRecording] = useState(null)
  const [transcribing, setTranscribing] = useState(false)
  const [heard, setHeard] = useState(false)          // the field holds recognised text the visitor has not checked yet
  const [countdown, setCountdown] = useState(null)   // continuous voice: seconds before the recognised text is sent
  const [consentOpen, setConsentOpen] = useState(false)
  const [voiceNotice, setVoiceNotice] = useState('')
  const [speak, setSpeakState] = useState(getSpeak())
  const [talk, setTalk] = useState(false)            // continuous voice (story 107): listen again after each answer
  const [calibrating, setCalibrating] = useState(false)  // the voice calibration dialog
  const [doc, setDoc] = useState(null)               // the visitor's attached document (name only; the text stays on the server)
  const [uploading, setUploading] = useState(false)
  const fileRef = useRef(null)
  const talkRef = useRef(false)
  const speakRef = useRef(speak)
  speakRef.current = speak
  const log = useRef(null)
  const field = useRef(null)
  const allowBtn = useRef(null)
  const lastAsk = useRef(null)
  const inputRef = useRef(input)
  inputRef.current = input

  const scroll = () => requestAnimationFrame(() => log.current?.scrollTo({ top: log.current.scrollHeight, behavior: reduceMotion() ? 'auto' : 'smooth' }))
  useEffect(() => { scroll() }, [messages, busy])
  useEffect(() => { if (active) scroll() }, [active])
  // recognised text lands in the field with the caret at its end, ready to be corrected (the field is enabled again only now)
  useEffect(() => {
    const f = field.current
    if (heard && !transcribing && countdown == null && f) { f.focus(); f.setSelectionRange(f.value.length, f.value.length) }
  }, [heard, transcribing])
  // the field grows with what is written (up to six lines), so a dictated paragraph can be read before it is sent
  useEffect(() => { const f = field.current; if (f) { f.style.height = 'auto'; f.style.height = `${Math.min(f.scrollHeight, 160)}px` } }, [input])

  async function send(text, extraContexte) {
    const message = (text ?? inputRef.current).trim().slice(0, 500)
    if (!message || busy) return
    setInput(''); setHeard(false); setCountdown(null); setVoiceNotice('')
    stopPlayback()
    const history = messages.filter((m) => !m.error).slice(-20).map((m) => ({ role: m.role, content: m.text }))
    lastAsk.current = { message, extraContexte }
    setMessages((m) => [...m, { id: mid(), role: 'user', text: message }])
    setBusy(Date.now())
    let spoken = null
    try {
      setLive([])
      const r = await askStream({ message, history, lang, contexte: { ...contexte, ...extraContexte } }, (e) => setLive((x) => (x.includes(e) ? x : [...x, e])))
      const down = r.source === 'agent_indisponible'
      const demande = r.action?.type === 'demande' ? r.action : null
      const card = ['comparaison', 'raisonnement', 'alerte', 'recommandation', 'regions', 'rappel'].includes(r.action?.type) ? r.action : null
      setMessages((m) => [...m, { id: mid(), role: 'assistant', text: r.message, logId: r.log_id, etapes: r.etapes || [], demande, card, error: down ? 'unavailable' : null,
        degraded: r.source === 'mode_degrade' ? message : undefined }])  // simplified answer: the question is kept for « réessayer »
      if (r.action) onAction?.(r.action)
      onAnswer?.()
      if (!down) spoken = r.message
    } catch (e) {
      setMessages((m) => [...m, { id: mid(), role: 'assistant', text: '', error: e instanceof ApiError && e.kind === 'network' ? 'network' : 'unavailable' }])
    } finally {
      setBusy(null)
    }
    if (spoken && speakRef.current) await say(spoken)
    if (talkRef.current) listen()
  }

  // questions sent from the map ("ask Dalila about this lot")
  useEffect(() => { if (outbox) send(outbox.text, outbox.contexte) }, [outbox?.key])

  async function say(text) {
    try {
      const r = await tts(text, lang)
      if (r.avis) setVoiceNotice(`${s.notice}: ${r.avis}`)
      await playWavBase64(r.audio_wav_base64)
    } catch { setVoiceNotice(s.voiceDown) }
  }
  function toggleSpeak() {
    const on = !speak
    setSpeakState(on); setSpeak(on)
    if (!on) return stopPlayback()
    // turning it on reads the last answer right away; otherwise nothing happens until the next answer and the button looks dead
    const last = [...messages].reverse().find((m) => m.role === 'assistant' && m.text && !m.error)
    if (last && !busy) say(last.text)
  }

  // Continuous voice: listen until silence, transcribe, show the text for a few seconds (the visitor can still edit it, as the
  // consent promises), send, let Dalila read the answer, listen again. Any control ends the loop cleanly.
  async function listen() {
    if (!talkRef.current) return
    let rec
    try { rec = await startRecording({ onSilence: () => turn(rec) }) } catch { setVoiceNotice(s.voiceDown); stopTalk(); return }
    setRecording(rec)
  }
  async function turn(rec) {
    const blob = await rec.stop()
    setRecording(null)
    if (!talkRef.current) return
    setTranscribing(true)
    let text = ''
    try { text = (await stt(blob)).texte?.trim() || '' } catch { setVoiceNotice(s.voiceDown); setTranscribing(false); stopTalk(); return }
    setTranscribing(false)
    if (!text || !talkRef.current) { listen(); return }
    setInput(text); setHeard(true); setCountdown(AUTO_SEND_S)
  }
  useEffect(() => {
    if (countdown == null) return
    if (countdown <= 0) { setCountdown(null); send(); return }
    const id = setTimeout(() => setCountdown((n) => (n == null ? null : n - 1)), 1000)
    return () => clearTimeout(id)
  }, [countdown])
  function stopTalk() { talkRef.current = false; setTalk(false); setCountdown(null) }
  async function toggleTalk() {
    if (talk) { stopTalk(); stopPlayback(); if (recording) { await recording.stop(); setRecording(null) } setVoiceNotice(''); return }
    if (!hasConsent()) { setConsentOpen('talk'); return }
    talkRef.current = true; setTalk(true); listen()
  }

  // Grid « analyse intelligente d'un document »: the visitor attaches a business plan, a scan or a photo; Dalila reads it and
  // matches the project to lots, zones and démarches. The text stays on the server for this session only.
  async function attach(e) {
    const f = e.target.files?.[0]
    e.target.value = ''
    if (!f) return
    setUploading(true); setVoiceNotice('')
    try {
      const r = await uploadDocument(f)
      setDoc(r)
      send(s.docAsk(r.nom))
    } catch (err) {
      setVoiceNotice(err?.status === 413 ? s.docTooBig : s.docError)
    } finally { setUploading(false) }
  }

  async function startDictation() {
    if (!hasConsent()) { setConsentOpen(true); return }
    try { setRecording(await startRecording()); setVoiceNotice('') } catch { setVoiceNotice(s.voiceDown) }
  }
  async function finishDictation() {
    const blob = await recording.stop()
    setRecording(null)
    setTranscribing(true)
    try {
      const r = await stt(blob)
      const txt = (r.texte || '').trim()
      if (txt) { setInput((v) => (v.trim() ? `${v.trim()} ${txt}` : txt)); setHeard(true); setVoiceNotice('') } else setVoiceNotice(s.notHeard)  // nothing understood: say so, never a silent empty field
    } catch { setVoiceNotice(s.voiceDown) } finally { setTranscribing(false) }
  }
  async function cancelRecording() {
    if (talk) { await toggleTalk(); return }
    await recording?.stop()   // the audio is dropped here: never sent
    setRecording(null)
  }
  async function allow() {
    const forTalk = consentOpen === 'talk'
    giveConsent(); setConsentOpen(false)
    if (forTalk) { talkRef.current = true; setTalk(true); listen(); return }
    try { setRecording(await startRecording()) } catch { setVoiceNotice(s.voiceDown) }
  }

  const ctx = useMemo(() => ({ zones, s, busy: !!busy, send, onZone, onLot }), [zones, s, busy, messages, contexte])
  const lastId = messages.length ? messages[messages.length - 1].id : null
  const mic = micSupported()

  return (
    <div className="relative flex min-h-0 flex-1 flex-col">
      {messages.length > 0 && (  // outside the scrolling log: always in reach, even in a long conversation
        <div className="flex shrink-0 justify-end px-3 pt-2">
          <Button type="button" variant="ghost" size="sm" className="h-7 gap-1.5 px-2 text-xs text-muted-foreground" onClick={newConversation} disabled={!!busy}><Pencil className="size-3.5" />{s.newChat}</Button>
        </div>
      )}
      <div className="flex min-h-0 flex-1 flex-col gap-6 overflow-y-auto overscroll-contain px-4 pt-4 pb-4 sm:px-5" ref={log} role="log" aria-live="polite" aria-relevant="additions">
        {messages.length === 0 && (
          <div className="my-auto grid justify-items-start gap-2 py-2">
            <AfiImg src="dalila.png" fallback="/mascot.svg" alt="" height="112" className="mb-1 h-24 w-auto sm:h-28" />
            <h2 className="text-2xl font-semibold tracking-tight text-primary dark:text-foreground">Dalila</h2>
            <p className="mb-3 max-w-[44ch] text-muted-foreground">{s.welcome}</p>
            <ul className="grid w-full gap-2">
              {s.ask.map((q) => (
                <li key={q}><button type="button" dir="auto" onClick={() => send(q)}
                  className="group flex min-h-12 w-full items-center gap-3 rounded-xl border bg-card px-3.5 py-2.5 text-start text-[14.5px] shadow-xs transition-colors hover:border-primary/60 hover:bg-accent/60">
                  <Sparkles className="size-4 shrink-0 text-cyan" aria-hidden /><span className="flex-1">{q}</span>
                  <ArrowUpRight className="flip size-4 shrink-0 text-muted-foreground transition-colors group-hover:text-primary" aria-hidden /></button></li>))}
            </ul>
          </div>
        )}
        {messages.map((m) => (m.role === 'user' ? (
          <div key={m.id} className="flex animate-rise justify-end"><p className="max-w-[85%] rounded-2xl rounded-ee-md bg-primary px-3.5 py-2 whitespace-pre-wrap text-primary-foreground [overflow-wrap:anywhere]" dir="auto">{m.text}</p></div>
        ) : (
          <article key={m.id} className="grid animate-rise gap-2.5" dir="auto">
            <header className="flex min-h-6 flex-wrap items-center gap-2 text-[13px] text-muted-foreground"><Avatar /><b className="font-semibold text-foreground">Dalila</b><StepList etapes={m.etapes} s={s} /></header>
            {m.error ? (
              <Soft role="alert">
                <p className="font-semibold">{m.error === 'network' ? s.network : s.unavailable}</p>
                {m.text && <p>{m.text}</p>}
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <Button type="button" size="sm" variant="outline" className="h-8 gap-1.5" onClick={() => { setMessages((x) => x.filter((y) => y.id !== m.id)); lastAsk.current && send(lastAsk.current.message, lastAsk.current.extraContexte) }}><Refresh className="size-3.5" />{s.retry}</Button>
                  {contact?.url && <Button asChild size="sm" variant="link" className="h-8 px-1"><a href={contact.url} target="_blank" rel="noreferrer">{s.contact}</a></Button>}
                </div>
              </Soft>
            ) : (
              <Answer text={m.text} ctx={ctx} live={m.id === lastId} />
            )}
            {!m.error && m.degraded && m.id === lastId && !busy && (
              <div className="flex flex-wrap gap-2"><Button type="button" variant="outline" size="sm" className="h-8 gap-1.5 rounded-full" onClick={() => send(m.degraded)}><Refresh className="size-3.5" />{s.retryFull}</Button></div>
            )}
            {m.card?.type === 'comparaison' && <ComparisonCard card={m.card} lang={lang} onLot={onLot} />}
            {m.card?.type === 'raisonnement' && <ReasoningCard card={m.card} lang={lang} onZone={onZone} />}
            {m.card?.type === 'alerte' && <AlertCard card={m.card} lang={lang} />}
            {m.card?.type === 'recommandation' && <RecommendationCard card={m.card} lang={lang} onLot={onLot} onAsk={m.id === lastId ? (q) => send(q) : null} />}
            {m.card?.type === 'regions' && <RegionsCard card={m.card} lang={lang} />}
            {m.card?.type === 'rappel' && <RappelCard card={m.card} lang={lang} />}
            {m.card?.type === 'depot' && <CardBox className="p-3.5"><Depot q={{ lot_id: m.card.lot_id }} lang={lang} /></CardBox>}
            {m.id === lastId && !busy && nextSteps(m.card, lang).length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-0.5" role="group" aria-label={s.nextLabel}>
                {nextSteps(m.card, lang).map((n) => (
                  <Button key={n.label} type="button" variant="outline" size="sm" className="h-8 gap-1.5 rounded-full border-primary/25 font-normal" onClick={() => doNext(n)}>
                    <ArrowUpRight className="flip size-3.5 text-primary dark:text-accent-foreground" />{n.label}</Button>))}
              </div>)}
            {m.demande && (
              <button type="button" onClick={() => onOpenDemande?.()}
                className="flex w-full animate-rise items-center gap-3 rounded-xl border border-action/35 bg-action-tint p-3 text-start transition-colors hover:border-action">
                <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-card text-action-fg ring-1 ring-action/25"><File className="size-[18px]" /></span>
                <span className="grid min-w-0 flex-1"><b className="text-sm font-semibold">{s.demandeReady}</b><span className="text-xs text-muted-foreground">{m.demande.manque?.length ? s.demandeMissing(m.demande.manque.length) : s.demandeComplete}</span></span>
                <span className="shrink-0 text-xs font-semibold text-action-fg">{s.demandeOpen}</span>
              </button>
            )}
            {!m.error && m.logId && (
              <div className="flex flex-wrap items-center gap-1" role="group" aria-label={s.rateLabel}>
                {[[1, ThumbUp, s.useful], [-1, ThumbDown, s.notUnderstood]].map(([v, Icon, label]) => (
                  <IconBtn key={v} className={cn('size-8', m.rated === v && 'bg-accent text-primary dark:text-accent-foreground')} aria-pressed={m.rated === v} title={label} aria-label={label}
                    onClick={() => { setMessages((x) => x.map((y) => (y.id === m.id ? { ...y, rated: v, commenting: !y.commentSent } : y))); rate(m.logId, v > 0).catch(() => {}) }}><Icon className="size-4" /></IconBtn>
                ))}
                {m.commenting && (
                  <form className="flex min-w-0 flex-1 basis-56 items-center gap-1.5" onSubmit={(e) => {
                    e.preventDefault()
                    const text = new FormData(e.currentTarget).get('c')?.toString().trim()
                    if (text) rate(m.logId, m.rated > 0, text).catch(() => {})
                    setMessages((x) => x.map((y) => (y.id === m.id ? { ...y, commenting: false, commentSent: !!text } : y)))
                  }}>
                    <Input name="c" dir="auto" maxLength={500} placeholder={s.commentPlaceholder} aria-label={s.commentPlaceholder} className="h-8 text-sm" />
                    <Button type="submit" variant="outline" size="sm" className="h-8">{s.send}</Button>
                  </form>
                )}
                {m.commentSent && <span className="ms-1 text-xs text-muted-foreground">{s.thanks}</span>}
              </div>
            )}
          </article>
        )))}
        {busy && (
          <div className="grid animate-rise gap-2.5" role="status">
            <header className="flex items-center gap-2 text-[13px]"><Avatar /><b className="font-semibold">{s.working}</b><Elapsed since={busy} /></header>
            {live.length > 0 && (
              <ol className="ms-8 grid gap-1.5 text-[13px] text-muted-foreground">{live.map((e, i) => (
                <li key={e} className={cn('flex items-center gap-2', i === live.length - 1 && 'font-medium text-foreground')}>
                  {i === live.length - 1 ? <span className="mx-[3px] size-2 shrink-0 animate-blink rounded-full bg-cyan" aria-hidden /> : <Check className="size-3.5 shrink-0 text-ok" />}{s.tool[e] || e}</li>))}
              </ol>)}
            <span className="scan ms-8" aria-hidden />
          </div>
        )}
      </div>

      {voiceNotice && <p className="mx-4 mb-2 rounded-md bg-muted px-3 py-1.5 text-xs text-muted-foreground" role="status">{voiceNotice}</p>}

      {(doc || contextLabel) && (
        <div className="flex flex-wrap gap-1.5 px-3 pb-2">
          {doc && (
            <span className="inline-flex max-w-full items-center gap-1.5 rounded-full border bg-muted/60 py-0.5 ps-2.5 pe-0.5 text-xs">
              <File className="size-3.5 shrink-0 text-primary dark:text-accent-foreground" /><bdi className="truncate">{doc.nom}</bdi>
              <IconBtn className="size-6" onClick={() => { removeDocument().catch(() => {}); setDoc(null) }} aria-label={s.docRemove} title={s.docRemove}><Close className="size-3.5" /></IconBtn>
            </span>
          )}
          {contextLabel && (
            <span className="inline-flex max-w-full items-center gap-1.5 rounded-full border bg-muted/60 py-0.5 ps-2.5 pe-0.5 text-xs">
              <Pin className="size-3.5 shrink-0 text-action-fg" /><span className="text-muted-foreground">{s.about}</span><bdi className="truncate font-medium">{contextLabel}</bdi>
              <IconBtn className="size-6" onClick={onClearContext} aria-label={s.clearContext} title={s.clearContext}><Close className="size-3.5" /></IconBtn>
            </span>
          )}
        </div>
      )}

      <form onSubmit={(e) => { e.preventDefault(); send() }}
        className={cn('@container mx-3 mb-3 shrink-0 rounded-2xl border bg-card shadow-xs transition-[border-color,box-shadow] focus-within:border-ring/60 focus-within:ring-[3px] focus-within:ring-ring/20 max-sm:mb-[max(0.75rem,env(safe-area-inset-bottom))]',
          recording && 'border-rec/50 focus-within:border-rec/60 focus-within:ring-rec/15')}>
        {recording ? (
          <div className="flex min-h-14 items-center gap-2.5 px-2" role="status">
            <IconBtn onClick={cancelRecording} aria-label={talk ? s.stopTalk : s.recCancel} title={talk ? s.stopTalk : s.recCancel}><Close className="size-5" /></IconBtn>
            <span className="size-2.5 shrink-0 animate-blink rounded-full bg-rec" aria-hidden /><span className="text-sm font-semibold whitespace-nowrap">{s.recording}</span>
            <Meter rec={recording} />
            <Elapsed since={recording.started} />
            {!talk && <Button type="button" size="icon" className="size-10 rounded-full" onClick={finishDictation} aria-label={s.recDone} title={s.recDone}><Check className="size-5" /></Button>}
          </div>
        ) : (
          <>
            <div className="relative">
              <textarea ref={field} rows={1} dir="auto" maxLength={500} value={input} disabled={transcribing}
                placeholder={transcribing ? s.transcribing : s.placeholder} aria-label={heard ? s.transcript : s.placeholder}
                className="block max-h-40 min-h-12 w-full resize-none bg-transparent px-3.5 pt-3 pb-1 text-[15px] outline-none placeholder:text-muted-foreground disabled:opacity-60"
                onChange={(e) => { setInput(e.target.value); setCountdown(null) }}
                onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() } }} />
              {transcribing && <span className="scan absolute inset-x-3.5 bottom-0 !w-auto" aria-hidden />}
            </div>
            {heard && countdown == null && !transcribing && <p className="px-3.5 pt-1 text-xs text-muted-foreground">{s.checkTranscript}</p>}
            {countdown != null && (
              <p className="flex items-center gap-2 px-3.5 pt-1 text-xs font-medium" role="status">{s.autoSend(countdown)}
                <Button type="button" variant="ghost" size="sm" className="h-7 gap-1 px-2 text-xs" onClick={() => { setCountdown(null); field.current?.focus() }}><Pencil className="size-3.5" />{s.edit}</Button></p>
            )}
            <div className="flex items-center justify-between gap-2 px-2 pt-1 pb-2">
              <div className="flex min-w-0 items-center gap-1">
                {mic && <ModeBtn on={talk} onClick={toggleTalk} label={s.talk} title={talk ? s.talkOn : s.talk} icon={<Talk />}>{s.talkShort}</ModeBtn>}
                <ModeBtn on={speak} onClick={toggleSpeak} label={s.speak} title={speak ? s.speakOn : s.speakOff} icon={speak ? <Speaker /> : <SpeakerOff />}>{s.speakShort}</ModeBtn>
                {mic && <IconBtn className="size-8" onClick={() => setCalibrating(true)} title={s.calibrate} aria-label={s.calibrate}><Sliders className="size-4" /></IconBtn>}
              </div>
              <div className="flex shrink-0 items-center gap-0.5">
                <input ref={fileRef} type="file" hidden accept=".pdf,.png,.jpg,.jpeg,.webp,.txt,application/pdf,image/*,text/plain" onChange={attach} />
                <IconBtn onClick={() => fileRef.current?.click()} disabled={!!busy || uploading} aria-label={s.attach} title={s.attach}>{uploading ? <LoaderCircle className="size-5 animate-spin" /> : <Paperclip className="size-5" />}</IconBtn>
                {mic && <IconBtn className="text-primary dark:text-accent-foreground" onClick={startDictation} disabled={transcribing || !!busy} aria-label={s.mic} title={s.mic}><Mic className="size-5" /></IconBtn>}
                <Button type="submit" size="icon" className="ms-1 size-10 rounded-full pointer-coarse:size-11 disabled:bg-muted disabled:text-muted-foreground disabled:opacity-100" disabled={!!busy || !input.trim()} aria-label={s.send} title={s.send}><ArrowUp className="size-5" /></Button>
              </div>
            </div>
          </>
        )}
      </form>

      {calibrating && <VoiceCalibration lang={lang} onClose={() => setCalibrating(false)} />}
      <Dialog open={!!consentOpen} onOpenChange={(o) => { if (!o) setConsentOpen(false) }}>
        <DialogContent className="max-w-sm" onOpenAutoFocus={(e) => { e.preventDefault(); allowBtn.current?.focus() }}>
          <DialogHeader className="items-start text-start">
            <span className="mb-1 grid size-11 place-items-center rounded-full bg-accent text-primary dark:text-accent-foreground"><Mic className="size-5" /></span>
            <DialogTitle>{s.consentTitle}</DialogTitle>
            <DialogDescription>{s.consentBody}</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => setConsentOpen(false)}>{s.notNow}</Button>
            <Button type="button" ref={allowBtn} onClick={allow}>{s.allow}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}

// A labelled toggle in the composer (Converser, Lecture): its name hides under 384 px of composer width, kept for screen readers.
function ModeBtn({ on, label, title, icon, children, ...rest }) {
  return (
    <Button type="button" variant="ghost" size="sm" aria-pressed={on} aria-label={label} title={title}
      className={cn('h-8 gap-1.5 rounded-full px-2.5 text-xs font-medium text-muted-foreground pointer-coarse:h-11 [&_svg]:size-4', on && 'bg-accent text-primary hover:bg-accent dark:text-accent-foreground')} {...rest}>
      {icon}<span className="@max-sm:sr-only">{children}</span>
    </Button>
  )
}
