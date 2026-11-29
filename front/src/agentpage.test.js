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

describe('« essayer sur la carte » links from the guide', () => {
  it('reads the question a link carries', () => {
    expect(questionFromHash('#/?q=' + encodeURIComponent('Des lots à Sfax ?'))).toBe('Des lots à Sfax ?')
  })
  it('finds nothing in an ordinary map address', () => {
    expect(questionFromHash('')).toBe(null)
    expect(questionFromHash('#/agent')).toBe(null)
  })
})
