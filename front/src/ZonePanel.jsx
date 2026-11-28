import { STATUS_COLOR } from './MapView.jsx'
import { commoditeLabel, t } from './i18n.js'
import { safeUrl } from './tags.js'

const nf = new Intl.NumberFormat('fr-FR')

// favoris is null when no promoteur is signed in: then no star is shown
function Star({ favoris, f, onFavori }) {
  if (!favoris) return null
  const on = favoris.some((x) => x.type === f.type && x.id === f.id)
  return <button className="icon" aria-pressed={on} aria-label={on ? '★' : '☆'} title={on ? '★' : '☆'} onClick={() => onFavori(f)}>{on ? '★' : '☆'}</button>
}

export default function ZonePanel({ zone, lotId, lang, onClose, onLot, onAsk, contact, favoris = null, onFavori }) {
  const s = t(lang)
  const free = zone.lots.filter((l) => l.statut === 'disponible')
  const lot = zone.lots.find((l) => l.lot_id === lotId)
  return (
    <aside className="panel" aria-label={zone.nom}>
      <header>
        <div>
          <h2>{zone.nom}</h2>
          <p className="muted">{zone.gouvernorat}{zone.zdr ? <span className="badge zdr"> · {s.zdr}</span> : null}</p>
        </div>
        <Star favoris={favoris} f={{ type: 'zone', id: zone.zone_id, label: zone.nom }} onFavori={onFavori} />
        <button className="icon" onClick={onClose} aria-label={s.close}>×</button>
      </header>

      <div className="stats">
        <b>{zone.lots_disponibles}</b> {s.lots} {s.free}
      </div>
      <button className="ghost" onClick={() => onAsk(s.aboutZone(zone.nom), { zone_id: zone.zone_id })}>{s.askDalila}</button>

      {lot && (
        <section className="lotcard" aria-live="polite">
          <h3>{s.lot} {lot.numero} <Star favoris={favoris} f={{ type: 'lot', id: lot.lot_id, label: `${lot.numero} · ${zone.nom}` }} onFavori={onFavori} /></h3>
          <dl>
            <dt>{s.surface}</dt><dd>{nf.format(lot.surface_m2)} m²</dd>
            <dt>{s.price}</dt><dd>{nf.format(lot.prix_m2)} DT</dd>
            <dt>{s.total}</dt><dd>{nf.format(Math.round(lot.surface_m2 * lot.prix_m2))} DT</dd>
            <dt>{s.sousZone}</dt><dd>{lot.sous_zone || '—'}</dd>
          </dl>
          <button className="primary" onClick={() => onAsk(s.aboutLot(lot.numero), { zone_id: zone.zone_id, lot_id: lot.lot_id })}>{s.askDalila}</button>
        </section>
      )}

      <section>
        <h3>{s.legend}</h3>
        <ul className="lots">
          {zone.lots.map((l) => (
            <li key={l.lot_id}>
              <button className={l.lot_id === lotId ? 'row on' : 'row'} onClick={() => onLot(l.lot_id)}>
                <span className="dot" style={{ background: STATUS_COLOR[l.statut] }} aria-hidden />
                <span>{s.lot} {l.numero}</span>
                <span className="muted">{nf.format(l.surface_m2)} m² · {s.status[l.statut] || l.statut}</span>
              </button>
            </li>
          ))}
        </ul>
        {free.length === 0 && (
          <p className="empty">{s.noFree} {contact && <a href={contact.url} target="_blank" rel="noreferrer">{s.contact}</a>}</p>
        )}
      </section>

      {zone.commodites.length > 0 && (
        <section>
          <h3>{s.commodites}</h3>
          <ul className="plain">{zone.commodites.map((c, i) => <li key={i}>{commoditeLabel[c.type] || c.type}: {c.nom} {c.distance_km ? <span className="muted">· {c.distance_km} km</span> : null}</li>)}</ul>
        </section>
      )}
      {zone.services.length > 0 && (
        <section><h3>{s.services}</h3><ul className="plain">{zone.services.slice(0, 8).map((x, i) => <li key={i}>{x.nom} {x.distance_km != null && <span className="muted">· {x.distance_km} km</span>}</li>)}</ul></section>
      )}
      {safeUrl(zone.cahier_des_charges) && <a className="link" href={safeUrl(zone.cahier_des_charges)} target="_blank" rel="noreferrer">{s.cahier} ↗</a>}
    </aside>
  )
}
