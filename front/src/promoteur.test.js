import { describe, expect, it } from 'vitest'
import { pt, when } from './PromoteurPanel.jsx'

describe('« mes demandes » time', () => {
  it('reads the service time as UTC and shows it in the visitor’s own time', () => {
    const shown = when('2026-11-29 00:09:06', 'fr')
    const local = new Date(Date.UTC(2026, 10, 29, 0, 9, 6))
    expect(shown).toBe(local.toLocaleString('fr-FR', { dateStyle: 'medium', timeStyle: 'short' }))
    expect(shown).not.toContain('2026-11-29')
  })
  it('keeps a value it cannot read as it is', () => {
    expect(when('hier', 'fr')).toBe('hier')
  })
})

describe('favourite star labels', () => {
  it('names the action in words in every language, never only a glyph', () => {
    for (const l of ['fr', 'en', 'ar']) {
      expect(pt(l).favAdd).toMatch(/\p{L}{3}/u)
      expect(pt(l).favDel).toMatch(/\p{L}{3}/u)
    }
  })
})
