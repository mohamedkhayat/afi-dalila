import { Arrow, MapIcon, Phone, Steps } from './icons.jsx'

// Answer cards (the `action` of a reply): a lot comparison and the reasoning path of a « pourquoi ». Every figure comes from the tool.
const T = {
  fr: { compare: 'Comparaison des lots', lot: 'Lot', zone: 'Zone', surface: 'Surface', price: 'Prix / m²', total: 'Prix total', zdr: 'ZDR',
    port: 'Port', autoroute: 'Autoroute', aeroport: 'Aéroport', gare: 'Gare', open: 'Ouvrir sur la carte', cheapest: 'le moins cher',
    biggest: 'le plus grand', yes: 'oui', no: 'non', why: 'Pourquoi ce conseil', share: 'Emporter sur mon téléphone', onto: 'Source : l\'ontologie des secteurs de Dalila', zdrAid: 'ZDR : l’aide de l’État au développement régional réduit le prix du terrain ; son montant se confirme auprès de l’APII.' },
  en: { compare: 'Lot comparison', lot: 'Lot', zone: 'Zone', surface: 'Area', price: 'Price / m²', total: 'Total price', zdr: 'ZDR',
    port: 'Port', autoroute: 'Highway', aeroport: 'Airport', gare: 'Station', open: 'Open on the map', cheapest: 'cheapest',
    biggest: 'largest', yes: 'yes', no: 'no', why: 'Why this advice', share: 'Take it on my phone', onto: 'Source: Dalila\'s ontology of sectors', zdrAid: 'ZDR: the State’s regional development aid lowers the land price; the amount is confirmed by the APII.' },
  ar: { compare: 'مقارنة القطع', lot: 'قطعة', zone: 'منطقة', surface: 'المساحة', price: 'السعر / م²', total: 'السعر الجملي', zdr: 'منطقة تنمية جهوية',
    port: 'ميناء', autoroute: 'طريق سيارة', aeroport: 'مطار', gare: 'محطة', open: 'فتح على الخريطة', cheapest: 'الأرخص',
    biggest: 'الأكبر', yes: 'نعم', no: 'لا', why: 'لماذا هذه النصيحة', share: 'خذها على هاتفي', onto: 'المصدر: أنطولوجيا القطاعات لدى دليلة', zdrAid: 'منطقة تنمية جهوية: منحة الدولة تخفّض سعر الأرض؛ ويُؤكَّد مبلغها لدى وكالة النهوض بالصناعة والتجديد.' },
}
const colon = (lang) => (lang === 'fr' || !T[lang] ? ' : ' : ': ')
// The tool's source id (« ontologie:dalila ») is for the log, never shown: the visitor reads where the path comes from, or nothing.
const sourceLabel = (src, s) => (String(src).startsWith('ontologie') ? s.onto : null)
// The ontology names its relations in French (dalila/ontology, `rel`); the visitor reads them in their language.
const REL = {
  'relève de': { en: 'comes under', ar: 'يتبع' },
  'a besoin de': { en: 'needs', ar: 'يحتاج إلى' },
  'proche de': { en: 'near', ar: 'قريب من' },
  'passe par': { en: 'goes through', ar: 'يمرّ عبر' },
  'peut bénéficier de': { en: 'may benefit from', ar: 'يمكن أن يستفيد من' },
}
export const relation = (lien, lang) => REL[lien]?.[lang] || lien
// A name on the path (secteur, organisme, commodité) in the visitor's language, from the ontology's labels the card carries (`noms`);
// a name it does not translate (a zone) stays as it comes.
export const nom = (text, noms, lang) => noms?.[text]?.[lang] || text
const nf = new Intl.NumberFormat('fr-FR')
const num = (v, unit) => (v == null ? '—' : `${nf.format(v)}${unit}`)

export function shareUrl(card) {
  return `${window.location.origin}${window.location.pathname}#/comparer?lots=${encodeURIComponent(card.lots.map((l) => l.lot_id).join(','))}`
}

export function ComparisonCard({ card, lang, onLot, qr = true }) {
  const s = T[lang] || T.fr
  const lots = card.lots || []
  const dist = ['port', 'autoroute', 'aeroport', 'gare'].filter((k) => lots.some((l) => l.distances_km?.[k] != null))
  const rows = [
    [s.zone, (l) => `${l.zone} · ${l.gouvernorat}`],
    [s.surface, (l) => num(l.surface_m2, ' m²')],
    [s.price, (l) => num(l.prix_m2, ' DT')],
    [s.total, (l) => num(l.prix_total, ' DT')],
    [s.zdr, (l) => (l.zdr ? s.yes : s.no)],
    ...dist.map((k) => [s[k], (l) => num(l.distances_km?.[k], ' km')]),
  ]
  return (
    <section className="card compare" aria-label={s.compare}>
      <header><b>{s.compare}</b></header>
      <div className="table-scroll">
        <table>
          <thead><tr><th />{lots.map((l) => (
            <th key={l.lot_id} scope="col">{s.lot} {l.numero}
              {card.moins_cher === l.lot_id && <span className="tag good">{s.cheapest}</span>}
              {card.plus_grand === l.lot_id && <span className="tag">{s.biggest}</span>}</th>))}</tr></thead>
          <tbody>
            {rows.map(([label, cell]) => <tr key={label}><th scope="row">{label}</th>{lots.map((l) => <td key={l.lot_id}>{cell(l)}</td>)}</tr>)}
            {onLot && <tr className="open-row"><th scope="row" />{lots.map((l) => (
              <td key={l.lot_id}><button type="button" className="ghost small" onClick={() => onLot(l.lot_id)}><MapIcon size={14} />{s.open}</button></td>))}</tr>}
          </tbody>
        </table>
      </div>
      {lots.some((l) => l.zdr) && <p className="muted small">{s.zdrAid}</p>}
      {qr && (
        <details className="share">
          <summary><Phone size={15} />{s.share}</summary>
          <img src={`/api/qr?texte=${encodeURIComponent(shareUrl(card))}`} alt={s.share} width="160" height="160" />
        </details>
      )}
    </section>
  )
}

export function ReasoningCard({ card, lang, onZone }) {
  const s = T[lang] || T.fr
  return (
    <details className="card reasoning">
      <summary><Steps size={15} /><span>{s.why}{card.secteur && <>{colon(lang)}<bdi>{nom(card.secteur, card.noms, lang)}</bdi></>}</span></summary>
      <ol className="path">
        {(card.chemin || []).map((e, i) => (
          <li key={i}>
            <bdi className="node">{nom(e.de, card.noms, lang)}</bdi>
            <span className="rel"><Arrow size={13} className="flip" /><bdi>{relation(e.lien, lang)}</bdi></span>
            {e.zone_id
              ? <button type="button" className="link node" onClick={() => onZone?.(e.zone_id)}><bdi>{e.vers}</bdi>{e.distance_km != null && <span className="dist">{num(e.distance_km, ' km')}</span>}</button>
              : <b className="node"><bdi>{nom(e.vers, card.noms, lang)}</bdi></b>}
          </li>
        ))}
      </ol>
      {sourceLabel(card.source, s) && <p className="muted small">{sourceLabel(card.source, s)}</p>}
    </details>
  )
}
