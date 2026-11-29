import { useCallback, useEffect, useRef, useState } from 'react'
import AfiImg from './AfiImg.jsx'
import { ApiError, agent, getToken, setToken } from './api.js'
import { CAPABILITIES, GROUPS, LANG_NAMES, LEARNING_STEPS, NEVER, SCRIPT_NAMES, TAB_INFO, attention, isUnanalysed, plain, sourceState } from './agentData.js'
import { t as tr } from './i18n.js'
import {
  Alert, Arrow, Back, Book, Bulb, Chat, Check, Close, Dashboard, Database, File, Globe, Help, History, Link, Pencil, Plot, Refresh, Reject, Search,
  Phone, Sliders, Steps, ThumbDown, ThumbUp, Users,
} from './icons.jsx'

const TAB_ICON = { rappels: Phone, apercu: Dashboard, guide: Book, journal: History, connaissances: Database, rejetes: Reject, analyses: Users, besoins: Bulb, mal: Help, sources: Link, reglages: Sliders }
const CAP_ICON = { search: Search, file: File, steps: Steps, chat: Chat, plot: Plot, pencil: Pencil, globe: Globe, link: Link }
const KINDS = [['synonym', 'Synonyme'], ['concept', 'Concept'], ['connaissance', 'Connaissance']]
const FILTERS = [['intention', 'Intention'], ['stade', 'Stade'], ['sentiment', 'Sentiment'], ['profil', 'Profil']]

// the service writes UTC, as ISO or « 2026-11-29 00:09:06 »; the agent de l'AFI reads local time
export function quand(v) {
  if (!v) return '—'
  const iso = /[zZ]|[+-]\d\d:?\d\d$/.test(v) ? v : `${String(v).replace(' ', 'T')}Z`
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? String(v) : d.toLocaleString('fr-FR', { dateStyle: 'medium', timeStyle: 'short' })
}
const plural = (n, one, many) => `${n} ${n > 1 ? many : one}`
const tryHref = (q) => `#/?q=${encodeURIComponent(q)}`

function accessError(e) {
  // two different 401s: the service has no token at all (closed, typing one cannot help) or the token is missing/wrong
  const closed = /aucun jeton/.test(String(e?.body?.detail || ''))
  if (!(e instanceof ApiError && e.status === 401)) return 'Impossible de charger cette liste pour le moment.'
  if (closed) return 'Accès fermé : le service a été démarré sans AFI_AGENT_TOKEN. Redémarrez-le avec AFI_AGENT_TOKEN=… puis saisissez ce jeton en haut à droite.'
  return getToken() ? 'Jeton refusé : vérifiez le jeton saisi en haut à droite.' : 'Jeton requis : saisissez le jeton de l’agent de l’AFI en haut à droite.'
}

const Status = ({ tone, children }) => <span className={`pill ${tone || ''}`}>{children}</span>
const EmptyState = ({ icon: Icon = Check, children }) => <div className="empty-state"><Icon size={20} /><p>{children}</p></div>

function Table({ rows, cols, action, empty }) {
  if (!rows?.length) return <EmptyState>{empty}</EmptyState>
  return (
    <div className="tablewrap"><table className="data">
      <thead><tr>{cols.map(([k, label]) => <th key={k} scope="col">{label}</th>)}{action && <th><span className="sr-only">Actions</span></th>}</tr></thead>
      <tbody>{rows.map((r, i) => (
        <tr key={r.id ?? r.version ?? r.url ?? i}>
          {cols.map(([k, , render]) => <td key={k}>{render ? render(r) : Array.isArray(r[k]) ? r[k].join(', ') || '—' : String(r[k] ?? '—')}</td>)}
          {action && <td className="actions-cell">{action(r)}</td>}
        </tr>))}
      </tbody>
    </table></div>
  )
}

function TabHead({ tab, children }) {
  const info = TAB_INFO[tab]
  const Icon = TAB_ICON[tab]
  return (
    <header className="tab-head">
      <h2><Icon size={20} />{info.title}</h2>
      <p>{info.lede}</p>
      {children}
    </header>
  )
}

function Overview({ sum, go, run }) {
  const items = attention(sum)
  const analysed = (sum.analyses || []).filter((a) => !isUnanalysed(a)).length
  const active = (sum.knowledge || []).filter((k) => k.active)
  const version = Math.max(0, ...(sum.knowledge || []).map((k) => k.version || 0), ...(sum.journal || []).map((j) => j.version || 0))
  const sourcesOk = (sum.sources || []).filter((s) => s.etat === 'ok')
  const lastRead = sourcesOk.map((s) => s.derniere_lecture).filter(Boolean).sort().pop()
  const st = sum.settings?.valeurs
  return (
    <div className="overview">
      <section className="panel attention" aria-labelledby="ov-todo">
        <h2 id="ov-todo">À traiter</h2>
        {items.length ? (
          <ul className="todo">{items.map((i) => (
            <li key={i.key} className={i.level || ''}>
              {i.level === 'alerte' ? <Alert size={18} /> : i.level === 'info' ? <Reject size={18} /> : <Help size={18} />}
              <span className="todo-text">{i.text(i.count)}</span>
              <span className="todo-actions">
                {i.run && <button type="button" className="primary small" onClick={run}><Refresh size={14} />Analyser</button>}
                <button type="button" className="ghost small" onClick={() => go(i.tab)}>Voir<Arrow size={14} className="flip" /></button>
              </span>
            </li>))}
          </ul>
        ) : <EmptyState>Rien ne vous attend : aucune source en échec, aucune question mal comprise, toutes les conversations sont analysées.</EmptyState>}
      </section>

      <section className="panel" aria-labelledby="ov-now">
        <h2 id="ov-now">Dalila en ce moment</h2>
        <dl className="ap-facts">
          <div><dt>Conversations</dt><dd>{sum.analyses ? `${plural(sum.analyses.length, 'conversation', 'conversations')} · ${analysed} analysée${analysed > 1 ? 's' : ''}` : '—'}</dd></div>
          <div><dt>Connaissances apprises</dt><dd>{sum.knowledge ? (active.length ? `${plural(active.length, 'active', 'actives')} · version ${version}` : 'Aucune pour le moment') : '—'}</dd></div>
          <div><dt>Sources partenaires</dt><dd>{sum.sources ? `${sourcesOk.length} lues sur ${sum.sources.length}${lastRead ? ` · dernière lecture ${quand(lastRead)}` : ''}` : '—'}</dd></div>
          <div><dt>Modèle</dt><dd>{st ? <><code>{st.llm_main}</code> · juge <code>{st.llm_judge}</code></> : '—'}</dd></div>
          <div><dt>Voix</dt><dd>{st ? `reconnaissance ${st.stt} · lecture ${st.tts}` : '—'}</dd></div>
          <div><dt>Langues proposées</dt><dd>{st ? st.langs_active.map((l) => LANG_NAMES[l] || l).join(', ') : '—'}</dd></div>
        </dl>
      </section>

      <section className="panel" aria-labelledby="ov-pub">
        <div className="panel-head"><h2 id="ov-pub">Dernières publications</h2>
          <button type="button" className="link" onClick={() => go('journal')}>Tout le journal</button></div>
        {sum.journal?.length ? (
          <ul className="pubs">{sum.journal.slice(0, 4).map((j, i) => (
            <li key={j.version ?? i}><b>{j.what}</b><span className="muted">version {j.version} · {quand(j.date)}</span>
              <Status tone={j.status === 'publiée' ? 'ok' : 'off'}>{j.status}</Status></li>))}
          </ul>
        ) : <EmptyState icon={History}>{TAB_INFO.journal.empty}</EmptyState>}
      </section>

      <aside className="panel guide-cta">
        <Book size={22} />
        <div><h2>Nouveau sur cette page ?</h2><p>Ce que Dalila sait faire pour un investisseur, ce qu’elle ne fait jamais, et comment elle apprend sous votre contrôle.</p></div>
        <button type="button" className="primary" onClick={() => go('guide')}>Lire le guide</button>
      </aside>
    </div>
  )
}

function Guide({ go }) {
  return (
    <div className="guide">
      <header className="tab-head">
        <h2><Book size={20} />Guide de Dalila</h2>
        <p>Dalila est l’agente conversationnelle de l’AFI, à côté de la carte des zones industrielles. Elle répond aux investisseurs avec les
          données de l’AFI, les cahiers des charges et les sources partenaires, et les mène jusqu’au bon service. Voici ce qu’elle fait, ce
          qu’elle ne fait jamais, et votre rôle.</p>
      </header>

      <section aria-labelledby="g-can">
        <h3 id="g-can">Ce qu’elle fait pour un investisseur</h3>
        <ul className="caps">{CAPABILITIES.map((c) => {
          const Icon = CAP_ICON[c.icon]
          return (
            <li key={c.title}>
              <span className="cap-icon"><Icon size={20} /></span>
              <div>
                <h4>{c.title}</h4>
                <p>{c.text}</p>
                <a className="try" href={tryHref(c.try)}><bdi>« {c.try} »</bdi><span>Essayer sur la carte<Arrow size={14} className="flip" /></span></a>
              </div>
            </li>)
        })}</ul>
      </section>

      <div className="guide-cols">
        <section aria-labelledby="g-never" className="panel">
          <h3 id="g-never">Ce qu’elle ne fait jamais</h3>
          <ul className="never">{NEVER.map((n) => <li key={n}><Close size={16} />{n}</li>)}</ul>
        </section>
        <section aria-labelledby="g-data" className="panel">
          <h3 id="g-data">Ce qu’elle consulte</h3>
          <ul className="never sourcesof">
            <li><Database size={16} />La base de l’AFI : zones, lots, surfaces, prix, commodités et distances.</li>
            <li><File size={16} />Les cahiers des charges des zones : règles par sous-zone, article et page.</li>
            <li><Steps size={16} />L’ontologie : secteurs, organismes, commodités et services, dans huit langues.</li>
            <li><Link size={16} /><span>Les sources partenaires de l’onglet <button type="button" className="link" onClick={() => go('sources')}>Sources</button>.</span></li>
            <li><Chat size={16} />Les fiches des services de l’AFI : conditions, étapes, pièces, frais.</li>
            <li><Alert size={16} />Si le modèle ne répond pas, elle répond encore aux recherches de lots en mode simplifié, à partir de la base de l’AFI seule, et le dit.</li>
          </ul>
        </section>
      </div>

      <section aria-labelledby="g-learn">
        <h3 id="g-learn">Comment elle apprend, sous votre contrôle</h3>
        <ol className="learn">{LEARNING_STEPS.map(([t, d]) => <li key={t}><b>{t}</b><p>{d}</p></li>)}</ol>
        <p className="muted">À surveiller : <button type="button" className="link" onClick={() => go('journal')}>Journal</button> (ce qui a été publié),{' '}
          <button type="button" className="link" onClick={() => go('mal')}>Mal compris</button> et{' '}
          <button type="button" className="link" onClick={() => go('besoins')}>Besoins</button> (ce qui manque).</p>
      </section>
    </div>
  )
}

// one conversation, turn by turn: what the visitor asked (anonymised), what Dalila answered, the steps she took, the visitor's rating
function ConversationView({ session, onClose }) {
  const [conv, setConv] = useState(null)
  const [err, setErr] = useState('')
  const close = useRef(null)
  const panel = useRef(null)
  useEffect(() => { if (conv) requestAnimationFrame(() => { if (panel.current) panel.current.scrollTop = panel.current.scrollHeight }) }, [conv])  // opens on the latest exchange
  useEffect(() => { agent.conversation(session).then(setConv).catch((e) => setErr(e?.status === 404 ? 'Conversation introuvable.' : 'Impossible de lire cette conversation pour le moment.')) }, [session])
  useEffect(() => {
    close.current?.focus()
    const k = (e) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', k)
    return () => window.removeEventListener('keydown', k)
  }, [])
  const tools = tr('fr').tool
  return (
    <div className="conv-overlay" onClick={(e) => { if (e.target === e.currentTarget) onClose() }}>
      <aside ref={panel} className="conv-panel" role="dialog" aria-modal="true" aria-labelledby="conv-t">
        <header className="conv-head">
          <div><h2 id="conv-t">Conversation <code>{session.slice(0, 8)}</code></h2>
            {conv && <p className="muted small">{plural(conv.tours.length, 'échange', 'échanges')} · {quand(conv.tours[0]?.quand)}</p>}</div>
          <button ref={close} type="button" className="icon" onClick={onClose} aria-label="Fermer"><Close size={18} /></button>
        </header>
        <p className="muted small conv-note">Questions et réponses anonymisées (téléphones, CIN, RNE, e-mails et noms donnés en se présentant sont retirés). Les réponses sont gardées depuis le 29/11 ; les plus anciennes n’ont que la question.</p>
        {err && <p className="softcard" role="alert">{err}</p>}
        {!conv && !err && <p className="muted">Chargement…</p>}
        {conv && (
          <ol className="conv-turns">{conv.tours.map((t) => (
            <li key={t.log_id}>
              <div className="conv-q">
                <p className="conv-meta">{quand(t.quand)} · {LANG_NAMES[t.langue] || t.langue}{t.ecriture ? ` · ${SCRIPT_NAMES[t.ecriture] || t.ecriture}` : ''}
                  {!t.compris && <Status tone="warn">non comprise</Status>}</p>
                <p className="conv-bubble" dir="auto">{t.question}</p>
              </div>
              <div className="conv-a">
                {t.etapes?.length > 0 && <p className="conv-steps">{t.etapes.map((e) => <span key={e} className="pill">{tools[e] || e}</span>)}</p>}
                {t.reponse ? <p className="conv-answer" dir="auto">{plain(t.reponse)}</p> : <p className="muted small">Réponse non gardée.</p>}
                {t.avis != null && t.avis !== 0 && (
                  <p className={`conv-rating ${t.avis > 0 ? 'up' : 'down'}`}>{t.avis > 0 ? <ThumbUp size={14} /> : <ThumbDown size={14} />}{t.avis > 0 ? 'Utile' : 'Pas utile'}
                    {t.commentaire && <span dir="auto"> : « {t.commentaire} »</span>}</p>)}
              </div>
            </li>))}
          </ol>)}
      </aside>
    </div>
  )
}

// the judge writes codes (« recherche_lot »): read as words
const human = (v) => (v ? String(v).replace(/_/g, ' ') : '—')

function Analyses({ data, all, filters, setFilters, run, onRead, job }) {
  const waiting = all.filter(isUnanalysed).length
  const hasValues = all.some((a) => !isUnanalysed(a))
  return (
    <>
      <div className="ap-toolbar">
        <p className="count-line"><b>{plural(all.length, 'conversation', 'conversations')}</b> · {all.length - waiting} analysée{all.length - waiting > 1 ? 's' : ''}
          {waiting > 0 && <> · <span className="accent-text">{waiting} en attente</span></>}</p>
        <button type="button" className={waiting && !job?.en_cours ? 'primary' : 'ghost'} onClick={run} disabled={!!job?.en_cours || !waiting}>
          <Refresh size={16} className={job?.en_cours ? 'spin' : ''} />{job?.en_cours ? `Analyse en cours : ${job.faites} / ${job.total}` : waiting ? 'Analyser les nouvelles conversations' : 'Tout est analysé'}</button>
      </div>
      {job?.en_cours && <div className="job-bar" role="progressbar" aria-valuemin={0} aria-valuemax={job.total} aria-valuenow={job.faites}><span style={{ width: `${Math.round(100 * job.faites / Math.max(1, job.total))}%` }} /></div>}
      {!job?.en_cours && waiting > 0 && <p className="hint-line">Le modèle lit chaque conversation et en tire le profil du visiteur, son intention, le stade de son projet, son sentiment, son besoin et les questions restées sans réponse. Une conversation à la fois, seulement quand le GPU est libre ; vous pouvez quitter cette page pendant l’analyse.</p>}
      {hasValues && (
        <div className="filters">{FILTERS.map(([k, l]) => (
          <label key={k}><span>{l}</span>
            <select value={filters[k] || ''} onChange={(e) => setFilters({ ...filters, [k]: e.target.value })}>
              <option value="">Tous</option>
              {[...new Set(all.map((a) => a[k]).filter(Boolean))].map((v) => <option key={v} value={v}>{human(v)}</option>)}
            </select></label>))}
        </div>
      )}
      {!data.length ? <EmptyState icon={Users}>{all.length ? 'Aucune conversation ne correspond à ces filtres.' : TAB_INFO.analyses.empty}</EmptyState> : (
        <div className="tablewrap"><table className="data">
          <thead><tr><th scope="col">Conversation</th><th scope="col"><span className="sr-only">Lire</span></th><th scope="col">Profil</th><th scope="col">Intention</th><th scope="col">Stade</th><th scope="col">Sentiment</th><th scope="col">Besoin</th><th scope="col">Questions sans réponse</th></tr></thead>
          <tbody>{data.map((a) => (
            <tr key={a.session}>
              <td><code title={a.session}>{a.session.slice(0, 8)}</code></td>
              <td><button type="button" className="ghost small" onClick={() => onRead(a.session)}><Chat size={14} />Lire</button></td>
              {isUnanalysed(a) ? <td colSpan={6}><Status tone="off">Pas encore analysée</Status></td> : (
                <>
                  <td>{human(a.profil)}</td><td>{human(a.intention)}</td><td>{human(a.stade)}</td><td>{human(a.sentiment)}</td>
                  <td dir="auto">{a.besoin || '—'}</td><td dir="auto">{(a.questions_sans_reponse || []).join(' · ') || '—'}</td>
                </>)}
            </tr>))}
          </tbody>
        </table></div>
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
  const [token, setTok] = useState(getToken())
  const [url, setUrl] = useState('')
  const [nom, setNom] = useState('')
  const [info, setInfo] = useState('')
  const [form, setForm] = useState({ kind: 'synonym', concept: '', label: '', text: '', source: '', par: '' })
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
      else if (tab === 'journal') put(await agent.journal())
      else if (tab === 'rappels') put(await agent.rappels())
      else if (tab === 'rejetes') put(await agent.candidates())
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
  useEffect(() => { load() }, [load])
  useEffect(() => { if (tab !== 'apercu' && tab !== 'guide') loadSummary() }, [])  // eslint-disable-line react-hooks/exhaustive-deps

  const act = async (fn, ok) => {
    try { await fn(); setInfo(ok); await load(); loadSummary() } catch (e) { setInfo(e.status === 422 ? 'Adresse refusée (http ou https attendu).' : 'Action impossible pour le moment.') }
  }
  const go = (k) => { setInfo(''); setTab(k); window.scrollTo?.(0, 0) }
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
  const counts = { rappels: sum.rappels?.filter((r) => r.statut === 'a_traiter').length, journal: sum.journal?.length, connaissances: sum.knowledge?.length, rejetes: sum.candidates?.length, analyses: sum.analyses?.length,
    besoins: sum.needs?.length, mal: sum.misunderstood?.length, sources: sum.sources?.length }
  const todo = attention(sum).length

  return (
    <main className="agentpage">
      <header className="banner">
        <span className="logo-box"><AfiImg src="logo.png" fallback="/logo.svg" alt="Agence Foncière Industrielle" height="44" /></span>
        <h1>Agent de l’AFI</h1>
        <a className="link" href="#/"><Back size={14} />Carte</a>
        <label className="token"><span>Jeton</span><input type="password" value={token} onChange={(e) => { setTok(e.target.value); setToken(e.target.value) }} onBlur={() => { load(); loadSummary() }} autoComplete="off" /></label>
      </header>
      <div className="agent-shell">
        <nav className="agent-nav" aria-label="Sections">
          {GROUPS.map((g, gi) => (
            <div key={gi} className="nav-group" role="group" aria-label={g.label || 'Accueil'}>
              {g.label && <p className="nav-label">{g.label}</p>}
              {g.tabs.map(([k, l]) => {
                const Icon = TAB_ICON[k]
                const n = k === 'apercu' ? todo : counts[k]
                return (
                  <button key={k} type="button" aria-current={tab === k ? 'page' : undefined} className={tab === k ? 'on' : ''} onClick={() => go(k)}>
                    <Icon size={18} /><span>{l}</span>{n > 0 && <span className={`nav-count${k === 'apercu' ? ' todo-count' : ''}`}>{n}</span>}
                  </button>)
              })}
            </div>))}
        </nav>
        <section className="agent-body" aria-live="polite">
          {err && <p className="softcard" role="alert">{err}</p>}
          {info && <p className="info-line" role="status"><Check size={16} />{info}</p>}
          {!data && !err && <p className="muted loading-line">Chargement…</p>}
          {data && tab === 'apercu' && <Overview sum={sum} go={go} run={run} />}
          {data && tab === 'guide' && <Guide go={go} />}
          {data && tab === 'journal' && (
            <><TabHead tab="journal" />
              <Table rows={data} empty={TAB_INFO.journal.empty}
                cols={[['version', 'Version'], ['what', 'Ajout', (r) => <b dir="auto">{r.what}</b>], ['kind', 'Type'], ['why', 'Pourquoi'], ['support', 'Sessions'], ['source', 'Source'],
                  ['date', 'Date', (r) => quand(r.date)], ['checks', 'Contrôles réussis'], ['status', 'Statut', (r) => <Status tone={r.status === 'publiée' ? 'ok' : 'off'}>{r.status}</Status>]]}
                action={(r) => r.status === 'publiée' && r.version != null ? <button className="ghost small" onClick={() => act(() => agent.undo(r.version), `Version ${r.version} annulée.`)}>Annuler</button> : null} /></>
          )}
          {data && tab === 'connaissances' && (
            <><TabHead tab="connaissances" />
              <form className="panel addform" onSubmit={(e) => { e.preventDefault(); act(async () => {
                const r = await agent.addKnowledge({ ...form, text: form.text || null })
                setInfo(r.status === 'publiée' ? `Publiée (version ${r.version}).` : `Refusée : ${r.failed || r.failed_check || 'contrôle échoué'}.`)
              }, '') }}>
                <h3>Ajouter une connaissance</h3>
                <div className="fields">
                  <label><span>Type</span><select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}>{KINDS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
                  <label><span>Concept</span><input required placeholder="projet_huilerie" value={form.concept} onChange={(e) => setForm({ ...form, concept: e.target.value })} /></label>
                  <label><span>Libellé</span><input required dir="auto" placeholder="maasra zit" value={form.label} onChange={(e) => setForm({ ...form, label: e.target.value })} /></label>
                  <label className="field-wide"><span>Texte (pour une connaissance)</span><input dir="auto" value={form.text} onChange={(e) => setForm({ ...form, text: e.target.value })} /></label>
                  <label><span>Source</span><input required placeholder="URL ou « ontologie »" value={form.source} onChange={(e) => setForm({ ...form, source: e.target.value })} /></label>
                  <label><span>Votre nom</span><input required value={form.par} onChange={(e) => setForm({ ...form, par: e.target.value })} /></label>
                </div>
                <div className="form-foot"><p className="muted">Un ajout passe les mêmes contrôles automatiques (pas de chiffre, une source, ontologie cohérente) et il est journalisé à votre nom.</p>
                  <button className="primary" type="submit">Ajouter</button></div>
              </form>
              <Table rows={data} empty={TAB_INFO.connaissances.empty}
                cols={[['version', 'Version'], ['kind', 'Type'], ['concept', 'Concept', (r) => <code>{r.concept}</code>], ['label', 'Libellé', (r) => <bdi>{r.label}</bdi>], ['text', 'Texte'], ['source', 'Source'], ['by', 'Par'],
                  ['date', 'Date', (r) => quand(r.date)], ['active', 'État', (r) => <Status tone={r.active ? 'ok' : 'off'}>{r.active ? 'active' : 'désactivée'}</Status>]]}
                action={(r) => (
                  <span className="row-actions start">
                    <button className="ghost small" onClick={() => act(() => agent.setActive(r.id, !r.active), r.active ? 'Désactivée : la prochaine réponse ne l’utilise plus.' : 'Réactivée.')}>{r.active ? 'Désactiver' : 'Activer'}</button>
                    <button className="ghost small" onClick={() => confirm(`Revenir à la version ${r.version} ? Tout ce qui a été publié après sera désactivé.`) && act(() => agent.restore(r.version), `Retour à la version ${r.version}.`)}>Restaurer</button>
                  </span>)} /></>
          )}
          {data && tab === 'analyses' && (
            <><TabHead tab="analyses" />
              <Analyses data={data} all={allAnalyses} filters={filters} setFilters={setFilters} run={run} onRead={setReading} job={job} /></>
          )}
          {data && tab === 'reglages' && (
            <><TabHead tab="reglages" />
              <form className="panel settings" onSubmit={(e) => {
                e.preventDefault()
                const f = new FormData(e.currentTarget)
                act(() => agent.saveSettings({ llm_main: f.get('llm_main'), llm_judge: f.get('llm_judge'), stt: f.get('stt'), tts: f.get('tts'), langs_active: f.getAll('langs') }), 'Réglages enregistrés : ils s’appliquent sans redémarrer.')
              }}>
                <fieldset><legend>Modèles</legend>
                  <label>Modèle principal <input name="llm_main" defaultValue={data.valeurs.llm_main} /><small>Celui qui répond aux visiteurs.</small></label>
                  <label>Modèle juge <input name="llm_judge" defaultValue={data.valeurs.llm_judge} /><small>Celui qui analyse les conversations et contrôle les apprentissages.</small></label>
                </fieldset>
                <fieldset><legend>Voix</legend>
                  <label>Reconnaissance vocale <select name="stt" defaultValue={data.valeurs.stt}>{data.choix.stt.map((c) => <option key={c}>{c}</option>)}</select><small>« routed » : la langue est détectée puis l’audio va au meilleur modèle (tunisien ou autre).</small></label>
                  <label>Synthèse vocale <select name="tts" defaultValue={data.valeurs.tts}>{data.choix.tts.map((c) => <option key={c}>{c}</option>)}</select><small>« off » : les réponses restent écrites.</small></label>
                </fieldset>
                <fieldset className="langs"><legend>Langues proposées aux visiteurs</legend>{data.choix.langs_active.map((l) => (
                  <label key={l} className="check"><input type="checkbox" name="langs" value={l} defaultChecked={data.valeurs.langs_active.includes(l)} /> {LANG_NAMES[l] || l}</label>))}</fieldset>
                <p className="muted">{data.note} Les droits d’accès restent le jeton de l’agent de l’AFI (variable d’environnement), jamais un réglage modifiable ici.</p>
                <button className="primary" type="submit">Enregistrer</button>
              </form></>
          )}
          {data && tab === 'rappels' && (
            <><TabHead tab="rappels" />
              {!data.length ? <EmptyState icon={Phone}>{TAB_INFO.rappels.empty}</EmptyState> : (
                <ul className="rappels">{data.map((r) => (
                  <li key={r.n} className={`panel rappel-item ${r.statut}`}>
                    <div className="rappel-head">
                      <Status tone={r.statut === 'a_traiter' ? 'warn' : 'ok'}>{r.statut === 'a_traiter' ? 'À rappeler' : 'Traitée'}</Status>
                      <span className="muted">{quand(r.ts)}</span>
                      <span className="rappel-contact"><Phone size={15} /><b dir="ltr">{r.contact}</b></span>
                    </div>
                    <p className="rappel-resume" dir="auto">{r.resume}</p>
                    {r.questions.length > 0 && <div className="rappel-q"><b>Questions restées sans réponse</b><ul>{r.questions.map((q, i) => <li key={i} dir="auto">{q}</li>)}</ul></div>}
                    {r.statut === 'a_traiter' && <div className="row-actions start"><button type="button" className="primary small" onClick={() => act(() => agent.rappelTraite(r.n), 'Demande marquée comme traitée.')}><Check size={14} />Marquer comme traitée</button></div>}
                  </li>))}
                </ul>)}</>
          )}
          {data && tab === 'rejetes' && (
            <><TabHead tab="rejetes" />
              <Table rows={data} empty={TAB_INFO.rejetes.empty}
                cols={[['what', 'Candidat', (r) => <b dir="auto">{r.what}</b>], ['kind', 'Type'], ['support', 'Sessions'], ['failed_check', 'Contrôle échoué', (r) => <Status tone="warn">{r.failed_check}</Status>], ['detail', 'Détail'], ['date', 'Date', (r) => quand(r.date)]]} /></>
          )}
          {data && tab === 'besoins' && (
            <><TabHead tab="besoins" />
              <Table rows={data} empty={TAB_INFO.besoins.empty}
                cols={[['besoin', 'Demande sans service ni donnée', (r) => <span dir="auto">{r.besoin}</span>], ['count', 'Fois'], ['last_seen', 'Dernière', (r) => quand(r.last_seen)]]} /></>
          )}
          {data && tab === 'mal' && (
            <><TabHead tab="mal" />
              <Table rows={data} empty={TAB_INFO.mal.empty}
                cols={[['question', 'Question', (r) => <span className="quote" dir="auto">{r.question}</span>], ['lang', 'Langue', (r) => LANG_NAMES[r.lang] || r.lang || '—'],
                  ['script', 'Écriture', (r) => SCRIPT_NAMES[r.script] || r.script || '—'], ['count', 'Fois']]} /></>
          )}
          {data && tab === 'sources' && (
            <><TabHead tab="sources" />
              <form className="panel addform" onSubmit={(e) => { e.preventDefault(); act(() => agent.addSource(url.trim(), nom.trim() || null), 'Source ajoutée.').then(() => { setUrl(''); setNom('') }) }}>
                <h3>Ajouter une source</h3>
                <div className="fields">
                  <label className="field-wide"><span>Adresse</span><input type="url" required placeholder="https://…" value={url} onChange={(e) => setUrl(e.target.value)} /></label>
                  <label><span>Nom (facultatif)</span><input value={nom} onChange={(e) => setNom(e.target.value)} /></label>
                </div>
                <div className="form-foot"><p className="muted">Seules les adresses http(s) publiques sont acceptées ; la page est lue tout de suite.</p>
                  <span className="row-actions"><button type="button" className="ghost" onClick={() => act(agent.reread, 'Sources relues.')}><Refresh size={16} />Relire toutes</button>
                    <button className="primary" type="submit">Ajouter</button></span></div>
              </form>
              <Table rows={[...data.status].sort((x, y) => (y.etat === 'échec') - (x.etat === 'échec'))} empty={TAB_INFO.sources.empty}
                cols={[['nom', 'Source', (r) => <span className="src-cell"><b>{r.nom || r.url}</b>
                    <a className="url" href={r.url} target="_blank" rel="noreferrer" title={r.url}>{r.url.replace(/^https?:\/\/(www\.)?/, '')}</a></span>],
                  ['etat', 'État', (r) => { const st = sourceState(r); return <span title={st.detail || undefined}><Status tone={st.tone}>{st.label}</Status></span> }],
                  ['derniere_lecture', 'Texte cité par Dalila', (r) => <span className="when">
                    {r.derniere_lecture ? `lu le ${quand(r.derniere_lecture)}` : r.texte_origine === 'base' ? 'texte de la base de l’AFI' : 'aucun'}
                    {r.etat === 'échec' && <small>dernier essai {quand(r.derniere_tentative)}</small>}</span>]]}
                action={(r) => <button className="ghost small" onClick={() => act(() => agent.removeSource(r.url), 'Source retirée.')}>Retirer</button>} />
              <h3 className="section-title">Journal des sources</h3>
              <Table rows={data.journal.slice(0, 50)} empty="Aucune lecture pour le moment."
                cols={[['quand', 'Quand', (r) => quand(r.quand)], ['action', 'Action'], ['url', 'Source', (r) => <span className="url">{r.url.replace(/^https?:\/\/(www\.)?/, '')}</span>], ['detail', 'Détail']]} /></>
          )}
        </section>
      </div>
      {reading && <ConversationView session={reading} onClose={() => setReading(null)} />}
    </main>
  )
}
