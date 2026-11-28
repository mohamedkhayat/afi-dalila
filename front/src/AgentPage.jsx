import { useCallback, useEffect, useState } from 'react'
import AfiImg from './AfiImg.jsx'
import { ApiError, agent, getToken, setToken } from './api.js'

const TABS = [['journal', 'Journal'], ['rejetes', 'Candidats rejetés'], ['besoins', 'Besoins'], ['mal', 'Mal compris'], ['sources', 'Sources']]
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

  const load = useCallback(async () => {
    setErr(''); setData(null)
    try {
      if (tab === 'journal') setData(await agent.journal())
      else if (tab === 'rejetes') setData(await agent.candidates())
      else if (tab === 'besoins') setData(await agent.needs())
      else if (tab === 'mal') setData(await agent.misunderstood())
      else setData({ sources: await agent.sources(), journal: await agent.sourcesJournal() })
    } catch (e) {
      setErr(e instanceof ApiError && e.status === 401 ? 'Jeton requis : saisissez le jeton de l’agent de l’AFI.' : 'Impossible de charger cette liste pour le moment.')
    }
  }, [tab])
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
            <Table rows={data.sources} cols={[['nom', 'Nom'], ['url', 'Adresse'], ['lu_le', 'Dernière lecture']]}
              action={(r) => <button className="ghost" onClick={() => act(() => agent.removeSource(r.url), 'Source retirée.')}>Retirer</button>} />
            <h3>Journal des sources</h3>
            <Table rows={data.journal} cols={[['quand', 'Quand'], ['action', 'Action'], ['url', 'Source'], ['detail', 'Détail']]} />
          </>
        )}
      </section>
    </main>
  )
}
