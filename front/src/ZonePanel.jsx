import { useMemo, useState } from 'react'
import { STATUS_COLOR } from './MapView.jsx'
import { Star } from './PromoteurPanel.jsx'
import { Back, Chat, File } from './icons.jsx'
import { t } from './i18n.js'
import { safeUrl } from './tags.js'

const nf = new Intl.NumberFormat('fr-FR')
const num = (v) => Number(String(v ?? '').replace(/\D/g, '')) || 0

function Status({ statut, s }) {
  return <span className="status"><span className="dot" style={{ background: STATUS_COLOR[statut] }} aria-hidden />{s.status[statut] || statut}</span>
}

// The selected lot sits at the top of the zone, with its figures, its two actions and the way back to the list.
function LotDetail({ lot, zone, s, lang, favoris, onFavori, onAsk, onBack }) {
  const ctx = { zone_id: zone.zone_id, lot_id: lot.lot_id }
  return (
    <section className="lot-detail" aria-live="polite">
      <button type="button" className="back" onClick={onBack}><Back size={16} className="flip" />{s.backToZone}</button>
      <div className="lot-title">
        <h3>{s.lot} {lot.numero}</h3>
        <Status statut={lot.statut} s={s} />
        <span className="grow" />
        <Star lang={lang} favoris={favoris} f={{ type: 'lot', id: lot.lot_id, label: `${lot.numero} · ${zone.nom}` }} onFavori={onFavori} />
      </div>
      <dl className="figures">
        <dt>{s.surface}</dt><dd>{nf.format(lot.surface_m2)} m²</dd>
        {/* a lot without a price in the dump shows a dash, never « 0 DT » */}
        <dt>{s.price}</dt><dd>{lot.prix_m2 ? `${nf.format(lot.prix_m2)} DT` : '—'}</dd>
        <dt>{s.total}</dt><dd className="strong">{lot.prix_m2 ? `${nf.format(Math.round(lot.surface_m2 * lot.prix_m2))} DT` : '—'}</dd>
        {lot.sous_zone && <><dt>{s.sousZone}</dt><dd>{lot.sous_zone}</dd></>}
      </dl>
      <div className="actions">
        <button type="button" className="primary" onClick={() => onAsk(s.aboutLot(lot.numero), ctx)}><Chat size={17} />{s.askDalila}</button>
        {lot.statut === 'disponible' && <button type="button" className="ghost" onClick={() => onAsk(s.prepareMsg(lot.numero, zone.nom), ctx)}><File size={17} />{s.prepare}</button>}
      </div>
    </section>
  )
}

export default function ZonePanel({ zone, lotId, lang, onLot, onBack, onAsk, contact, favoris = null, onFavori }) {
  const s = t(lang)
  const free = zone.lots.filter((l) => l.statut === 'disponible')
  const lot = zone.lots.find((l) => l.lot_id === lotId)
  const [only, setOnly] = useState(free.length > 0)
  const [sort, setSort] = useState('num')
  const list = useMemo(() => {
    const l = (only ? free : zone.lots).slice()
    const by = { num: (a, b) => num(a.numero) - num(b.numero), surface: (a, b) => b.surface_m2 - a.surface_m2, price: (a, b) => (a.prix_m2 || 0) - (b.prix_m2 || 0) }
    return l.sort(by[sort])
  }, [zone, only, sort])
  const present = [...new Set(zone.lots.map((l) => l.statut))]

  return (
    <div className="zone">
      <header className="zone-head">
        <div className="grow">
          <h2><bdi>{zone.nom}</bdi></h2>
          <p className="sub">{zone.gouvernorat}{zone.zdr ? <span className="badge">{s.zdr}</span> : null}</p>
        </div>
        <Star lang={lang} favoris={favoris} f={{ type: 'zone', id: zone.zone_id, label: zone.nom }} onFavori={onFavori} />
      </header>
      <p className="zone-stats"><b>{nf.format(free.length)}</b> {s.ofTotal('', nf.format(zone.lots.length)).trim()}</p>
      {!lot && <button type="button" className="primary wide" onClick={() => onAsk(s.aboutZone(zone.nom), { zone_id: zone.zone_id })}><Chat size={17} />{s.askDalila}</button>}

      {lot && <LotDetail lot={lot} zone={zone} s={s} lang={lang} favoris={favoris} onFavori={onFavori} onAsk={onAsk} onBack={onBack} />}

      <section className="block">
        <div className="block-head">
          <h3>{s.lotsTitle} <span className="count">{list.length}</span></h3>
          <div className="segmented" role="group" aria-label={s.lotsTitle}>
            <button type="button" aria-pressed={only} onClick={() => setOnly(true)}>{s.freeOnly}</button>
            <button type="button" aria-pressed={!only} onClick={() => setOnly(false)}>{s.allLots}</button>
          </div>
        </div>
        <div className="list-tools">
          <label className="sort">{s.sortBy}
            <select value={sort} onChange={(e) => setSort(e.target.value)}>
              <option value="num">{s.sortNum}</option><option value="surface">{s.sortSurface}</option><option value="price">{s.sortPrice}</option>
            </select>
          </label>
          <ul className="legend" aria-label={s.legend}>{present.map((st) => <li key={st}><Status statut={st} s={s} /></li>)}</ul>
        </div>
        {list.length === 0 ? (
          <p className="empty">{s.noFree} {contact && <a className="link" href={contact.url} target="_blank" rel="noreferrer">{s.contact}</a>}</p>
        ) : (
          <ul className="lots">
            {list.map((l) => (
              <li key={l.lot_id}>
                <button type="button" className={l.lot_id === lotId ? 'row on' : 'row'} aria-current={l.lot_id === lotId || undefined} onClick={() => onLot(l.lot_id)}>
                  <span className="dot" style={{ background: STATUS_COLOR[l.statut] }} aria-hidden />
                  <span className="row-main">{s.lot} {l.numero}</span>
                  <span className="row-facts">{nf.format(l.surface_m2)} m²{l.prix_m2 ? <> · {nf.format(l.prix_m2)} DT/m²</> : null}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      {zone.commodites.length > 0 && (
        <details className="block fold">
          <summary><h3>{s.commodites} <span className="count">{zone.commodites.length}</span></h3></summary>
          <ul className="facts">{zone.commodites.map((c, i) => {
            const label = s.commodite?.[c.type] || c.type
            return <li key={i}><span className="fact-kind">{label}</span><bdi>{c.nom && c.nom !== label && c.nom !== c.type ? c.nom : ''}</bdi>{c.distance_km ? <span className="km">{c.distance_km} km</span> : null}</li>
          })}</ul>
        </details>
      )}
      {zone.services.length > 0 && (
        <details className="block fold">
          <summary><h3>{s.services} <span className="count">{zone.services.length}</span></h3></summary>
          <ul className="facts">{zone.services.map((x, i) => <li key={i}><bdi>{x.nom}</bdi>{x.distance_km != null && <span className="km">{x.distance_km} km</span>}</li>)}</ul>
        </details>
      )}
      {safeUrl(zone.cahier_des_charges) && <a className="doc-link" href={safeUrl(zone.cahier_des_charges)} target="_blank" rel="noreferrer"><File size={17} />{s.cahier}</a>}
    </div>
  )
}
