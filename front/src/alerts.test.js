import { describe, expect, it } from 'vitest'
import { criteria } from './Alerts.jsx'

const nnbsp = ' ' // fr-FR groups thousands with a narrow no-break space

describe('alert criteria as the promoteur reads them', () => {
  it('gives surfaces in m² and prices in DT, with grouped thousands', () => {
    expect(criteria({ gouvernorat: 'Sousse', surface_min: 3000, prix_max_m2: 80 }, 'fr'))
      .toBe(`Gouvernorat : Sousse · Surface min. : 3${nnbsp}000 m² · Prix max / m² : 80 DT`)
  })
  it('names the criteria in the visitor’s language', () => {
    expect(criteria({ surface_max: 500 }, 'en')).toBe('Max. area: 500 m²')
  })
  it('keeps a criterion it does not know, as given', () => {
    expect(criteria({ secteur: 'textile' }, 'fr')).toBe('secteur : textile')
  })
})
