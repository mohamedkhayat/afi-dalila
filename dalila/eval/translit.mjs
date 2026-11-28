// Arabizi → Arabic letters, word by word, in the browser (Yamli-style typing in the golden-set editor). Nothing leaves the page.
// Order of the candidates: the team's own lexicon (learned from lines they checked), the built-in derja words, then two
// spellings from the rules (short vowels dropped, then kept), and last the Latin word itself so the typist can undo.

const DIGITS = { 2: 'ء', 3: 'ع', 5: 'خ', 7: 'ح', 8: 'غ', 9: 'ق' }
const DIGRAPHS = [['ch', 'ش'], ['sh', 'ش'], ['gh', 'غ'], ['kh', 'خ'], ['th', 'ث'], ['dh', 'ذ']]
const LETTERS = { b: 'ب', t: 'ت', j: 'ج', d: 'د', r: 'ر', z: 'ز', s: 'س', f: 'ف', q: 'ق', k: 'ك', l: 'ل', m: 'م', n: 'ن', h: 'ه', w: 'و', y: 'ي',
  g: 'ڨ', p: 'ب', v: 'ف', c: 'ك', x: 'كس' }
// Usual derja spellings that the rules alone would get wrong.
export const BUILTIN = {
  n7eb: ['نحب'], nheb: ['نحب'], n7ib: ['نحب'], t7eb: ['تحب'], bech: ['باش'], bch: ['باش'], bach: ['باش'], barcha: ['برشا'], barsha: ['برشا'],
  f: ['في'], fi: ['في'], men: ['من'], mel: ['مل'], mn: ['من'], el: ['ال'], l: ['ل'], w: ['و'], wa: ['و'], '3andi': ['عندي'], '3and': ['عند'],
  ard: ['أرض'], '9at3a': ['قطعة'], chnowa: ['شنوة'], chnoua: ['شنوة'], chniya: ['شنية'], kifech: ['كيفاش'], kifach: ['كيفاش'],
  wa9tech: ['وقتاش'], fama: ['فما'], famma: ['فما'], mouch: ['موش'], mich: ['ميش'], moch: ['موش'], ama: ['أما'], '3la': ['على'], '3ala': ['على'],
  lel: ['لل'], mta3: ['متاع'], mte3: ['متاع'], ena: ['أنا'], ana: ['أنا'], enti: ['إنتي'], inti: ['إنتي'], howa: ['هو'], hiya: ['هي'],
  '9rib': ['قريب'], b3id: ['بعيد'], zit: ['زيت'], ma3sra: ['معصرة'], kridi: ['كريدي'], bank: ['بنك'], nlawej: ['نلوج'], na3mel: ['نعمل'],
  nahel: ['نحل'], n7el: ['نحل'], el7a9: ['الحق'], ya3tik: ['يعطيك'], 'sa7a': ['صحة'], chkoun: ['شكون'], jiran: ['جيران'], '9bal': ['قبل'],
}

const norm = (w) => w.toLowerCase().replace(/'/g, '')

export function isArabizi(word) {
  if (!/^[A-Za-z0-9']+$/.test(word) || !/[A-Za-z]/.test(word)) return false  // accents (French) or digits only: leave it
  if (word.length >= 2 && word === word.toUpperCase() && !/\d/.test(word)) return false  // AFI, ZDR, APII: acronyms stay
  return true
}

function spell(word, keepShort) {
  const w = norm(word)
  let out = ''
  for (let i = 0; i < w.length; ) {
    const two = w.slice(i, i + 2), first = i === 0, last = i === w.length - 1
    const dg = DIGRAPHS.find(([k]) => k === two)
    if (dg) { out += dg[1]; i += 2; continue }
    if (two === 'ou' || two === 'oo') { out += first ? 'أو' : 'و'; i += 2; continue }
    const c = w[i]
    if (DIGITS[c]) out += DIGITS[c]
    else if (c === 'a') out += first ? 'أ' : last ? (keepShort ? 'ا' : 'ة') : keepShort ? 'ا' : ''
    else if (c === 'e') out += first ? 'إ' : ''
    else if (c === 'i') out += first ? 'إ' : 'ي'
    else if (c === 'o' || c === 'u') out += first ? 'أو' : 'و'
    else if (LETTERS[c]) out += LETTERS[c]
    i += 1
  }
  return out
}

export function candidates(word, lexicon = {}) {
  const w = norm(word)
  const out = [...(lexicon[w] || []), ...(BUILTIN[w] || []), spell(word, false), spell(word, true)]
  return [...new Set(out.filter(Boolean)), word]
}

// The word just before the caret, converted: {text, caret, from, to} or null when it is not arabizi.
export function convertLastWord(text, caret, lexicon = {}) {
  const before = text.slice(0, caret)
  const m = before.match(/([A-Za-z0-9']+)$/)
  if (!m || !isArabizi(m[1])) return null
  const to = candidates(m[1], lexicon)[0]
  const start = caret - m[1].length
  return { text: text.slice(0, start) + to + text.slice(caret), caret: start + to.length, from: m[1], to }
}

// Every arabizi word inside [start, end) that is already finished (followed by a space or punctuation) becomes Arabic.
// Works from the text itself, so it does not depend on key events (phone keyboards and input methods send none).
export function convertSegment(text, start, end, lexicon = {}) {
  let out = text.slice(0, start), last = null
  const seg = text.slice(start, end)
  const re = /([A-Za-z0-9']+)(?=[\s.,;:!?؟،])/g
  let i = 0, m
  while ((m = re.exec(seg))) {
    out += seg.slice(i, m.index)
    if (isArabizi(m[1])) { const to = candidates(m[1], lexicon)[0]; out += to; last = { from: m[1], to } } else out += m[1]
    i = m.index + m[1].length
  }
  out += seg.slice(i)
  return { text: out + text.slice(end), caret: out.length, last }
}
