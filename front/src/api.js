// Thin client for the Dalila service. Every failure is typed so the UI can show a designed state, never a raw error.
export class ApiError extends Error {
  constructor(kind, status = 0, body = null) { super(kind); this.kind = kind; this.status = status; this.body = body }
}

async function call(url, opts = {}) {
  let r
  try { r = await fetch(url, opts) } catch { throw new ApiError('network') }
  let body = null
  try { body = await r.json() } catch { /* not JSON */ }
  if (!r.ok) throw new ApiError(r.status === 503 ? 'unavailable' : 'http', r.status, body)
  return body
}
const json = (method, data, headers = {}) => ({ method, headers: { 'Content-Type': 'application/json', ...headers }, body: JSON.stringify(data) })

export const ask = ({ message, history, lang, contexte }) => call('/carte/chatbot', json('POST', { message, history, lang, contexte }))
export const getZones = () => call('/api/zones')
export const getZone = (id) => call(`/api/zones/${encodeURIComponent(id)}`)
export const getContact = () => call('/api/contact')
export const getLot = (id) => call(`/api/lots/${encodeURIComponent(id)}`)

export function stt(blob, lang) {
  const fd = new FormData()
  fd.append('audio', blob, 'voix.webm')
  if (lang) fd.append('lang', lang)
  return call('/voix/stt', { method: 'POST', body: fd, headers: { 'X-Voice-Consent': '1' } })
}
export const tts = (texte, lang) => call('/voix/tts', json('POST', { texte, lang }))

// Agent de l'AFI. The token (if the service asks for one) lives in sessionStorage only.
const tokenKey = 'dalila.agent.token'
export const getToken = () => { try { return sessionStorage.getItem(tokenKey) || '' } catch { return '' } }
export const setToken = (t) => { try { sessionStorage.setItem(tokenKey, t) } catch { /* private mode */ } }
const h = () => (getToken() ? { 'X-Agent-Token': getToken() } : {})
export const agent = {
  journal: () => call('/agent/journal', { headers: h() }),
  undo: (v) => call(`/agent/undo/${v}`, { method: 'POST', headers: h() }),
  candidates: () => call('/agent/candidates', { headers: h() }),
  needs: () => call('/agent/needs', { headers: h() }),
  misunderstood: () => call('/agent/misunderstood', { headers: h() }),
  sources: () => call('/agent/sources', { headers: h() }),
  addSource: (url, nom) => call('/agent/sources', json('POST', { url, nom }, h())),
  removeSource: (url) => call(`/agent/sources?url=${encodeURIComponent(url)}`, { method: 'DELETE', headers: h() }),
  reread: () => call('/agent/sources/relire', { method: 'POST', headers: h() }),
  sourcesJournal: () => call('/agent/sources/journal', { headers: h() }),
}
