// What the visitor can do next, after each card: buttons decided here, from the card's own data, so they are instant and never wait on
// the model. `compare` and `depot` are answered by the service directly (/api/comparer, /carte/depot); `send` asks Dalila.
const T = {
  fr: { compare: 'Comparer ces lots', depot: 'Pièces à fournir', ask: (n) => `Préparer ma demande (lot ${n})`, askText: (n, z) => `Préparez ma demande pour le lot ${n} de ${z}`,
    region: (g) => `Des lots disponibles à ${g}`, reco: (sec) => `Recommande-moi des lots pour un projet : ${sec}`, recoLabel: 'Des lots pour ce projet' },
  en: { compare: 'Compare these plots', depot: 'Documents to provide', ask: (n) => `Prepare my request (plot ${n})`, askText: (n, z) => `Prepare my request for plot ${n} in ${z}`,
    region: (g) => `Available plots in ${g}`, reco: (sec) => `Recommend plots for a project: ${sec}`, recoLabel: 'Plots for this project' },
  ar: { compare: 'مقارنة هذه القطع', depot: 'الوثائق المطلوبة', ask: (n) => `تحضير طلبي (القطعة ${n})`, askText: (n, z) => `حضّر طلبي للقطعة ${n} في ${z}`,
    region: (g) => `القطع المتاحة في ${g}`, reco: (sec) => `اقترح عليّ قطعًا لمشروع: ${sec}`, recoLabel: 'قطع لهذا المشروع' },
}

export function nextSteps(card, lang) {
  const s = T[lang] || T.fr
  if (!card) return []
  if (card.type === 'recommandation' && card.lots?.length) {
    const first = card.lots[0]
    return [
      ...(card.lots.length >= 2 ? [{ kind: 'compare', label: s.compare, lots: card.lots.slice(0, 4).map((l) => l.lot_id) }] : []),
      { kind: 'depot', label: s.depot, lot_id: first.lot_id },
      { kind: 'send', label: s.ask(first.numero), text: s.askText(first.numero, first.zone) },
    ]
  }
  if (card.type === 'comparaison' && card.lots?.length) {
    const best = card.lots.find((l) => l.lot_id === card.moins_cher) || card.lots[0]
    return [{ kind: 'send', label: s.ask(best.numero), text: s.askText(best.numero, best.zone) }, { kind: 'depot', label: s.depot, lot_id: best.lot_id }]
  }
  if (card.type === 'regions' && card.regions?.length) {
    return card.regions.slice(0, 2).map((r) => ({ kind: 'send', label: s.region(r.gouvernorat), text: s.region(r.gouvernorat) }))
  }
  if (card.type === 'raisonnement' && card.secteur) {
    return [{ kind: 'send', label: s.recoLabel, text: s.reco(card.secteur) }]
  }
  return []
}
