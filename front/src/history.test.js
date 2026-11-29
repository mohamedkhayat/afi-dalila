import { describe, expect, it } from 'vitest'
import { keep } from './history.js'

describe('the conversation kept across a reload', () => {
  it('keeps what the visitor reads, never an error or a half-typed comment', () => {
    const msgs = [
      { id: 1, role: 'user', text: 'Des lots à Sousse ?' },
      { id: 2, role: 'assistant', text: 'Voici.', logId: 'a', etapes: ['search_lots'], card: { type: 'comparaison' }, rated: 1, commenting: true },
      { id: 3, role: 'assistant', text: '', error: 'network' },
    ]
    expect(keep(msgs)).toEqual([
      { role: 'user', text: 'Des lots à Sousse ?' },
      { role: 'assistant', text: 'Voici.', logId: 'a', etapes: ['search_lots'], card: { type: 'comparaison' }, rated: 1 },
    ])
  })
  it('keeps the last 60 messages', () => {
    const msgs = Array.from({ length: 80 }, (_, i) => ({ id: i, role: 'user', text: `q${i}` }))
    const kept = keep(msgs)
    expect(kept.length).toBe(60)
    expect(kept[0].text).toBe('q20')
  })
})
