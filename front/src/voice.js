// Microphone and playback. Consent is asked once per session; audio is only ever sent to our own service.
const consentKey = 'dalila.voice.consent'
export const hasConsent = () => { try { return sessionStorage.getItem(consentKey) === '1' } catch { return false } }
export const giveConsent = () => { try { sessionStorage.setItem(consentKey, '1') } catch { /* private mode */ } }
const speakKey = 'dalila.voice.speak'
export const getSpeak = () => { try { return sessionStorage.getItem(speakKey) === '1' } catch { return false } }
export const setSpeak = (on) => { try { sessionStorage.setItem(speakKey, on ? '1' : '0') } catch { /* private mode */ } }

export const micSupported = () => typeof navigator !== 'undefined' && !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== 'undefined'

// true once the visitor has spoken and then been quiet for silenceMs, or after maxMs; silence before any speech never ends a turn
export function silenceGate({ silenceMs, maxMs, threshold }, t0) {
  let spoke = false, quietSince = t0
  return (rms, now) => {
    if (rms > threshold) { spoke = true; quietSince = now }
    return (spoke && now - quietSince > silenceMs) || now - t0 > maxMs
  }
}

// onSilence (continuous voice, story 107): called once when the visitor has spoken and then been quiet for silenceMs,
// or after maxMs. ponytail: a fixed loudness threshold; make it adaptive if noisy rooms cut people off.
export async function startRecording({ onSilence, silenceMs = 1200, maxMs = 15000, threshold = 0.02 } = {}) {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
  const rec = new MediaRecorder(stream)
  const chunks = []
  let ctx = null, timer = null
  rec.ondataavailable = (e) => e.data.size && chunks.push(e.data)
  const done = new Promise((resolve) => {
    rec.onstop = () => {
      clearInterval(timer); ctx?.close().catch(() => {})
      stream.getTracks().forEach((tr) => tr.stop()); resolve(new Blob(chunks, { type: rec.mimeType || 'audio/webm' }))
    }
  })
  rec.start()
  if (onSilence && typeof AudioContext !== 'undefined') {
    ctx = new AudioContext()
    const an = ctx.createAnalyser()
    ctx.createMediaStreamSource(stream).connect(an)
    const buf = new Float32Array(an.fftSize)
    const ended = silenceGate({ silenceMs, maxMs, threshold }, Date.now())
    let fired = false
    timer = setInterval(() => {
      an.getFloatTimeDomainData(buf)
      const rms = Math.sqrt(buf.reduce((a, v) => a + v * v, 0) / buf.length)
      if (!fired && ended(rms, Date.now())) { fired = true; onSilence() }
    }, 100)
  }
  return { stop: () => { if (rec.state !== 'inactive') rec.stop(); return done } }
}

let current = null
let finish = null
export function stopPlayback() { if (current) { current.pause(); current = null; finish?.() } }
// resolves when the reading ends or is stopped, so continuous voice listens again only after Dalila has spoken
export function playWavBase64(b64) {
  stopPlayback()
  const bin = atob(b64)
  const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0))
  const url = URL.createObjectURL(new Blob([bytes], { type: 'audio/wav' }))
  const a = new Audio(url)
  current = a
  return new Promise((resolve) => {
    finish = () => { finish = null; URL.revokeObjectURL(url); resolve() }
    a.onended = () => { if (current === a) current = null; finish?.() }
    a.play().catch(() => finish?.())
  })
}
