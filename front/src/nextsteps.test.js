import { describe, expect, it } from 'vitest'
import { nextSteps } from './nextsteps.js'

const reco = { type: 'recommandation', lots: [{ lot_id: '15', numero: '15', zone: 'Ghriba Sfax', zone_id: 'z1' }, { lot_id: '5', numero: '5', zone: 'Jbeniana', zone_id: 'z2' }] }

describe('what to do next, after each card (no model needed)', () => {
  it('after recommended lots: compare them, the documents to provide, prepare the request for the first one', () => {
    expect(nextSteps(reco, 'fr')).toEqual([
      { kind: 'compare', label: 'Comparer ces lots', lots: ['15', '5'] },
      { kind: 'depot', label: 'Pièces à fournir', lot_id: '15' },
      { kind: 'send', label: 'Préparer ma demande (lot 15)', text: 'Préparez ma demande pour le lot 15 de Ghriba Sfax' },
    ])
  })
  it('after a comparison: the request and the documents for the cheapest lot', () => {
    const card = { type: 'comparaison', moins_cher: '5', lots: reco.lots }
    expect(nextSteps(card, 'en').map((x) => [x.kind, x.label])).toEqual([['send', 'Prepare my request (plot 5)'], ['depot', 'Documents to provide']])
  })
  it('after regions: the plots of the first two', () => {
    const card = { type: 'regions', regions: [{ gouvernorat: 'Sidi Bouzid' }, { gouvernorat: 'Sfax' }, { gouvernorat: 'Sousse' }] }
    expect(nextSteps(card, 'fr').map((x) => x.text)).toEqual(['Des lots disponibles à Sidi Bouzid', 'Des lots disponibles à Sfax'])
  })
  it('after « pourquoi »: lots for that project; nothing after an alert, a call-back or a request', () => {
    expect(nextSteps({ type: 'raisonnement', secteur: 'Produits de la mer' }, 'fr')[0].text).toBe('Recommande-moi des lots pour un projet : Produits de la mer')
    for (const type of ['alerte', 'rappel', 'demande']) expect(nextSteps({ type }, 'fr')).toEqual([])
    expect(nextSteps(null, 'fr')).toEqual([])
  })
  it('a single recommended lot is not compared with itself', () => {
    expect(nextSteps({ type: 'recommandation', lots: [reco.lots[0]] }, 'fr').map((x) => x.kind)).toEqual(['depot', 'send'])
  })
})
