import { useEffect, useState } from 'react'
import { calibration } from './api.js'
import { Check, Close, Mic } from './icons.jsx'
import { giveConsent, hasConsent, startRecording } from './voice.js'

// Voice calibration: the visitor reads one known sentence per language they will speak; the service measures how its engines hear
// this voice and adjusts the routing for the session (a Tunisian's French is heard less surely than a native's). Only numbers are
// kept, never the audio or the words.
const L = {
  fr: { title: 'Calibrer ma voix', intro: 'Choisissez les langues que vous allez parler, puis lisez une phrase dans chacune (environ 20 secondes). Dalila s\'adapte à votre voix pour cette visite ; l\'audio n\'est pas conservé.',
    read: 'Lire', reading: 'Je vous écoute…', heard: 'Reconnu :', done: 'Terminé', reset: 'Recommencer', fail: 'Lecture impossible, réessayez.', ok: (n) => `Voix calibrée pour ${n} langue(s).`,
    names: { tn: 'Tunisien', fr: 'Français', ar: 'Arabe standard', en: 'English', de: 'Deutsch', tr: 'Türkçe' } },
  en: { title: 'Calibrate my voice', intro: 'Choose the languages you will speak, then read one sentence in each (about 20 seconds). Dalila adapts to your voice for this visit; audio is not kept.',
    read: 'Read', reading: 'Listening…', heard: 'Recognised:', done: 'Done', reset: 'Start over', fail: 'Could not read it, try again.', ok: (n) => `Voice calibrated for ${n} language(s).`,
    names: { tn: 'Tunisian', fr: 'Français', ar: 'Standard Arabic', en: 'English', de: 'Deutsch', tr: 'Türkçe' } },
  ar: { title: 'معايرة صوتي', intro: 'اختر اللغات التي ستتحدث بها ثم اقرأ جملة واحدة بكل لغة (حوالي 20 ثانية). تتأقلم دليلة مع صوتك خلال هذه الزيارة، ولا يُحفظ التسجيل.',
    read: 'اقرأ', reading: 'أستمع إليك…', heard: 'تم التعرف على:', done: 'تم', reset: 'إعادة', fail: 'تعذرت القراءة، أعد المحاولة.', ok: (n) => `تمت معايرة الصوت لـ ${n} لغة.`,
    names: { tn: 'تونسي', fr: 'Français', ar: 'العربية الفصحى', en: 'English', de: 'Deutsch', tr: 'Türkçe' } },
}

// Writing direction and language tag of each sentence to read (« tn » is Tunisian Arabic).
const SCRIPT = { tn: { dir: 'rtl', lang: 'ar-TN' }, ar: { dir: 'rtl', lang: 'ar' } }

export default function VoiceCalibration({ lang, onClose }) {
  const s = L[lang] || L.fr
  const [phrases, setPhrases] = useState(null)
  const [chosen, setChosen] = useState(() => new Set(['tn', lang === 'ar' ? 'ar' : lang === 'en' ? 'en' : 'fr']))
  const [done, setDone] = useState({})        // lang -> recognised text
  const [active, setActive] = useState(null)  // lang being read
  const [err, setErr] = useState('')
  useEffect(() => { calibration.status().then((r) => setPhrases(r.phrases)).catch(() => setErr(s.fail)) }, [])

  async function read(code) {
    if (active) return
    if (!hasConsent()) giveConsent()  // opening this dialog and pressing « Lire » is the visitor's consent for the mic
    setErr(''); setActive(code)
    try {
      let rec
      const stopped = new Promise((resolve) => { startRecording({ onSilence: () => resolve(), maxMs: 9000 }).then((r) => { rec = r }).catch(() => resolve()) })
      await stopped
      const blob = await rec.stop()
      const r = await calibration.add(code, blob)
      setDone((d) => ({ ...d, [code]: r.reconnu || '…' }))
    } catch { setErr(s.fail) } finally { setActive(null) }
  }
  const toggle = (code) => setChosen((c) => { const n = new Set(c); n.has(code) ? n.delete(code) : n.add(code); return n })
  const count = Object.keys(done).length

  return (
    <div className="modal" role="dialog" aria-modal="true" aria-labelledby="cal-t">
      <div className="modal-card calib">
        <header className="row-actions spread"><h3 id="cal-t">{s.title}</h3>
          <button type="button" className="icon" onClick={onClose} aria-label={s.done}><Close size={16} /></button></header>
        <p className="muted">{s.intro}</p>
        <div className="chips">
          {Object.keys(s.names).map((code) => (
            <button type="button" key={code} className={`chip${chosen.has(code) ? ' on' : ''}`} aria-pressed={chosen.has(code)} onClick={() => toggle(code)}>{s.names[code]}</button>
          ))}
        </div>
        {phrases && [...chosen].map((code) => (
          <div key={code} className="calib-row">
            <p className="calib-phrase"><b>{s.names[code]}</b><bdi dir={SCRIPT[code]?.dir || 'ltr'} lang={SCRIPT[code]?.lang || code}>{phrases[code]}</bdi></p>
            <button type="button" className={active === code ? 'primary rec' : 'ghost'} onClick={() => read(code)} disabled={!!active && active !== code}>
              {done[code] ? <Check size={14} /> : <Mic size={14} />} {active === code ? s.reading : s.read}</button>
            {done[code] && <p className="muted small">{s.heard} <bdi>{done[code]}</bdi></p>}
          </div>
        ))}
        {err && <p className="softcard" role="alert">{err}</p>}
        <div className="row-actions">
          {count > 0 && <span className="muted">{s.ok(count)}</span>}
          <button type="button" className="ghost" onClick={() => { calibration.reset().catch(() => {}); setDone({}) }}>{s.reset}</button>
          <button type="button" className="primary" onClick={onClose}>{s.done}</button>
        </div>
      </div>
    </div>
  )
}
