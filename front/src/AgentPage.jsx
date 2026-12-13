import { useCallback, useEffect, useRef, useState } from 'react'
import AfiImg from './AfiImg.jsx'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Progress } from '@/components/ui/progress'
import { Separator } from '@/components/ui/separator'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { Table as T, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Sidebar, SidebarContent, SidebarFooter, SidebarGroup, SidebarGroupContent, SidebarGroupLabel, SidebarHeader, SidebarInset, SidebarMenu, SidebarMenuBadge, SidebarMenuButton, SidebarMenuItem, SidebarProvider, SidebarTrigger } from '@/components/ui/sidebar'
import { NativeSelect, Pill, Soft } from '@/components/bits.jsx'
import { cn } from '@/lib/utils'
import { Cpu, GraduationCap, LogOut, ShieldCheck } from 'lucide-react'
import ModelsPanel from '@/components/models-panel.jsx'
import Gate from './agent/Gate.jsx'
import Activity from './agent/Activity.jsx'
import Health from './agent/Health.jsx'
import { Pager, SearchBox, useSearchPage } from '@/components/data-list.jsx'
import { Globe2, FileText as PageIcon } from 'lucide-react'
import { CHECKS, CyclePanel, LearnInbox, LearnSheet } from './agent/Learn.jsx'
import { ApiError, agent, getToken, setToken } from './api.js'
import { CAPABILITIES, GROUPS, LANG_NAMES, LEARNING_STEPS, NEVER, SCRIPT_NAMES, TAB_INFO, attention, isUnanalysed, plain, sourceState } from './agentData.js'
import { t as tr } from './i18n.js'
import {
  Alert, Arrow, Back, Book, Bulb, Chat, Check, Close, Dashboard, Database, File, Globe, Help, Link, Pencil, Plot, Refresh, Reject, Search,
  Call, LoaderCircle, MapIcon, Plus, Sliders, Steps, ThumbDown, ThumbUp, Users,
} from './icons.jsx'

const TAB_ICON = { modeles: Cpu, rappels: Call, apercu: Dashboard, guide: Book, connaissances: Database, controles: ShieldCheck, analyses: Users, besoins: Bulb, mal: Help, sources: Link, reglages: Sliders }
const CAP_ICON = { search: Search, file: File, steps: Steps, chat: Chat, plot: Plot, pencil: Pencil, globe: Globe, link: Link }
const FILTERS = [['intention', 'Intention'], ['stade', 'Stade'], ['sentiment', 'Sentiment'], ['profil', 'Profil']]

// the service writes UTC, as ISO or « 2026-11-29 00:09:06 »; the agent de l'AFI reads local time
export function quand(v) {
  if (!v) return '—'
  const iso = /[zZ]|[+-]\d\d:?\d\d$/.test(v) ? v : `${String(v).replace(' ', 'T')}Z`
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? String(v) : d.toLocaleString('fr-FR', { dateStyle: 'medium', timeStyle: 'short' })
}
const plural = (n, one, many) => `${n} ${n > 1 ? many : one}`
const KIND = { synonym: 'Mot', connaissance: 'Connaissance', concept: 'Concept', journal: 'Action' }
const CHECK = { support: 'soutien', source: 'source', no_figure: 'sans chiffre', ontology: 'ontologie', regression: 'jeu de test' }
const kindOf = (r) => KIND[r.kind] || r.kind || '—'
const checksOf = (r) => (Array.isArray(r.checks) && r.checks.length ? r.checks.map((c) => CHECK[c] || c).join(' · ') : '—')
const srcOf = (r) => { const v = String(r.source || ''); return v.startsWith('expert:') ? `Expert : ${v.slice(7)}` : v.startsWith('ontologie') ? 'Ontologie' : v ? bare(v) : '—' }
const SOURCE_ACTION = { ajout: 'Ajoutée', retrait: 'Retirée', lecture: 'Lue', lecture_echec: 'Lecture impossible' }
const CAUSE = { delai: 'le site met trop de temps à répondre', injoignable: 'le site est injoignable', introuvable: 'la page n’existe plus (erreur 404)',
  erreur_site: 'le site renvoie une erreur', page_vide: 'la page est vide', refusee: 'adresse refusée par la sécurité', autre: 'erreur inconnue' }
const causeOf = (d) => { const x = String(d || '').toLowerCase(); return /timeout|timed out/.test(x) ? 'delai' : /introuvable|getaddrinfo|connect|refused/.test(x) && !/^refused/.test(x) ? 'injoignable'
  : /http (404|410)/.test(x) ? 'introuvable' : /http \d{3}/.test(x) ? 'erreur_site' : /empty page/.test(x) ? 'page_vide' : /^refused/.test(x) ? 'refusee' : 'autre' }
const bare = (u) => u.replace(/^https?:\/\/(www\.)?/, '')
const tryHref = (q) => `#/?q=${encodeURIComponent(q)}`
// older links (health alerts, « à traiter », buttons) still name the former tabs: each opens its part of the page that took it over
const ALIAS = { apprendre: ['connaissances', 'apprendre'], journal: ['controles', 'journal'], rejetes: ['controles', 'rejetes'] }

/** A two-or-three-way switch inside a page (not another tab in the menu). */
function Seg({ value, onChange, options }) {
  return (
    <div className="flex gap-1 rounded-lg bg-muted p-1 sm:w-fit" role="tablist">{options.map(([k, l, I]) => (
      <button key={k} type="button" role="tab" aria-selected={value === k} onClick={() => onChange(k)}
        className={cn('flex h-9 flex-1 items-center justify-center gap-1.5 rounded-md px-3 text-sm font-medium whitespace-nowrap text-muted-foreground', value === k && 'bg-card text-foreground shadow-xs')}>{I && <I className="size-4" />}{l}</button>))}
    </div>
  )
}

/** The automatic checks every addition passes, in plain words, with how often each one stopped something. */
function ChecksPanel({ candidates, minSupport, go }) {
  const blocked = (k) => candidates.filter((c) => c.failed_check === k).length
  const why = { support: `au moins ${minSupport ?? 'quelques'} visiteurs différents l’ont employé (un ajout fait par vous n’en a pas besoin)`,
    source: 'l’ajout cite l’ontologie, un site partenaire de la liste des sources, ou une personne qui s’en porte garante',
    no_figure: 'aucun prix, surface, délai ni montant : les chiffres viennent toujours de la base de l’AFI',
    ontology: 'le concept existe et l’ajout ne contredit rien de ce que Dalila sait déjà',
    regression: 'Dalila ne répond pas moins bien qu’avant aux questions du jeu de test' }
  return (
    <Panel>
      <PanelTitle action={<LinkBtn className="text-sm" onClick={() => go('reglages')}>Changer le nombre de visiteurs</LinkBtn>}>Les 5 contrôles</PanelTitle>
      <p className="mb-3 text-sm text-muted-foreground">Rien n’est utilisé par Dalila avant d’avoir passé ces 5 contrôles, dans l’ordre. S’il en manque un, l’ajout est refusé et rangé dans « Refusés ».</p>
      <ol className="grid gap-2 sm:grid-cols-2 xl:grid-cols-5">{CHECKS.map(([k, label], i) => {
        const n = blocked(k)
        return (
          <li key={k} className="grid content-start gap-1 rounded-lg border p-3">
            <span className="flex items-center gap-2"><span className="num grid size-6 place-items-center rounded-full bg-primary text-[12px] font-bold text-primary-foreground">{i + 1}</span><b className="text-sm font-semibold">{label}</b></span>
            <span className="text-[13px] text-muted-foreground">Vérifie que {why[k]}.</span>
            <span className={cn('text-[13px] font-medium', n ? 'text-action-fg' : 'text-muted-foreground')}>{n ? `a bloqué ${n} ajout${n > 1 ? 's' : ''}` : 'n’a rien bloqué'}</span>
          </li>)
      })}</ol>
    </Panel>
  )
}

function accessError(e) {
  // two different 401s: the service has no token at all (closed, typing one cannot help) or the token is missing/wrong
  const closed = /aucun jeton/.test(String(e?.body?.detail || ''))
  if (!(e instanceof ApiError && e.status === 401)) return 'Impossible de charger cette liste pour le moment.'
  if (closed) return 'Accès fermé : le service a été démarré sans AFI_AGENT_TOKEN. Redémarrez-le avec AFI_AGENT_TOKEN=… puis saisissez ce jeton en haut à droite.'
  return getToken() ? 'Jeton refusé : vérifiez le jeton saisi en haut à droite.' : 'Jeton requis : saisissez le jeton de l’agent de l’AFI en haut à droite.'
}

const Status = ({ tone, children }) => <Pill tone={tone}>{children}</Pill>
const EmptyState = ({ icon: Icon = Check, children }) => (
  <div className="flex flex-col items-center gap-2 rounded-xl border border-dashed bg-card/50 px-6 py-10 text-center">
    <span className="grid size-10 place-items-center rounded-full bg-muted text-muted-foreground"><Icon className="size-5" /></span>
    <p className="max-w-prose text-sm text-muted-foreground">{children}</p>
  </div>
)
const Panel = ({ className, children, ...p }) => <section className={cn('rounded-xl border bg-card p-5', className)} {...p}>{children}</section>
const PanelTitle = ({ children, id, action }) => <div className="mb-3 flex items-center gap-2"><h2 id={id} className="text-[15px] font-semibold">{children}</h2>{action && <div className="ms-auto">{action}</div>}</div>
const LinkBtn = ({ className, ...p }) => <button type="button" className={cn('font-medium text-primary underline-offset-4 hover:underline dark:text-accent-foreground', className)} {...p} />
const Field = ({ label, hint, className, children }) => (
  <label className={cn('grid min-w-0 gap-1.5 text-[13px] font-medium', className)}><span>{label}</span>{children}{hint && <small className="text-[13px] font-normal text-muted-foreground">{hint}</small>}</label>
)
const Code = ({ children, ...p }) => <code className="rounded bg-muted px-1.5 py-0.5 text-[13px]" {...p}>{children}</code>
const When = ({ v }) => <span className="whitespace-nowrap">{quand(v)}</span>

function Table({ rows, cols, action, empty, pageSize = 15, placeholder = 'Rechercher dans cette liste…' }) {
  const sp = useSearchPage(rows, { pageSize })
  if (!rows?.length) return <EmptyState>{empty}</EmptyState>
  return (
    <div className="grid gap-3">
    {rows.length > 8 && <SearchBox s={sp} placeholder={placeholder} />}
    {sp.total === 0 ? <EmptyState icon={Search}>Rien ne correspond à « {sp.q} ».</EmptyState> : (
    <div className="overflow-hidden rounded-xl border bg-card">
      <T>
        <TableHeader className="bg-muted/50"><TableRow className="hover:bg-transparent">{cols.map(([k, label]) => <TableHead key={k} className="h-10 text-[13px] font-semibold text-muted-foreground">{label}</TableHead>)}{action && <TableHead><span className="sr-only">Actions</span></TableHead>}</TableRow></TableHeader>
        <TableBody>{sp.rows.map((r, i) => (
          <TableRow key={r.id ?? r.version ?? r.url ?? i}>
            {cols.map(([k, , render]) => <TableCell key={k} className="max-w-[28rem] align-top whitespace-normal">{render ? render(r) : Array.isArray(r[k]) ? r[k].join(', ') || '—' : String(r[k] ?? '—')}</TableCell>)}
            {action && <TableCell className="text-end align-top">{action(r)}</TableCell>}
          </TableRow>))}
        </TableBody>
      </T>
    </div>)}
    <Pager s={sp} />
    </div>
  )
}

/** A list of cards with the same search and pages as the tables. */
function PagedList({ rows, children, pageSize = 10, placeholder = 'Rechercher…', text }) {
  const sp = useSearchPage(rows, { pageSize, text })
  return (
    <div className="grid gap-3">
      {rows.length > 5 && <SearchBox s={sp} placeholder={placeholder} />}
      {sp.total === 0 ? <EmptyState icon={Search}>Rien ne correspond à « {sp.q} ».</EmptyState> : children(sp.rows)}
      <Pager s={sp} />
    </div>
  )
}

/** Add a source: one page, or a whole site read politely (robots.txt respected, a pause between pages, a page budget). */
function SourceForm({ act, reread, maxDefault }) {
  const [url, setUrl] = useState('')
  const [nom, setNom] = useState('')
    const [site, setSite] = useState(true)
  const [pages, setPages] = useState(maxDefault || 25)
  const submit = (e) => {
    e.preventDefault()
    act(() => (site ? agent.addSite(url.trim(), nom.trim() || null, Number(pages)) : agent.addSource(url.trim(), nom.trim() || null)),
      site ? 'Site ajouté : sa lecture commence, page après page. Son état s’affiche dans la liste.' : 'Page ajoutée : elle est lue tout de suite.')
      .then(() => { setUrl(''); setNom('') })
  }
  return (
    <form className="grid gap-4 rounded-xl border bg-card p-5" onSubmit={submit}>
      <h2 className="flex items-center gap-2 text-[15px] font-semibold"><Plus className="size-4" />Ajouter une source</h2>
      <div className="grid gap-2 sm:grid-cols-2" role="radiogroup" aria-label="Que lire ?">
        {[[true, 'Tout le site', 'Dalila lit les pages du site sous cette adresse, poliment : elle respecte ses règles (robots.txt), attend entre deux pages, et s’arrête au nombre de pages choisi.', Globe2],
          [false, 'Une seule page', 'Seulement la page de cette adresse (ou un PDF).', PageIcon]].map(([v, l, d, I]) => (
          <button key={l} type="button" role="radio" aria-checked={site === v} onClick={() => setSite(v)}
            className={cn('grid gap-1 rounded-xl border p-3.5 text-start transition-colors hover:border-primary/50', site === v && 'border-primary bg-accent')}>
            <span className="flex items-center gap-2 font-semibold"><I className="size-4" />{l}</span><span className="text-[13px] text-muted-foreground">{d}</span></button>))}
      </div>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-[2fr_1fr_auto]">
        <Field label={site ? 'Adresse du site (ou d’une de ses rubriques)' : 'Adresse de la page'}><Input type="url" required placeholder="https://www.exemple.tn/investir/" value={url} onChange={(e) => setUrl(e.target.value)} /></Field>
        <Field label="Nom (facultatif)"><Input value={nom} onChange={(e) => setNom(e.target.value)} placeholder="ex. APII" /></Field>
        {site && <Field label="Pages au plus"><Input type="number" min="1" max="200" value={pages} onChange={(e) => setPages(e.target.value)} className="w-24" /></Field>}
      </div>
      <div className="flex flex-wrap items-center gap-3 border-t pt-4"><p className="min-w-0 flex-1 text-[13px] text-muted-foreground">Seules les adresses publiques sont acceptées. Les textes sont nettoyés : aucun prix ni consigne d’un site n’est jamais suivi.</p>
        <Button type="button" variant="outline" onClick={reread}><Refresh />Relire toutes</Button>
        <Button type="submit">Ajouter</Button></div>
    </form>
  )
}

function PageTitle({ icon: Icon, title, children }) {
  return (
    <header className="grid gap-1.5">
      <h1 className="flex items-center gap-2.5 text-2xl font-semibold tracking-tight">{Icon && <Icon className="size-6 text-primary dark:text-accent-foreground" />}{title}</h1>
      {children && <p className="max-w-3xl text-sm text-pretty text-muted-foreground">{children}</p>}
    </header>
  )
}
const TabHead = ({ tab }) => <PageTitle icon={TAB_ICON[tab]} title={TAB_INFO[tab].title}>{TAB_INFO[tab].lede}</PageTitle>

function Overview({ sum, go, run }) {
  const items = attention(sum)
  const analysed = (sum.analyses || []).filter((a) => !isUnanalysed(a)).length
  const active = (sum.knowledge || []).filter((k) => k.active)
  const version = Math.max(0, ...(sum.knowledge || []).map((k) => k.version || 0), ...(sum.journal || []).map((j) => j.version || 0))
  const sourcesOk = (sum.sources || []).filter((s) => s.etat === 'ok')
  const lastRead = sourcesOk.map((s) => s.derniere_lecture).filter(Boolean).sort().pop()
  const st = sum.settings?.valeurs
  const kpis = [
    ['À traiter', items.length, items.length ? 'voir la liste ci-dessous' : 'rien en attente', Alert, items.length > 0],
    ['Conversations', sum.analyses?.length, sum.analyses ? `${analysed} analysée${analysed > 1 ? 's' : ''}` : null, Users],
    ['Ce qu’elle a appris', sum.knowledge ? active.length : null, sum.knowledge ? (active.length ? 'mots et connaissances en service' : 'rien pour le moment') : null, Database],
    ['Sources lues', sum.sources ? `${sourcesOk.length}/${sum.sources.length}` : null, lastRead ? `dernière lecture ${quand(lastRead)}` : null, Link],
  ]
  return (
    <div className="grid gap-6">
      <PageTitle title="Vue d’ensemble">D’abord : est-ce que tout fonctionne ? Ensuite : ce qui attend une personne, et l’activité des visiteurs.</PageTitle>
      <Health go={go} />
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {kpis.map(([label, v, sub, Icon, hot]) => (
          <div key={label} className={cn('rounded-xl border bg-card p-4', hot && 'border-action/35')}>
            <p className="flex items-center gap-2 text-[13px] text-muted-foreground"><Icon className={cn('size-4', hot && 'text-action-fg')} />{label}</p>
            <p className={cn('num mt-1.5 text-3xl font-semibold tracking-tight', hot && 'text-action-fg')}>{v ?? '—'}</p>
            {sub && <p className="mt-0.5 truncate text-[13px] text-muted-foreground">{sub}</p>}
          </div>))}
      </div>
      <Activity />
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <Panel aria-labelledby="ov-todo" className="p-0">
          <div className="border-b px-5 py-3.5"><h2 id="ov-todo" className="text-[15px] font-semibold">À traiter</h2></div>
          {items.length ? (
            <ul className="divide-y">{items.map((i) => (
              <li key={i.key} className="flex flex-wrap items-center gap-3 px-5 py-3">
                <span className={cn('grid size-8 shrink-0 place-items-center rounded-full', i.level === 'alerte' ? 'bg-action-tint text-action-fg' : i.level === 'info' ? 'bg-muted text-muted-foreground' : 'bg-accent text-primary dark:text-accent-foreground')}>
                  {i.level === 'alerte' ? <Alert className="size-4" /> : i.level === 'info' ? <Reject className="size-4" /> : <Help className="size-4" />}</span>
                <span className="min-w-0 flex-1 text-sm">{i.text(i.count)}</span>
                <span className="flex gap-1.5 max-sm:basis-full max-sm:ps-11">
                  {i.run && <Button type="button" size="sm" className="h-8" onClick={run}><Refresh />Analyser</Button>}
                  <Button type="button" variant="outline" size="sm" className="h-8" onClick={() => go(i.tab)}>Voir<Arrow className="flip" /></Button>
                </span>
              </li>))}
            </ul>
          ) : <div className="p-5"><EmptyState>Rien ne vous attend : aucune source en échec, aucune question mal comprise, toutes les conversations sont analysées.</EmptyState></div>}
        </Panel>

        <aside className="flex flex-col items-start gap-3 rounded-xl border border-primary/20 bg-accent/60 p-5">
          <span className="grid size-10 place-items-center rounded-lg bg-primary text-primary-foreground"><Book className="size-5" /></span>
          <div><h2 className="text-[15px] font-semibold">Nouveau sur cette page ?</h2><p className="mt-1 text-sm text-muted-foreground">Ce que Dalila sait faire pour un investisseur, ce qu’elle ne fait jamais, et comment elle apprend sous votre contrôle.</p></div>
          <Button type="button" onClick={() => go('guide')}>Lire le guide<Arrow className="flip" /></Button>
        </aside>
      </div>
    </div>
  )
}

function Guide({ go }) {
  return (
    <div className="grid gap-8">
      <PageTitle icon={Book} title="Guide de Dalila">Dalila est l’agente conversationnelle de l’AFI, à côté de la carte des zones industrielles. Elle répond aux investisseurs avec les
        données de l’AFI, les cahiers des charges et les sources partenaires, et les mène jusqu’au bon service. Voici ce qu’elle fait, ce
        qu’elle ne fait jamais, et votre rôle.</PageTitle>

      <section aria-labelledby="g-can" className="grid gap-3">
        <h2 id="g-can" className="text-lg font-semibold">Ce qu’elle fait pour un investisseur</h2>
        <ul className="grid grid-cols-1 gap-3 md:grid-cols-2">{CAPABILITIES.map((c) => {
          const Icon = CAP_ICON[c.icon]
          return (
            <li key={c.title} className="flex gap-3.5 rounded-xl border bg-card p-4">
              <span className="grid size-10 shrink-0 place-items-center rounded-lg bg-accent text-primary dark:text-accent-foreground"><Icon className="size-5" /></span>
              <div className="grid min-w-0 gap-1.5">
                <h3 className="font-semibold">{c.title}</h3>
                <p className="text-sm text-muted-foreground">{c.text}</p>
                <a className="group mt-1 grid gap-1 rounded-lg border border-dashed px-3 py-2 text-sm transition-colors hover:border-primary/50 hover:bg-accent/50" href={tryHref(c.try)}>
                  <bdi>« {c.try} »</bdi>
                  <span className="inline-flex items-center gap-1 text-[13px] font-semibold text-primary dark:text-accent-foreground">Essayer sur la carte<Arrow className="flip size-3.5" /></span></a>
              </div>
            </li>)
        })}</ul>
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Panel aria-labelledby="g-never">
          <PanelTitle id="g-never">Ce qu’elle ne fait jamais</PanelTitle>
          <ul className="grid gap-2.5 text-sm">{NEVER.map((n) => <li key={n} className="flex items-start gap-2.5"><Close className="mt-0.5 size-4 shrink-0 text-action-fg" />{n}</li>)}</ul>
        </Panel>
        <Panel aria-labelledby="g-data">
          <PanelTitle id="g-data">Ce qu’elle consulte</PanelTitle>
          <ul className="grid gap-2.5 text-sm [&_svg]:mt-0.5 [&_svg]:size-4 [&_svg]:shrink-0 [&_svg]:text-primary dark:[&_svg]:text-accent-foreground [&>li]:flex [&>li]:items-start [&>li]:gap-2.5">
            <li><Database />La base de l’AFI : zones, lots, surfaces, prix, commodités et distances.</li>
            <li><File />Les cahiers des charges des zones : règles par sous-zone, article et page.</li>
            <li><Steps />L’ontologie : secteurs, organismes, commodités et services, dans huit langues.</li>
            <li><Link /><span>Les sources partenaires de l’onglet <LinkBtn onClick={() => go('sources')}>Sources</LinkBtn>.</span></li>
            <li><Chat />Les fiches des services de l’AFI : conditions, étapes, pièces, frais.</li>
            <li><Alert />Si le modèle ne répond pas, elle répond encore aux recherches de lots en mode simplifié, à partir de la base de l’AFI seule, et le dit.</li>
          </ul>
        </Panel>
      </div>

      <section aria-labelledby="g-learn" className="grid gap-3">
        <h2 id="g-learn" className="text-lg font-semibold">Comment elle apprend, sous votre contrôle</h2>
        <ol className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5">{LEARNING_STEPS.map(([t, d], i) => (
          <li key={t} className="rounded-xl border bg-card p-4"><span className="num mb-2 grid size-7 place-items-center rounded-full bg-primary text-[13px] font-bold text-primary-foreground">{i + 1}</span>
            <b className="font-semibold">{t}</b><p className="mt-1 text-sm text-muted-foreground">{d}</p></li>))}</ol>
        <p className="text-sm text-muted-foreground">À surveiller : <LinkBtn onClick={() => go('journal')}>Contrôles</LinkBtn> (ce qui a été publié ou refusé),{' '}
          <LinkBtn onClick={() => go('mal')}>Mal compris</LinkBtn> et{' '}
          <LinkBtn onClick={() => go('besoins')}>Besoins</LinkBtn> (ce qui manque).</p>
      </section>
    </div>
  )
}

// one conversation, turn by turn: what the visitor asked (anonymised), what Dalila answered, the steps she took, the visitor's rating
function ConversationView({ session, onClose, onLearn }) {
  const [conv, setConv] = useState(null)
  const [err, setErr] = useState('')
  const panel = useRef(null)
  useEffect(() => { if (conv) requestAnimationFrame(() => { if (panel.current) panel.current.scrollTop = panel.current.scrollHeight }) }, [conv])  // opens on the latest exchange
  useEffect(() => { agent.conversation(session).then(setConv).catch((e) => setErr(e?.status === 404 ? 'Conversation introuvable.' : 'Impossible de lire cette conversation pour le moment.')) }, [session])
  const tools = tr('fr').tool
  return (
    <Sheet open onOpenChange={(o) => { if (!o) onClose() }}>
      <SheetContent ref={panel} className="w-full gap-0 overflow-y-auto sm:max-w-[560px]">
        <SheetHeader className="border-b">
          <SheetTitle>Conversation <Code>{session.slice(0, 8)}</Code></SheetTitle>
          <SheetDescription>{conv ? `${plural(conv.tours.length, 'échange', 'échanges')} · ${quand(conv.tours[0]?.quand)}` : 'Chargement…'}</SheetDescription>
        </SheetHeader>
        <div className="grid gap-4 p-4">
          <p className="rounded-lg bg-muted/70 px-3 py-2 text-[13px] text-muted-foreground">Questions et réponses anonymisées (téléphones, CIN, RNE, e-mails et noms donnés en se présentant sont retirés). Les réponses sont gardées depuis le 29/11 ; les plus anciennes n’ont que la question.</p>
          {err && <Soft role="alert">{err}</Soft>}
          {conv && (
            <ol className="grid gap-5">{conv.tours.map((t) => (
              <li key={t.log_id} className="grid gap-2.5 border-b pb-5 last:border-b-0">
                <div className="grid gap-1.5">
                  <p className="flex flex-wrap items-center gap-1.5 text-[13px] text-muted-foreground">{quand(t.quand)} · {LANG_NAMES[t.langue] || t.langue}{t.ecriture ? ` · ${SCRIPT_NAMES[t.ecriture] || t.ecriture}` : ''}
                    {!t.compris && <Status tone="warn">non comprise</Status>}</p>
                  <p className="justify-self-start rounded-2xl rounded-es-md bg-primary px-3.5 py-2 text-sm whitespace-pre-line text-primary-foreground" dir="auto">{t.question}</p>
                  {(!t.compris || (t.avis ?? 0) < 0) && <Button type="button" variant="outline" size="sm" className="h-7 justify-self-start text-[13px]" onClick={() => onLearn({ question: t.question, label: t.question, kind: 'connaissance' })}><GraduationCap className="size-3.5" />Apprendre de cette question</Button>}
                </div>
                <div className="grid gap-2 border-s-2 ps-3.5">
                  {t.etapes?.length > 0 && <p className="flex flex-wrap gap-1">{t.etapes.map((e) => <Status key={e} tone="info">{tools[e] || e}</Status>)}</p>}
                  {t.reponse ? <p className="text-sm leading-relaxed whitespace-pre-line" dir="auto">{plain(t.reponse)}</p> : <p className="text-[13px] text-muted-foreground">Réponse non gardée.</p>}
                  {t.avis != null && t.avis !== 0 && (
                    <p className={cn('flex flex-wrap items-center gap-1.5 text-[13px] font-semibold', t.avis > 0 ? 'text-ok' : 'text-action-fg')}>{t.avis > 0 ? <ThumbUp className="size-3.5" /> : <ThumbDown className="size-3.5" />}{t.avis > 0 ? 'Utile' : 'Pas utile'}
                      {t.commentaire && <span className="font-normal text-foreground" dir="auto"> : « {t.commentaire} »</span>}</p>)}
                </div>
              </li>))}
            </ol>)}
        </div>
      </SheetContent>
    </Sheet>
  )
}

const STT_LABEL = { routed: 'Automatique, selon la langue (conseillé)', 'faster-whisper': 'Whisper pour toutes les langues', fake: 'Démonstration (sans micro réel)', off: 'Désactivé : pas de micro' }
const TTS_LABEL = { piper: 'Voix de Dalila (conseillé)', fake: 'Démonstration', off: 'Désactivée : réponses écrites' }

// Réglages: what the agent de l'AFI may change, in four plain sections, each saved on its own.
function Settings({ data, act, go }) {
  const v = data.valeurs
  const [contact, setContact] = useState(null)
  useEffect(() => { agent.contact().then(setContact).catch(() => setContact({})) }, [])
  const Section = ({ title, desc, children, onSubmit }) => (
    <form className="grid gap-4 rounded-xl border bg-card p-5" onSubmit={(e) => { e.preventDefault(); onSubmit(new FormData(e.currentTarget)) }}>
      <div><h2 className="text-[15px] font-semibold">{title}</h2>{desc && <p className="mt-0.5 text-sm text-muted-foreground">{desc}</p>}</div>
      {children}
      <div className="flex justify-end border-t pt-4"><Button type="submit">Enregistrer</Button></div>
    </form>
  )
  const nums = (keys) => keys.map((k) => { const n = data.nombres?.[k]; return n && (
    <Field key={k} label={n.libelle} hint={`Entre ${n.min} et ${n.max} · conseillé : ${n.defaut}`}><Input name={k} type="number" min={n.min} max={n.max} defaultValue={v[k] ?? n.defaut} className="w-32" /></Field>) })
  const asNums = (f, keys) => Object.fromEntries(keys.filter((k) => f.get(k) !== null && f.get(k) !== '').map((k) => [k, Number(f.get(k))]))
  return (
    <div className="grid gap-5">
      <p className="flex flex-wrap items-center gap-2 rounded-xl border bg-card px-4 py-3 text-sm">Les modèles (principal : <code className="rounded bg-muted px-1.5 text-[13px]">{v.llm_main}</code>, juge : <code className="rounded bg-muted px-1.5 text-[13px]">{v.llm_judge}</code>) se choisissent dans
        <button type="button" className="font-semibold text-primary hover:underline dark:text-accent-foreground" onClick={() => go('modeles')}>Modèles</button>.</p>
      <Section title="Coordonnées de l’AFI" desc="Ce que Dalila donne aux visiteurs quand elle ne peut pas les aider, et pour être rappelé." onSubmit={(f) => act(() => agent.saveContact(Object.fromEntries(f)), 'Coordonnées enregistrées.')}>
        {contact ? <div className="grid gap-3 sm:grid-cols-2">
          {[['nom', 'Nom affiché', 'Agence Foncière Industrielle'], ['telephone', 'Téléphone', '+216 …'], ['email', 'E-mail', 'contact@…'], ['url', 'Site', 'https://…'], ['adresse', 'Adresse', ''], ['horaires', 'Horaires d’accueil', 'du lundi au vendredi, 8 h – 17 h']].map(([k, l, ph]) => (
            <Field key={k} label={l}><Input name={k} defaultValue={contact[k] || ''} placeholder={ph} /></Field>))}
        </div> : <div className="h-24 animate-pulse rounded-lg bg-muted" />}
      </Section>
      <Section title="Voix et langues" desc="Comment Dalila écoute et parle, et dans quelles langues les visiteurs peuvent lui écrire."
        onSubmit={(f) => act(() => agent.saveSettings({ stt: f.get('stt'), tts: f.get('tts'), langs_active: f.getAll('langs') }), 'Réglages enregistrés : ils s’appliquent tout de suite.')}>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Écouter les visiteurs" hint="La langue est reconnue d’abord, puis le meilleur moteur écrit le texte, tunisien compris."><NativeSelect name="stt" defaultValue={v.stt}>{data.choix.stt.map((c) => <option key={c} value={c}>{STT_LABEL[c] || c}</option>)}</NativeSelect></Field>
          <Field label="Lire les réponses à voix haute" hint="Désactivée : les réponses restent seulement écrites."><NativeSelect name="tts" defaultValue={v.tts}>{data.choix.tts.map((c) => <option key={c} value={c}>{TTS_LABEL[c] || c}</option>)}</NativeSelect></Field>
        </div>
        <fieldset className="grid gap-2"><legend className="mb-2 text-[13px] font-medium">Langues proposées aux visiteurs</legend><div className="flex flex-wrap gap-2">{data.choix.langs_active.map((l) => (
          <label key={l} className="flex h-10 items-center gap-2 rounded-full border bg-card px-4 text-sm has-[:checked]:border-primary has-[:checked]:bg-accent"><input type="checkbox" name="langs" value={l} defaultChecked={v.langs_active.includes(l)} className="size-4 accent-[var(--primary)]" /> {LANG_NAMES[l] || l}</label>))}</div></fieldset>
      </Section>
      <Section title="Apprentissage et sources" desc="Quand Dalila apprend seule un mot, et à quel rythme elle relit les sites partenaires."
        onSubmit={(f) => act(() => agent.saveSettings(asNums(f, ['learn_min_support', 'sources_max_age_days', 'site_max_pages'])), 'Réglages enregistrés.')}>
        <div className="grid gap-4 sm:grid-cols-3">{nums(['learn_min_support', 'sources_max_age_days', 'site_max_pages'])}</div>
      </Section>
      <Section title="Seuils d’alerte" desc="Quand la vue d’ensemble doit vous prévenir qu’une part trop grande des visiteurs n’est pas bien servie."
        onSubmit={(f) => act(() => agent.saveSettings(asNums(f, ['seuil_non_compris', 'seuil_pas_utile'])), 'Seuils enregistrés.')}>
        <div className="grid gap-4 sm:grid-cols-2">{nums(['seuil_non_compris', 'seuil_pas_utile'])}</div>
      </Section>
      <p className="text-[13px] text-muted-foreground">L’accès à cette page reste protégé par le code d’accès du serveur ; il ne se change pas ici.</p>
    </div>
  )
}

// the judge writes codes (« recherche_lot »): read as words
const human = (v) => (v ? String(v).replace(/_/g, ' ') : '—')

function Analyses({ data, all, filters, setFilters, run, onRead, job }) {
  const waiting = all.filter(isUnanalysed).length
  const hasValues = all.some((a) => !isUnanalysed(a))
  const cell = (k, render) => (a) => (isUnanalysed(a) ? '' : render ? render(a) : human(a[k]))
  return (
    <>
      <div className="flex flex-wrap items-center gap-3">
        <p className="text-sm"><b className="font-semibold">{plural(all.length, 'conversation', 'conversations')}</b> · {all.length - waiting} analysée{all.length - waiting > 1 ? 's' : ''}
          {waiting > 0 && <> · <span className="font-medium text-action-fg">{waiting} en attente</span></>}</p>
        <Button type="button" className="ms-auto" variant={waiting && !job?.en_cours ? 'default' : 'outline'} onClick={run} disabled={!!job?.en_cours || !waiting}>
          {job?.en_cours ? <LoaderCircle className="animate-spin" /> : <Refresh />}{job?.en_cours ? `Analyse en cours : ${job.faites} / ${job.total}` : waiting ? 'Analyser les nouvelles conversations' : 'Tout est analysé'}</Button>
      </div>
      {job?.en_cours && <Progress value={Math.round(100 * job.faites / Math.max(1, job.total))} aria-valuemin={0} aria-valuemax={job.total} aria-valuenow={job.faites} />}
      {!job?.en_cours && waiting > 0 && <p className="max-w-3xl text-[13px] text-muted-foreground">Le modèle lit chaque conversation et en tire le profil du visiteur, son intention, le stade de son projet, son sentiment, son besoin et les questions restées sans réponse. Une conversation à la fois, seulement quand le GPU est libre ; vous pouvez quitter cette page pendant l’analyse.</p>}
      {hasValues && (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">{FILTERS.map(([k, l]) => (
          <Field key={k} label={l}>
            <NativeSelect value={filters[k] || ''} onChange={(e) => setFilters({ ...filters, [k]: e.target.value })}>
              <option value="">Tous</option>
              {[...new Set(all.map((a) => a[k]).filter(Boolean))].map((v) => <option key={v} value={v}>{human(v)}</option>)}
            </NativeSelect></Field>))}
        </div>
      )}
      {!data.length ? <EmptyState icon={Users}>{all.length ? 'Aucune conversation ne correspond à ces filtres.' : TAB_INFO.analyses.empty}</EmptyState> : (
        <Table rows={data.map((a) => ({ ...a, id: a.session }))} cols={[
          ['session', 'Conversation', (a) => <span className="flex items-center gap-2"><Code title={a.session}>{a.session.slice(0, 8)}</Code>
            <Button type="button" variant="outline" size="sm" className="h-7 px-2 text-[13px]" onClick={() => onRead(a.session)}><Chat className="size-3.5" />Lire</Button></span>],
          ['profil', 'Profil', (a) => (isUnanalysed(a) ? <Status tone="off">Pas encore analysée</Status> : human(a.profil))],
          ['intention', 'Intention', cell('intention')],
          ['stade', 'Stade', cell('stade')],
          ['sentiment', 'Sentiment', cell('sentiment')],
          ['besoin', 'Besoin', cell('besoin', (a) => <span dir="auto">{a.besoin || '—'}</span>)],
          ['questions_sans_reponse', 'Questions sans réponse', cell('q', (a) => <span dir="auto">{(a.questions_sans_reponse || []).join(' · ') || '—'}</span>)],
        ]} />
      )}
    </>
  )
}

export default function AgentPage() {
  const [tab, setTab] = useState('apercu')
  const [loaded, setLoaded] = useState({ tab: null, v: null })  // each list remembers the tab it was loaded for (fast switches, late answers)
  const data = loaded.tab === tab ? loaded.v : null
  const [sum, setSum] = useState({})
  const [err, setErr] = useState('')
  const [auth, setAuth] = useState('checking')     // checking | ok | code | closed
  const [authErr, setAuthErr] = useState('')
  const [learn, setLearn] = useState(null)          // the « apprendre » sheet's prefill, open when set
  const [learnKey, setLearnKey] = useState(0)
  const [sub, setSub] = useState({ connaissances: null, controles: 'journal' })  // the part shown inside these two pages
  const [info, setInfo] = useState('')
  const [filters, setFilters] = useState({})
  const [allAnalyses, setAllAnalyses] = useState([])
  const [reading, setReading] = useState(null)   // the conversation open in the side panel

  // the overview and the counts in the navigation: every list at once, each one allowed to fail on its own
  const loadSummary = useCallback(async () => {
    const calls = { rappels: agent.rappels(), journal: agent.journal(), candidates: agent.candidates(), needs: agent.needs(), misunderstood: agent.misunderstood(),
      knowledge: agent.knowledge(), analyses: agent.analyses({}), sources: agent.sourcesStatus(), settings: agent.settings() }
    const keys = Object.keys(calls)
    const res = await Promise.allSettled(Object.values(calls))
    const next = {}
    res.forEach((r, i) => { if (r.status === 'fulfilled') next[keys[i]] = r.value })
    setSum(next)
    const denied = res.find((r) => r.status === 'rejected')
    return Object.keys(next).length ? null : denied?.reason
  }, [])

  const load = useCallback(async () => {
    setErr('')
    const put = (v) => setLoaded({ tab, v })
    try {
      if (tab === 'apercu' || tab === 'guide') { const e = await loadSummary(); if (e) throw e; put(true) }
      else if (tab === 'modeles') put(true)
      else if (tab === 'controles') { const [journal, candidates] = await Promise.all([agent.journal(), agent.candidates()]); put({ journal: journal.filter((r) => r.status !== 'rejetée'), candidates }) }  // refusals are listed once, under « Refusé »
      else if (tab === 'rappels') put(await agent.rappels())
      else if (tab === 'besoins') put(await agent.needs())
      else if (tab === 'mal') put(await agent.misunderstood())
      else if (tab === 'connaissances') put(await agent.knowledge())
      else if (tab === 'reglages') put(await agent.settings())
      else if (tab === 'analyses') { const all = await agent.analyses({}); setAllAnalyses(all); put(await agent.analyses(filters)) }
      else put({ sources: await agent.sources(), status: await agent.sourcesStatus(), journal: await agent.sourcesJournal() })
    } catch (e) {
      setErr(accessError(e))
    }
  }, [tab, filters, loadSummary])
  // access: one sign-in screen when the service asks for a code (no token field in the page)
  const probe = useCallback(() => agent.settings().then(() => { setAuth('ok'); return true }).catch((e) => {
    if (e instanceof ApiError && e.status === 401) setAuth(/aucun jeton/.test(String(e.body?.detail || '')) ? 'closed' : 'code')
    else setAuth('ok')  // another failure: the page shows it in place
    return false
  }), [])
  useEffect(() => { probe() }, [probe])
  const signIn = async (code) => { setToken(code); setAuthErr(''); if (!(await probe())) setAuthErr('Code refusé.') }
  const signOut = () => { setToken(''); setAuth('code') }
  useEffect(() => { if (auth === 'ok') load() }, [load, auth])
  useEffect(() => { if (auth === 'ok' && tab !== 'apercu' && tab !== 'guide') loadSummary() }, [auth])  // eslint-disable-line react-hooks/exhaustive-deps

  const act = async (fn, ok) => {
    try { await fn(); setInfo(ok); await load(); loadSummary() } catch (e) { setInfo(e.status === 422 ? 'Adresse refusée (http ou https attendu).' : 'Action impossible pour le moment.') }
  }
  const go = (k) => { const [t, part] = ALIAS[k] || [k]; if (part) setSub((x) => ({ ...x, [t]: part })); setInfo(''); setTab(t); window.scrollTo?.(0, 0) }
  // the analysis runs on the service, one conversation at a time: the page follows it, fills the table as results come, and says how it ended
  const [job, setJob] = useState(null)
  const follow = useCallback(async () => {
    let last = -1
    for (;;) {
      let st
      try { st = await agent.analysesState() } catch { return }
      setJob(st)
      if (st.faites !== last) { last = st.faites; if (tab === 'analyses') load(); loadSummary() }
      if (!st.en_cours) {
        setInfo(st.busy ? `Analyse arrêtée : le GPU est occupé par un autre travail (${st.busy}). Réessayez plus tard ; rien n’est perdu.`
          : st.erreur ? `Analyse interrompue (${st.erreur}). Réessayez ; les conversations déjà analysées sont gardées.`
            : st.non_lues ? `${plural(st.faites, 'conversation analysée', 'conversations analysées')} ; ${st.non_lues} n’ont pas pu être lues par le modèle, elles seront reprises au prochain lancement.`
              : st.total ? `Analyse terminée : ${plural(st.faites, 'conversation analysée', 'conversations analysées')}.` : 'Aucune nouvelle conversation à analyser.')
        return
      }
      await new Promise((r) => setTimeout(r, 2000))
    }
  }, [tab, load, loadSummary])
  const run = async () => {
    setInfo('')
    try { setJob(await agent.runAnalyses()); follow() } catch (e) { setErr(accessError(e)) }
  }
  useEffect(() => { agent.analysesState().then((st) => { setJob(st); if (st.en_cours) follow() }).catch(() => {}) }, [])  // eslint-disable-line react-hooks/exhaustive-deps
  const counts = { rappels: sum.rappels?.filter((r) => r.statut === 'a_traiter').length, connaissances: sum.knowledge?.filter((k) => k.active).length, analyses: sum.analyses?.length,
    besoins: sum.needs?.length, mal: sum.misunderstood?.length, sources: sum.sources?.length }
  const todo = attention(sum).length

  const current = GROUPS.flatMap((g) => g.tabs).find(([k]) => k === tab)?.[1]
  if (auth === 'checking') return <div className="min-h-dvh bg-background" />
  if (auth !== 'ok') return <Gate closed={auth === 'closed'} onCode={signIn} error={authErr} />

  return (
    <SidebarProvider style={{ '--sidebar-width': '15rem' }} lang="fr" dir="ltr">
      <Sidebar collapsible="offcanvas">
        <SidebarHeader>
          <SidebarMenu><SidebarMenuItem>
            <SidebarMenuButton size="lg" asChild className="hover:bg-sidebar-accent/60">
              <a href="#/">
                <span className="flex size-9 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-white p-0.5"><AfiImg src="logo.png" fallback="/logo.svg" alt="" className="size-full object-contain" /></span>
                <span className="grid flex-1 text-start leading-tight"><span className="truncate text-[15px] font-semibold text-white">Agent de l’AFI</span><span className="truncate text-[13px] text-sidebar-foreground/80">Dalila, sous votre contrôle</span></span>
              </a>
            </SidebarMenuButton>
          </SidebarMenuItem></SidebarMenu>
        </SidebarHeader>
        <SidebarContent>
          {GROUPS.map((g, gi) => (
            <SidebarGroup key={gi}>
              {g.label && <SidebarGroupLabel className="text-sidebar-foreground/55">{g.label}</SidebarGroupLabel>}
              <SidebarGroupContent><SidebarMenu>
                {g.tabs.map(([k, l]) => {
                  const Icon = TAB_ICON[k]
                  const n = k === 'apercu' ? todo : counts[k]
                  const hot = k === 'apercu' || k === 'rappels'
                  return (
                    <SidebarMenuItem key={k}>
                      <SidebarMenuButton isActive={tab === k} aria-current={tab === k ? 'page' : undefined} onClick={() => go(k)} tooltip={l}
                        className="relative data-[active=true]:bg-sidebar-accent data-[active=true]:font-semibold data-[active=true]:before:absolute data-[active=true]:before:inset-y-1.5 data-[active=true]:before:start-0 data-[active=true]:before:w-[3px] data-[active=true]:before:rounded-full data-[active=true]:before:bg-action">
                        <Icon /><span>{l}</span>
                      </SidebarMenuButton>
                      {n > 0 && <SidebarMenuBadge className={cn('num rounded-full px-1.5 text-[11px]', hot ? 'bg-action font-semibold text-white peer-data-[active=true]/menu-button:text-white' : 'text-sidebar-foreground/70')}>{n}</SidebarMenuBadge>}
                    </SidebarMenuItem>)
                })}
              </SidebarMenu></SidebarGroupContent>
            </SidebarGroup>))}
        </SidebarContent>
        <SidebarFooter>
          <SidebarMenu><SidebarMenuItem>
            <SidebarMenuButton asChild className="border border-sidebar-border bg-sidebar-accent/50 hover:bg-sidebar-accent"><a href="#/"><MapIcon /><span>Retour à la carte</span></a></SidebarMenuButton>
          </SidebarMenuItem>
          {getToken() && <SidebarMenuItem><SidebarMenuButton onClick={signOut} className="text-sidebar-foreground/75"><LogOut /><span>Se déconnecter</span></SidebarMenuButton></SidebarMenuItem>}
          </SidebarMenu>
        </SidebarFooter>
      </Sidebar>
      <SidebarInset className="min-w-0">
        <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center gap-2 border-b bg-background/90 px-4 backdrop-blur">
          <SidebarTrigger className="-ms-1" />
          <Separator orientation="vertical" className="me-1 data-[orientation=vertical]:h-4" />
          <span className="truncate text-sm font-medium">{current}</span>
        </header>
        <div className="mx-auto grid w-full max-w-6xl gap-5 p-4 md:p-6" aria-live="polite">
          {err && <Soft role="alert">{err}</Soft>}
          {info && <p className="flex items-center gap-2 rounded-lg border border-ok/30 bg-ok-tint px-3 py-2 text-sm text-ok" role="status"><Check className="size-4 shrink-0" />{info}</p>}
          {!data && !err && <div className="grid gap-3" aria-busy="true"><div className="h-8 w-64 animate-pulse rounded-md bg-muted" /><div className="h-4 w-96 max-w-full animate-pulse rounded bg-muted" /><div className="h-48 animate-pulse rounded-xl bg-muted" /></div>}
          {data && tab === 'apercu' && <Overview sum={sum} go={go} run={run} />}
          {data && tab === 'guide' && <Guide go={go} />}
          {data && tab === 'modeles' && <ModelsPanel api={{ models: agent.models, saveProvider: agent.saveProvider, deleteProvider: agent.deleteProvider, providerModels: agent.providerModels, activate: agent.activate, tryModel: agent.tryModel }}
            title={TAB_INFO.modeles.title} lede={TAB_INFO.modeles.lede}
            notice="Les questions des visiteurs (anonymisées) partent vers ce fournisseur. Les chiffres, eux, viennent toujours de la base de l’AFI." />}
          {data && tab === 'connaissances' && (() => {
            const known = data.filter((k) => k.active).length
            const part = sub.connaissances || (known ? 'sait' : 'apprendre')  // nothing known yet: open on what she lacks
            return (
            <><TabHead tab="connaissances" />
              <div className="flex flex-wrap items-center gap-3">
                <Seg value={part} onChange={(v) => setSub((x) => ({ ...x, connaissances: v }))}
                  options={[['sait', `Ce qu’elle sait (${known})`, Database], ['apprendre', 'Ce qui lui manque', GraduationCap]]} />
                <Button type="button" className="ms-auto" onClick={() => setLearn({ kind: 'connaissance' })}><Plus />Lui apprendre quelque chose</Button>
              </div>
              {part === 'apprendre' ? (<>
                <p className="text-sm text-muted-foreground">Les questions que Dalila n’a pas comprises ou que les visiteurs ont mal notées, et les mots inconnus qui reviennent. « Apprendre » ouvre le formulaire déjà rempli ; ou laissez Dalila essayer seule.</p>
                <LearnInbox reloadKey={learnKey} onLearn={setLearn} />
                <CyclePanel onDone={() => { loadSummary(); setLearnKey((k) => k + 1) }} /></>
              ) : (
              <Table rows={data} empty={TAB_INFO.connaissances.empty}
                cols={[['label', 'Mot ou question', (r) => <b className="font-semibold"><bdi>{r.label}</bdi></b>], ['kind', 'Type', kindOf], ['concept', 'Concept', (r) => <Code>{r.concept}</Code>], ['text', 'Texte'], ['source', 'Source', srcOf], ['by', 'Ajouté par'],
                  ['date', 'Date', (r) => <When v={r.date} />], ['active', 'État', (r) => <Status tone={r.active ? 'ok' : 'off'}>{r.active ? 'utilisée' : 'désactivée'}</Status>]]}
                action={(r) => (
                  <span className="flex justify-end gap-1.5">
                    <Button variant="outline" size="sm" className="h-7 text-[13px]" onClick={() => act(() => agent.setActive(r.id, !r.active), r.active ? 'Désactivée : la prochaine réponse ne l’utilise plus.' : 'Réactivée.')}>{r.active ? 'Désactiver' : 'Activer'}</Button>
                    <Button variant="ghost" size="sm" className="h-7 text-[13px]" onClick={() => confirm(`Revenir à la version ${r.version} ? Tout ce qui a été publié après sera désactivé.`) && act(() => agent.restore(r.version), `Retour à la version ${r.version}.`)}>Restaurer</Button>
                  </span>)} />)}</>)
          })()}
          {data && tab === 'controles' && (
            <><TabHead tab="controles" />
              <ChecksPanel candidates={data.candidates} minSupport={sum.settings?.valeurs?.learn_min_support} go={go} />
              <Seg value={sub.controles} onChange={(v) => setSub((x) => ({ ...x, controles: v }))}
                options={[['journal', `Publié (${data.journal.length})`, Check], ['rejetes', `Refusé (${data.candidates.length})`, Reject]]} />
              {sub.controles === 'journal' ? (
              <Table rows={data.journal} empty={TAB_INFO.controles.empty}
                cols={[['version', 'Version', (r) => <span className="num font-medium">{r.version != null ? `v${r.version}` : '—'}</span>], ['what', 'Ajout', (r) => <b className="font-semibold" dir="auto">{r.what}</b>], ['kind', 'Type', kindOf], ['why', 'Pourquoi'], ['source', 'Source', srcOf],
                  ['date', 'Date', (r) => <When v={r.date} />], ['checks', 'Contrôles passés', checksOf], ['status', 'Statut', (r) => <Status tone={r.status === 'publiée' ? 'ok' : 'off'}>{r.status}</Status>]]}
                action={(r) => r.status === 'publiée' && r.version != null ? <Button variant="outline" size="sm" className="h-7 text-[13px]" onClick={() => act(() => agent.undo(r.version), `Version ${r.version} annulée.`)}>Annuler</Button> : null} />
              ) : (
              <Table rows={data.candidates} empty="Rien n’a été refusé : tout ce qui a été proposé a passé les contrôles."
                cols={[['what', 'Ce qu’elle voulait apprendre', (r) => <b className="font-semibold" dir="auto">{r.what}</b>], ['kind', 'Type', kindOf], ['support', 'Visiteurs'], ['failed_check', 'Contrôle qui a bloqué', (r) => <Status tone="warn">{CHECK[r.failed_check] || r.failed_check}</Status>], ['detail', 'Détail'], ['date', 'Date', (r) => <When v={r.date} />]]} />)}
              {sub.controles === 'rejetes' && data.candidates.length > 0 && <p className="text-sm text-muted-foreground">Un refus vous semble injuste ? Ajoutez-le vous-même dans <LinkBtn onClick={() => go('connaissances')}>Connaissances</LinkBtn> : vous en serez la source.</p>}</>
          )}
          {data && tab === 'analyses' && (
            <><TabHead tab="analyses" />
              <Analyses data={data} all={allAnalyses} filters={filters} setFilters={setFilters} run={run} onRead={setReading} job={job} /></>
          )}
          {data && tab === 'reglages' && (
            <><TabHead tab="reglages" />
              <Settings data={data} act={act} go={go} /></>
          )}
          {data && tab === 'rappels' && (
            <><TabHead tab="rappels" />
              {!data.length ? <EmptyState icon={Call}>{TAB_INFO.rappels.empty}</EmptyState> : (
                <PagedList rows={[...data].sort((a, b) => (b.statut === 'a_traiter') - (a.statut === 'a_traiter'))} placeholder="Chercher un nom, un numéro, un mot…" text={(r) => `${r.contact} ${r.resume} ${r.questions.join(' ')}`}>{(rows) => (
                <ul className="grid gap-3">{rows.map((r) => (
                  <li key={r.n} className={cn('grid gap-3 rounded-xl border bg-card p-5', r.statut === 'a_traiter' && 'border-action/35')}>
                    <div className="flex flex-wrap items-center gap-3">
                      <Status tone={r.statut === 'a_traiter' ? 'warn' : 'ok'}>{r.statut === 'a_traiter' ? 'À rappeler' : 'Traitée'}</Status>
                      <span className="text-[13px] text-muted-foreground">{quand(r.ts)}</span>
                      <span className="ms-auto inline-flex items-center gap-1.5 text-sm"><Call className="size-4 text-muted-foreground" /><b className="num font-semibold" dir="ltr">{r.contact}</b></span>
                    </div>
                    <p className="text-sm leading-relaxed whitespace-pre-line" dir="auto">{r.resume}</p>
                    {r.questions.length > 0 && <div className="rounded-lg bg-muted/60 px-3 py-2.5 text-[13px]"><b className="font-semibold">Questions restées sans réponse</b><ul className="mt-1 list-disc ps-5 text-muted-foreground">{r.questions.map((q, i) => <li key={i} dir="auto">{q}</li>)}</ul></div>}
                    {r.statut === 'a_traiter' && <div><Button type="button" size="sm" onClick={() => act(() => agent.rappelTraite(r.n), 'Demande marquée comme traitée.')}><Check />Marquer comme traitée</Button></div>}
                  </li>))}
                </ul>)}</PagedList>)}</>
          )}
          {data && tab === 'besoins' && (
            <><TabHead tab="besoins" />
              <Table rows={data} empty={TAB_INFO.besoins.empty}
                cols={[['besoin', 'Demande sans service ni donnée', (r) => <span dir="auto">{r.besoin}</span>], ['count', 'Fois', (r) => <span className="num font-semibold">{r.count}</span>], ['last_seen', 'Dernière', (r) => <When v={r.last_seen} />]]} /></>
          )}
          {data && tab === 'mal' && (
            <><TabHead tab="mal" />
              <Table rows={data} empty={TAB_INFO.mal.empty}
                cols={[['question', 'Question', (r) => <span className="block border-s-2 border-action/50 ps-2.5" dir="auto">{r.question}</span>], ['lang', 'Langue', (r) => LANG_NAMES[r.lang] || r.lang || '—'],
                  ['script', 'Écriture', (r) => SCRIPT_NAMES[r.script] || r.script || '—'], ['count', 'Fois', (r) => <span className="num font-semibold">{r.count}</span>]]} /></>
          )}
          {data && tab === 'sources' && (
            <><TabHead tab="sources" />
              <SourceForm act={act} reread={() => act(agent.reread, 'Sources relues.')} maxDefault={sum.settings?.valeurs?.site_max_pages} />
              <Table rows={[...data.status].sort((x, y) => (y.etat === 'échec') - (x.etat === 'échec'))} empty={TAB_INFO.sources.empty}
                placeholder="Chercher une source…"
                cols={[['nom', 'Source', (r) => <span className="grid max-w-[22rem] gap-0.5"><b className="flex items-center gap-1.5 truncate font-semibold">{r.site ? <Globe2 className="size-3.5 shrink-0 text-primary" /> : <PageIcon className="size-3.5 shrink-0 text-muted-foreground" />}{r.nom || r.url}</b>
                    {r.site && <span className="text-[13px] text-muted-foreground">site entier · {r.pages || 0} page(s) lue(s) sur {r.max_pages} au plus</span>}
                    <a className="truncate text-[13px] text-primary hover:underline dark:text-accent-foreground" href={r.url} target="_blank" rel="noreferrer" title={r.url}>{bare(r.url)}</a></span>],
                  ['etat', 'État', (r) => { const st = sourceState(r); return <span title={st.detail || undefined}><Status tone={st.tone}>{st.label}</Status></span> }],
                  ['derniere_lecture', 'Texte cité par Dalila', (r) => <span className="grid text-[13px]">
                    {r.derniere_lecture ? `lu le ${quand(r.derniere_lecture)}` : r.texte_origine === 'base' ? 'texte de la base de l’AFI' : 'aucun'}
                    {r.etat === 'échec' && <small className="text-[13px] text-muted-foreground">dernier essai {quand(r.derniere_tentative)}</small>}</span>]]}
                action={(r) => <Button variant="ghost" size="sm" className="h-7 text-[13px] text-muted-foreground" onClick={() => act(() => agent.removeSource(r.url), 'Source retirée.')}>Retirer</Button>} />
              <h2 className="pt-2 text-[15px] font-semibold">Journal des sources</h2>
              <Table rows={data.journal} pageSize={10} empty="Aucune lecture pour le moment."
                cols={[['quand', 'Quand', (r) => <When v={r.quand} />], ['action', 'Ce qui s’est passé', (r) => <Status tone={r.action === 'lecture_echec' ? 'warn' : r.action === 'retrait' ? 'off' : 'ok'}>{SOURCE_ACTION[r.action] || r.action}</Status>],
                  ['url', 'Source', (r) => <span className="block max-w-[20rem] truncate">{bare(r.url)}</span>], ['detail', 'Détail', (r) => (r.action === 'lecture_echec' ? CAUSE[causeOf(r.detail)] : r.detail) || '—']]} /></>
          )}
        </div>
      </SidebarInset>
      {reading && <ConversationView session={reading} onClose={() => setReading(null)} onLearn={(p) => { setReading(null); setLearn(p) }} />}
      <LearnSheet open={!!learn} onOpenChange={(o) => !o && setLearn(null)} prefill={learn} onDone={() => { loadSummary(); setLearnKey((k) => k + 1); if (tab === 'connaissances' || tab === 'controles') load() }} />
    </SidebarProvider>
  )
}
