import { useEffect, useState } from 'react'
import { promoteur as api } from './api.js'
import { Bell, Check, Close, Plot } from './icons.jsx'

// Promoteur alerts: « préviens-moi si un lot de 3000 m² se libère à Sousse ». Dalila proposes (card in the conversation); the promoteur's
// own button creates it; « Mes alertes » shows the lots that match now and were not there when the alert was made.
const T = {
  fr: { card: 'Alerte proposée', today: (n) => `${n} lot(s) correspondent aujourd'hui ; vous serez prévenu des nouveaux.`, create: 'Créer l\'alerte',
    created: 'Alerte créée : retrouvez-la dans « Mes alertes ».', signIn: 'Connectez-vous dans l\'espace promoteur pour créer l\'alerte.',
    mine: 'Mes alertes', none: 'Aucune alerte. Demandez à Dalila : « préviens-moi si un lot se libère à Sousse ».', news: (n) => (n ? `${n} nouveau(x) lot(s)` : 'Rien de nouveau'),
    remove: 'Supprimer l\'alerte', lot: 'Lot', keys: { gouvernorat: 'Gouvernorat', zone: 'Zone', surface_min: 'Surface min.', surface_max: 'Surface max.', prix_max_m2: 'Prix max / m²', near: 'Près de' } },
  en: { card: 'Suggested alert', today: (n) => `${n} plot(s) match today; you will be told about new ones.`, create: 'Create the alert',
    created: 'Alert created: see « My alerts ».', signIn: 'Sign in to the developer space to create the alert.',
    mine: 'My alerts', none: 'No alerts. Ask Dalila: « tell me if a plot becomes free in Sousse ».', news: (n) => (n ? `${n} new plot(s)` : 'Nothing new'),
    remove: 'Delete the alert', lot: 'Plot', keys: { gouvernorat: 'Governorate', zone: 'Zone', surface_min: 'Min. area', surface_max: 'Max. area', prix_max_m2: 'Max price / m²', near: 'Near' } },
  ar: { card: 'تنبيه مقترح', today: (n) => `${n} قطعة تطابق اليوم؛ سيتم إعلامك بالجديد.`, create: 'إنشاء التنبيه',
    created: 'تم إنشاء التنبيه: تجده في « تنبيهاتي ».', signIn: 'سجّل الدخول في فضاء الباعث لإنشاء التنبيه.',
    mine: 'تنبيهاتي', none: 'لا توجد تنبيهات. اسأل دليلة: « نبّهني إذا تحررت قطعة في سوسة ».', news: (n) => (n ? `${n} قطعة جديدة` : 'لا جديد'),
    remove: 'حذف التنبيه', lot: 'قطعة', keys: { gouvernorat: 'الولاية', zone: 'المنطقة', surface_min: 'المساحة الدنيا', surface_max: 'المساحة القصوى', prix_max_m2: 'السعر الأقصى / م²', near: 'قرب' } },
}
const t = (lang) => T[lang] || T.fr
const nf = new Intl.NumberFormat('fr-FR')
const UNIT = { surface_min: ' m²', surface_max: ' m²', prix_max_m2: ' DT' }

// « Surface min. : 3 000 m² · Prix max / m² : 80 DT »: the criteria as the promoteur reads them (French puts a space before the colon).
export function criteria(c, lang) {
  const s = t(lang)
  const colon = (T[lang] ? lang : 'fr') === 'fr' ? ' : ' : ': '
  return Object.entries(c || {}).map(([k, v]) => {
    const val = UNIT[k] && typeof v === 'number' ? `${nf.format(v)}${UNIT[k]}` : v
    return `${s.keys[k] || k}${colon}${val}`
  }).join(' · ')
}

export function AlertCard({ card, lang }) {
  const s = t(lang)
  const [state, setState] = useState(null)  // null | 'created' | 'signin' | 'error'
  const create = () => api.creerAlerte(card.criteres).then(() => setState('created')).catch((e) => setState(e?.status === 401 ? 'signin' : 'error'))
  return (
    <section className="card alert-card">
      <header className="card-head"><Bell size={16} className="row-icon" /><b>{s.card}</b></header>
      <p><bdi>{criteria(card.criteres, lang)}</bdi></p>
      <p className="muted small">{s.today(card.correspondent_aujourdhui ?? 0)}</p>
      {state === 'created' ? <p className="ok"><Check size={14} />{s.created}</p>
        : <button type="button" className="primary small" onClick={create}>{s.create}</button>}
      {state === 'signin' && <p className="softcard">{s.signIn}</p>}
    </section>
  )
}

export function MyAlerts({ lang, onLot }) {
  const s = t(lang)
  const [list, setList] = useState([])
  const reload = () => api.alertes().then(setList).catch(() => setList([]))
  useEffect(() => { reload() }, [])
  return (
    <section className="block">
      <div className="block-head"><h3>{s.mine} <span className="count">{list.length}</span></h3></div>
      {list.length === 0 ? <p className="empty">{s.none}</p> : (
        <ul className="alerts">{list.map((a) => (
          <li key={a.n} className="alert">
            <div className="alert-head"><Bell size={16} className="row-icon" /><bdi className="alert-crit">{criteria(a.criteres, lang)}</bdi>
              <button type="button" className="icon tiny" onClick={() => api.supprimerAlerte(a.n).then(reload)} aria-label={s.remove} title={s.remove}><Close size={14} /></button></div>
            <p className={a.nouveaux.length ? 'ok small' : 'muted small'}>{s.news(a.nouveaux.length)}</p>
            {a.nouveaux.slice(0, 5).map((l) => (
              <button key={l.lot_id} type="button" className="row" onClick={() => onLot?.(l.lot_id)}>
                <Plot size={15} className="row-icon" /><span className="row-main">{s.lot} {l.numero} · <bdi>{l.zone}</bdi></span>
                {l.surface_m2 != null && <span className="row-facts">{nf.format(l.surface_m2)} m²</span>}
              </button>
            ))}
          </li>
        ))}</ul>
      )}
    </section>
  )
}
