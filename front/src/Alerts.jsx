import { useEffect, useState } from 'react'
import { promoteur as api } from './api.js'
import { Bell, Check, Close, Plot } from './icons.jsx'

// Promoteur alerts: « préviens-moi si un lot de 3000 m² se libère à Sousse ». Dalila proposes (card in the conversation); the promoteur's
// own button creates it; « Mes alertes » shows the lots that match now and were not there when the alert was made.
const T = {
  fr: { card: 'Alerte proposée', today: (n) => `${n} lot(s) correspondent aujourd'hui ; vous serez prévenu des nouveaux.`, create: 'Créer l\'alerte',
    created: 'Alerte créée : retrouvez-la dans « Mes alertes ».', signIn: 'Connectez-vous dans l\'espace promoteur pour créer l\'alerte.',
    mine: 'Mes alertes', none: 'Aucune alerte. Demandez à Dalila : « préviens-moi si un lot se libère à Sousse ».', news: (n) => (n ? `${n} nouveau(x) lot(s)` : 'Rien de nouveau'),
    remove: 'Supprimer l\'alerte', lot: 'Lot', add: 'Nouvelle alerte', addHint: 'Soyez prévenu dès qu\'un lot qui vous convient se libère.', any: 'Toutes les régions', anyNear: 'Peu importe', save: 'Créer l\'alerte', cancel: 'Annuler', need: 'Choisissez au moins un critère.', nearOpts: { port: 'un port', aeroport: 'un aéroport', autoroute: 'une autoroute', gare: 'une gare' }, keys: { gouvernorat: 'Gouvernorat', zone: 'Zone', surface_min: 'Surface min.', surface_max: 'Surface max.', prix_max_m2: 'Prix max / m²', near: 'Près de' } },
  en: { card: 'Suggested alert', today: (n) => `${n} plot(s) match today; you will be told about new ones.`, create: 'Create the alert',
    created: 'Alert created: see « My alerts ».', signIn: 'Sign in to the developer space to create the alert.',
    mine: 'My alerts', none: 'No alerts. Ask Dalila: « tell me if a plot becomes free in Sousse ».', news: (n) => (n ? `${n} new plot(s)` : 'Nothing new'),
    remove: 'Delete the alert', lot: 'Plot', add: 'New alert', addHint: 'Be told as soon as a plot that suits you becomes free.', any: 'All regions', anyNear: 'Any', save: 'Create the alert', cancel: 'Cancel', need: 'Choose at least one criterion.', nearOpts: { port: 'a port', aeroport: 'an airport', autoroute: 'a highway', gare: 'a station' }, keys: { gouvernorat: 'Governorate', zone: 'Zone', surface_min: 'Min. area', surface_max: 'Max. area', prix_max_m2: 'Max price / m²', near: 'Near' } },
  ar: { card: 'تنبيه مقترح', today: (n) => `${n} قطعة تطابق اليوم؛ سيتم إعلامك بالجديد.`, create: 'إنشاء التنبيه',
    created: 'تم إنشاء التنبيه: تجده في « تنبيهاتي ».', signIn: 'سجّل الدخول في فضاء الباعث لإنشاء التنبيه.',
    mine: 'تنبيهاتي', none: 'لا توجد تنبيهات. اسأل دليلة: « نبّهني إذا تحررت قطعة في سوسة ».', news: (n) => (n ? `${n} قطعة جديدة` : 'لا جديد'),
    remove: 'حذف التنبيه', lot: 'قطعة', add: 'تنبيه جديد', addHint: 'كن أول من يعلم عندما تتحرر قطعة تناسبك.', any: 'كل الجهات', anyNear: 'لا يهم', save: 'إنشاء التنبيه', cancel: 'إلغاء', need: 'اختر معيارًا واحدًا على الأقل.', nearOpts: { port: 'ميناء', aeroport: 'مطار', autoroute: 'طريق سيارة', gare: 'محطة' }, keys: { gouvernorat: 'الولاية', zone: 'المنطقة', surface_min: 'المساحة الدنيا', surface_max: 'المساحة القصوى', prix_max_m2: 'السعر الأقصى / م²', near: 'قرب' } },
}
const t = (lang) => T[lang] || T.fr
const nf = new Intl.NumberFormat('fr-FR')
const UNIT = { surface_min: ' m²', surface_max: ' m²', prix_max_m2: ' DT' }

// « Surface min. : 3 000 m² · Prix max / m² : 80 DT »: the criteria as the promoteur reads them (French puts a space before the colon).
export function criteria(c, lang) {
  const s = t(lang)
  const colon = lang === 'fr' || !T[lang] ? ' : ' : ': '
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

// the promoteur sets an alert from Mon espace too, not only through Dalila
function NewAlert({ lang, gouvernorats = [], onDone }) {
  const s = t(lang)
  const [open, setOpen] = useState(false)
  const [f, setF] = useState({ gouvernorat: '', surface_min: '', surface_max: '', prix_max_m2: '', near: '' })
  const [err, setErr] = useState('')
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const submit = (e) => {
    e.preventDefault()
    const crit = Object.fromEntries(Object.entries(f).filter(([, v]) => v !== '').map(([k, v]) => [k, ['surface_min', 'surface_max', 'prix_max_m2'].includes(k) ? Number(v) : v]))
    if (!Object.keys(crit).length) { setErr(s.need); return }
    api.creerAlerte(crit).then(() => { setOpen(false); setErr(''); setF({ gouvernorat: '', surface_min: '', surface_max: '', prix_max_m2: '', near: '' }); onDone() })
      .catch((x) => setErr(x?.body?.detail ? String(x.body.detail) : s.need))
  }
  if (!open) return <button type="button" className="ghost small add-alert" onClick={() => setOpen(true)}><Bell size={14} />{s.add}</button>
  return (
    <form className="alert-form" onSubmit={submit}>
      <p className="muted small">{s.addHint}</p>
      <label><span>{s.keys.gouvernorat}</span><select value={f.gouvernorat} onChange={set('gouvernorat')}><option value="">{s.any}</option>{gouvernorats.map((g) => <option key={g}>{g}</option>)}</select></label>
      <div className="two">
        <label><span>{s.keys.surface_min} (m²)</span><input type="number" min="0" step="100" inputMode="numeric" value={f.surface_min} onChange={set('surface_min')} /></label>
        <label><span>{s.keys.surface_max} (m²)</span><input type="number" min="0" step="100" inputMode="numeric" value={f.surface_max} onChange={set('surface_max')} /></label>
      </div>
      <div className="two">
        <label><span>{s.keys.prix_max_m2} (DT)</span><input type="number" min="0" inputMode="numeric" value={f.prix_max_m2} onChange={set('prix_max_m2')} /></label>
        <label><span>{s.keys.near}</span><select value={f.near} onChange={set('near')}><option value="">{s.anyNear}</option>{Object.entries(s.nearOpts).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
      </div>
      {err && <p className="softcard small" role="alert">{err}</p>}
      <div className="row-actions start"><button type="submit" className="primary small"><Bell size={14} />{s.save}</button><button type="button" className="ghost small" onClick={() => setOpen(false)}>{s.cancel}</button></div>
    </form>
  )
}

export function MyAlerts({ lang, onLot, gouvernorats }) {
  const s = t(lang)
  const [list, setList] = useState([])
  const reload = () => api.alertes().then(setList).catch(() => setList([]))
  useEffect(() => { reload() }, [])
  return (
    <section className="block">
      <div className="block-head"><h3>{s.mine} <span className="count">{list.length}</span></h3></div>
      <NewAlert lang={lang} gouvernorats={gouvernorats} onDone={reload} />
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
