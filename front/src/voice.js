// Microphone and playback. Consent is asked once per session; audio is only ever sent to our own service.
const consentKey = 'dalila.voice.consent'
export const hasConsent = () => { try { return sessionStorage.getItem(consentKey) === '1' } catch { return false } }
export const giveConsent = () => { try { sessionStorage.setItem(consentKey, '1') } catch { /* private mode */ } }
const speakKey = 'dalila.voice.speak'
export const getSpeak = () => { try { return sessionStorage.getItem(speakKey) === '1' } catch { return false } }
export const setSpeak = (on) => { try { sessionStorage.setItem(speakKey, on ? '1' : '0') } catch { /* private mode */ } }

export const micSupported = () => typeof navigator !== 'undefined' && !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== 'undefined'

export async function startRecording() {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
  const rec = new MediaRecorder(stream)
  const chunks = []
  rec.ondataavailable = (e) => e.data.size && chunks.push(e.data)
  const done = new Promise((resolve) => {
    rec.onstop = () => { stream.getTracks().forEach((tr) => tr.stop()); resolve(new Blob(chunks, { type: rec.mimeType || 'audio/webm' })) }
  })
  rec.start()
  return { stop: () => { if (rec.state !== 'inactive') rec.stop(); return done } }
}

let current = null
export function stopPlayback() { if (current) { current.pause(); current = null } }
export function playWavBase64(b64) {
  stopPlayback()
  const bin = atob(b64)
  const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0))
  const url = URL.createObjectURL(new Blob([bytes], { type: 'audio/wav' }))
  current = new Audio(url)
  current.onended = () => URL.revokeObjectURL(url)
  return current.play().catch(() => {})
}
