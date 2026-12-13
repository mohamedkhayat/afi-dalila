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
// The same answer with Dalila's steps as she takes them (newline-delimited JSON: {etape} per tool, then {reponse}). If the stream
// cannot be read (an older service, a proxy that buffers), the plain route answers instead: the steps then come with the answer.
export async function askStream(body, onStep) {
  let r
  try { r = await fetch('/carte/chatbot/flux', json('POST', body)) } catch { throw new ApiError('network') }
  if (!r.ok || !r.body) return ask(body)
  const reader = r.body.getReader()
  const dec = new TextDecoder()
  let buf = ''
  for (;;) {
    let chunk
    try { chunk = await reader.read() } catch { throw new ApiError('network') }
    if (chunk.done) break
    buf += dec.decode(chunk.value, { stream: true })
    let nl
    while ((nl = buf.indexOf('\n')) >= 0) {
      const line = buf.slice(0, nl).trim()
      buf = buf.slice(nl + 1)
      if (!line) continue
      let ev
      try { ev = JSON.parse(line) } catch { continue }
      if (ev.etape) onStep?.(ev.etape)
      if (ev.reponse) return ev.reponse
    }
  }
  return ask(body)
}
// « utile / pas utile » with an optional comment: badly rated questions feed the learning cycle (F06)
export const rate = (log_id, utile, commentaire) => call('/carte/chatbot/avis', json('POST', { log_id, utile, commentaire: commentaire || null }))
// The visitor's document (business plan, scan, photo), read on the server for this session only
export function uploadDocument(file) {
  const fd = new FormData()
  fd.append('fichier', file, file.name)
  return call('/carte/chatbot/document', { method: 'POST', body: fd })
}
// Voice calibration (one known sentence per language; the service keeps only numbers, per session)
export const calibration = {
  status: () => call('/voix/calibrer'),
  add: (lang, blob) => { const fd = new FormData(); fd.append('audio', blob, 'calibration.webm'); fd.append('lang', lang); return call('/voix/calibrer', { method: 'POST', body: fd, headers: { 'X-Voice-Consent': '1' } }) },
  reset: () => call('/voix/calibrer', { method: 'DELETE' }),
}
export const removeDocument = () => call('/carte/chatbot/document', { method: 'DELETE' })
export const getZones = () => call('/api/zones')
export const getZone = (id) => call(`/api/zones/${encodeURIComponent(id)}`)
export const getContact = () => call('/api/contact')
export const getLangs = () => call('/api/langues')
export const getLot = (id) => call(`/api/lots/${encodeURIComponent(id)}`)
export const getComparison = (ids) => call(`/api/comparer?lots=${encodeURIComponent(ids.join(','))}`)

// Promoteur space (story 105). The signed cookie is the session: nothing is kept in the browser's storage.
export const promoteur = {
  login: (identifiant) => call('/carte/promoteur/login', json('POST', { identifiant })),
  logout: () => call('/carte/promoteur/logout', { method: 'POST' }),
  me: () => call('/carte/promoteur/me'),
  favoris: () => call('/carte/promoteur/favoris'),
  addFavori: (f) => call('/carte/promoteur/favoris', json('POST', f)),
  delFavori: (f) => call('/carte/promoteur/favoris', json('DELETE', f)),
  demandes: () => call('/carte/promoteur/demandes'),
  confirmer: (formulaire) => call('/carte/promoteur/demandes', json('POST', { formulaire })),
  alertes: () => call('/carte/promoteur/alertes'),
  creerAlerte: (criteres) => call('/carte/promoteur/alertes', json('POST', { criteres })),
  supprimerAlerte: (n) => call(`/carte/promoteur/alertes/${n}`, { method: 'DELETE' }),
  conversation: () => call('/carte/promoteur/conversation'),
  saveConversation: (messages) => call('/carte/promoteur/conversation', json('PUT', { messages })),
  deleteConversation: () => call('/carte/promoteur/conversation', { method: 'DELETE' }),
}

// « Comment la déposer » (the acquisition fiche of the lot's case) and « vérifier mon dossier » (documents read, never kept)
const where = ({ zone_id, lot_id, variante }) => new URLSearchParams(Object.entries({ zone_id, lot_id, variante }).filter(([, v]) => v))
export const depot = (q) => call(`/carte/depot?${where(q)}`)
export function verifierDossier(q, files) {
  const fd = new FormData()
  for (const f of files) fd.append('fichiers', f, f.name)
  return call(`/carte/dossier/verifier?${where(q)}`, { method: 'POST', body: fd })
}
// The call-back to an AFI adviser: sent by the visitor's own button, with consent
export const demanderRappel = (body) => call('/carte/rappels', json('POST', body))

// No language hint: the engine detects it, so derja dictated under a French interface still gets the derja pass.
export function stt(blob) {
  const fd = new FormData()
  fd.append('audio', blob, 'voix.webm')
  return call('/voix/stt', { method: 'POST', body: fd, headers: { 'X-Voice-Consent': '1' } })
}
// The voice follows the answer's script (lang auto); the notice follows the interface.
export const tts = (texte, uiLang) => call('/voix/tts', json('POST', { texte, lang: 'auto', ui_lang: uiLang }))

// Agent de l'AFI. The access code (when the service asks for one) is typed once on the sign-in screen and kept on this device.
const tokenKey = 'dalila.agent.token'
export const getToken = () => { try { return localStorage.getItem(tokenKey) || sessionStorage.getItem(tokenKey) || '' } catch { return '' } }
export const setToken = (t) => { try { t ? localStorage.setItem(tokenKey, String(t).trim()) : localStorage.removeItem(tokenKey); sessionStorage.removeItem(tokenKey) } catch { /* private mode */ } }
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
  sourcesStatus: () => call('/agent-afi/sources/status', { headers: h() }),
  knowledge: () => call('/agent-afi/connaissances', { headers: h() }),
  addKnowledge: (body) => call('/agent-afi/connaissances', json('POST', body, h())),
  setActive: (id, active) => call(`/agent-afi/connaissances/${id}/actif`, json('POST', { active }, h())),
  restore: (version) => call(`/agent-afi/versions/${version}/restaurer`, { method: 'POST', headers: h() }),
  analyses: (filters) => call('/agent-afi/analyses?' + new URLSearchParams(Object.entries(filters || {}).filter(([, v]) => v)), { headers: h() }),
  runAnalyses: () => call('/agent-afi/analyses/lancer', { method: 'POST', headers: h() }),
  analysesState: () => call('/agent-afi/analyses/etat', { headers: h() }),
  settings: () => call('/agent-afi/reglages', { headers: h() }),
  saveSettings: (body) => call('/agent-afi/reglages', json('POST', body, h())),
  rappels: () => call('/agent-afi/rappels', { headers: h() }),
  conversation: (session) => call(`/agent-afi/conversations/${encodeURIComponent(session)}`, { headers: h() }),
  rappelTraite: (n) => call(`/agent-afi/rappels/${n}/traite`, { method: 'POST', headers: h() }),
  // models: providers, keys, switching
  models: () => call('/agent-afi/modeles', { headers: h() }),
  saveProvider: (body) => call('/agent-afi/modeles/fournisseurs', json('POST', body, h())),
  deleteProvider: (id) => call(`/agent-afi/modeles/fournisseurs/${encodeURIComponent(id)}`, { method: 'DELETE', headers: h() }),
  providerModels: (id) => call(`/agent-afi/modeles/fournisseurs/${encodeURIComponent(id)}/liste`, { headers: h() }),
  activate: (provider, models) => call('/agent-afi/modeles/activer', json('POST', { provider, models }, h())),
  tryModel: (role) => call('/agent-afi/modeles/essai', json('POST', { role }, h())),
  // learning under the staff's control
  learnRun: () => call('/agent-afi/apprentissage/lancer', { method: 'POST', headers: h() }),
  learnState: () => call('/agent-afi/apprentissage/etat', { headers: h() }),
  learnInbox: () => call('/agent-afi/apprentissage/a-traiter', { headers: h() }),
  testKnowledge: (body) => call('/agent-afi/connaissances/tester', json('POST', body, h())),
  concepts: () => call('/agent-afi/concepts', { headers: h() }),
  activity: () => call('/agent-afi/activite', { headers: h() }),
  health: () => call('/agent-afi/sante', { headers: h() }),
  contact: () => call('/agent-afi/contact', { headers: h() }),
  saveContact: (body) => call('/agent-afi/contact', json('POST', body, h())),
  addSite: (url, nom, maxPages) => call('/agent/sources', json('POST', { url, nom, site: true, max_pages: maxPages }, h())),
}

// The investor's explorer: national figures, search with filters, « trouver mon lot », regions, a lot's full sheet.
const qs = (p) => new URLSearchParams(Object.entries(p).filter(([, v]) => v !== '' && v != null && v !== false)).toString()
export const explore = {
  stats: () => call('/api/stats'),
  search: (p) => call(`/api/lots?${qs(p)}`),
  recommander: (p) => call(`/api/recommander?${qs(p)}`),
  regions: () => call('/api/regions'),
  fiche: (id) => call(`/api/lots/${encodeURIComponent(id)}/fiche`),
}
