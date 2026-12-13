import { useEffect, useState } from 'react'
import { Depot } from './Advice.jsx'
import { MyAlerts } from './Alerts.jsx'
import { promoteur as api } from './api.js'
import { Check, ChevronDown, File, KeyRound, Pin, Plot, Star as StarIcon, StarFilled } from './icons.jsx'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Block, Facts, Soft } from '@/components/bits.jsx'
import { cn } from '@/lib/utils'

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
    prepare: 'Préparer mon dossier', prepareHint: 'Les pièces à réunir pour votre cas, et la vérification de vos documents.', caseQ: 'Votre lot est en :', cases: { zdr: 'Zone de développement régional', littoral_grand_tunis: 'Littoral ou Grand Tunis' },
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
    prepare: 'Prepare my file', prepareHint: 'The documents to gather for your case, and a check of yours.', caseQ: 'Your plot is in:', cases: { zdr: 'A regional development zone', littoral_grand_tunis: 'The coast or Greater Tunis' },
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
    prepare: 'تحضير ملفي', prepareHint: 'الوثائق التي يجب جمعها لحالتك، والتحقق من وثائقك.', caseQ: 'قطعتك في:', cases: { zdr: 'منطقة تنمية جهوية', littoral_grand_tunis: 'الشريط الساحلي أو تونس الكبرى' },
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
  return <Facts items={Object.entries(f).filter(([k]) => !skip.has(k)).map(([k, v]) => [s.fields[k] || k, show(v)])} />
}
const title = (f, s) => [f.lot && `${s.lot} ${f.lot}`, f.zone].filter(Boolean).join(' · ') || s.draft

// the star on a zone or lot; favoris is null when no promoteur is signed in: then no star is shown
export function Star({ lang, favoris, f, onFavori }) {
  if (!favoris) return null
  const s = pt(lang)
  const on = favoris.some((x) => x.type === f.type && x.id === f.id)
  const label = on ? s.favDel : s.favAdd
  return (
    <Button type="button" variant="ghost" size="icon" aria-pressed={on} aria-label={label} title={label} onClick={() => onFavori(f)}
      className={cn('size-10 shrink-0 rounded-full', on ? 'text-action hover:text-action' : 'text-muted-foreground')}>{on ? <StarFilled className="size-5" /> : <StarIcon className="size-5" />}</Button>
  )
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
    <div className="grid gap-6 p-4 sm:p-5">
      <header className="flex items-center gap-3">
        <span className="grid size-10 shrink-0 place-items-center rounded-full bg-accent text-primary dark:text-accent-foreground"><KeyRound className="size-5" /></span>
        <div className="min-w-0 flex-1"><h2 className="text-xl font-semibold tracking-tight">{s.space}</h2>{me && <p className="text-[13px] text-muted-foreground">{s.signedIn}</p>}</div>
      </header>
      {err && <Soft role="alert">{s.error}</Soft>}

      {draft && (
        <section className="grid animate-rise gap-3 rounded-xl border border-action/35 bg-action-tint/60 p-4" aria-live="polite">
          <div className="flex items-center gap-2.5"><span className="grid size-8 place-items-center rounded-lg bg-card text-action-fg ring-1 ring-action/25"><File className="size-4" /></span><h3 className="font-semibold">{title(draft.formulaire, s)}</h3></div>
          <p className="text-[13px] text-muted-foreground">{s.draftHint}</p>
          <div className="rounded-lg bg-card p-3"><Formulaire f={draft.formulaire} s={s} /></div>
          {draft.manque?.length > 0 && <p className="text-[13px]"><b className="font-semibold text-action-fg">{s.missing} :</b> {draft.manque.map((k) => s.fields[k] || k).join(', ')}</p>}
          <p className="text-xs text-muted-foreground">{s.neverSubmit}</p>
          {!me && <Soft tone="info">{s.signInFirst}</Soft>}
          <div className="flex flex-wrap gap-2">
            {me && <Button type="button" onClick={confirm}><Check />{s.confirm}</Button>}
            <Button type="button" variant="ghost" onClick={() => setDraft(null)}>{s.drop}</Button>
          </div>
        </section>
      )}

      {!me ? (
        <form className="grid gap-4 rounded-xl border bg-card p-4" onSubmit={signIn}>
          <p className="text-sm text-muted-foreground">{s.intro}</p>
          <label className="grid gap-1.5 text-[13px] font-medium">{s.ident}<Input value={ident} onChange={(e) => setIdent(e.target.value)} maxLength={64} autoComplete="username" required /></label>
          <Button type="submit" className="justify-self-start">{s.signIn}</Button>
          <p className="text-xs text-muted-foreground">{s.demoNote}</p>
        </form>
      ) : (
        <>
          <MyAlerts lang={lang} onLot={onLot} gouvernorats={gouvernorats} />
          <Block title={s.mine} count={mine.length}>
            {mine.length === 0 ? <p className="text-sm text-muted-foreground">{s.noMine}</p> : (
              <ul className="grid gap-2">{mine.map((d) => (
                <li key={d.n}>
                  <details className="group/dem rounded-xl border bg-card">
                    <summary className="flex items-center gap-3 p-3 hover:bg-muted/40">
                      <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-accent text-primary dark:text-accent-foreground"><File className="size-[18px]" /></span>
                      <span className="grid min-w-0 flex-1"><b className="truncate text-sm font-semibold">{title(d.formulaire, s)}</b>
                        <span className="flex flex-wrap items-center gap-x-1.5 text-xs text-muted-foreground"><span className="inline-flex items-center gap-1 font-medium text-ok"><Check className="size-3.5" />{s.confirmed}</span> · <time dateTime={d.ts}>{when(d.ts, lang)}</time></span></span>
                      <ChevronDown className="size-4 shrink-0 text-muted-foreground transition-transform group-open/dem:rotate-180" />
                    </summary>
                    <div className="grid gap-3 border-t p-3.5">
                      <Formulaire f={d.formulaire} s={s} />
                      {d.formulaire.lot_id && <details className="group/how rounded-lg border">
                        <summary className="flex min-h-10 items-center gap-2 px-3 text-sm font-semibold hover:bg-muted/40">{s.howToFile}<ChevronDown className="ms-auto size-4 text-muted-foreground transition-transform group-open/how:rotate-180" /></summary>
                        <div className="border-t p-3"><Depot q={{ lot_id: d.formulaire.lot_id }} lang={lang} /></div>
                      </details>}
                    </div>
                  </details>
                </li>
              ))}</ul>
            )}
          </Block>
          <Block title={s.prepare}>
            <p className="text-[13px] text-muted-foreground">{s.prepareHint}</p>
            <div className="flex flex-wrap items-center gap-2" role="group" aria-label={s.caseQ}><span className="text-[13px]">{s.caseQ}</span>
              {Object.entries(s.cases).map(([k, l]) => (
                <Button key={k} type="button" variant="outline" size="sm" aria-pressed={caseV === k} onClick={() => setCaseV(caseV === k ? null : k)}
                  className={cn('h-10 rounded-full px-4', caseV === k && 'border-primary bg-accent text-primary hover:bg-accent dark:text-accent-foreground')}>{l}</Button>))}
            </div>
            {caseV && <div className="rounded-xl border bg-card p-3.5"><Depot q={{ variante: caseV }} lang={lang} /></div>}
          </Block>
          <Block title={s.favs} count={favoris.length}>
            {favoris.length === 0 ? <p className="text-sm text-muted-foreground">{s.noFavs}</p> : (
              <ul className="divide-y overflow-hidden rounded-xl border bg-card">{favoris.map((f) => (
                <li key={f.type + f.id}>
                  <button type="button" className="flex min-h-11 w-full items-center gap-3 px-3.5 text-start text-sm hover:bg-accent/60" onClick={() => (f.type === 'lot' ? onLot(f.id) : onZone(f.id))}>
                    {f.type === 'lot' ? <Plot className="size-4 shrink-0 text-muted-foreground" /> : <Pin className="size-4 shrink-0 text-muted-foreground" />}
                    <span className="min-w-0 flex-1 truncate"><span className="text-muted-foreground">{f.type === 'lot' ? s.lot : s.zone}</span> <bdi className="font-medium">{f.label || f.id}</bdi></span>
                    <StarFilled className="size-4 shrink-0 text-action" />
                  </button>
                </li>
              ))}</ul>
            )}
          </Block>
          <Button type="button" variant="ghost" className="justify-self-start text-muted-foreground" onClick={signOut}>{s.signOut}</Button>
        </>
      )}
    </div>
  )
}
