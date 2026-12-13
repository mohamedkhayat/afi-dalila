import { Columns3 } from 'lucide-react'
import { Arrow, ChevronDown, MapIcon, Phone, Steps } from './icons.jsx'
import { Button } from '@/components/ui/button'
import { CardBox } from '@/components/bits.jsx'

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

// The table every comparison card shares: it scrolls sideways inside its card, the row labels stay put while the lots scroll.
export const TABLE = {
  wrap: 'overflow-x-auto overscroll-x-contain',
  table: 'w-full border-collapse text-[13px]',
  th: 'sticky start-0 z-[1] bg-card px-3.5 py-2 text-start font-medium whitespace-nowrap text-muted-foreground',
  head: 'border-b bg-muted/40 px-3 py-2 text-start align-bottom text-[13px] font-semibold whitespace-nowrap',
  td: 'num px-3 py-2 whitespace-nowrap',
  row: 'border-b last:border-b-0',
}
const Tag = ({ good, children }) => <span className={`ms-1.5 inline-flex h-5 items-center rounded-full border px-1.5 text-[11px] font-medium ${good ? 'border-ok/30 bg-ok-tint text-ok' : 'border-border bg-muted text-muted-foreground'}`}>{children}</span>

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
    <CardBox icon={Columns3} title={s.compare} aria-label={s.compare}>
      <div className={TABLE.wrap}>
        <table className={TABLE.table}>
          <thead><tr><th className={`${TABLE.th} border-b bg-muted/40`} />{lots.map((l) => (
            <th key={l.lot_id} scope="col" className={TABLE.head}>{s.lot} {l.numero}
              {card.moins_cher === l.lot_id && <Tag good>{s.cheapest}</Tag>}
              {card.plus_grand === l.lot_id && <Tag>{s.biggest}</Tag>}</th>))}</tr></thead>
          <tbody>
            {rows.map(([label, cell]) => <tr key={label} className={TABLE.row}><th scope="row" className={TABLE.th}>{label}</th>{lots.map((l) => <td key={l.lot_id} className={TABLE.td}>{cell(l)}</td>)}</tr>)}
            {onLot && <tr><th scope="row" className={TABLE.th} />{lots.map((l) => (
              <td key={l.lot_id} className="px-2 py-2"><Button type="button" variant="outline" size="sm" className="h-7 gap-1 px-2 text-xs" onClick={() => onLot(l.lot_id)}><MapIcon className="size-3.5" />{s.open}</Button></td>))}</tr>}
          </tbody>
        </table>
      </div>
      {lots.some((l) => l.zdr) && <p className="border-t px-3.5 py-2 text-xs text-muted-foreground">{s.zdrAid}</p>}
      {qr && (
        <details className="group/qr border-t">
          <summary className="flex h-10 items-center gap-2 px-3.5 text-[13px] font-medium text-primary hover:bg-muted/50 dark:text-accent-foreground">
            <Phone className="size-4" />{s.share}<ChevronDown className="ms-auto size-4 text-muted-foreground transition-transform group-open/qr:rotate-180" /></summary>
          <div className="px-3.5 pb-3.5"><img src={`/api/qr?texte=${encodeURIComponent(shareUrl(card))}`} alt={s.share} width="160" height="160" className="rounded-lg bg-white p-2 ring-1 ring-border" /></div>
        </details>
      )}
    </CardBox>
  )
}

export function ReasoningCard({ card, lang, onZone }) {
  const s = T[lang] || T.fr
  return (
    <details className="group/why animate-rise overflow-hidden rounded-xl border bg-card">
      <summary className="flex min-h-10 items-center gap-2 px-3.5 py-2 text-[13.5px] font-semibold hover:bg-muted/50">
        <Steps className="size-4 shrink-0 text-primary dark:text-accent-foreground" />
        <span className="min-w-0 flex-1">{s.why}{card.secteur && <>{colon(lang)}<bdi className="font-normal">{nom(card.secteur, card.noms, lang)}</bdi></>}</span>
        <ChevronDown className="size-4 shrink-0 text-muted-foreground transition-transform group-open/why:rotate-180" />
      </summary>
      <ol className="grid gap-1.5 border-t p-3">
        {(card.chemin || []).map((e, i) => (
          <li key={i} className="flex flex-wrap items-center gap-x-2 gap-y-1 rounded-lg bg-muted/60 px-3 py-2 text-[13px]">
            <bdi className="font-semibold">{nom(e.de, card.noms, lang)}</bdi>
            <span className="inline-flex items-center gap-1 text-muted-foreground"><Arrow className="flip size-3.5 text-cyan" /><bdi>{relation(e.lien, lang)}</bdi></span>
            {e.zone_id
              ? <button type="button" className="inline-flex items-center gap-1.5 font-semibold text-primary underline decoration-primary/35 underline-offset-[3px] dark:text-accent-foreground" onClick={() => onZone?.(e.zone_id)}>
                  <bdi>{e.vers}</bdi>{e.distance_km != null && <span className="num text-xs font-normal text-muted-foreground no-underline">{num(e.distance_km, ' km')}</span>}</button>
              : <b className="font-semibold"><bdi>{nom(e.vers, card.noms, lang)}</bdi></b>}
          </li>
        ))}
      </ol>
      {sourceLabel(card.source, s) && <p className="px-3.5 pb-3 text-xs text-muted-foreground">{sourceLabel(card.source, s)}</p>}
    </details>
  )
}
