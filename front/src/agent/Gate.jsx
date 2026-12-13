// Access to the agent de l'AFI: no token field in the page any more. When the service asks for an access code, one sign-in screen,
// once per device; when it has none configured, the screen says how to open it. Supervision stays closed by default on the server.
import { useState } from 'react'
import { KeyRound, LoaderCircle, LockKeyhole } from 'lucide-react'
import AfiImg from '../AfiImg.jsx'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

export default function Gate({ closed, onCode, error }) {
  const [code, setCode] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (e) => { e.preventDefault(); setBusy(true); try { await onCode(code.trim()) } finally { setBusy(false) } }
  return (
    <main className="relative grid min-h-dvh place-items-center overflow-hidden bg-[linear-gradient(150deg,#0d2436_0%,#17598b_55%,#0d3a5e_100%)] p-4" lang="fr" dir="ltr">
      <div className="pointer-events-none absolute -end-24 -top-24 size-96 rounded-full bg-cyan/20 blur-3xl" aria-hidden />
      <div className="pointer-events-none absolute -bottom-32 -start-16 size-96 rounded-full bg-action/20 blur-3xl" aria-hidden />
      <section className="relative w-full max-w-sm rounded-2xl border border-white/15 bg-card p-6 shadow-float">
        <div className="mb-5 flex items-center gap-3">
          <span className="flex size-11 items-center justify-center rounded-xl bg-white p-1 ring-1 ring-border"><AfiImg src="logo.png" fallback="/logo.svg" alt="" className="size-full object-contain" /></span>
          <div><h1 className="text-lg font-semibold">Agent de l’AFI</h1><p className="text-[13px] text-muted-foreground">Dalila, sous votre contrôle</p></div>
        </div>
        {closed ? (
          <div className="grid gap-3 text-sm">
            <p className="flex items-center gap-2 font-semibold"><LockKeyhole className="size-4 text-action-fg" />Accès fermé sur ce serveur</p>
            <p className="text-muted-foreground">Le service a démarré sans code d’accès : la supervision reste fermée par sécurité. Redémarrez-le avec <code className="rounded bg-muted px-1">AFI_AGENT_TOKEN=…</code> (ou <code className="rounded bg-muted px-1">AFI_AGENT_INSECURE_DEV=1</code> sur un poste de développement), puis rechargez la page.</p>
            <Button asChild variant="outline"><a href="#/">Retour à la carte</a></Button>
          </div>
        ) : (
          <form onSubmit={submit} className="grid gap-3">
            <label className="grid gap-1.5 text-[13px] font-medium">Code d’accès
              <div className="relative"><KeyRound className="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
                <Input type="password" autoFocus autoComplete="current-password" required value={code} onChange={(e) => setCode(e.target.value)} className="h-10 ps-9" /></div></label>
            {error && <p className="text-sm text-destructive" role="alert">{error}</p>}
            <Button type="submit" className="h-10" disabled={busy || !code.trim()}>{busy && <LoaderCircle className="animate-spin" />}Entrer</Button>
            <p className="text-[13px] text-muted-foreground">Demandé une seule fois sur cet appareil. « Se déconnecter » dans le menu l’oublie.</p>
          </form>
        )}
      </section>
    </main>
  )
}
