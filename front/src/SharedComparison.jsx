import { useEffect, useState } from 'react'
import { Banner } from '@/components/banner.jsx'
import { Button } from '@/components/ui/button'
import { Soft } from '@/components/bits.jsx'
import { ComparisonCard } from './Cards.jsx'
import { MapIcon } from './icons.jsx'

// A comparison opened from its link or QR code on a phone (« emporter sur mon téléphone »): the same table, nothing to log in to.
const T = {
  fr: { title: 'Carte des zones industrielles', loading: 'Chargement de la comparaison…', open: 'Ouvrir la carte', missing: 'Cette comparaison est introuvable. Ouvrez la carte pour chercher à nouveau.' },
  en: { title: 'Industrial zones map', loading: 'Loading the comparison…', open: 'Open the map', missing: 'This comparison cannot be found. Open the map to search again.' },
  ar: { title: 'خريطة المناطق الصناعية', loading: 'جارٍ تحميل المقارنة…', open: 'فتح الخريطة', missing: 'تعذّر العثور على هذه المقارنة. افتح الخريطة للبحث من جديد.' },
}

export default function SharedComparison({ lang }) {
  const s = T[lang] || T.fr
  const [card, setCard] = useState(null)
  const [err, setErr] = useState(false)
  useEffect(() => {
    const lots = new URLSearchParams(window.location.hash.split('?')[1] || '').get('lots') || ''
    fetch(`/api/comparer?lots=${encodeURIComponent(lots)}`).then((r) => (r.ok ? r.json() : Promise.reject())).then((d) => setCard({ type: 'comparaison', ...d })).catch(() => setErr(true))
  }, [])
  return (
    <div className="min-h-dvh bg-background">
      <Banner title={s.title} />
      <main className="mx-auto grid max-w-3xl gap-4 p-4 sm:p-6">
        {!card && !err && <p className="text-muted-foreground" role="status">{s.loading}</p>}
        {card && <ComparisonCard card={card} lang={lang} qr={false} />}
        {err && <Soft role="alert">{s.missing}</Soft>}
        <Button asChild className="justify-self-start"><a href="#/"><MapIcon />{s.open}</a></Button>
      </main>
    </div>
  )
}
