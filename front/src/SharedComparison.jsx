import { useEffect, useState } from 'react'
import AfiImg from './AfiImg.jsx'
import { ComparisonCard } from './Cards.jsx'

// A comparison opened from its link or QR code on a phone (« emporter sur mon téléphone »): the same table, nothing to log in to.
export default function SharedComparison({ lang }) {
  const [card, setCard] = useState(null)
  const [err, setErr] = useState(false)
  useEffect(() => {
    const lots = new URLSearchParams(window.location.hash.split('?')[1] || '').get('lots') || ''
    fetch(`/api/comparer?lots=${encodeURIComponent(lots)}`).then((r) => (r.ok ? r.json() : Promise.reject())).then((d) => setCard({ type: 'comparaison', ...d })).catch(() => setErr(true))
  }, [])
  return (
    <main className="shared">
      <header className="banner"><span className="logo-box"><AfiImg src="logo.png" fallback="/logo.svg" alt="Agence Foncière Industrielle" height="40" /></span></header>
      {card && <ComparisonCard card={card} lang={lang} qr={false} />}
      {err && <p className="softcard" role="alert">Comparaison introuvable.</p>}
      <p><a className="link" href="#/">Carte des zones industrielles</a></p>
    </main>
  )
}
