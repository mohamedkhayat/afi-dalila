import { describe, expect, it } from 'vitest'
import { attention } from './agentData.js'
import { questionFromHash } from './i18n.js'

describe('the overview’s « à traiter » list', () => {
  it('lists only what needs the agent de l’AFI, most urgent first, with where to act', () => {
    const items = attention({
      analyses: [{ session: 'a', intention: null }, { session: 'b', intention: 'acheter' }, { session: 'c', intention: null }],
      misunderstood: [{ question: 'x', count: 3 }],
      needs: [],
      sources: [{ etat: 'ok' }, { etat: 'échec' }],
      candidates: [{ what: 'y' }],
    })
    expect(items.map((i) => [i.key, i.count, i.tab])).toEqual([
      ['sources', 1, 'sources'], ['mal', 1, 'mal'], ['analyses', 2, 'analyses'], ['rejetes', 1, 'rejetes']])
  })
  it('is empty when nothing waits', () => {
    expect(attention({ analyses: [{ session: 'a', intention: 'acheter' }], misunderstood: [], needs: [], sources: [{ etat: 'ok' }], candidates: [] })).toEqual([])
  })
  it('skips a list that could not be loaded', () => {
    expect(attention({ misunderstood: [{ question: 'x' }] }).map((i) => i.key)).toEqual(['mal'])
  })
})

describe('call-backs in « à traiter »', () => {
  it('puts a visitor waiting for a call first', () => {
    const items = attention({ rappels: [{ statut: 'a_traiter' }, { statut: 'traite' }], misunderstood: [{ question: 'x' }] })
    expect(items.map((i) => [i.key, i.count])).toEqual([['rappels', 1], ['mal', 1]])
    expect(items[0].text(1)).toBe('Un visiteur attend d\u2019être rappelé par un conseiller')
  })
})

describe('« essayer sur la carte » links from the guide', () => {
  it('reads the question a link carries', () => {
    expect(questionFromHash('#/?q=' + encodeURIComponent('Des lots à Sfax ?'))).toBe('Des lots à Sfax ?')
  })
  it('finds nothing in an ordinary map address', () => {
    expect(questionFromHash('')).toBe(null)
    expect(questionFromHash('#/agent')).toBe(null)
  })
})

describe('a partner source that fails, in words', () => {
  it('names the cause and keeps the raw error for the tooltip', async () => {
    const { sourceState } = await import('./agentData.js')
    expect(sourceState({ etat: 'échec', cause: 'delai', erreur: 'ReadTimeout: The read operation timed out' }))
      .toEqual({ label: 'Le site ne répond pas', tone: 'warn', detail: 'ReadTimeout: The read operation timed out' })
    expect(sourceState({ etat: 'ok' })).toEqual({ label: 'ok', tone: 'ok', detail: null })
  })
  it('says Dalila keeps the text of a source that cannot be read', () => {
    const items = attention({ sources: [{ etat: 'échec', texte_garde: true }, { etat: 'échec', texte_garde: true }, { etat: 'ok' }] })
    expect(items[0].text(2)).toBe('2 sources partenaires n’ont pas pu être relues : Dalila cite leur dernier texte gardé')
  })
})

describe('an answer read by the agent de l’AFI', () => {
  it('shows the names behind the tags, the choices offered, the label of a PDF', async () => {
    const { plain } = await import('./agentData.js')
    expect(plain('Voir [[LOT:4549:Lot 37 · ENFIDHA 1]] dans [[ZONE:930605:ENFIDHA 1]]. [[CHOIX:Oui|Non]] [[PDF:https://x.tn/f.pdf:Fiche]]'))
      .toBe('Voir Lot 37 · ENFIDHA 1 dans ENFIDHA 1. (choix : Oui · Non) Fiche')
    expect(plain('[[LOT:12]] et [[PDF:https://x.tn/a.pdf|Guide]]')).toBe('lot 12 et Guide')
  })
})

describe('an answer read by the agent de l\u2019AFI, without its markdown', () => {
  it('keeps the words, drops the emphasis and heading marks', async () => {
    const { plain } = await import('./agentData.js')
    expect(plain('### Organismes\nAdressez-vous à l\'**APIA** et au __port__.')).toBe('Organismes\nAdressez-vous à l\'APIA et au port.')
  })
})
