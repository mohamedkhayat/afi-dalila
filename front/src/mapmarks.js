// The lots Dalila proposes (a recommendation, a comparison) as numbered marks on the map, numbered as in the card; one per zone.
export function marksFor(card, zones) {
  if (!card || !['recommandation', 'comparaison'].includes(card.type) || !card.lots?.length) return null
  const byId = new Map((zones || []).map((z) => [String(z.zone_id), z]))
  const seen = new Set()
  const out = []
  for (const l of card.lots) {
    const z = byId.get(String(l.zone_id))
    if (!z || seen.has(z.zone_id) || z.lat == null || z.lon == null) continue
    seen.add(z.zone_id)
    out.push({ n: out.length + 1, zone_id: z.zone_id, lot_id: l.lot_id, lat: z.lat, lon: z.lon, label: `Lot ${l.numero} · ${l.zone || z.nom}` })
  }
  return out
}
