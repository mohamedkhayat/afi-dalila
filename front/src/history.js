// The conversation with Dalila survives a reload: kept in this browser tab (sessionStorage) for anyone, and on the server for a
// signed-in promoteur, so it follows them to another device. What the visitor reads, never an error or a half-typed comment.
const KEY = 'dalila.conversation'
const FIELDS = ['role', 'text', 'logId', 'etapes', 'card', 'demande', 'rated', 'degraded']
export const MAX_KEPT = 60

export function keep(messages) {
  return messages.filter((m) => !m.error && (m.role === 'user' || m.role === 'assistant'))
    .slice(-MAX_KEPT)
    .map((m) => Object.fromEntries(FIELDS.filter((k) => m[k] !== undefined && m[k] !== null).map((k) => [k, m[k]])))
}

export function loadTab() {
  try { return JSON.parse(sessionStorage.getItem(KEY) || '[]') } catch { return [] }
}

export function saveTab(messages) {
  try { sessionStorage.setItem(KEY, JSON.stringify(keep(messages))) } catch { /* private mode or full: the conversation still works */ }
}

export function clearTab() {
  try { sessionStorage.removeItem(KEY) } catch { /* nothing kept */ }
}
