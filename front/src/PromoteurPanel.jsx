import { Fragment, useEffect, useState } from 'react'
import { Depot } from './Advice.jsx'
import { MyAlerts } from './Alerts.jsx'
import { promoteur as api } from './api.js'
import { Check, File, Pin, Plot, Star as StarIcon, StarFilled } from './icons.jsx'

// Story 105: demo sign-in, favourites, « mes demandes », and the confirm button for a demande Dalila prepared.
// Dalila never submits: confirming only keeps the demande in « mes demandes » for the promoteur to file with the AFI.
const P = {
  fr: {
    space: 'Mon espace promoteur', spaceShort: 'Mon espace', signIn: 'Se connecter', signOut: 'Se déconnecter', ident: 'Identifiant de démonstration',
    demoNote: 'Connexion de démonstration : aucun mot de passe, aucune donnée personnelle.',
    favs: 'Mes favoris', noFavs: 'Aucun favori. Ajoutez une zone ou un lot avec l’étoile.', mine: 'Mes demandes', noMine: 'Aucune demande confirmée.',
    draft: 'Demande préparée par Dalila', missing: 'À compléter', confirm: 'Confirmer ma demande', drop: 'Ignorer',
    neverSubmit: 'Dalila ne dépose rien à votre place : en confirmant, vous la gardez dans « Mes demandes » pour la déposer vous-même auprès de l’AFI.',
    confirmed: 'Confirmée par vous', signInFirst: 'Connectez-vous pour confirmer cette demande.', zone: 'Zone', lot: 'Lot', error: 'Action impossible, réessayez.',
    fields: { lot: 'Lot', zone: 'Zone', gouvernorat: 'Gouvernorat', surface_m2: 'Surface (m²)', societe: 'Société', activite: 'Activité', emplois: 'Emplois', investissement: 'Investissement' },
    favAdd: 'Ajouter aux favoris', favDel: 'Retirer des favoris',
    intro: 'Gardez vos zones et lots favoris, retrouvez les demandes que Dalila prépare avec vous, et confirmez-les vous-même.', signedIn: 'Connecté · démonstration',
    prepare: 'Préparer mon dossier', prepareHint: 'Avant même une demande : la fiche de l’AFI pour votre cas, les pièces à réunir, et la vérification de vos documents.', caseQ: 'Votre lot est en :', cases: { zdr: 'Zone de développement régional', littoral_grand_tunis: 'Littoral ou Grand Tunis' },
    howToFile: 'Comment la déposer', details: 'Détails', draftHint: 'Dalila a rempli ce qu’elle sait. Complétez le reste en lui répondant.',
  },
  en: {
    space: 'My developer space', spaceShort: 'My space', signIn: 'Sign in', signOut: 'Sign out', ident: 'Demo identifier',
    demoNote: 'Demo sign-in: no password, no personal data.',
    favs: 'My favourites', noFavs: 'No favourites yet. Add a zone or lot with the star.', mine: 'My requests', noMine: 'No confirmed request.',
    draft: 'Request prepared by Dalila', missing: 'Still needed', confirm: 'Confirm my request', drop: 'Dismiss',
    neverSubmit: 'Dalila never files anything for you: confirming keeps it in « My requests » so you can file it yourself with the AFI.',
    confirmed: 'Confirmed by you', signInFirst: 'Sign in to confirm this request.', zone: 'Zone', lot: 'Lot', error: 'Could not do that, try again.',
    fields: { lot: 'Lot', zone: 'Zone', gouvernorat: 'Governorate', surface_m2: 'Area (m²)', societe: 'Company', activite: 'Activity', emplois: 'Jobs', investissement: 'Investment' },
    favAdd: 'Add to favourites', favDel: 'Remove from favourites',
    intro: 'Keep your favourite zones and lots, find the requests Dalila prepares with you, and confirm them yourself.', signedIn: 'Signed in · demo',
    prepare: 'Prepare my file', prepareHint: 'Even before a request: AFI’s sheet for your case, the documents to gather, and a check of your documents.', caseQ: 'Your plot is in:', cases: { zdr: 'A regional development zone', littoral_grand_tunis: 'The coast or Greater Tunis' },
    howToFile: 'How to file it', details: 'Details', draftHint: 'Dalila filled in what she knows. Answer her to complete the rest.',
  },
  ar: {
    space: 'فضاء الباعث', spaceShort: 'فضائي', signIn: 'تسجيل الدخول', signOut: 'تسجيل الخروج', ident: 'معرّف تجريبي',
    demoNote: 'دخول تجريبي: بدون كلمة سر وبدون معطيات شخصية.',
    favs: 'مفضّلاتي', noFavs: 'لا توجد مفضّلات. أضف منطقة أو قطعة بالنجمة.', mine: 'طلباتي', noMine: 'لا يوجد طلب مؤكَّد.',
    draft: 'طلب حضّرته دليلة', missing: 'ينقص', confirm: 'تأكيد طلبي', drop: 'تجاهل',
    neverSubmit: 'دليلة لا تودع أي شيء مكانك: بالتأكيد يبقى الطلب في « طلباتي » لتودعه بنفسك لدى الوكالة.',
    confirmed: 'أكّدته أنت', signInFirst: 'سجّل الدخول لتأكيد هذا الطلب.', zone: 'منطقة', lot: 'قطعة', error: 'تعذّر ذلك، أعد المحاولة.',
    fields: { lot: 'القطعة', zone: 'المنطقة', gouvernorat: 'الولاية', surface_m2: 'المساحة (م²)', societe: 'الشركة', activite: 'النشاط', emplois: 'مواطن الشغل', investissement: 'الاستثمار' },
    favAdd: 'إضافة إلى المفضّلات', favDel: 'حذف من المفضّلات',
    intro: 'احتفظ بالمناطق والقطع المفضّلة، واعثر على الطلبات التي تحضّرها دليلة معك، وأكّدها بنفسك.', signedIn: 'متصل · تجريبي',
    prepare: 'تحضير ملفي', prepareHint: 'حتى قبل الطلب: بطاقة الوكالة لحالتك، والوثائق التي يجب جمعها، والتحقق من وثائقك.', caseQ: 'قطعتك في:', cases: { zdr: 'منطقة تنمية جهوية', littoral_grand_tunis: 'الشريط الساحلي أو تونس الكبرى' },
    howToFile: 'كيف تودعه', details: 'التفاصيل', draftHint: 'عبّأت دليلة ما تعرفه. أجبها لإكمال الباقي.',
  },
}
export const pt = (lang) => P[lang] || P.fr

const nf = new Intl.NumberFormat('fr-FR')
const LOCALE = { fr: 'fr-FR', en: 'en-GB', ar: 'ar-TN' }
// the service stores « AAAA-MM-JJ HH:MM:SS » in UTC (SQLite CURRENT_TIMESTAMP): shown in the visitor's own time
export const when = (ts, lang) => {
  const d = new Date(String(ts).replace(' ', 'T') + 'Z')
  return isNaN(d) ? String(ts) : d.toLocaleString(LOCALE[lang] || 'fr-FR', { dateStyle: 'medium', timeStyle: 'short' })
}
const show = (v) => (typeof v === 'number' ? nf.format(v) : String(v))
const TITLE_KEYS = new Set(['lot_id', 'lot', 'zone'])

function Formulaire({ f, s, skip = TITLE_KEYS }) {
  return <dl className="figures">{Object.entries(f).filter(([k]) => !skip.has(k)).map(([k, v]) => <Fragment key={k}><dt>{s.fields[k] || k}</dt><dd dir="auto">{show(v)}</dd></Fragment>)}</dl>
}
const title = (f, s) => [f.lot && `${s.lot} ${f.lot}`, f.zone].filter(Boolean).join(' · ') || s.draft

// the star on a zone or lot; favoris is null when no promoteur is signed in: then no star is shown
export function Star({ lang, favoris, f, onFavori }) {
  if (!favoris) return null
  const s = pt(lang)
  const on = favoris.some((x) => x.type === f.type && x.id === f.id)
  const label = on ? s.favDel : s.favAdd
  return <button type="button" className={`icon star${on ? ' on' : ''}`} aria-pressed={on} aria-label={label} title={label} onClick={() => onFavori(f)}>{on ? <StarFilled /> : <StarIcon />}</button>
}

export default function PromoteurPanel({ lang, me, setMe, favoris, reloadFavoris, draft, setDraft, contact, onZone, onLot, gouvernorats }) {
  const s = pt(lang)
  const [ident, setIdent] = useState('')
  const [caseV, setCaseV] = useState(null)
  const [mine, setMine] = useState([])
  const [err, setErr] = useState(false)
  const reload = () => api.demandes().then(setMine).catch(() => setMine([]))
  useEffect(() => { if (me) reload() }, [me])

  const guard = (p) => p.then(() => setErr(false)).catch(() => setErr(true))
  const signIn = (e) => { e.preventDefault(); if (ident.trim()) guard(api.login(ident.trim()).then((r) => { setMe(r.promoteur_id); reloadFavoris() })) }
  const signOut = () => guard(api.logout().then(() => { setMe(null); setMine([]); reloadFavoris() }))
  const confirm = () => guard(api.confirmer(draft.formulaire).then(() => { setDraft(null); reload() }))

  return (
    <div className="space">
      <header className="zone-head">
        <div className="grow"><h2>{s.space}</h2>{me && <p className="sub">{s.signedIn}</p>}</div>
      </header>
      {err && <p className="softcard" role="alert">{s.error}</p>}

      {draft && (
        <section className="lot-detail draft" aria-live="polite">
          <div className="lot-title"><File size={18} /><h3>{title(draft.formulaire, s)}</h3></div>
          <p className="note">{s.draftHint}</p>
          <Formulaire f={draft.formulaire} s={s} />
          {draft.manque?.length > 0 && <p className="missing"><b>{s.missing}</b> {draft.manque.map((k) => s.fields[k] || k).join(', ')}</p>}
          <p className="note">{s.neverSubmit}</p>
          {!me && <p className="softcard">{s.signInFirst}</p>}
          <div className="actions">
            {me && <button type="button" className="primary" onClick={confirm}><Check size={17} />{s.confirm}</button>}
            <button type="button" className="ghost" onClick={() => setDraft(null)}>{s.drop}</button>
          </div>
        </section>
      )}

      {!me ? (
        <form className="signin" onSubmit={signIn}>
          <p>{s.intro}</p>
          <label>{s.ident}<input value={ident} onChange={(e) => setIdent(e.target.value)} maxLength={64} autoComplete="username" required /></label>
          <button className="primary" type="submit">{s.signIn}</button>
          <p className="note">{s.demoNote}</p>
        </form>
      ) : (
        <>
          <MyAlerts lang={lang} onLot={onLot} gouvernorats={gouvernorats} />
          <section className="block">
            <div className="block-head"><h3>{s.mine} <span className="count">{mine.length}</span></h3></div>
            {mine.length === 0 ? <p className="empty">{s.noMine}</p> : (
              <ul className="demandes">{mine.map((d) => (
                <li key={d.n}>
                  <details className="demande">
                    <summary>
                      <span className="entity-icon"><File size={18} /></span>
                      <span className="entity-body"><b>{title(d.formulaire, s)}</b><span className="entity-facts"><span className="ok"><Check size={13} />{s.confirmed}</span> · <time dateTime={d.ts}>{when(d.ts, lang)}</time></span></span>
                    </summary>
                    <Formulaire f={d.formulaire} s={s} />
                    {d.formulaire.lot_id && <details className="howto">
                      <summary><b>{s.howToFile}</b></summary>
                      <Depot q={{ lot_id: d.formulaire.lot_id }} lang={lang} />
                    </details>}
                  </details>
                </li>
              ))}</ul>
            )}
          </section>
          <section className="block">
            <div className="block-head"><h3>{s.prepare}</h3></div>
            <p className="muted small">{s.prepareHint}</p>
            <div className="case-pick" role="group" aria-label={s.caseQ}><span className="small">{s.caseQ}</span>
              {Object.entries(s.cases).map(([k, l]) => <button key={k} type="button" className={`chip-btn${caseV === k ? ' on' : ''}`} aria-pressed={caseV === k} onClick={() => setCaseV(caseV === k ? null : k)}>{l}</button>)}
            </div>
            {caseV && <Depot q={{ variante: caseV }} lang={lang} />}
          </section>
          <section className="block">
            <div className="block-head"><h3>{s.favs} <span className="count">{favoris.length}</span></h3></div>
            {favoris.length === 0 ? <p className="empty">{s.noFavs}</p> : (
              <ul className="lots">{favoris.map((f) => (
                <li key={f.type + f.id}>
                  <button type="button" className="row" onClick={() => (f.type === 'lot' ? onLot(f.id) : onZone(f.id))}>
                    {f.type === 'lot' ? <Plot size={17} className="row-icon" /> : <Pin size={17} className="row-icon" />}
                    <span className="row-main"><span className="fav-type">{f.type === 'lot' ? s.lot : s.zone}</span> <bdi>{f.label || f.id}</bdi></span>
                    <StarFilled size={15} className="fav-mark" />
                  </button>
                </li>
              ))}</ul>
            )}
          </section>
          <div className="row-actions start"><button type="button" className="ghost" onClick={signOut}>{s.signOut}</button></div>
        </>
      )}
    </div>
  )
}
