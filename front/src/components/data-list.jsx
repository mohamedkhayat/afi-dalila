// Search and pages for every list of the agent de l'AFI: no list scrolls forever. The search is hybrid: exact words first (accents
// and capitals ignored, any order), then close spellings (« huilrie » finds « huilerie », « Sfakes » finds « Sfax »), best first.
import { useEffect, useMemo, useState } from 'react'
import { ChevronLeft, ChevronRight, Search, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

export const fold = (v) => String(v ?? '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
const grams = (w) => { const s = ` ${w} `; const g = new Set(); for (let i = 0; i < s.length - 2; i++) g.add(s.slice(i, i + 3)); return g }
const dice = (a, b) => { if (!a.size || !b.size) return 0; let n = 0; for (const x of a) if (b.has(x)) n++; return (2 * n) / (a.size + b.size) }

/** 0 when nothing matches; higher is better. Every query word must be found exactly or closely in the row's text. */
export function score(text, query) {
  const t = fold(text), words = fold(query).split(/\s+/).filter(Boolean)
  if (!words.length) return 1
  const tw = [...new Set(t.split(/[^\p{L}\p{N}]+/u).filter(Boolean))]
  let total = 0
  for (const w of words) {
    if (t.includes(w)) { total += 2; continue }
    const gw = grams(w)
    const best = Math.max(0, ...tw.filter((x) => Math.abs(x.length - w.length) <= 3).map((x) => dice(gw, grams(x))))
    if (best < 0.5) return 0
    total += best
  }
  return total
}

/** rows → the ones matching `q`, best first (stable for equal scores), and the current page of them. */
export function useSearchPage(rows, { text, pageSize = 15 } = {}) {
  const [q, setQ] = useState('')
  const [page, setPage] = useState(0)
  const found = useMemo(() => {
    const list = rows || []
    if (!q.trim()) return list
    const textOf = text || ((r) => Object.values(r).filter((v) => typeof v !== 'object' || Array.isArray(v)).join(' '))
    return list.map((r, i) => [score(textOf(r), q), i, r]).filter(([s]) => s > 0).sort((a, b) => b[0] - a[0] || a[1] - b[1]).map(([, , r]) => r)
  }, [rows, q, text])
  useEffect(() => { setPage(0) }, [q, rows])
  const pages = Math.max(1, Math.ceil(found.length / pageSize))
  const p = Math.min(page, pages - 1)
  return { q, setQ, page: p, setPage, pages, total: found.length, all: (rows || []).length, rows: found.slice(p * pageSize, (p + 1) * pageSize), pageSize }
}

export function SearchBox({ s, placeholder = 'Rechercher…', className }) {
  return (
    <div className={`relative w-full sm:max-w-xs ${className || ''}`}>
      <Search className="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
      <Input value={s.q} onChange={(e) => s.setQ(e.target.value)} placeholder={placeholder} aria-label={placeholder} className="h-9 ps-9 pe-8" />
      {s.q && <button type="button" onClick={() => s.setQ('')} aria-label="Effacer la recherche" className="absolute end-2 top-1/2 grid size-6 -translate-y-1/2 place-items-center rounded-full text-muted-foreground hover:bg-muted"><X className="size-3.5" /></button>}
    </div>
  )
}

export function Pager({ s }) {
  if (s.total <= s.pageSize) return s.q ? <p className="text-[13px] text-muted-foreground">{s.total} résultat(s) sur {s.all}</p> : null
  const from = s.page * s.pageSize + 1, to = Math.min(s.total, (s.page + 1) * s.pageSize)
  return (
    <nav className="flex flex-wrap items-center justify-between gap-2 text-sm" aria-label="Pages">
      <span className="text-muted-foreground"><b className="num text-foreground">{from}–{to}</b> sur <b className="num text-foreground">{s.total}</b>{s.q ? ` (recherche dans ${s.all})` : ''}</span>
      <span className="flex items-center gap-1">
        <Button type="button" variant="outline" size="sm" className="h-9" disabled={s.page === 0} onClick={() => s.setPage(s.page - 1)}><ChevronLeft />Précédent</Button>
        <span className="num px-2 text-muted-foreground">Page {s.page + 1} / {s.pages}</span>
        <Button type="button" variant="outline" size="sm" className="h-9" disabled={s.page >= s.pages - 1} onClick={() => s.setPage(s.page + 1)}>Suivant<ChevronRight /></Button>
      </span>
    </nav>
  )
}
