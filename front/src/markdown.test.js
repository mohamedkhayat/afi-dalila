import { describe, expect, it } from 'vitest'
import { isNumeric, parseAnswer, parseInline } from './markdown.js'

describe('answer parsing', () => {
  it('pulls the choices out of the prose, once each, in order', () => {
    const { blocks, choix } = parseAnswer('Pour avancer : [[CHOIX:Acheter un lot|Un document]] ou [[CHOIX:Un document|Une enchère]]')
    expect(choix).toEqual(['Acheter un lot', 'Un document', 'Une enchère'])
    expect(JSON.stringify(blocks)).not.toContain('CHOIX')
  })
  it('keeps zone, lot and pdf tags inline with their label', () => {
    const p = parseInline('Voir [[ZONE:932119:Ras El Morj]], [[LOT:7045]] et [[PDF:https://x.tn/a.pdf|Fiche]].')
    expect(p.filter((x) => x.t !== 'text')).toEqual([
      { t: 'zone', value: '932119', label: 'Ras El Morj' }, { t: 'lot', value: '7045', label: null }, { t: 'pdf', value: 'https://x.tn/a.pdf', label: 'Fiche' }])
  })
  it('reads headings, bold with a tag inside, italics, code and safe links only', () => {
    const { blocks } = parseAnswer('### Le lot\n**Lot [[LOT:1]]** *libre* `A-12` [AFI](https://www.afi.nat.tn) [x](javascript:alert(1))')
    expect(blocks[0]).toMatchObject({ type: 'heading', level: 3 })
    const p = blocks[1].inline
    expect(p[0].t).toBe('b')
    expect(p[0].children.some((c) => c.t === 'lot')).toBe(true)
    expect(p.map((x) => x.t)).toEqual(expect.arrayContaining(['i', 'code', 'link']))
    expect(p.filter((x) => x.t === 'link').map((x) => x.href)).toEqual(['https://www.afi.nat.tn/'])  // the javascript: one stays plain text
  })
  it('reads LaTeX inline and on its own lines, and never mistakes prices for math', () => {
    const { blocks } = parseAnswer('Le total vaut $S \\times p$ soit :\n$$\n16154 \\times 70 = 1\\,130\\,780\n$$\nPas de math dans $5 et $6.')
    expect(blocks[0].inline.find((x) => x.t === 'math').v).toBe('S \\times p')
    expect(blocks[1]).toEqual({ type: 'math', v: '16154 \\times 70 = 1\\,130\\,780' })
    expect(blocks[2].inline.every((x) => x.t === 'text')).toBe(true)
  })
  it('aligns figure columns of a table on the end edge', () => {
    const { blocks } = parseAnswer('| Lot | Surface | Prix |\n|---|---|---|\n| 3 · Ras El Morj | 16 154 m² | 70 DT |\n| 4 | 4 720 m² | 70 DT |')
    expect(blocks[0].type).toBe('table')
    expect(blocks[0].numeric).toEqual([false, true, true])
    expect(isNumeric('12,5 %')).toBe(true)
    expect(isNumeric('Monastir')).toBe(false)
  })
})
