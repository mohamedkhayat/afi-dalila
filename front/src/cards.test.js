import { describe, expect, it } from 'vitest'
import { nom, relation } from './Cards.jsx'

describe('« pourquoi ce conseil » names in the visitor’s language', () => {
  const noms = { 'Produits de la mer': { fr: 'Produits de la mer', en: 'Seafood and fishing', ar: 'منتوجات البحر' } }
  it('shows the ontology’s name in Arabic or English', () => {
    expect(nom('Produits de la mer', noms, 'ar')).toBe('منتوجات البحر')
    expect(nom('Produits de la mer', noms, 'en')).toBe('Seafood and fishing')
  })
  it('keeps a name the ontology does not translate (a zone) as it comes', () => {
    expect(nom('LA GOULETTE', noms, 'ar')).toBe('LA GOULETTE')
    expect(nom('Produits de la mer', undefined, 'ar')).toBe('Produits de la mer')
  })
})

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
