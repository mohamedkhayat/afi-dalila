// Dalila's answer carries tags: [[ZONE:id(:label)]] [[LOT:id(:label)]] [[CHOIX:label]] [[PDF:url]]. Split text into typed parts.
// AFI's widget writes the label after the id (« [[ZONE:932112:Korba]] »); a CHOIX or PDF value is kept whole.
const TAG = /\[\[(ZONE|LOT|CHOIX|PDF):([^\]]*)\]\]/g

export function parseTags(raw) {
  const text = String(raw ?? '')
  const parts = []
  let last = 0
  for (const m of String(text ?? '').matchAll(TAG)) {
    if (m.index > last) parts.push({ type: 'text', value: text.slice(last, m.index) })
    const type = m[1].toLowerCase()
    const raw = m[2].trim()
    if (type === 'choix') {  // the Brain writes the options of one question in one tag: [[CHOIX:a|b|c]]
      for (const opt of raw.split('|').map((o) => o.trim()).filter(Boolean)) parts.push({ type, value: opt, label: null })
    } else if (type === 'pdf') {  // [[PDF:url|label]] or the brief's [[PDF:url:libellé]]
      const bar = raw.indexOf('|')
      if (bar >= 0) parts.push({ type, value: raw.slice(0, bar).trim(), label: raw.slice(bar + 1).trim() || null })
      else {
        const host = raw.indexOf('://'), cut = raw.lastIndexOf(':')
        const label = cut > host + 2 ? raw.slice(cut + 1) : ''
        parts.push(label && !label.includes('/') ? { type, value: raw.slice(0, cut).trim(), label: label.trim() || null } : { type, value: raw, label: null })
      }
    } else {
      const cut = raw.indexOf(':')
      parts.push(cut >= 0 ? { type, value: raw.slice(0, cut).trim(), label: raw.slice(cut + 1).trim() || null } : { type, value: raw, label: null })
    }
    last = m.index + m[0].length
  }
  if (last < text.length) parts.push({ type: 'text', value: text.slice(last) })
  return parts
}

export function stripTags(text) {
  return String(text ?? '').replace(TAG, ' ').replace(/[ \t]+/g, ' ').trim()
}

// Only http(s) links are ever opened from a PDF tag.
export function safeUrl(u) {
  try {
    const url = new URL(u)
    return url.protocol === 'https:' || url.protocol === 'http:' ? url.href : null
  } catch {
    return null
  }
}

// Short markdown: paragraphs, **bold**, bullet and numbered lists, pipe tables. Returns blocks the UI renders without innerHTML.
export function parseBlocks(text) {
  const lines = String(text ?? '').split('\n')
  const blocks = []
  let i = 0
  const isRow = (l) => /^\s*\|.*\|\s*$/.test(l)
  while (i < lines.length) {
    const l = lines[i]
    if (!l.trim()) { i++; continue }
    if (isRow(l)) {
      const rows = []
      while (i < lines.length && isRow(lines[i])) { rows.push(lines[i]); i++ }
      const cells = (r) => r.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim())
      const sep = rows.length > 1 && /^[\s|:-]+$/.test(rows[1])
      blocks.push({ type: 'table', head: sep ? cells(rows[0]) : null, rows: (sep ? rows.slice(2) : rows).map(cells) })
      continue
    }
    if (/^\s*([-*•]|\d+[.)])\s+/.test(l)) {
      const ordered = /^\s*\d+[.)]/.test(l)
      const items = []
      while (i < lines.length && /^\s*([-*•]|\d+[.)])\s+/.test(lines[i])) { items.push(lines[i].replace(/^\s*([-*•]|\d+[.)])\s+/, '')); i++ }
      blocks.push({ type: ordered ? 'ol' : 'ul', items })
      continue
    }
    const para = []
    while (i < lines.length && lines[i].trim() && !isRow(lines[i]) && !/^\s*([-*•]|\d+[.)])\s+/.test(lines[i])) { para.push(lines[i]); i++ }
    blocks.push({ type: 'p', text: para.join('\n') })
  }
  return blocks
}

// **bold** inside a text run
export function parseInline(text) {
  const out = []
  let last = 0
  for (const m of String(text).matchAll(/\*\*([^*]+)\*\*/g)) {
    if (m.index > last) out.push({ b: false, t: text.slice(last, m.index) })
    out.push({ b: true, t: m[1] })
    last = m.index + m[0].length
  }
  if (last < text.length) out.push({ b: false, t: text.slice(last) })
  // a tag inside **…** splits the run: the lone ** left on either side is markup, not text
  return out.map((r) => (r.b ? r : { b: false, t: r.t.replace(/\*\*/g, '') })).filter((r) => r.t)
}
