import { describe, expect, it } from 'vitest'
import { relation } from './Cards.jsx'

describe('« pourquoi ce conseil » relations in the visitor’s language', () => {
  it('reads the ontology’s relations in Arabic and English', () => {
    expect(relation('relève de', 'ar')).toBe('يتبع')
    expect(relation('a besoin de', 'en')).toBe('needs')
    expect(relation('proche de', 'en')).toBe('near')
  })
  it('keeps French as it comes, and a relation it does not know as given', () => {
    expect(relation('relève de', 'fr')).toBe('relève de')
    expect(relation('exporte vers', 'ar')).toBe('exporte vers')
  })
})
