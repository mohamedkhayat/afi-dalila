// Cache-first for map tiles and map fonts, so the demo zones never go blank without a network (DESIGN.md, SPEC story 69).
const CACHE = 'dalila-tiles-v1'  // same cache as before: the tiles already kept stay usable offline
const HOSTS = /(^|\.)(tile\.openstreetmap\.org|basemaps\.cartocdn\.com|server\.arcgisonline\.com|tiles\.openfreemap\.org)$/
self.addEventListener('install', () => self.skipWaiting())
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()))
self.addEventListener('fetch', (e) => {
  const u = new URL(e.request.url)
  const isTile = u.pathname.startsWith('/tiles/') || HOSTS.test(u.hostname)
  if (!isTile || e.request.method !== 'GET') return
  e.respondWith(caches.open(CACHE).then(async (c) => {
    const hit = await c.match(e.request)
    if (hit) return hit
    try {
      const res = await fetch(e.request)
      if (res.ok || res.type === 'opaque') c.put(e.request, res.clone())
      return res
    } catch { return hit || Response.error() }
  }))
})
