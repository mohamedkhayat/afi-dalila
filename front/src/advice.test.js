import { describe, expect, it } from 'vitest'
import { reasonText } from './advice.js'

const nn = ' '

describe('why a lot is recommended, in words', () => {
  it('quotes the cahier with its sous-zone, article and page', () => {
    expect(reasonText({ critere: 'regle', etat: 'autorisee', sous_zone: 'UIb', article: 'Article 4', page: 18 }, 'fr'))
      .toBe('Activité autorisée par le cahier des charges (UIb, Article 4, p. 18)')
    expect(reasonText({ critere: 'regle', etat: 'inconnu' }, 'fr')).toBe('Le cahier des charges ne dit rien de cette activité : à confirmer avec l’AFI')
  })
  it('gives the distance to a commodité, and says when it is unknown', () => {
    expect(reasonText({ critere: 'commodite', type: 'port', nom: 'Sfax', distance_km: 7, etat: 'ok' }, 'fr')).toBe('Port à 7 km (Sfax)')
    expect(reasonText({ critere: 'commodite', type: 'gare', etat: 'inconnu' }, 'en')).toBe('Station: distance unknown')
  })
  it('gives surface and price from the data, in the visitor’s language', () => {
    expect(reasonText({ critere: 'surface', etat: 'ok', surface_m2: 3028 }, 'fr')).toBe(`Surface : 3${nn}028 m², proche de votre besoin`)
    expect(reasonText({ critere: 'prix', etat: 'ok', prix_m2: 35, prix_total: 105980 }, 'ar')).toBe(`35 د/م² · المجموع 105${nn}980 د`)
    expect(reasonText({ critere: 'zdr', etat: 'ok' }, 'en')).toBe('Regional development zone: the State’s aid lowers the land price')
  })
})
