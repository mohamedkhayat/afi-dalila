// Teaching Dalila, under the agent de l'AFI's control: the questions she did not understand or that visitors rated badly, the unknown
// words that keep coming back, a form to teach a word (synonym) or a fact (connaissance) with the automatic checks shown before
// publishing, and the automatic learning cycle started from here. Every publication is journaled and can be undone.
import { useEffect, useMemo, useState } from 'react'
import { BookOpenCheck, Check, CircleDashed, GraduationCap, LoaderCircle, MessageSquareWarning, Play, Search, ThumbsDown, Type, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { NativeSelect, Pill } from '@/components/bits.jsx'
import { agent } from '../api.js'
import { Pager, SearchBox, score, useSearchPage } from '@/components/data-list.jsx'
import { LANG_NAMES } from '../agentData.js'
import { cn } from '@/lib/utils'

export const CHECKS = [['support', 'Soutien', 'plusieurs visiteurs (sauf ajout manuel)'], ['source', 'Source vérifiable', 'ontologie ou source configurée'],
  ['no_figure', 'Sans chiffre', 'aucun prix, surface ni délai'], ['ontology', 'Ontologie cohérente', 'concept connu, aucun conflit'], ['regression', 'Jeu de test', 'le score ne baisse pas']]

/** The automatic checks, in order: passed, the one that failed (with its reason), the ones not reached. */
export function Pipeline({ result, compact }) {
  return (
    <ol className={cn('grid gap-1.5', !compact && 'sm:grid-cols-5')}>
      {CHECKS.map(([k, label, hint]) => {
        const passed = result?.passed?.includes(k), failed = result?.failed === k
        return (
          <li key={k} className={cn('flex items-start gap-2 rounded-lg border px-2.5 py-2 text-[13px]', passed && 'border-ok/30 bg-ok-tint', failed && 'border-action/40 bg-action-tint', !result && 'bg-muted/40')}>
            <span className={cn('mt-0.5 grid size-4 shrink-0 place-items-center rounded-full', passed ? 'bg-ok text-white' : failed ? 'bg-action text-white' : 'border border-dashed border-muted-foreground/50')}>
              {passed ? <Check className="size-3" /> : failed ? <X className="size-3" /> : null}</span>
            <span className="grid"><b className="font-semibold">{label}</b><span className="text-muted-foreground">{failed && result.detail ? result.detail : hint}</span></span>
          </li>)
      })}
    </ol>
  )
}

/** One partner page among many (146 and counting): a search, never a long menu. */
function SitePicker({ srcs, value, onChange }) {
  const [q, setQ] = useState('')
  const chosen = srcs.find((s) => s.url === value)
  const found = useMemo(() => (q.trim() ? srcs.map((s) => [score(`${s.nom} ${s.url}`, q), s]).filter(([n]) => n > 0).sort((a, b) => b[0] - a[0]).map(([, s]) => s) : srcs).slice(0, 6), [q, srcs])
  if (chosen) return (
    <div className="flex items-center gap-2 rounded-md border border-primary/40 bg-accent px-3 py-2 text-sm"><Check className="size-4 shrink-0 text-primary" /><b className="min-w-0 flex-1 truncate font-semibold">{chosen.nom || chosen.url}</b>
      <button type="button" className="text-[13px] text-muted-foreground hover:text-foreground" onClick={() => onChange('')}>changer</button></div>)
  return (
    <div className="grid gap-1.5 rounded-md border p-2">
      <div className="relative"><Search className="pointer-events-none absolute start-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" /><Input value={q} onChange={(e) => setQ(e.target.value)} placeholder={`Chercher parmi ${srcs.length} pages (incitations, financement…)`} className="ps-8" /></div>
      <ul className="grid">{found.map((s) => (
        <li key={s.url}><button type="button" className="w-full truncate rounded px-2 py-1.5 text-start text-sm font-normal hover:bg-accent" title={s.url} onClick={() => onChange(s.url)}>{s.nom || s.url}</button></li>))}
        {!found.length && <li className="px-2 py-2 text-[13px] font-normal text-muted-foreground">Aucune page ne correspond.</li>}</ul>
    </div>)
}

/** Teach a word or a fact: concept from the ontology, source from the configured ones, checks before publishing. */
export function LearnSheet({ open, onOpenChange, prefill, onDone }) {
  const [concepts, setConcepts] = useState([])
  const [srcs, setSrcs] = useState([])
  const [q, setQ] = useState('')
  const [f, setF] = useState({ kind: 'synonym', concept: '', label: '', text: '', source: 'ontologie', par: '' })
  const [check, setCheck] = useState(null)
  const [busy, setBusy] = useState(null)
  const [done, setDone] = useState(null)
  useEffect(() => {
    if (!open) return
    setF((x) => ({ ...x, kind: prefill?.kind || 'synonym', label: prefill?.label || '', text: prefill?.text || '', concept: prefill?.concept || '', source: prefill?.kind === 'connaissance' ? 'expert' : 'ontologie', par: x.par || localStorage.getItem('dalila.agent.par') || '' }))
    setCheck(null); setDone(null); setQ('')
    if (!concepts.length) agent.concepts().then(setConcepts).catch(() => {})
    agent.sources().then((s) => setSrcs(s || [])).catch(() => {})
  }, [open])
  const set = (k, v) => { setF((x) => ({ ...x, [k]: v })); setCheck(null) }
  const shown = useMemo(() => (q.trim() ? concepts.map((c) => [score(`${c.label} ${c.id.replace(/_/g, ' ')}`, q), c]).filter(([n]) => n > 0).sort((x, y) => y[0] - x[0]).map(([, c]) => c) : concepts).slice(0, 60), [q, concepts])  // accents, case and close spellings forgiven
  const body = () => ({ ...f, text: f.kind === 'connaissance' ? f.text : null })
  const verify = async () => { setBusy('check'); try { setCheck(await agent.testKnowledge(body())) } catch (e) { setCheck({ ok: false, failed: null, detail: e?.body?.detail || 'Vérification impossible.' }) } finally { setBusy(null) } }
  const publish = async (e) => {
    e.preventDefault(); setBusy('pub'); localStorage.setItem('dalila.agent.par', f.par)
    try { const r = await agent.addKnowledge(body()); setDone(r); setCheck(r); if (r.status === 'publiée') onDone?.(r) } catch (x) { setDone({ status: 'erreur', detail: x?.body?.detail || 'Ajout impossible.' }) } finally { setBusy(null) }
  }
  const concept = concepts.find((c) => c.id === f.concept)
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent className="w-full gap-0 overflow-y-auto sm:max-w-xl">
        <SheetHeader className="border-b">
          <SheetTitle className="flex items-center gap-2"><GraduationCap className="size-5 text-primary dark:text-accent-foreground" />Apprendre à Dalila</SheetTitle>
          <SheetDescription>Les mêmes contrôles que pour ce qu’elle apprend seule ; l’ajout est journalisé à votre nom et se défait en un clic.</SheetDescription>
        </SheetHeader>
        <form onSubmit={publish} className="grid gap-4 p-4">
          {prefill?.question && <blockquote className="rounded-lg bg-muted/70 px-3 py-2 text-sm" dir="auto">« {prefill.question} »</blockquote>}
          <div className="grid grid-cols-2 gap-2" role="group" aria-label="Type">
            {[['synonym', 'Un mot', 'ce mot veut dire…', Type], ['connaissance', 'Une connaissance', 'un fait court et sourcé', BookOpenCheck]].map(([k, l, d, I]) => (
              <button key={k} type="button" aria-pressed={f.kind === k} onClick={() => { set('kind', k); set('source', k === 'synonym' ? 'ontologie' : 'expert') }}
                className={cn('grid gap-0.5 rounded-xl border p-3 text-start transition-colors hover:border-primary/50', f.kind === k && 'border-primary bg-accent')}>
                <span className="flex items-center gap-2 text-sm font-semibold"><I className="size-4" />{l}</span><span className="text-[13px] text-muted-foreground">{d}</span></button>))}
          </div>
          <label className="grid gap-1.5 text-[13px] font-medium">{f.kind === 'synonym' ? 'Le mot ou l’expression des visiteurs' : 'La question ou les mots qui l’appellent'}
            <Input required dir="auto" value={f.label} onChange={(e) => set('label', e.target.value)} placeholder={f.kind === 'synonym' ? 'maasra zit' : 'horaires du guichet'} /></label>
          <div className="grid gap-1.5 text-[13px] font-medium">Le concept de l’ontologie
            {concept ? (
              <div className="flex items-center gap-2 rounded-md border border-primary/40 bg-accent px-3 py-2 text-sm"><Check className="size-4 text-primary" /><b className="font-semibold">{concept.label}</b><code className="text-[13px] text-muted-foreground">{concept.id}</code>
                <button type="button" className="ms-auto text-[13px] text-muted-foreground hover:text-foreground" onClick={() => set('concept', '')}>changer</button></div>
            ) : (
              <div className="grid gap-1.5 rounded-md border p-2">
                <div className="relative"><Search className="pointer-events-none absolute start-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" /><Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Chercher un concept (huilerie, port, banque…)" className="ps-8" /></div>
                <ul className="grid max-h-48 overflow-y-auto">{shown.map((c) => (
                  <li key={c.id}><button type="button" className="flex w-full items-baseline gap-2 rounded px-2 py-1.5 text-start text-sm hover:bg-accent" onClick={() => set('concept', c.id)}>
                    <span className="min-w-0 flex-1 truncate">{c.label}</span><code className="shrink-0 text-[11px] text-muted-foreground">{c.id}</code></button></li>))}
                  {!shown.length && <li className="px-2 py-2 text-[13px] text-muted-foreground">{concepts.length ? 'Aucun concept.' : 'Chargement…'}</li>}</ul>
              </div>)}
          </div>
          {f.kind === 'connaissance' && (
            <label className="grid gap-1.5 text-[13px] font-medium">Ce que Dalila doit savoir
              <Textarea dir="auto" rows={3} required value={f.text} onChange={(e) => set('text', e.target.value)} placeholder="Une phrase courte, sans chiffre (les prix et surfaces viennent toujours de la base)." /></label>)}
          <div className="grid gap-1.5 text-[13px] font-medium">D’où vient cette information ?
            <div className="grid gap-1.5 sm:grid-cols-3" role="radiogroup" aria-label="Source">
              {[f.kind === 'synonym' && ['ontologie', 'Du concept lui-même', 'le mot désigne ce concept'], ['expert', 'De mon expertise', 'je m’en porte garant'], ['site', 'D’une page partenaire', 'TIA, APIA, FIPA…']].filter(Boolean).map(([k, l, d]) => {
                const on = k === 'site' ? !['ontologie', 'expert'].includes(f.source) : f.source === k
                return (
                  <button key={k} type="button" role="radio" aria-checked={on} onClick={() => set('source', k === 'site' ? '' : k)}
                    className={cn('grid gap-0.5 rounded-lg border p-2.5 text-start transition-colors hover:border-primary/50', on && 'border-primary bg-accent')}>
                    <span className="text-sm font-semibold">{l}</span><span className="text-[12px] font-normal text-muted-foreground">{d}</span></button>)
              })}
            </div>
            {f.source === 'expert' && <small className="text-[13px] font-normal text-muted-foreground">L’ajout est signé de votre nom dans l’historique : vous en êtes la source.</small>}
            {!['ontologie', 'expert'].includes(f.source) && <SitePicker srcs={srcs} value={f.source} onChange={(u) => set('source', u)} />}
          </div>
          <label className="grid gap-1.5 text-[13px] font-medium">Votre nom (pour le journal)<Input required value={f.par} onChange={(e) => set('par', e.target.value)} /></label>

          <div className="grid gap-2 rounded-xl border bg-card p-3">
            <div className="flex items-center gap-2"><p className="text-[13px] font-semibold">Contrôles automatiques</p>
              {check && !done && <span className={cn('text-[13px] font-medium', check.ok ? 'text-ok' : 'text-action-fg')}>{check.ok ? 'tout passe : prêt à publier' : 'un contrôle bloque'}</span>}</div>
            <Pipeline result={check} compact />
          </div>
          {done && (done.status === 'publiée'
            ? <p className="flex items-center gap-2 rounded-lg border border-ok/30 bg-ok-tint px-3 py-2 text-sm text-ok"><Check className="size-4" />Publiée (version {done.version}) : la prochaine réponse l’utilise.</p>
            : <p className="rounded-lg border border-action/35 bg-action-tint px-3 py-2 text-sm">Refusée : {done.detail || done.failed}. Elle est rangée dans Contrôles › Refusé.</p>)}
          <div className="flex flex-wrap justify-end gap-2 border-t pt-3">
            <Button type="button" variant="outline" onClick={verify} disabled={!!busy || !f.concept || !f.label || !f.source}>{busy === 'check' ? <LoaderCircle className="animate-spin" /> : <CircleDashed />}Vérifier</Button>
            <Button type="submit" disabled={!!busy || !f.concept || !f.source || check?.ok === false || done?.status === 'publiée'}>{busy === 'pub' ? <LoaderCircle className="animate-spin" /> : <GraduationCap />}Publier</Button>
          </div>
        </form>
      </SheetContent>
    </Sheet>
  )
}

/** The automatic cycle: what it does, start it now, and how it ended. */
export function CyclePanel({ onDone }) {
  const [st, setSt] = useState(null)
  const follow = async () => {
    for (;;) {
      let s
      try { s = await agent.learnState() } catch { return }
      setSt(s)
      if (!s.en_cours) { if (s.resultat) onDone?.(); return }
      await new Promise((r) => setTimeout(r, 1500))
    }
  }
  useEffect(() => { follow() }, [])
  const run = async () => { try { setSt(await agent.learnRun()); follow() } catch { setSt({ erreur: 'accès refusé' }) } }
  const r = st?.resultat
  return (
    <section className="grid gap-4 rounded-2xl border bg-card p-5">
      <div className="flex flex-wrap items-start gap-3">
        <span className="grid size-10 place-items-center rounded-xl bg-primary text-primary-foreground"><GraduationCap className="size-5" /></span>
        <div className="min-w-0 flex-1"><h2 className="text-[15px] font-semibold">Apprentissage automatique</h2>
          <p className="mt-0.5 max-w-2xl text-sm text-muted-foreground">Dalila reprend les mots que plusieurs visiteurs emploient sans être compris et cherche à quel concept ils correspondent : d’abord dans l’ontologie (orthographe proche, mots voisins dans les mêmes questions), sans GPU ; le modèle n’aide que pour les mots restants, et seulement si le GPU est libre. Les contrôles décident ensuite.</p></div>
        <Button type="button" onClick={run} disabled={st?.en_cours}>{st?.en_cours ? <LoaderCircle className="animate-spin" /> : <Play />}{st?.en_cours ? 'En cours…' : 'Lancer maintenant'}</Button>
      </div>
      <Pipeline result={null} />
      {st?.mode && !st.en_cours && <p className="text-[13px] text-muted-foreground">Dernier passage : {st.mode}.</p>}
      {st && !st.en_cours && (st.erreur ? <p className="rounded-lg border border-action/35 bg-action-tint px-3 py-2 text-sm">Interrompu ({st.erreur}).</p>
          : r ? <p className="flex flex-wrap gap-2 text-sm"><Pill tone="ok">{r.published} publié(s)</Pill><Pill tone="warn">{r.rejected} rejeté(s)</Pill><Pill tone="off">{r.skipped} sans proposition</Pill>
            <span className="text-[13px] text-muted-foreground">terminé le {new Date(st.fini.replace(' ', 'T') + (st.fini.endsWith('Z') ? '' : 'Z')).toLocaleString('fr-FR', { dateStyle: 'medium', timeStyle: 'short' })}</span></p> : null)}
    </section>
  )
}

/** What Dalila could learn from: questions and words, each with « Apprendre ». */
export function LearnInbox({ onLearn, reloadKey }) {
  const [d, setD] = useState(null)
  const [mode, setMode] = useState('questions')
  const qs = useSearchPage(d?.questions || [], { pageSize: 10, text: (q) => `${q.question} ${q.commentaires.join(' ')} ${q.lang}` })
  const ws = useSearchPage(d?.mots || [], { pageSize: 18, text: (m) => m.mot })
  useEffect(() => { agent.learnInbox().then(setD).catch(() => setD({ questions: [], mots: [] })) }, [reloadKey])
  if (!d) return <div className="grid gap-2">{[0, 1, 2].map((i) => <div key={i} className="h-16 animate-pulse rounded-xl bg-muted" />)}</div>
  const tabs = [['questions', `Questions (${d.questions.length})`, MessageSquareWarning], ['mots', `Mots inconnus (${d.mots.length})`, Type]]
  return (
    <section className="grid gap-3">
      <div className="flex gap-1 rounded-lg bg-muted p-1 sm:w-fit">{tabs.map(([k, l, I]) => (
        <button key={k} type="button" aria-pressed={mode === k} onClick={() => setMode(k)} className={cn('flex h-9 flex-1 items-center justify-center gap-1.5 rounded-md px-3 text-sm font-medium whitespace-nowrap text-muted-foreground', mode === k && 'bg-card text-foreground shadow-xs')}><I className="size-4" />{l}</button>))}</div>
      {mode === 'questions' && (d.questions.length ? (<>
        {d.questions.length > 5 && <SearchBox s={qs} placeholder="Chercher une question…" />}
        <ul className="grid gap-2">{qs.rows.map((q, i) => (
          <li key={i} className="flex flex-wrap items-start gap-3 rounded-xl border bg-card p-4">
            <div className="grid min-w-0 flex-1 gap-1.5">
              <p className="text-sm font-medium" dir="auto">{q.question}</p>
              <p className="flex flex-wrap items-center gap-1.5">
                <Pill tone="info">{LANG_NAMES[q.lang] || q.lang}{q.script ? ` · ${q.script}` : ''}</Pill>
                {q.count > 1 && <Pill tone="warn">×{q.count}</Pill>}
                {q.non_compris > 0 && <Pill tone="warn">non comprise</Pill>}
                {q.mal_note > 0 && <Pill tone="off"><ThumbsDown className="size-3" />mal notée</Pill>}
              </p>
              {q.commentaires.map((c, j) => <p key={j} className="border-s-2 ps-2.5 text-[13px] text-muted-foreground" dir="auto">« {c} »</p>)}
            </div>
            <Button type="button" size="sm" onClick={() => onLearn({ question: q.question, label: q.question, kind: 'connaissance' })}><GraduationCap />Apprendre</Button>
          </li>))}</ul>
        <Pager s={qs} /></>
      ) : <p className="rounded-xl border border-dashed px-4 py-10 text-center text-sm text-muted-foreground">Aucune question non comprise ni mal notée.</p>)}
      {mode === 'mots' && (d.mots.length ? (<>
        {d.mots.length > 9 && <SearchBox s={ws} placeholder="Chercher un mot…" />}
        <ul className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">{ws.rows.map((m) => (
          <li key={m.mot} className="flex items-center gap-3 rounded-xl border bg-card p-3">
            <div className="min-w-0 flex-1"><p className="truncate font-mono text-sm font-semibold" dir="auto">{m.mot}</p><p className="text-[13px] text-muted-foreground">dans {m.questions} question(s) non comprise(s)</p></div>
            <Button type="button" variant="outline" size="sm" onClick={() => onLearn({ label: m.mot, kind: 'synonym' })}>Apprendre</Button>
          </li>))}</ul>
        <Pager s={ws} /></>
      ) : <p className="rounded-xl border border-dashed px-4 py-10 text-center text-sm text-muted-foreground">Aucun mot inconnu qui revient.</p>)}
    </section>
  )
}
