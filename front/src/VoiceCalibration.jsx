import { useEffect, useState } from 'react'
import { calibration } from './api.js'
import { Check, Mic } from './icons.jsx'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Soft } from '@/components/bits.jsx'
import { cn } from '@/lib/utils'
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
    <Dialog open onOpenChange={(o) => { if (!o) onClose() }}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-md">
        <DialogHeader className="text-start">
          <DialogTitle>{s.title}</DialogTitle>
          <DialogDescription>{s.intro}</DialogDescription>
        </DialogHeader>
        <div className="flex flex-wrap gap-2">
          {Object.keys(s.names).map((code) => (
            <Button type="button" key={code} variant="outline" aria-pressed={chosen.has(code)} onClick={() => toggle(code)}
              className={cn('h-11 rounded-full px-4', chosen.has(code) && 'border-primary bg-primary text-primary-foreground hover:bg-primary/90 hover:text-primary-foreground')}>{s.names[code]}</Button>
          ))}
        </div>
        {phrases && (
          <ul className="grid gap-2">{[...chosen].map((code) => (
            <li key={code} className="grid gap-2 rounded-xl border bg-muted/30 p-3">
              <p className="grid gap-1 text-sm"><b className="text-xs font-semibold text-muted-foreground">{s.names[code]}</b>
                <bdi dir={SCRIPT[code]?.dir || 'ltr'} lang={SCRIPT[code]?.lang || code} className="text-[15px] leading-relaxed">{phrases[code]}</bdi></p>
              <div className="flex flex-wrap items-center gap-2">
                <Button type="button" size="sm" variant={active === code ? 'default' : 'outline'} onClick={() => read(code)} disabled={!!active && active !== code}
                  className={cn(active === code && 'bg-rec hover:bg-rec/90')}>
                  {done[code] ? <Check /> : <Mic />} {active === code ? s.reading : s.read}</Button>
                {done[code] && <p className="min-w-0 text-xs text-muted-foreground">{s.heard} <bdi className="text-foreground">{done[code]}</bdi></p>}
              </div>
            </li>
          ))}</ul>
        )}
        {err && <Soft role="alert">{err}</Soft>}
        <DialogFooter className="items-center gap-2 sm:justify-between">
          {count > 0 ? <span className="text-sm font-medium text-ok">{s.ok(count)}</span> : <span />}
          <div className="flex gap-2">
            <Button type="button" variant="ghost" onClick={() => { calibration.reset().catch(() => {}); setDone({}) }}>{s.reset}</Button>
            <Button type="button" onClick={onClose}>{s.done}</Button>
          </div>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
