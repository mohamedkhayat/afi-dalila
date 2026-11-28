import { Fragment, useEffect, useState } from 'react'
import { promoteur as api } from './api.js'

// Story 105: demo sign-in, favourites, « mes demandes », and the confirm button for a demande Dalila prepared.
// Dalila never submits: confirming only keeps the demande in « mes demandes » for the promoteur to file with the AFI.
const P = {
  fr: {
    space: 'Mon espace promoteur', signIn: 'Se connecter', signOut: 'Se déconnecter', ident: 'Identifiant de démonstration',
    demoNote: 'Connexion de démonstration : aucun mot de passe, aucune donnée personnelle.',
    favs: 'Mes favoris', noFavs: 'Aucun favori. Ajoutez une zone ou un lot avec ☆.', mine: 'Mes demandes', noMine: 'Aucune demande confirmée.',
    draft: 'Demande préparée par Dalila', missing: 'À compléter', confirm: 'Confirmer ma demande', drop: 'Ignorer',
    neverSubmit: 'Dalila ne dépose rien à votre place : en confirmant, vous la gardez dans « Mes demandes » pour la déposer vous-même auprès de l’AFI.',
    confirmed: 'Confirmée par vous', signInFirst: 'Connectez-vous pour confirmer cette demande.', zone: 'Zone', lot: 'Lot', error: 'Action impossible, réessayez.',
    fields: { lot: 'Lot', zone: 'Zone', gouvernorat: 'Gouvernorat', surface_m2: 'Surface (m²)', societe: 'Société', activite: 'Activité', emplois: 'Emplois', investissement: 'Investissement' },
  },
  en: {
    space: 'My developer space', signIn: 'Sign in', signOut: 'Sign out', ident: 'Demo identifier',
    demoNote: 'Demo sign-in: no password, no personal data.',
    favs: 'My favourites', noFavs: 'No favourites yet. Add a zone or lot with ☆.', mine: 'My requests', noMine: 'No confirmed request.',
    draft: 'Request prepared by Dalila', missing: 'Still needed', confirm: 'Confirm my request', drop: 'Dismiss',
    neverSubmit: 'Dalila never files anything for you: confirming keeps it in « My requests » so you can file it yourself with the AFI.',
    confirmed: 'Confirmed by you', signInFirst: 'Sign in to confirm this request.', zone: 'Zone', lot: 'Lot', error: 'Could not do that, try again.',
    fields: { lot: 'Lot', zone: 'Zone', gouvernorat: 'Governorate', surface_m2: 'Area (m²)', societe: 'Company', activite: 'Activity', emplois: 'Jobs', investissement: 'Investment' },
  },
  ar: {
    space: 'فضاء الباعث', signIn: 'تسجيل الدخول', signOut: 'تسجيل الخروج', ident: 'معرّف تجريبي',
    demoNote: 'دخول تجريبي: بدون كلمة سر وبدون معطيات شخصية.',
    favs: 'مفضّلاتي', noFavs: 'لا توجد مفضّلات. أضف منطقة أو قطعة بـ ☆.', mine: 'طلباتي', noMine: 'لا يوجد طلب مؤكَّد.',
    draft: 'طلب حضّرته دليلة', missing: 'ينقص', confirm: 'تأكيد طلبي', drop: 'تجاهل',
    neverSubmit: 'دليلة لا تودع أي شيء مكانك: بالتأكيد يبقى الطلب في « طلباتي » لتودعه بنفسك لدى الوكالة.',
    confirmed: 'أكّدته أنت', signInFirst: 'سجّل الدخول لتأكيد هذا الطلب.', zone: 'منطقة', lot: 'قطعة', error: 'تعذّر ذلك، أعد المحاولة.',
    fields: { lot: 'القطعة', zone: 'المنطقة', gouvernorat: 'الولاية', surface_m2: 'المساحة (م²)', societe: 'الشركة', activite: 'النشاط', emplois: 'مواطن الشغل', investissement: 'الاستثمار' },
  },
}
export const pt = (lang) => P[lang] || P.fr

function Formulaire({ f, s }) {
  return <dl>{Object.entries(f).filter(([k]) => k !== 'lot_id').map(([k, v]) => <Fragment key={k}><dt>{s.fields[k] || k}</dt><dd>{String(v)}</dd></Fragment>)}</dl>
}

export default function PromoteurPanel({ lang, me, setMe, favoris, reloadFavoris, draft, setDraft, onZone, onLot, onClose }) {
  const s = pt(lang)
  const [ident, setIdent] = useState('')
  const [mine, setMine] = useState([])
  const [err, setErr] = useState(false)
  const reload = () => api.demandes().then(setMine).catch(() => setMine([]))
  useEffect(() => { if (me) reload() }, [me])

  const guard = (p) => p.then(() => setErr(false)).catch(() => setErr(true))
  const signIn = (e) => { e.preventDefault(); if (ident.trim()) guard(api.login(ident.trim()).then((r) => { setMe(r.promoteur_id); reloadFavoris() })) }
  const signOut = () => guard(api.logout().then(() => { setMe(null); setMine([]); reloadFavoris() }))
  const confirm = () => guard(api.confirmer(draft.formulaire).then(() => { setDraft(null); reload() }))

  return (
    <aside className="panel" aria-label={s.space}>
      <header><h2>{s.space}</h2><button className="icon" onClick={onClose} aria-label="×">×</button></header>
      {err && <p className="softcard" role="alert">{s.error}</p>}

      {draft && (
        <section className="lotcard" aria-live="polite">
          <h3>{s.draft}</h3>
          <Formulaire f={draft.formulaire} s={s} />
          {draft.manque?.length > 0 && <p className="muted">{s.missing} : {draft.manque.map((k) => s.fields[k] || k).join(', ')}</p>}
          <p className="muted">{s.neverSubmit}</p>
          {me ? <button className="primary" onClick={confirm}>{s.confirm}</button> : <p>{s.signInFirst}</p>}
          <button className="ghost" onClick={() => setDraft(null)}>{s.drop}</button>
        </section>
      )}

      {!me ? (
        <form onSubmit={signIn}>
          <label>{s.ident}<input value={ident} onChange={(e) => setIdent(e.target.value)} maxLength={64} autoComplete="username" /></label>
          <button className="primary" type="submit">{s.signIn}</button>
          <p className="muted">{s.demoNote}</p>
        </form>
      ) : (
        <>
          <section>
            <h3>{s.favs}</h3>
            {favoris.length === 0 ? <p className="empty">{s.noFavs}</p> : (
              <ul className="plain">{favoris.map((f) => (
                <li key={f.type + f.id}><button className="ghost" onClick={() => (f.type === 'lot' ? onLot(f.id) : onZone(f.id))}>{f.type === 'lot' ? s.lot : s.zone} {f.label || f.id}</button></li>
              ))}</ul>
            )}
          </section>
          <section>
            <h3>{s.mine}</h3>
            {mine.length === 0 ? <p className="empty">{s.noMine}</p> : mine.map((d) => (
              <div key={d.n} className="lotcard"><p className="muted">{s.confirmed} · {d.ts}</p><Formulaire f={d.formulaire} s={s} /></div>
            ))}
          </section>
          <button className="ghost" onClick={signOut}>{s.signOut}</button>
        </>
      )}
    </aside>
  )
}
