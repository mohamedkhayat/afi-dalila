// AFI's own images (logo, Dalila) are copied into public/afi/ from the confidential folder and never committed;
// without them the placeholder shows instead.
export default function AfiImg({ src, fallback, ...rest }) {
  return <img src={`/afi/${src}`} onError={(e) => { if (!e.currentTarget.dataset.fb) { e.currentTarget.dataset.fb = '1'; e.currentTarget.src = fallback } }} {...rest} />
}
