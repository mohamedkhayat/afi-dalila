import { useEffect, useState } from 'react'
import { promoteur as api } from './api.js'
import { Bell, Check, Close, Plot } from './icons.jsx'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Block, CardBox, NativeSelect, Soft } from '@/components/bits.jsx'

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
    <CardBox icon={Bell} title={s.card}>
      <div className="grid gap-2 p-3.5">
        <p className="text-sm font-medium"><bdi>{criteria(card.criteres, lang)}</bdi></p>
        <p className="text-xs text-muted-foreground">{s.today(card.correspondent_aujourdhui ?? 0)}</p>
        {state === 'created' ? <p className="flex items-center gap-1.5 text-sm font-medium text-ok"><Check className="size-4" />{s.created}</p>
          : <Button type="button" size="sm" className="h-8 justify-self-start" onClick={create}><Bell />{s.create}</Button>}
        {state === 'signin' && <Soft tone="info">{s.signIn}</Soft>}
      </div>
    </CardBox>
  )
}

const Field = ({ label, children }) => <label className="grid min-w-0 gap-1.5 text-[13px] font-medium"><span>{label}</span>{children}</label>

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
  if (!open) return <Button type="button" variant="outline" size="sm" className="h-8 justify-self-start" onClick={() => setOpen(true)}><Bell />{s.add}</Button>
  return (
    <form className="grid gap-3 rounded-xl border bg-muted/30 p-3.5" onSubmit={submit}>
      <p className="text-xs text-muted-foreground">{s.addHint}</p>
      <Field label={s.keys.gouvernorat}><NativeSelect value={f.gouvernorat} onChange={set('gouvernorat')}><option value="">{s.any}</option>{gouvernorats.map((g) => <option key={g}>{g}</option>)}</NativeSelect></Field>
      <div className="grid grid-cols-2 gap-3">
        <Field label={`${s.keys.surface_min} (m²)`}><Input type="number" min="0" step="100" inputMode="numeric" value={f.surface_min} onChange={set('surface_min')} /></Field>
        <Field label={`${s.keys.surface_max} (m²)`}><Input type="number" min="0" step="100" inputMode="numeric" value={f.surface_max} onChange={set('surface_max')} /></Field>
      </div>
      <div className="grid grid-cols-2 gap-3">
        <Field label={`${s.keys.prix_max_m2} (DT)`}><Input type="number" min="0" inputMode="numeric" value={f.prix_max_m2} onChange={set('prix_max_m2')} /></Field>
        <Field label={s.keys.near}><NativeSelect value={f.near} onChange={set('near')}><option value="">{s.anyNear}</option>{Object.entries(s.nearOpts).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</NativeSelect></Field>
      </div>
      {err && <Soft role="alert">{err}</Soft>}
      <div className="flex flex-wrap gap-2"><Button type="submit" size="sm"><Bell />{s.save}</Button><Button type="button" variant="ghost" size="sm" onClick={() => setOpen(false)}>{s.cancel}</Button></div>
    </form>
  )
}

export function MyAlerts({ lang, onLot, gouvernorats }) {
  const s = t(lang)
  const [list, setList] = useState([])
  const reload = () => api.alertes().then(setList).catch(() => setList([]))
  useEffect(() => { reload() }, [])
  return (
    <Block title={s.mine} count={list.length}>
      <NewAlert lang={lang} gouvernorats={gouvernorats} onDone={reload} />
      {list.length === 0 ? <p className="text-sm text-muted-foreground">{s.none}</p> : (
        <ul className="grid gap-2">{list.map((a) => (
          <li key={a.n} className="rounded-xl border bg-card p-3">
            <div className="flex items-start gap-2.5"><Bell className="mt-0.5 size-4 shrink-0 text-primary dark:text-accent-foreground" /><bdi className="min-w-0 flex-1 text-sm font-medium">{criteria(a.criteres, lang)}</bdi>
              <Button type="button" variant="ghost" size="icon" className="-my-1 size-7 text-muted-foreground" onClick={() => api.supprimerAlerte(a.n).then(reload)} aria-label={s.remove} title={s.remove}><Close className="size-4" /></Button></div>
            <p className={a.nouveaux.length ? 'mt-1 ps-6.5 text-xs font-medium text-ok' : 'mt-1 ps-6.5 text-xs text-muted-foreground'}>{s.news(a.nouveaux.length)}</p>
            {a.nouveaux.length > 0 && <div className="mt-1.5 grid ps-4">{a.nouveaux.slice(0, 5).map((l) => (
              <button key={l.lot_id} type="button" className="flex min-h-9 items-center gap-2 rounded-md px-2 text-start text-[13px] hover:bg-accent/60" onClick={() => onLot?.(l.lot_id)}>
                <Plot className="size-4 shrink-0 text-muted-foreground" /><span className="min-w-0 flex-1 truncate">{s.lot} {l.numero} · <bdi>{l.zone}</bdi></span>
                {l.surface_m2 != null && <span dir="ltr" className="num text-xs text-muted-foreground">{nf.format(l.surface_m2)} m²</span>}
              </button>
            ))}</div>}
          </li>
        ))}</ul>
      )}
    </Block>
  )
}
