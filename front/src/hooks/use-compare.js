import { useCallback, useEffect, useState } from 'react'

// The lots the visitor put side by side (4 at most), kept for this browser tab.
const KEY = 'dalila.compare'
const load = () => { try { return JSON.parse(sessionStorage.getItem(KEY) || '[]') } catch { return [] } }

export function useCompare() {
  const [items, setItems] = useState(load)
  useEffect(() => { try { sessionStorage.setItem(KEY, JSON.stringify(items)) } catch { /* private mode */ } }, [items])
  const has = useCallback((id) => items.some((x) => String(x.lot_id) === String(id)), [items])
  const toggle = useCallback((lot) => setItems((cur) => (cur.some((x) => String(x.lot_id) === String(lot.lot_id))
    ? cur.filter((x) => String(x.lot_id) !== String(lot.lot_id))
    : cur.length >= 4 ? cur : [...cur, { lot_id: lot.lot_id, numero: lot.numero, zone: lot.zone }])), [])
  const add = useCallback((lots) => setItems((cur) => {
    const out = [...cur]
    for (const l of lots) if (out.length < 4 && !out.some((x) => String(x.lot_id) === String(l.lot_id))) out.push({ lot_id: l.lot_id, numero: l.numero, zone: l.zone })
    return out
  }), [])
  const remove = useCallback((id) => setItems((cur) => cur.filter((x) => String(x.lot_id) !== String(id))), [])
  const clear = useCallback(() => setItems([]), [])
  return { items, has, toggle, add, remove, clear }
}
