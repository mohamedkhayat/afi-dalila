import { useEffect, useMemo, useRef, useState } from 'react'
import AfiImg from './AfiImg.jsx'
import { ApiError, askStream, getComparison, promoteur, rate, removeDocument, stt, tts, uploadDocument } from './api.js'
import { clearTab, keep, loadTab, saveTab } from './history.js'
import { t } from './i18n.js'
import { ArrowUp, Check, Close, File, Mic, Pencil, Refresh, Sliders, Speaker, SpeakerOff, Steps, Talk, ThumbDown, ThumbUp } from './icons.jsx'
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

// Five bars that follow the microphone's loudness: the visitor sees they are heard before any text exists.
function Meter({ rec }) {
  const [lv, setLv] = useState(Array(9).fill(0))
  useEffect(() => {
    if (!rec?.level) return
    const id = setInterval(() => { const v = rec.level(); setLv((p) => [...p.slice(1), v]) }, 90)
    return () => clearInterval(id)
  }, [rec])
  return <span className="meter" aria-hidden>{lv.map((v, i) => <i key={i} style={{ transform: `scaleY(${0.18 + v * 0.82})` }} />)}</span>
}
function Elapsed({ since }) {
  const [now, setNow] = useState(Date.now())
  useEffect(() => { const id = setInterval(() => setNow(Date.now()), 500); return () => clearInterval(id) }, [])
  return <span className="elapsed">{clock(now - since)}</span>
}

// The steps Dalila took for this answer (the tools it called), in the visitor's words; never their arguments.
function StepList({ etapes, s }) {
  if (!etapes?.length) return null
  return (
    <details className="steps">
      <summary><Steps size={15} />{s.etapes(etapes.length)}</summary>
      <ol>{etapes.map((e) => <li key={e}><Check size={14} />{s.tool[e] || e}</li>)}</ol>
    </details>
  )
}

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
  useEffect(() => {
    if (!consentOpen) return
    allowBtn.current?.focus()
    const esc = (e) => { if (e.key === 'Escape') setConsentOpen(false) }
    window.addEventListener('keydown', esc)
    return () => window.removeEventListener('keydown', esc)
  }, [consentOpen])

  const ctx = useMemo(() => ({ zones, s, busy: !!busy, send, onZone, onLot }), [zones, s, busy, messages, contexte])
  const lastId = messages.length ? messages[messages.length - 1].id : null
  const mic = micSupported()

  return (
    <div className="convo">
      {messages.length > 0 && (  // outside the scrolling log: always in reach, even in a long conversation
        <div className="log-top"><button type="button" className="ghost small" onClick={newConversation} disabled={busy}><Pencil size={14} />{s.newChat}</button></div>
      )}
      <div className="log" ref={log} role="log" aria-live="polite" aria-relevant="additions">
        {messages.length === 0 && (
          <div className="welcome">
            <AfiImg src="dalila.png" fallback="/mascot.svg" alt="" height="112" className="mascot" />
            <h2>Dalila</h2>
            <p>{s.welcome}</p>
            <ul className="starters">
              {s.ask.map((q) => <li key={q}><button type="button" dir="auto" onClick={() => send(q)}><span>{q}</span><ArrowUp size={16} className="go" /></button></li>)}
            </ul>
          </div>
        )}
        {messages.map((m) => (m.role === 'user' ? (
          <div key={m.id} className="turn user"><p className="bubble" dir="auto">{m.text}</p></div>
        ) : (
          <article key={m.id} className="turn dalila" dir="auto">
            <header className="who"><AfiImg src="dalila-avatar.png" fallback="/mascot.svg" alt="" width="24" height="24" className="avatar" /><b>Dalila</b><StepList etapes={m.etapes} s={s} /></header>
            {m.error ? (
              <div className="softcard" role="alert">
                <p><b>{m.error === 'network' ? s.network : s.unavailable}</b></p>
                {m.text && <p>{m.text}</p>}
                <div className="row-actions start">
                  <button type="button" className="ghost" onClick={() => { setMessages((x) => x.filter((y) => y.id !== m.id)); lastAsk.current && send(lastAsk.current.message, lastAsk.current.extraContexte) }}>{s.retry}</button>
                  {contact?.url && <a className="link" href={contact.url} target="_blank" rel="noreferrer">{s.contact}</a>}
                </div>
              </div>
            ) : (
              <Answer text={m.text} ctx={ctx} live={m.id === lastId} />
            )}
            {!m.error && m.degraded && m.id === lastId && !busy && (
              <div className="next-steps"><button type="button" className="ghost small" onClick={() => send(m.degraded)}><Refresh size={14} />{s.retryFull}</button></div>
            )}
            {m.card?.type === 'comparaison' && <ComparisonCard card={m.card} lang={lang} onLot={onLot} />}
            {m.card?.type === 'raisonnement' && <ReasoningCard card={m.card} lang={lang} onZone={onZone} />}
            {m.card?.type === 'alerte' && <AlertCard card={m.card} lang={lang} />}
            {m.card?.type === 'recommandation' && <RecommendationCard card={m.card} lang={lang} onLot={onLot} onAsk={m.id === lastId ? (q) => send(q) : null} />}
            {m.card?.type === 'regions' && <RegionsCard card={m.card} lang={lang} />}
            {m.card?.type === 'rappel' && <RappelCard card={m.card} lang={lang} />}
            {m.card?.type === 'depot' && <div className="card"><Depot q={{ lot_id: m.card.lot_id }} lang={lang} /></div>}
            {m.id === lastId && !busy && nextSteps(m.card, lang).length > 0 && (
              <div className="next-steps" role="group" aria-label={s.nextLabel}>
                {nextSteps(m.card, lang).map((n) => <button key={n.label} type="button" className="ghost small" onClick={() => doNext(n)}><ArrowUp size={14} className="go-next" />{n.label}</button>)}
              </div>)}
            {m.demande && (
              <button type="button" className="action-card" onClick={() => onOpenDemande?.()}>
                <span className="entity-icon"><File size={18} /></span>
                <span className="entity-body"><b>{s.demandeReady}</b><span className="entity-facts">{m.demande.manque?.length ? s.demandeMissing(m.demande.manque.length) : s.demandeComplete}</span></span>
                <span className="entity-go">{s.demandeOpen}</span>
              </button>
            )}
            {!m.error && m.logId && (
              <div className="rate" role="group" aria-label={s.rateLabel}>
                {[[1, ThumbUp, s.useful], [-1, ThumbDown, s.notUnderstood]].map(([v, Icon, label]) => (
                  <button type="button" key={v} className={m.rated === v ? 'on' : ''} aria-pressed={m.rated === v} title={label} aria-label={label}
                    onClick={() => { setMessages((x) => x.map((y) => (y.id === m.id ? { ...y, rated: v, commenting: !y.commentSent } : y))); rate(m.logId, v > 0).catch(() => {}) }}><Icon size={16} /></button>
                ))}
                {m.commenting && (
                  <form className="rate-comment" onSubmit={(e) => {
                    e.preventDefault()
                    const text = new FormData(e.currentTarget).get('c')?.toString().trim()
                    if (text) rate(m.logId, m.rated > 0, text).catch(() => {})
                    setMessages((x) => x.map((y) => (y.id === m.id ? { ...y, commenting: false, commentSent: !!text } : y)))
                  }}>
                    <input name="c" dir="auto" maxLength={500} placeholder={s.commentPlaceholder} aria-label={s.commentPlaceholder} />
                    <button type="submit" className="ghost small">{s.send}</button>
                  </form>
                )}
                {m.commentSent && <span className="muted thanks">{s.thanks}</span>}
              </div>
            )}
          </article>
        )))}
        {busy && (
          <div className="turn dalila working" role="status">
            <header className="who"><AfiImg src="dalila-avatar.png" fallback="/mascot.svg" alt="" width="24" height="24" className="avatar" /><b>{s.working}</b><Elapsed since={busy} /></header>
            {live.length > 0 && (
              <ol className="live-steps">{live.map((e, i) => (
                <li key={e} className={i === live.length - 1 ? 'now' : 'done'}>{i === live.length - 1 ? <span className="live-dot" aria-hidden /> : <Check size={13} />}{s.tool[e] || e}</li>))}
              </ol>)}
            <span className="scan" aria-hidden />
          </div>
        )}
      </div>

      {voiceNotice && <p className="notice" role="status">{voiceNotice}</p>}

      {doc && (
        <div className="context">
          <File size={14} /><bdi>{doc.nom}</bdi>
          <button type="button" className="icon tiny" onClick={() => { removeDocument().catch(() => {}); setDoc(null) }} aria-label={s.docRemove} title={s.docRemove}><Close size={14} /></button>
        </div>
      )}
      {contextLabel && (
        <div className="context">
          <span className="muted">{s.about}</span><bdi>{contextLabel}</bdi>
          <button type="button" className="icon tiny" onClick={onClearContext} aria-label={s.clearContext} title={s.clearContext}><Close size={14} /></button>
        </div>
      )}

      <form className={`composer${recording ? ' is-rec' : ''}`} onSubmit={(e) => { e.preventDefault(); send() }}>
        {recording ? (
          <div className="recbar" role="status">
            <button type="button" className="icon" onClick={cancelRecording} aria-label={talk ? s.stopTalk : s.recCancel} title={talk ? s.stopTalk : s.recCancel}><Close /></button>
            <span className="rec-dot" aria-hidden /><span className="rec-label">{s.recording}</span>
            <Meter rec={recording} />
            <Elapsed since={recording.started} />
            {!talk && <button type="button" className="send" onClick={finishDictation} aria-label={s.recDone} title={s.recDone}><Check /></button>}
          </div>
        ) : (
          <>
            <textarea ref={field} rows={1} dir="auto" maxLength={500} value={input} disabled={transcribing}
              placeholder={transcribing ? s.transcribing : s.placeholder} aria-label={heard ? s.transcript : s.placeholder}
              onChange={(e) => { setInput(e.target.value); setCountdown(null) }}
              onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() } }} />
            {transcribing && <span className="progress" aria-hidden />}
            {heard && countdown == null && !transcribing && <p className="hint">{s.checkTranscript}</p>}
            {countdown != null && (
              <p className="hint countdown" role="status">{s.autoSend(countdown)}
                <button type="button" className="ghost small" onClick={() => { setCountdown(null); field.current?.focus() }}><Pencil size={14} />{s.edit}</button></p>
            )}
            <div className="toolbar">
              <div className="modes">
                {mic && <button type="button" className={`mode${talk ? ' on' : ''}`} onClick={toggleTalk} aria-pressed={talk} aria-label={s.talk} title={talk ? s.talkOn : s.talk}><Talk size={16} /><span>{s.talkShort}</span></button>}
                <button type="button" className={`mode${speak ? ' on' : ''}`} onClick={toggleSpeak} aria-pressed={speak} aria-label={s.speak} title={speak ? s.speakOn : s.speakOff}>{speak ? <Speaker size={16} /> : <SpeakerOff size={16} />}<span>{s.speakShort}</span></button>
                {mic && <button type="button" className="mode only-icon" onClick={() => setCalibrating(true)} title={s.calibrate} aria-label={s.calibrate}><Sliders size={16} /></button>}
              </div>
              <div className="send-group">
                <input ref={fileRef} type="file" hidden accept=".pdf,.png,.jpg,.jpeg,.webp,.txt,application/pdf,image/*,text/plain" onChange={attach} />
                <button type="button" className="icon" onClick={() => fileRef.current?.click()} disabled={!!busy || uploading} aria-label={s.attach} title={s.attach}><File /></button>
                {mic && <button type="button" className="icon mic" onClick={startDictation} disabled={transcribing || !!busy} aria-label={s.mic} title={s.mic}><Mic /></button>}
                <button type="submit" className="send" disabled={!!busy || !input.trim()} aria-label={s.send} title={s.send}><ArrowUp /></button>
              </div>
            </div>
          </>
        )}
      </form>

      {calibrating && <VoiceCalibration lang={lang} onClose={() => setCalibrating(false)} />}
      {consentOpen && (
        <div className="modal" role="dialog" aria-modal="true" aria-labelledby="consent-t" onClick={(e) => { if (e.target === e.currentTarget) setConsentOpen(false) }}>
          <div className="modal-card">
            <span className="modal-icon"><Mic size={22} /></span>
            <h3 id="consent-t">{s.consentTitle}</h3>
            <p>{s.consentBody}</p>
            <div className="row-actions"><button type="button" className="ghost" onClick={() => setConsentOpen(false)}>{s.notNow}</button><button type="button" ref={allowBtn} className="primary" onClick={allow}>{s.allow}</button></div>
          </div>
        </div>
      )}
    </div>
  )
}
