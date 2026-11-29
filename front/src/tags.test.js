import { describe, expect, it } from 'vitest'
import { parseBlocks, parseInline, parseTags, safeUrl, stripTags } from './tags.js'

describe('parseTags', () => {
  it('splits text and the four tag kinds in order', () => {
    const p = parseTags('Voici [[LOT:990001-02]] dans [[ZONE:990001]]. [[CHOIX:Oui]] [[PDF:https://x.test/a.pdf]]')
    expect(p.map((x) => x.type)).toEqual(['text', 'lot', 'text', 'zone', 'text', 'choix', 'text', 'pdf'])
    expect(p[1].value).toBe('990001-02')
    expect(p[5].value).toBe('Oui')
  })
  it('keeps plain text whole and handles empty input', () => {
    expect(parseTags('rien')).toEqual([{ type: 'text', value: 'rien' }])
    expect(parseTags('')).toEqual([])
    expect(parseTags(null)).toEqual([])
  })
  it('does not turn unknown tags into chips', () => {
    expect(parseTags('[[FOO:1]]').every((p) => p.type === 'text')).toBe(true)
  })
  it('stripTags removes tags for plain display', () => {
    expect(stripTags('A [[ZONE:1]] B')).toBe('A B')
  })
})

describe('safeUrl', () => {
  it('only lets http(s) through', () => {
    expect(safeUrl('https://afi.test/f.pdf')).toBe('https://afi.test/f.pdf')
    expect(safeUrl('javascript:alert(1)')).toBeNull()
    expect(safeUrl('not a url')).toBeNull()
  })
})

describe('parseBlocks', () => {
  it('reads a short table as head and rows', () => {
    const [t] = parseBlocks('| Étape | Pièces |\n|---|---|\n| 1 | Demande |\n| 2 | Contrat |')
    expect(t.type).toBe('table')
    expect(t.head).toEqual(['Étape', 'Pièces'])
    expect(t.rows).toEqual([['1', 'Demande'], ['2', 'Contrat']])
  })
  it('reads paragraphs and lists', () => {
    const b = parseBlocks('Bonjour\n\n- a\n- b\n\n1. x\n2. y')
    expect(b.map((x) => x.type)).toEqual(['p', 'ul', 'ol'])
    expect(b[1].items).toEqual(['a', 'b'])
  })
  it('parseInline marks bold runs', () => {
    expect(parseInline('un **deux** trois')).toEqual([{ b: false, t: 'un ' }, { b: true, t: 'deux' }, { b: false, t: ' trois' }])
  })
})

describe('tags with a label, as AFI writes them', () => {
  it('splits [[ZONE:id:label]] and [[LOT:id:label]] into id and label', () => {
    const p = parseTags('Voir [[ZONE:932112:Korba]] et [[LOT:6734:Lot 14]]')
    expect(p[1]).toEqual({ type: 'zone', value: '932112', label: 'Korba' })
    expect(p[3]).toEqual({ type: 'lot', value: '6734', label: 'Lot 14' })
  })
  it('keeps a PDF url and a CHOIX label whole even with colons', () => {
    expect(parseTags('[[PDF:https://x.test/a.pdf]]')[0]).toEqual({ type: 'pdf', value: 'https://x.test/a.pdf', label: null })
    expect(parseTags('[[CHOIX:Option : A]]')[0]).toEqual({ type: 'choix', value: 'Option : A', label: null })
  })
})

describe("the Brain's tag forms", () => {
  it('splits [[CHOIX:a|b|c]] into one choice per option', () => {
    const p = parseTags('Pour avancer : [[CHOIX:Acheter un lot|Un document|Une enchère]]')
    expect(p.filter((x) => x.type === 'choix').map((x) => x.value)).toEqual(['Acheter un lot', 'Un document', 'Une enchère'])
  })
  it('reads [[PDF:url|label]] as a link with its label', () => {
    expect(parseTags('[[PDF:https://x.test/f.pdf|Fiche de service]]')[0]).toEqual({ type: 'pdf', value: 'https://x.test/f.pdf', label: 'Fiche de service' })
  })
})

describe('bold that straddles a tag', () => {
  it('drops a ** left alone once a tag split the bold run', () => {
    expect(parseInline('**في قليبية ')).toEqual([{ b: false, t: 'في قليبية ' }])
    expect(parseInline(':**')).toEqual([{ b: false, t: ':' }])
  })
})

describe("the brief's tag format", () => {
  it('reads [[PDF:url:libellé]] and keeps a bare url whole', () => {
    expect(parseTags('[[PDF:https://afi.example/f.pdf:Fiche acquisition]]')[0]).toMatchObject({ type: 'pdf', value: 'https://afi.example/f.pdf', label: 'Fiche acquisition' })
    expect(parseTags('[[PDF:https://afi.example/f.pdf]]')[0]).toMatchObject({ value: 'https://afi.example/f.pdf', label: null })
    expect(parseTags('[[ZONE:932112:ZI Korba]]')[0]).toMatchObject({ type: 'zone', value: '932112', label: 'ZI Korba' })
  })
})
