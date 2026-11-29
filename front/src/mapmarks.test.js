import { describe, expect, it } from 'vitest'
import { marksFor } from './mapmarks.js'

const zones = [{ zone_id: 'z1', nom: 'Ghriba Sfax', lat: 34.7, lon: 10.7 }, { zone_id: 'z2', nom: 'Jbeniana', lat: 35.0, lon: 10.9 }]

describe('the lots Dalila proposes, shown on the map', () => {
  it('numbers each proposed zone as the card does, with its lot', () => {
    const card = { type: 'recommandation', lots: [{ lot_id: '15', numero: '15', zone_id: 'z1', zone: 'Ghriba Sfax' }, { lot_id: '5', numero: '5', zone_id: 'z2', zone: 'Jbeniana' }] }
    expect(marksFor(card, zones)).toEqual([
      { n: 1, zone_id: 'z1', lot_id: '15', lat: 34.7, lon: 10.7, label: 'Lot 15 · Ghriba Sfax' },
      { n: 2, zone_id: 'z2', lot_id: '5', lat: 35.0, lon: 10.9, label: 'Lot 5 · Jbeniana' },
    ])
  })
  it('a comparison with two lots of one zone gives one mark; a zone the map does not know gives none', () => {
    const card = { type: 'comparaison', lots: [{ lot_id: 'a', numero: '1', zone_id: 'z1', zone: 'Ghriba Sfax' }, { lot_id: 'b', numero: '2', zone_id: 'z1', zone: 'Ghriba Sfax' }, { lot_id: 'c', numero: '3', zone_id: 'zz', zone: 'X' }] }
    expect(marksFor(card, zones).map((m) => [m.n, m.lot_id])).toEqual([[1, 'a']])
  })
  it('other cards leave the map as it is', () => {
    expect(marksFor({ type: 'alerte' }, zones)).toBe(null)
    expect(marksFor(null, zones)).toBe(null)
  })
})
