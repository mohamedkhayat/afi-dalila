import { useEffect, useMemo, useRef, useState } from 'react'
import AfiImg from './AfiImg.jsx'
import { ApiError, ask, getLot, rate, removeDocument, stt, tts, uploadDocument } from './api.js'
import { t } from './i18n.js'
import { parseBlocks, parseInline, parseTags, safeUrl } from './tags.js'
import { getSpeak, giveConsent, hasConsent, micSupported, playWavBase64, setSpeak, startRecording, stopPlayback } from './voice.js'

const reduceMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
// The id in [[LOT:id]] is the database's; the visitor knows the lot by its number in the zone: fetched once per lot.
const lotNames = new Map()
function LotChip({ id, label, onLot, s }) {
  const [name, setName] = useState(label || lotNames.get(id) || null)
  useEffect(() => {
    if (name) return
    let live = true
    getLot(id).then((l) => { const n = `${s.lot} ${l.numero} · ${l.zone}`; lotNames.set(id, n); if (live) setName(n) }).catch(() => {})
    return () => { live = false }
  }, [id])
  return <button className="chip lot" onClick={() => onLot(id)}><span aria-hidden>▢</span>{name || s.lot}</button>
}
let seq = 0
const mid = () => `m${++seq}`

// Cut the text at n characters without cutting inside a [[tag]].
function cut(text, n) {
  if (n >= text.length) return text
  const open = text.lastIndexOf('[[', n)
  const close = text.indexOf(']]', open)
  return open >= 0 && close >= n ? text.slice(0, close + 2) : text.slice(0, n)
}

function Inline({ text, ctx, live }) {
  return parseTags(text).map((p, i) => {
    if (p.type === 'text') return parseInline(p.value).map((r, j) => (r.b ? <strong key={`${i}-${j}`}>{r.t}</strong> : <span key={`${i}-${j}`}>{r.t}</span>))
    if (p.type === 'zone') {
      const z = ctx.zones.find((x) => x.zone_id === p.value)
      const name = z?.nom || p.label
      return name ? <button key={i} className="chip zone" onClick={() => ctx.onZone(p.value)}><span aria-hidden>📍</span>{name}</button> : <span key={i}>{p.value}</span>
    }
    if (p.type === 'lot') return <LotChip key={i} id={p.value} label={p.label} onLot={ctx.onLot} s={ctx.s} />
    if (p.type === 'choix') return <button key={i} className="chip choix" disabled={!live || ctx.busy} onClick={() => ctx.send(p.value)}>{p.value}</button>
    if (p.type === 'pdf') {
      // a study PDF is served by this same service: open it here whatever public address the tool wrote
      const href = /\/etudes\/[0-9a-f]{16}\.pdf$/.test(p.value) ? p.value.slice(p.value.indexOf('/etudes/')) : safeUrl(p.value)
      return href ? <a key={i} className="chip pdf" href={href} target="_blank" rel="noreferrer"><span aria-hidden>📄</span>{p.label || ctx.s.pdf}</a> : null
    }
    return null
  })
}

function Body({ text, ctx, live }) {
  return parseBlocks(text).map((b, i) => {
    if (b.type === 'table') {
      return (
        <div className="tablewrap" key={i}><table>
          {b.head && <thead><tr>{b.head.map((c, j) => <th key={j}><Inline text={c} ctx={ctx} live={live} /></th>)}</tr></thead>}
          <tbody>{b.rows.map((r, j) => <tr key={j}>{r.map((c, k) => <td key={k}><Inline text={c} ctx={ctx} live={live} /></td>)}</tr>)}</tbody>
        </table></div>
      )
    }
    if (b.type === 'ul' || b.type === 'ol') {
      const L = b.type
      return <L key={i}>{b.items.map((it, j) => <li key={j}><Inline text={it} ctx={ctx} live={live} /></li>)}</L>
    }
    return <p key={i}><Inline text={b.text} ctx={ctx} live={live} /></p>
  })
}

// The newest answer is revealed progressively, unless the visitor prefers reduced motion or it holds a table.
function Reveal({ text, ctx, live, onDone }) {
  const instant = reduceMotion() || /\n\s*\|/.test(text)
  const [n, setN] = useState(instant ? text.length : 0)
  useEffect(() => {
    if (n >= text.length) { onDone?.(); return }
    const id = setTimeout(() => setN((v) => v + 4), 16)
    return () => clearTimeout(id)
  }, [n, text])
  return <Body text={cut(text, n)} ctx={ctx} live={live} />
}

export default function ChatWidget({ lang, zones, contexte, onZone, onLot, onAction, outbox, open, onClose, contact }) {
  const s = t(lang)
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [reveal, setReveal] = useState(null)
  const [recording, setRecording] = useState(null)
  const [transcribing, setTranscribing] = useState(false)
  const [consentOpen, setConsentOpen] = useState(false)
  const [voiceNotice, setVoiceNotice] = useState('')
  const [speak, setSpeakState] = useState(getSpeak())
  const [doc, setDoc] = useState(null)
  const [uploading, setUploading] = useState(false)
  const fileRef = useRef(null)
  const [talk, setTalk] = useState(false)   // continuous voice (story 107): listen again after each answer
  const talkRef = useRef(false)
  const speakRef = useRef(speak)
  speakRef.current = speak
  const log = useRef(null)
  const field = useRef(null)
  const lastAsk = useRef(null)

  const scroll = () => requestAnimationFrame(() => log.current?.scrollTo({ top: log.current.scrollHeight, behavior: reduceMotion() ? 'auto' : 'smooth' }))
  useEffect(() => { scroll() }, [messages, busy, reveal])

  async function send(text, extraContexte) {
    const message = (text ?? input).trim().slice(0, 500)
    if (!message || busy) return
    setInput('')
    setVoiceNotice('')
    stopPlayback()
    const history = messages.filter((m) => !m.error).slice(-20).map((m) => ({ role: m.role, content: m.text }))
    lastAsk.current = { message, extraContexte }
    setMessages((m) => [...m, { id: mid(), role: 'user', text: message }])
    setBusy(true)
    let spoken = null
    try {
      const r = await ask({ message, history, lang, contexte: { ...contexte, ...extraContexte } })
      const down = r.source === 'agent_indisponible'
      const id = mid()
      setMessages((m) => [...m, { id, role: 'assistant', text: r.message, source: r.source, logId: r.log_id, error: down ? 'unavailable' : null }])
      if (!down) setReveal(id)
      if (r.action) onAction?.(r.action)
      if (!down) spoken = r.message
    } catch (e) {
      setMessages((m) => [...m, { id: mid(), role: 'assistant', text: '', error: e instanceof ApiError && e.kind === 'network' ? 'network' : 'unavailable' }])
    } finally {
      setBusy(false)
    }
    if (spoken && speakRef.current) await say(spoken)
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
    if (!on) stopPlayback()
  }

  // Continuous voice: listen until silence, transcribe, send, let Dalila read the answer, listen again. The mic button,
  // the reading toggle and this toggle all stay usable; any of them ends the loop cleanly.
  async function listen() {
    if (!talkRef.current) return
    let rec
    try { rec = await startRecording({ onSilence: () => turn(rec) }) } catch { setVoiceNotice(s.voiceDown); stopTalk(); return }
    setRecording(rec); setVoiceNotice(s.listening)
  }
  async function turn(rec) {
    const blob = await rec.stop()
    setRecording(null); setVoiceNotice('')
    if (!talkRef.current) return
    setTranscribing(true)
    let text = ''
    try { text = (await stt(blob)).texte?.trim() || '' } catch { setVoiceNotice(s.voiceDown); setTranscribing(false); stopTalk(); return }
    setTranscribing(false)
    if (text && talkRef.current) await send(text)
    listen()
  }
  function stopTalk() { talkRef.current = false; setTalk(false) }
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

  async function micClick() {
    if (talk) { await toggleTalk(); return }
    if (recording) {
      const blob = await recording.stop()
      setRecording(null)
      setTranscribing(true)
      try {
        const r = await stt(blob)
        setInput(r.texte || '')
        field.current?.focus()
      } catch { setVoiceNotice(s.voiceDown) } finally { setTranscribing(false) }
      return
    }
    if (!hasConsent()) { setConsentOpen(true); return }
    try { setRecording(await startRecording()); setVoiceNotice('') } catch { setVoiceNotice(s.voiceDown) }
  }
  async function allow() {
    const forTalk = consentOpen === 'talk'
    giveConsent(); setConsentOpen(false)
    if (forTalk) { talkRef.current = true; setTalk(true); listen(); return }
    try { setRecording(await startRecording()) } catch { setVoiceNotice(s.voiceDown) }
  }

  const ctx = useMemo(() => ({ zones, s, busy, send, onZone, onLot }), [zones, s, busy, messages, contexte])
  const lastId = messages.length ? messages[messages.length - 1].id : null

  return (
    <section className={`dock ${open ? 'open' : ''}`} aria-label="Dalila" aria-hidden={!open}>
      <header className="dock-head">
        <AfiImg src="dalila-avatar.png" fallback="/mascot.svg" alt="" width="40" height="40" className="avatar" />
        <div><b>Dalila</b><span className="muted">AFI</span></div>
        {micSupported() && <button className={`icon toggle ${talk ? 'on' : ''}`} onClick={toggleTalk} aria-pressed={talk} title={talk ? s.talkOn : s.talk} aria-label={s.talk}>🗣</button>}
        <button className={`icon toggle ${speak ? 'on' : ''}`} onClick={toggleSpeak} aria-pressed={speak} title={speak ? s.speakOn : s.speakOff} aria-label={s.speak}>{speak ? '🔊' : '🔈'}</button>
        <button className="icon" onClick={onClose} aria-label={s.close}>×</button>
      </header>

      <div className="log" ref={log} role="log" aria-live="polite">
        {messages.length === 0 && (
          <div className="empty-chat">
            <AfiImg src="dalila.png" fallback="/mascot.svg" alt="Dalila" height="150" className="mascot" />
            <p>{s.welcome}</p>
            <div className="suggest">{s.ask.map((q) => <button key={q} className="chip choix" onClick={() => send(q)}>{q}</button>)}</div>
          </div>
        )}
        {messages.map((m) => (
          <div key={m.id} className={`msg ${m.role}`} dir="auto">
            {m.error ? (
              <div className="softcard" role="alert">
                <p><b>{m.error === 'network' ? s.network : s.unavailable}</b></p>
                {m.text && <p>{m.text}</p>}
                {contact?.url && <p><a href={contact.url} target="_blank" rel="noreferrer">{s.contact}</a></p>}
                <button className="ghost" onClick={() => { setMessages((x) => x.filter((y) => y.id !== m.id)); lastAsk.current && send(lastAsk.current.message, lastAsk.current.extraContexte) }}>{s.retry}</button>
              </div>
            ) : m.role === 'assistant' && reveal === m.id ? (
              <Reveal text={m.text} ctx={ctx} live={m.id === lastId} onDone={() => setReveal(null)} />
            ) : (
              <Body text={m.text} ctx={ctx} live={m.id === lastId} />
            )}
            {m.role === 'assistant' && !m.error && m.logId && reveal !== m.id && (
              <div className="rate" role="group" aria-label={s.rateLabel}>
                {[[1, '👍', s.useful], [-1, '👎', s.notUnderstood]].map(([v, icon, label]) => (
                  <button key={v} className={m.rated === v ? 'on' : ''} aria-pressed={m.rated === v} title={label} aria-label={label}
                    onClick={() => { setMessages((x) => x.map((y) => (y.id === m.id ? { ...y, rated: v, commenting: !y.commentSent } : y))); rate(m.logId, v > 0).catch(() => {}) }}>{icon}</button>
                ))}
                {m.commenting && (
                  <form className="rate-comment" onSubmit={(e) => {
                    e.preventDefault()
                    const text = new FormData(e.currentTarget).get('c')?.toString().trim()
                    if (text) rate(m.logId, m.rated > 0, text).catch(() => {})
                    setMessages((x) => x.map((y) => (y.id === m.id ? { ...y, commenting: false, commentSent: !!text } : y)))
                  }}>
                    <input name="c" dir="auto" maxLength={500} placeholder={s.commentPlaceholder} aria-label={s.commentPlaceholder} autoFocus />
                    <button type="submit" className="ghost">{s.send}</button>
                  </form>
                )}
                {m.commentSent && <span className="muted thanks">{s.thanks}</span>}
              </div>
            )}
          </div>
        ))}
        {busy && <div className="msg assistant typing" aria-label={s.thinking}><i /><i /><i /></div>}
      </div>

      {voiceNotice && <p className="notice" role="status">{voiceNotice}</p>}
      {transcribing && <p className="notice" role="status">…</p>}

      {doc && (
        <p className="notice doc-chip" role="status">📎 {doc.nom}
          <button type="button" className="icon" aria-label={s.docRemove} title={s.docRemove} onClick={() => { removeDocument().catch(() => {}); setDoc(null) }}>×</button></p>
      )}
      <form className="composer" onSubmit={(e) => { e.preventDefault(); send() }}>
        <input ref={fileRef} type="file" hidden accept=".pdf,.png,.jpg,.jpeg,.webp,.txt,application/pdf,image/*,text/plain" onChange={attach} />
        <button type="button" className="icon" aria-label={s.attach} title={s.attach} disabled={busy || uploading} onClick={() => fileRef.current?.click()}>{uploading ? '…' : '📎'}</button>
        {micSupported() && (
          <button type="button" className={`icon mic ${recording ? 'rec' : ''}`} onClick={micClick} aria-pressed={!!recording} aria-label={recording ? s.micStop : s.mic} title={recording ? s.micStop : s.mic}>{recording ? '■' : '🎙'}</button>
        )}
        <textarea ref={field} rows={1} dir="auto" maxLength={500} value={input} placeholder={s.placeholder} aria-label={input ? s.transcript : s.placeholder}
          onChange={(e) => setInput(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() } }} />
        <button type="submit" className="send" disabled={busy || !input.trim()} aria-label={s.send}>➤</button>
      </form>

      {consentOpen && (
        <div className="modal" role="dialog" aria-modal="true" aria-labelledby="consent-t">
          <div className="modal-card">
            <h3 id="consent-t">{s.consentTitle}</h3>
            <p>{s.consentBody}</p>
            <div className="row-actions"><button className="ghost" onClick={() => setConsentOpen(false)}>{s.notNow}</button><button className="primary" onClick={allow}>{s.allow}</button></div>
          </div>
        </div>
      )}
    </section>
  )
}
