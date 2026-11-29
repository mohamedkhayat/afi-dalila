import { useCallback, useEffect, useState } from 'react'
import AfiImg from './AfiImg.jsx'
import { ApiError, agent, getToken, setToken } from './api.js'

const TABS = [['journal', 'Journal'], ['connaissances', 'Connaissances'], ['analyses', 'Conversations analysées'], ['rejetes', 'Candidats rejetés'],
  ['besoins', 'Besoins'], ['mal', 'Mal compris'], ['sources', 'Sources'], ['reglages', 'Réglages']]
const LANG_NAMES = { fr: 'Français', en: 'English', ar: 'العربية', tn: 'Tunisien', dz: 'Algérien', ly: 'Libyen', de: 'Deutsch', tr: 'Türkçe' }
const KINDS = [['synonym', 'Synonyme'], ['concept', 'Concept'], ['connaissance', 'Connaissance']]
const FILTERS = [['intention', 'Intention'], ['stade', 'Stade'], ['sentiment', 'Sentiment'], ['profil', 'Profil']]
const Empty = () => <p className="empty">Rien à signaler.</p>

function Table({ rows, cols, action }) {
  if (!rows?.length) return <Empty />
  return (
    <div className="tablewrap"><table>
      <thead><tr>{cols.map(([k, label]) => <th key={k}>{label}</th>)}{action && <th />}</tr></thead>
      <tbody>{rows.map((r, i) => (
        <tr key={i}>
          {cols.map(([k]) => <td key={k}>{Array.isArray(r[k]) ? r[k].join(', ') : String(r[k] ?? '—')}</td>)}
          {action && <td>{action(r)}</td>}
        </tr>))}
      </tbody>
    </table></div>
  )
}

export default function AgentPage() {
  const [tab, setTab] = useState('journal')
  const [data, setData] = useState(null)
  const [err, setErr] = useState('')
  const [token, setTok] = useState(getToken())
  const [url, setUrl] = useState('')
  const [nom, setNom] = useState('')
  const [info, setInfo] = useState('')
  const [form, setForm] = useState({ kind: 'synonym', concept: '', label: '', text: '', source: '', par: '' })
  const [filters, setFilters] = useState({})
  const [allAnalyses, setAllAnalyses] = useState([])

  const load = useCallback(async () => {
    setErr(''); setData(null)
    try {
      if (tab === 'journal') setData(await agent.journal())
      else if (tab === 'rejetes') setData(await agent.candidates())
      else if (tab === 'besoins') setData(await agent.needs())
      else if (tab === 'mal') setData(await agent.misunderstood())
      else if (tab === 'connaissances') setData(await agent.knowledge())
      else if (tab === 'reglages') setData(await agent.settings())
      else if (tab === 'analyses') { const all = await agent.analyses({}); setAllAnalyses(all); setData(await agent.analyses(filters)) }
      else setData({ sources: await agent.sources(), status: await agent.sourcesStatus(), journal: await agent.sourcesJournal() })
    } catch (e) {
      // two different 401s: the service has no token at all (closed, typing one cannot help) or the token is missing/wrong
      const closed = /aucun jeton/.test(String(e?.body?.detail || ''))
      setErr(!(e instanceof ApiError && e.status === 401) ? 'Impossible de charger cette liste pour le moment.'
        : closed ? 'Accès fermé : le service a été démarré sans AFI_AGENT_TOKEN. Redémarrez-le avec AFI_AGENT_TOKEN=… puis saisissez ce jeton en haut à droite.'
          : getToken() ? 'Jeton refusé : vérifiez le jeton saisi en haut à droite.' : 'Jeton requis : saisissez le jeton de l’agent de l’AFI en haut à droite.')
    }
  }, [tab, filters])
  useEffect(() => { load() }, [load])

  const act = async (fn, ok) => { try { await fn(); setInfo(ok); await load() } catch (e) { setInfo(e.status === 422 ? 'Adresse refusée (http ou https attendu).' : 'Action impossible pour le moment.') } }

  return (
    <main className="agentpage">
      <header className="banner">
        <span className="logo-box"><AfiImg src="logo.png" fallback="/logo.svg" alt="Agence Foncière Industrielle" height="44" /></span>
        <h1>Agent de l’AFI</h1>
        <a className="link" href="#/">← Carte</a>
        <label className="token"><span>Jeton</span><input type="password" value={token} onChange={(e) => { setTok(e.target.value); setToken(e.target.value) }} onBlur={load} autoComplete="off" /></label>
      </header>
      <nav className="tabs" role="tablist">{TABS.map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? 'on' : ''} onClick={() => { setInfo(''); setTab(k) }}>{l}</button>)}</nav>
      <section className="agent-body" aria-live="polite">
        {err && <p className="softcard" role="alert">{err}</p>}
        {info && <p className="notice" role="status">{info}</p>}
        {!data && !err && <p className="muted">Chargement…</p>}
        {data && tab === 'journal' && (
          <Table rows={data} cols={[['version', 'Version'], ['what', 'Ajout'], ['kind', 'Type'], ['why', 'Pourquoi'], ['support', 'Sessions'], ['source', 'Source'], ['date', 'Date'], ['checks', 'Contrôles réussis'], ['status', 'Statut']]}
            action={(r) => r.status === 'publiée' && r.version != null ? <button className="ghost" onClick={() => act(() => agent.undo(r.version), `Version ${r.version} annulée.`)}>Annuler</button> : null} />
        )}
        {data && tab === 'connaissances' && (
          <>
            <form className="addsource" onSubmit={(e) => { e.preventDefault(); act(async () => {
              const r = await agent.addKnowledge({ ...form, text: form.text || null })
              setInfo(r.status === 'publiée' ? `Publiée (version ${r.version}).` : `Refusée : ${r.failed || r.failed_check || 'contrôle échoué'}.`)
            }, '') }}>
              <select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })} aria-label="Type">{KINDS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
              <input required placeholder="Concept (ex : projet_huilerie)" value={form.concept} onChange={(e) => setForm({ ...form, concept: e.target.value })} aria-label="Concept" />
              <input required dir="auto" placeholder="Libellé (ex : maasra zit)" value={form.label} onChange={(e) => setForm({ ...form, label: e.target.value })} aria-label="Libellé" />
              <input dir="auto" placeholder="Texte (connaissance)" value={form.text} onChange={(e) => setForm({ ...form, text: e.target.value })} aria-label="Texte" />
              <input required placeholder="Source (URL ou ontologie)" value={form.source} onChange={(e) => setForm({ ...form, source: e.target.value })} aria-label="Source" />
              <input required placeholder="Votre nom" value={form.par} onChange={(e) => setForm({ ...form, par: e.target.value })} aria-label="Votre nom" />
              <button className="primary" type="submit">Ajouter</button>
            </form>
            <p className="muted">Un ajout manuel passe les contrôles automatiques (pas de chiffre, une source, ontologie cohérente) ; il est journalisé à votre nom.</p>
            <Table rows={data} cols={[['version', 'Version'], ['kind', 'Type'], ['concept', 'Concept'], ['label', 'Libellé'], ['text', 'Texte'], ['source', 'Source'], ['by', 'Par'], ['date', 'Date'], ['active', 'Actif']]}
              action={(r) => (
                <span className="row-actions">
                  <button className="ghost" onClick={() => act(() => agent.setActive(r.id, !r.active), r.active ? 'Désactivée : la prochaine réponse ne l’utilise plus.' : 'Réactivée.')}>{r.active ? 'Désactiver' : 'Activer'}</button>
                  <button className="ghost" onClick={() => confirm(`Revenir à la version ${r.version} ? Tout ce qui a été publié après sera désactivé.`) && act(() => agent.restore(r.version), `Retour à la version ${r.version}.`)}>Restaurer</button>
                </span>)} />
          </>
        )}
        {data && tab === 'analyses' && (
          <>
            <div className="addsource">
              {FILTERS.map(([k, l]) => (
                <select key={k} value={filters[k] || ''} onChange={(e) => setFilters({ ...filters, [k]: e.target.value })} aria-label={l}>
                  <option value="">{l} : tous</option>
                  {[...new Set(allAnalyses.map((a) => a[k]).filter(Boolean))].map((v) => <option key={v}>{v}</option>)}
                </select>
              ))}
              <button className="ghost" onClick={() => act(agent.runAnalyses, 'Analyse lancée : les résultats apparaissent au fil de l’eau.')}>Analyser les nouvelles conversations</button>
            </div>
            <Table rows={data.map((a) => ({ ...a, questions_sans_reponse: (a.questions_sans_reponse || []).join(' · ') || '—' }))}
              cols={[['session', 'Conversation'], ['profil', 'Profil'], ['intention', 'Intention'], ['stade', 'Stade'], ['sentiment', 'Sentiment'], ['besoin', 'Besoin'], ['questions_sans_reponse', 'Questions sans réponse']]} />
          </>
        )}
        {data && tab === 'reglages' && (
          <form className="settings" onSubmit={(e) => {
            e.preventDefault()
            const f = new FormData(e.currentTarget)
            act(() => agent.saveSettings({ llm_main: f.get('llm_main'), llm_judge: f.get('llm_judge'), stt: f.get('stt'), tts: f.get('tts'), langs_active: f.getAll('langs') }), 'Réglages enregistrés : ils s’appliquent sans redémarrer.')
          }}>
            <label>Modèle principal <input name="llm_main" defaultValue={data.valeurs.llm_main} /></label>
            <label>Modèle juge <input name="llm_judge" defaultValue={data.valeurs.llm_judge} /></label>
            <label>Reconnaissance vocale <select name="stt" defaultValue={data.valeurs.stt}>{data.choix.stt.map((c) => <option key={c}>{c}</option>)}</select></label>
            <label>Synthèse vocale <select name="tts" defaultValue={data.valeurs.tts}>{data.choix.tts.map((c) => <option key={c}>{c}</option>)}</select></label>
            <fieldset><legend>Langues actives</legend>{data.choix.langs_active.map((l) => (
              <label key={l} className="check"><input type="checkbox" name="langs" value={l} defaultChecked={data.valeurs.langs_active.includes(l)} /> {LANG_NAMES[l] || l}</label>))}</fieldset>
            <p className="muted">{data.note} Les droits d’accès restent le jeton de l’agent de l’AFI (variable d’environnement), jamais un réglage modifiable ici.</p>
            <button className="primary" type="submit">Enregistrer</button>
          </form>
        )}
        {data && tab === 'rejetes' && <Table rows={data} cols={[['what', 'Candidat'], ['kind', 'Type'], ['support', 'Sessions'], ['failed_check', 'Contrôle échoué'], ['detail', 'Détail'], ['date', 'Date']]} />}
        {data && tab === 'besoins' && <Table rows={data} cols={[['besoin', 'Demande sans service ni donnée'], ['count', 'Fois'], ['last_seen', 'Dernière']]} />}
        {data && tab === 'mal' && <Table rows={data} cols={[['question', 'Question'], ['lang', 'Langue'], ['script', 'Écriture'], ['count', 'Fois']]} />}
        {data && tab === 'sources' && (
          <>
            <form className="addsource" onSubmit={(e) => { e.preventDefault(); act(() => agent.addSource(url.trim(), nom.trim() || null), 'Source ajoutée.').then(() => { setUrl(''); setNom('') }) }}>
              <input type="url" required placeholder="https://…" value={url} onChange={(e) => setUrl(e.target.value)} aria-label="Adresse de la source" />
              <input placeholder="Nom (facultatif)" value={nom} onChange={(e) => setNom(e.target.value)} aria-label="Nom" />
              <button className="primary" type="submit">Ajouter</button>
              <button type="button" className="ghost" onClick={() => act(agent.reread, 'Sources relues.')}>Relire maintenant</button>
            </form>
            <Table rows={data.status.map((st) => ({ ...st, etat: st.etat === 'échec' ? `échec : ${st.erreur || ''}` : st.etat, texte_garde: st.texte_garde ? 'oui' : 'non' }))}
              cols={[['nom', 'Nom'], ['url', 'Adresse'], ['etat', 'État'], ['derniere_lecture', 'Dernière bonne lecture'], ['derniere_tentative', 'Dernière tentative'], ['texte_garde', 'Texte gardé']]}
              action={(r) => <button className="ghost" onClick={() => act(() => agent.removeSource(r.url), 'Source retirée.')}>Retirer</button>} />
            <h3>Journal des sources</h3>
            <Table rows={data.journal} cols={[['quand', 'Quand'], ['action', 'Action'], ['url', 'Source'], ['detail', 'Détail']]} />
          </>
        )}
      </section>
    </main>
  )
}
