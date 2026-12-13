// « Modèles »: where the assistant finds its models. One provider is active; each role (principal, juge…) names one of its models.
// Providers are OpenAI-compatible endpoints (the team's llama-swap, vLLM, Ollama, OpenAI, OpenRouter…). API keys go to the server,
// which keeps them outside the repository and only ever sends back whether one is set and its last four characters.
// Shared by Dalila's agent de l'AFI and Amine's administration (same component, its own `api`, presets and notice).
import { useEffect, useState } from 'react'
import { CheckCircle2, CircleAlert, Cpu, KeyRound, LoaderCircle, Pencil, Plus, Server, Trash2, Zap } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Sheet, SheetContent, SheetDescription, SheetFooter, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { cn } from '@/lib/utils'

// what each role does, in words (the role ids come from the server)
const ROLE_HELP = { main: 'Celui qui répond aux questions.', judge: 'Celui qui relit : il analyse les conversations et vérifie ce qui est appris.', ocr: 'Celui qui lit les documents scannés.' }

const Field = ({ label, hint, children }) => (
  <label className="grid gap-1.5 text-[13px] font-medium">{label}{children}{hint && <small className="text-[13px] font-normal text-muted-foreground">{hint}</small>}</label>
)
const Sel = ({ className, ...p }) => <select className={cn('h-9 w-full rounded-md border border-input bg-card px-2.5 text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50', className)} {...p} />

export const PRESETS = [
  { nom: 'llama-swap (GPU de l’équipe)', kind: 'llama-swap', base_url: 'http://100.80.43.34:8080/v1' },
  { nom: 'Ollama (ce poste)', kind: 'openai', base_url: 'http://localhost:11434/v1' },
  { nom: 'vLLM', kind: 'openai', base_url: 'http://localhost:8000/v1' },
  { nom: 'OpenAI', kind: 'openai', base_url: 'https://api.openai.com/v1' },
  { nom: 'OpenRouter', kind: 'openai', base_url: 'https://openrouter.ai/api/v1' },
]

function ProviderSheet({ open, onOpenChange, initial, kinds, presets, onSave, notice }) {
  const [f, setF] = useState({ nom: '', kind: 'openai', base_url: '', api_key: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => { if (open) { setF(initial ? { id: initial.id, nom: initial.nom, kind: initial.kind, base_url: initial.base_url, api_key: '' } : { nom: '', kind: 'openai', base_url: '', api_key: '' }); setErr('') } }, [open])
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr('')
    const body = { ...f }
    if (initial && !body.api_key) delete body.api_key   // left empty while editing: the key stays as it is
    try { await onSave(body); onOpenChange(false) } catch (x) { setErr(x?.body?.detail || 'Enregistrement impossible.') } finally { setBusy(false) }
  }
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent className="w-full gap-0 overflow-y-auto sm:max-w-md">
        <SheetHeader className="border-b">
          <SheetTitle>{initial?.builtin ? 'Clé et adresse du serveur' : initial ? 'Modifier le fournisseur' : 'Ajouter un fournisseur'}</SheetTitle>
          <SheetDescription>Une adresse compatible OpenAI (…/v1) et, si le fournisseur en demande une, sa clé.</SheetDescription>
        </SheetHeader>
        <form onSubmit={submit} className="grid gap-4 p-4">
          {!initial && (
            <div className="grid gap-1.5"><p className="text-[13px] font-medium">Modèles courants</p>
              <div className="flex flex-wrap gap-1.5">{presets.map((p) => (
                <button key={p.nom} type="button" onClick={() => setF({ ...f, nom: p.nom, kind: p.kind, base_url: p.base_url })}
                  className={cn('h-8 rounded-full border bg-card px-3 text-[13px] font-medium text-muted-foreground hover:border-primary/50 hover:text-foreground', f.base_url === p.base_url && 'border-primary bg-accent text-primary dark:text-accent-foreground')}>{p.nom}</button>))}
              </div></div>
          )}
          {!initial?.builtin && <Field label="Nom"><Input required maxLength={60} value={f.nom} onChange={set('nom')} placeholder="ex. OpenRouter" /></Field>}
          <Field label="Type" hint={f.kind === 'llama-swap' ? 'Le GPU partagé est vérifié avant chaque appel : un modèle chargé par quelqu’un d’autre n’est jamais déchargé.' : 'Aucune vérification de GPU : chaque appel part directement.'}>
            <Sel value={f.kind} onChange={set('kind')}>{Object.entries(kinds).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</Sel></Field>
          <Field label="Adresse de l’API" hint="Sans identifiant ni paramètre dans l’adresse."><Input required type="url" value={f.base_url} onChange={set('base_url')} placeholder="https://…/v1" /></Field>
          <Field label="Clé API" hint={initial?.has_key && f.base_url.replace(/\/$/, '') !== initial.base_url ? 'Adresse changée : par sécurité, la clé enregistrée sera effacée. Retapez-la si ce nouveau serveur en demande une.'
            : initial?.has_key ? `Une clé est enregistrée (${initial.key_hint}). Laissez vide pour la garder.` : 'Gardée sur le serveur, hors du dépôt ; jamais renvoyée à cette page.'}>
            <Input type="password" autoComplete="off" value={f.api_key} onChange={set('api_key')} placeholder={initial?.has_key ? '••••••••  (inchangée)' : 'sk-…'} /></Field>
          {initial?.has_key && <button type="button" className="justify-self-start text-[13px] font-medium text-destructive hover:underline" onClick={() => onSave({ id: initial.id, api_key: '' }).then(() => onOpenChange(false)).catch(() => setErr('Suppression impossible.'))}>Supprimer la clé enregistrée</button>}
          {notice && <p className="rounded-lg border border-action/30 bg-action-tint/60 px-3 py-2 text-[13px]">{notice}</p>}
          {err && <p className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive" role="alert">{err}</p>}
          <SheetFooter className="flex-row justify-end gap-2 p-0 pt-2">
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)}>Annuler</Button>
            <Button type="submit" disabled={busy}>{busy && <LoaderCircle className="animate-spin" />}Enregistrer</Button>
          </SheetFooter>
        </form>
      </SheetContent>
    </Sheet>
  )
}

export default function ModelsPanel({ api, presets = PRESETS, notice, title = 'Modèles et fournisseurs', lede }) {
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  const [lists, setLists] = useState({})        // provider id -> {ok, models, ms, error} | 'loading'
  const [choice, setChoice] = useState({})      // role -> model (being chosen)
  const [sheet, setSheet] = useState(null)      // null | 'new' | provider
  const [trial, setTrial] = useState({})        // role -> result | 'loading'
  const [info, setInfo] = useState('')
  const load = () => api.models().then((x) => { setD(x); setChoice(x.models) }).catch((e) => setErr(e?.status === 401 ? 'Accès refusé.' : 'Impossible de lire la configuration des modèles.'))
  useEffect(() => { load() }, [])
  const probe = (id) => { setLists((l) => ({ ...l, [id]: 'loading' })); api.providerModels(id).then((r) => setLists((l) => ({ ...l, [id]: r }))).catch(() => setLists((l) => ({ ...l, [id]: { ok: false, error: 'injoignable', models: [] } }))) }
  useEffect(() => { if (d?.active) probe(d.active) }, [d?.active])
  if (err) return <p className="rounded-lg border border-action/30 bg-action-tint px-3 py-2 text-sm" role="alert">{err}</p>
  if (!d) return <div className="grid gap-3">{[0, 1, 2].map((i) => <div key={i} className="h-24 animate-pulse rounded-xl bg-muted" />)}</div>
  const active = d.providers.find((p) => p.active)
  const list = lists[d.active]
  const options = list && list !== 'loading' && list.ok ? list.models : []
  const dirty = Object.keys(d.roles).some((r) => (choice[r] || '') !== (d.models[r] || ''))
  const use = async (pid) => { setInfo(''); try { const x = await api.activate(pid, {}); setD(x); setChoice(x.models); setInfo(`Fournisseur actif : ${x.providers.find((p) => p.active)?.nom}. Choisissez les modèles ci-dessous.`) } catch (e) { setInfo(e?.body?.detail || 'Impossible.') } }
  const saveModels = async () => { setInfo(''); try { const x = await api.activate(d.active, choice); setD(x); setChoice(x.models); setInfo('Modèles enregistrés : la prochaine réponse les utilise.') } catch (e) { setInfo(e?.body?.detail || 'Impossible.') } }
  const tryRole = (role) => { setTrial((t) => ({ ...t, [role]: 'loading' })); api.tryModel(role).then((r) => setTrial((t) => ({ ...t, [role]: r }))).catch(() => setTrial((t) => ({ ...t, [role]: { ok: false, error: 'injoignable' } }))) }

  return (
    <div className="grid gap-6">
      <header className="grid gap-1.5">
        <h1 className="flex items-center gap-2.5 text-2xl font-semibold tracking-tight"><Cpu className="size-6 text-primary dark:text-accent-foreground" />{title}</h1>
        {lede && <p className="max-w-3xl text-sm text-pretty text-muted-foreground">{lede}</p>}
      </header>
      {info && <p className="flex items-center gap-2 rounded-lg border border-ok/30 bg-ok-tint px-3 py-2 text-sm text-ok" role="status"><CheckCircle2 className="size-4 shrink-0" />{info}</p>}

      {/* what answers now */}
      <section className="overflow-hidden rounded-2xl border bg-card">
        <div className="flex flex-wrap items-center gap-3 border-b bg-[linear-gradient(135deg,var(--accent),transparent)] px-5 py-4">
          <span className="grid size-10 place-items-center rounded-xl bg-primary text-primary-foreground"><Zap className="size-5" /></span>
          <div className="min-w-0 flex-1"><p className="text-[13px] text-muted-foreground">Fournisseur actif</p><p className="truncate text-lg font-semibold">{active?.nom}</p>
            <p className="truncate font-mono text-[13px] text-muted-foreground">{active?.base_url}</p></div>
          {list === 'loading' ? <span className="inline-flex items-center gap-1.5 text-[13px] text-muted-foreground"><LoaderCircle className="size-3.5 animate-spin" />Lecture des modèles…</span>
            : list?.ok ? <span className="inline-flex items-center gap-1.5 rounded-full border border-ok/30 bg-ok-tint px-2.5 py-1 text-[13px] font-medium text-ok"><CheckCircle2 className="size-3.5" />{list.models.length} modèle(s) · {list.ms} ms</span>
              : list ? <span className="inline-flex items-center gap-1.5 rounded-full border border-action/35 bg-action-tint px-2.5 py-1 text-[13px] font-medium text-action-fg"><CircleAlert className="size-3.5" />{list.error}</span> : null}
        </div>
        <div className="grid gap-4 p-5 md:grid-cols-2">
          {Object.entries(d.roles).map(([role, label]) => (
            <div key={role} className="grid gap-2 rounded-xl border p-4">
              <div><p className="text-[15px] font-semibold">{label}</p>{ROLE_HELP[role] && <p className="text-[13px] text-muted-foreground">{ROLE_HELP[role]}</p>}</div>
              <Input list={`models-${role}`} value={choice[role] || ''} onChange={(e) => setChoice({ ...choice, [role]: e.target.value })} placeholder="nom du modèle" className="font-mono text-sm" />
              {options.length > 0 && choice[role] && !options.includes(choice[role]) && <p className="flex items-center gap-1.5 text-[13px] font-medium text-action-fg" role="alert"><CircleAlert className="size-3.5 shrink-0" />Ce fournisseur ne sert pas « {choice[role]} ». Choisissez un modèle ci-dessous.</p>}
              <datalist id={`models-${role}`}>{options.map((m) => <option key={m} value={m} />)}</datalist>
              {options.length > 0 && <div className="flex max-h-24 flex-wrap gap-1 overflow-y-auto">{options.slice(0, 30).map((m) => (
                <button key={m} type="button" onClick={() => setChoice({ ...choice, [role]: m })}
                  className={cn('h-6 rounded-full border px-2 font-mono text-[11px] text-muted-foreground hover:border-primary/50 hover:text-foreground', choice[role] === m && 'border-primary bg-primary text-primary-foreground hover:text-primary-foreground')}>{m}</button>))}</div>}
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <Button type="button" variant="outline" size="sm" className="h-8" onClick={() => tryRole(role)} disabled={trial[role] === 'loading' || dirty}>
                  {trial[role] === 'loading' ? <LoaderCircle className="animate-spin" /> : <Zap />}Essayer</Button>
                {trial[role] && trial[role] !== 'loading' && (trial[role].ok
                  ? <span className="text-[13px] text-ok">✓ {trial[role].model} a répondu en {trial[role].ms} ms</span>
                  : <span className="text-[13px] text-action-fg">{trial[role].error}</span>)}
              </div>
            </div>))}
        </div>
        <div className="flex flex-wrap items-center gap-3 border-t px-5 py-3">
          <p className="min-w-0 flex-1 text-[13px] text-muted-foreground">{dirty ? 'Modifications non enregistrées. « Essayer » utilise les modèles enregistrés.' : 'Changer de modèle s’applique à la réponse suivante, sans redémarrer.'}</p>
          <Button type="button" variant="ghost" size="sm" disabled={!dirty} onClick={() => setChoice(d.models)}>Annuler</Button>
          <Button type="button" size="sm" disabled={!dirty} onClick={saveModels}>Enregistrer les modèles</Button>
        </div>
      </section>

      {/* providers */}
      <section className="grid gap-3">
        <div className="flex items-center gap-2"><h2 className="text-[15px] font-semibold">Fournisseurs</h2>
          <Button type="button" size="sm" className="ms-auto" onClick={() => setSheet('new')}><Plus />Ajouter un fournisseur</Button></div>
        <ul className="grid gap-3 lg:grid-cols-2">
          {d.providers.map((p) => {
            const l = lists[p.id]
            return (
              <li key={p.id} className={cn('grid gap-3 rounded-xl border bg-card p-4', p.active && 'border-primary/50 ring-1 ring-primary/20')}>
                <div className="flex items-start gap-3">
                  <span className={cn('grid size-9 shrink-0 place-items-center rounded-lg', p.active ? 'bg-primary text-primary-foreground' : 'bg-muted text-muted-foreground')}><Server className="size-4" /></span>
                  <div className="min-w-0 flex-1">
                    <p className="flex flex-wrap items-center gap-2 font-semibold">{p.nom}
                      {p.active && <span className="rounded-full bg-primary px-2 py-0.5 text-[10.5px] font-semibold text-primary-foreground">actif</span>}
                      <span className="rounded-full border px-2 py-0.5 text-[10.5px] font-medium text-muted-foreground">{p.kind}</span></p>
                    <p className="truncate font-mono text-[13px] text-muted-foreground" title={p.base_url}>{p.base_url}</p>
                    <p className="mt-1 flex items-center gap-1.5 text-[13px] text-muted-foreground"><KeyRound className="size-3.5" />{p.has_key ? `clé enregistrée ${p.key_hint}` : 'aucune clé'}{p.builtin && (p.changed ? ' · saisie sur cette page' : ' · variables du serveur')}</p>
                  </div>
                </div>
                {l && l !== 'loading' && (
                  <p className={cn('rounded-lg px-3 py-2 text-[13px]', l.ok ? 'bg-ok-tint text-ok' : 'bg-action-tint text-action-fg')}>
                    {l.ok ? `Joignable en ${l.ms} ms · ${l.models.length} modèle(s)${l.models.length ? ` : ${l.models.slice(0, 4).join(', ')}${l.models.length > 4 ? '…' : ''}` : ''}` : `Échec : ${l.error}`}
                    {!l.ok && /clé/.test(l.error || '') && <button type="button" className="ms-2 font-semibold underline underline-offset-2" onClick={() => setSheet(p)}>{p.has_key ? "Saisir la bonne clé" : "Saisir la clé"}</button>}</p>)}
                <div className="flex flex-wrap gap-1.5">
                  {!p.active && <Button type="button" size="sm" className="h-8" onClick={() => use(p.id)}>Utiliser</Button>}
                  <Button type="button" variant="outline" size="sm" className="h-8" onClick={() => probe(p.id)} disabled={l === 'loading'}>{l === 'loading' ? <LoaderCircle className="animate-spin" /> : <CheckCircle2 />}Tester</Button>
                  <Button type="button" variant="ghost" size="sm" className="h-8" onClick={() => setSheet(p)}>{p.builtin ? <KeyRound /> : <Pencil />}{p.builtin ? (p.has_key ? 'Changer la clé' : 'Saisir la clé') : 'Modifier'}</Button>
                  {p.builtin && p.changed && <Button type="button" variant="ghost" size="sm" className="h-8 text-muted-foreground" onClick={() => confirm('Oublier la clé et l’adresse saisies ici et revenir aux variables du serveur ?') && api.deleteProvider(p.id).then(load)}>Revenir aux variables du serveur</Button>}
                  {!p.builtin && <Button type="button" variant="ghost" size="sm" className="h-8 text-muted-foreground hover:text-destructive" onClick={() => confirm(`Retirer « ${p.nom} » et sa clé ?`) && api.deleteProvider(p.id).then(load)}><Trash2 />Retirer</Button>}
                </div>
              </li>)
          })}
        </ul>
        <p className="text-[13px] text-muted-foreground">Les clés sont enregistrées sur le serveur dans <code className="rounded bg-muted px-1 py-0.5">{d.file}</code>, hors du dépôt, lisibles par son seul compte. Le fournisseur « Serveur » part des variables du serveur (AFI_LLM_BASE_URL, AFI_LLM_API_KEY) ; une clé saisie ici les remplace, et « Revenir aux variables du serveur » l’oublie.</p>
      </section>

      <ProviderSheet open={!!sheet} onOpenChange={(o) => !o && setSheet(null)} initial={sheet && sheet !== 'new' ? sheet : null} kinds={d.kinds} presets={presets} notice={notice}
        onSave={async (body) => { await api.saveProvider(body); await load() }} />
    </div>
  )
}
