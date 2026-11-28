// Download the map tiles around the demo zones into public/tiles/{z}/{x}/{y}.png, so the map never goes blank without a network.
// Run once, online, with the service up:  npm run tiles        (DALILA_API=http://localhost:8000 by default)
// Small by design (a few hundred tiles, one at a time, with a pause) to respect OpenStreetMap's tile usage policy.
import { mkdir, writeFile, access, readdir } from 'node:fs/promises'
import path from 'node:path'

const api = process.env.DALILA_API || 'http://localhost:8000'
const out = path.resolve('public/tiles')
const ZOOMS = [9, 10, 11, 12, 13, 14, 15, 16]
const tileXY = (lat, lon, z) => {
  const n = 2 ** z
  const x = Math.floor(((lon + 180) / 360) * n)
  const y = Math.floor(((1 - Math.log(Math.tan((lat * Math.PI) / 180) + 1 / Math.cos((lat * Math.PI) / 180)) / Math.PI) / 2) * n)
  return [x, y]
}
const zones = (await (await fetch(`${api}/api/zones`)).json()).filter((z) => z.tuiles_demo)
if (!zones.length) { console.error('No demo zone (tuiles_demo) in the database.'); process.exit(1) }
const wanted = new Set()
for (const z of zones) for (const zoom of ZOOMS) {
  const [cx, cy] = tileXY(z.lat, z.lon, zoom)
  const r = zoom >= 14 ? 1 : 0
  for (let dx = -r; dx <= r; dx++) for (let dy = -r; dy <= r; dy++) wanted.add(`${zoom}/${cx + dx}/${cy + dy}`)
}
console.log(`${wanted.size} tiles for ${zones.length} zones`)
let done = 0
for (const t of wanted) {
  const file = path.join(out, `${t}.png`)
  try { await access(file); continue } catch { /* not there yet */ }
  const res = await fetch(`https://tile.openstreetmap.org/${t}.png`, { headers: { 'User-Agent': 'dalila-demo-tiles/0.1 (hackathon demo, one-off prefetch)' } })
  if (!res.ok) { console.warn('skip', t, res.status); continue }
  await mkdir(path.dirname(file), { recursive: true })
  await writeFile(file, Buffer.from(await res.arrayBuffer()))
  if (++done % 20 === 0) console.log(done, 'downloaded')
  await new Promise((r) => setTimeout(r, 300))
}
// The manifest lets the map ask for a local tile only when it exists (no 404 for the rest of the country).
const have = []
for (const z of await readdir(out).catch(() => [])) {
  if (!/^\d+$/.test(z)) continue
  for (const x of await readdir(path.join(out, z))) for (const y of await readdir(path.join(out, z, x))) have.push(`${z}/${x}/${y.replace('.png', '')}`)
}
await writeFile(path.join(out, 'index.json'), JSON.stringify(have))
console.log('done:', done, 'new tiles,', have.length, 'in the manifest', out)
