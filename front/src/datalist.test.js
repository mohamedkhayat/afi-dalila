import { describe, expect, it } from 'vitest'
import { score } from './components/data-list.jsx'

describe('hybrid list search', () => {
  it('ignores accents, capitals and word order', () => { expect(score('Zone de développement régional', 'REGIONAL developpement')).toBeGreaterThan(0) })
  it('tolerates a typo', () => { expect(score('Huilerie de Sfax', 'huilrie')).toBeGreaterThan(0) })
  it('ranks an exact word above a close one', () => { expect(score('huilerie', 'huilerie')).toBeGreaterThan(score('huilerie', 'huilrie')) })
  it('rejects what is not there', () => { expect(score('port de Rades', 'aéroport banque')).toBe(0) })
})
