// Dalila's answer, parsed for display without innerHTML (only KaTeX's own escaped output is injected, in Rich.jsx).
// Blocks: heading, p, ul, ol, table, math. Inline: text, b, i, code, link, math, and the tags [[ZONE]] [[LOT]] [[PDF]].
// [[CHOIX:a|b]] options are pulled out of the prose: they are the visitor's next replies, shown as a row of buttons.

const CHOIX = /\[\[CHOIX:([^\]]*)\]\]/g
const INLINE = new RegExp([
  /\[\[(ZONE|LOT|PDF):([^\]]*)\]\]/.source,                       // 1 type, 2 body
  /\$\$([^$]+?)\$\$/.source,                                      // 3 display math written inline
  /\\\((.+?)\\\)/.source,                                         // 4 \( … \)
  /\$(?![\s\d])([^$\n]+?)(?<!\s)\$/.source,                        // 5 $ … $ (never "$5 and $6": no digit or space after the opening $)
  /`([^`\n]+)`/.source,                                           // 6 code
  /\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)/.source,                  // 7 label, 8 url
  /\*\*(.+?)\*\*/.source,                                         // 9 bold
  /(?<![\w*])\*(?![\s*])([^*\n]+?)(?<![\s*])\*(?![\w*])/.source,  // 10 italic
].join('|'), 'g')

export function safeHref(u) {
  try {
    const url = new URL(u)
    return url.protocol === 'https:' || url.protocol === 'http:' ? url.href : null
  } catch { return null }
}

function tag(type, body) {
  const t = type.toLowerCase()
  if (t === 'pdf') {
    const bar = body.indexOf('|')
    return bar >= 0 ? { t, value: body.slice(0, bar).trim(), label: body.slice(bar + 1).trim() || null } : { t, value: body.trim(), label: null }
  }
  const c = body.indexOf(':')
  return c >= 0 ? { t, value: body.slice(0, c).trim(), label: body.slice(c + 1).trim() || null } : { t, value: body.trim(), label: null }
}

export function parseInline(text) {
  const s = String(text ?? '')
  const out = []
  let last = 0
  const push = (v) => { if (v) out.push({ t: 'text', v: v.replace(/\*\*/g, '') }) }
  for (const m of s.matchAll(INLINE)) {
    push(s.slice(last, m.index))
    if (m[1]) out.push(tag(m[1], m[2]))
    else if (m[3] != null) out.push({ t: 'math', v: m[3].trim(), display: true })
    else if (m[4] != null) out.push({ t: 'math', v: m[4].trim() })
    else if (m[5] != null) out.push({ t: 'math', v: m[5].trim() })
    else if (m[6] != null) out.push({ t: 'code', v: m[6] })
    else if (m[7] != null) {
      const href = safeHref(m[8])
      out.push(href ? { t: 'link', href, v: m[7] } : { t: 'text', v: m[7] })
    } else if (m[9] != null) out.push({ t: 'b', children: parseInline(m[9]) })
    else if (m[10] != null) out.push({ t: 'i', children: parseInline(m[10]) })
    last = m.index + m[0].length
  }
  push(s.slice(last))
  return out
}

// a figure with its unit (« 16 154 m² », « 70 DT », « 12,5 % ») lines up on the end edge of a table column
export const isNumeric = (cell) => /\d/.test(cell) && /^[\s\d.,'  %+\-–]*(m²|m2|DT|TND|km|ha|%|€|\$)?\s*$/i.test(cell)

const ROW = (l) => /^\s*\|.*\|\s*$/.test(l)
const ITEM = /^\s*([-*•]|\d+[.)])\s+/
const HEAD = /^\s*(#{1,4})\s+(.+?)\s*#*\s*$/
const MATH_OPEN = /^\s*(\$\$|\\\[)/

export function parseAnswer(raw) {
  const choix = []
  const text = String(raw ?? '').replace(CHOIX, (_, body) => {
    for (const o of body.split('|').map((x) => x.trim()).filter(Boolean)) if (!choix.includes(o)) choix.push(o)
    return ''
  })
  const lines = text.split('\n')
  const blocks = []
  let i = 0
  while (i < lines.length) {
    const l = lines[i]
    if (!l.trim()) { i++; continue }
    const h = l.match(HEAD)
    if (h) { blocks.push({ type: 'heading', level: h[1].length, inline: parseInline(h[2]) }); i++; continue }
    if (MATH_OPEN.test(l)) {
      const close = l.trim().startsWith('$$') ? '$$' : '\\]'
      let body = l.trim().slice(2)
      if (body.trim().endsWith(close)) { body = body.trim().slice(0, -2); i++ } else {
        i++
        while (i < lines.length && !lines[i].trim().endsWith(close)) { body += '\n' + lines[i]; i++ }
        if (i < lines.length) { body += '\n' + lines[i].trim().slice(0, -2); i++ }
      }
      blocks.push({ type: 'math', v: body.trim() })
      continue
    }
    if (ROW(l)) {
      const rows = []
      while (i < lines.length && ROW(lines[i])) { rows.push(lines[i]); i++ }
      const cells = (r) => r.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim())
      const sep = rows.length > 1 && /^[\s|:-]+$/.test(rows[1])
      const body = (sep ? rows.slice(2) : rows).map(cells)
      const width = Math.max(...body.map((r) => r.length), sep ? cells(rows[0]).length : 0)
      const numeric = Array.from({ length: width }, (_, k) => body.length > 0 && body.every((r) => !r[k] || isNumeric(r[k])) && body.some((r) => r[k]))
      blocks.push({ type: 'table', head: sep ? cells(rows[0]).map(parseInline) : null, rows: body.map((r) => r.map(parseInline)), numeric })
      continue
    }
    if (ITEM.test(l)) {
      const ordered = /^\s*\d+[.)]/.test(l)
      const items = []
      while (i < lines.length && ITEM.test(lines[i])) { items.push(parseInline(lines[i].replace(ITEM, ''))); i++ }
      blocks.push({ type: ordered ? 'ol' : 'ul', items })
      continue
    }
    const para = []
    while (i < lines.length && lines[i].trim() && !ROW(lines[i]) && !ITEM.test(lines[i]) && !HEAD.test(lines[i]) && !MATH_OPEN.test(lines[i])) { para.push(lines[i].trim()); i++ }
    blocks.push({ type: 'p', inline: parseInline(para.join('\n')) })
  }
  return { blocks, choix }
}
