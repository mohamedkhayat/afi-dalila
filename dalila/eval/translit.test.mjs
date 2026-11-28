// node --test dalila/eval/translit.test.mjs : the arabizi → Arabic engine behind the editor's Yamli-style typing.
import test from 'node:test'
import assert from 'node:assert/strict'
import { candidates, isArabizi, convertLastWord } from './translit.mjs'

test('known words come from the lexicon first', () => {
  const lex = { n7eb: ['نحب'], ard: ['أرض'] }
  assert.equal(candidates('n7eb', lex)[0], 'نحب')
  assert.equal(candidates('N7EB', lex)[0], 'نحب')
})

test('arabizi digits and digraphs map to letters', () => {
  assert.equal(candidates('3andi')[0], 'عندي')
  assert.equal(candidates('9rib')[0], 'قريب')
  assert.equal(candidates('chnowa')[0].startsWith('ش'), true)
  assert.equal(candidates('5edma')[0].startsWith('خ'), true)
  assert.equal(candidates('7ajet')[0].startsWith('ح'), true)
})

test('built-in derja words are spelled the usual way', () => {
  assert.equal(candidates('bech')[0], 'باش')
  assert.equal(candidates('barcha')[0], 'برشا')
  assert.equal(candidates('f')[0], 'في')
  assert.equal(candidates('el')[0], 'ال')
})

test('several spellings are offered, the Latin word last so the visitor can undo', () => {
  const c = candidates('ma3sra')
  assert.ok(c.length >= 2 && c.includes('معصرة'))
  assert.equal(c[c.length - 1], 'ma3sra')
})

test('what counts as arabizi: Latin letters, maybe digits; not French accents, not numbers alone', () => {
  assert.equal(isArabizi('n7eb'), true)
  assert.equal(isArabizi('terrain'), true)
  assert.equal(isArabizi('3000'), false)
  assert.equal(isArabizi('Sfax'), true)
  assert.equal(isArabizi('développement'), false)
  assert.equal(isArabizi('AFI'), false)  // an acronym stays as it is
})

test('the last word before the caret is converted, the rest untouched', () => {
  assert.deepEqual(convertLastWord('نحب ard', 7, {}), { text: 'نحب أرض', caret: 7, from: 'ard', to: 'أرض' })
  assert.equal(convertLastWord('3000', 4, {}), null)
})

test('every finished arabizi word of a typed or pasted segment is converted, the one being typed is left', async () => {
  const { convertSegment } = await import('./translit.mjs')
  const typed = 'n7eb ard f Korba bech ma3sra '
  const r = convertSegment(typed, 0, typed.length, {})
  assert.equal(r.text, 'نحب أرض في قربة باش معصرة '.replace('قربة', r.text.split(' ')[3]))
  assert.ok(r.text.startsWith('نحب أرض في ') && r.text.endsWith('باش معصرة '))
  assert.deepEqual(r.last, { from: 'ma3sra', to: 'معصرة' })
  assert.equal(convertSegment('n7eb ar', 0, 7, {}).text, 'نحب ar')  // « ar » is still being typed
  assert.equal(convertSegment('AFI 3000 ', 0, 9, {}).text, 'AFI 3000 ')
})

test('same candidates as the Python port (dalila/agent/script.py): translit_pairs.json', async () => {
  const { readFileSync } = await import('node:fs')
  const pairs = JSON.parse(readFileSync(new URL('./translit_pairs.json', import.meta.url), 'utf8'))
  for (const [word, expected] of Object.entries(pairs)) assert.deepEqual(candidates(word), expected, word)
})
