/* EduMind AI service worker: offline-tolerant app shell. */
const VERSION = 'v1'
const SHELL_CACHE = `edumind-shell-${VERSION}`
const ASSET_CACHE = `edumind-assets-${VERSION}`
const OFFLINE_URL = '/offline.html'
const PRECACHE = ['/', OFFLINE_URL, '/manifest.webmanifest', '/icons/icon-192.png', '/icons/icon-512.png']

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(SHELL_CACHE)
    await Promise.all(PRECACHE.map((url) => cache.add(new Request(url, { cache: 'reload' })).catch(() => {})))
    await self.skipWaiting()
  })())
})

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keep = [SHELL_CACHE, ASSET_CACHE]
    const keys = await caches.keys()
    await Promise.all(keys.filter((k) => k.startsWith('edumind-') && !keep.includes(k)).map((k) => caches.delete(k)))
    await self.clients.claim()
  })())
})

self.addEventListener('message', (event) => {
  if (event.data === 'skipWaiting') self.skipWaiting()
})

const isApi = (pathname) => pathname.startsWith('/api/') || pathname === '/api' || pathname.startsWith('/admin/') || pathname.startsWith('/media/')

self.addEventListener('fetch', (event) => {
  const { request } = event
  if (request.method !== 'GET') return
  const url = new URL(request.url)
  if (url.origin !== self.location.origin) return
  if (isApi(url.pathname)) return

  // Navigations: network first, fall back to the cached shell, then the offline page.
  if (request.mode === 'navigate') {
    event.respondWith((async () => {
      try {
        const fresh = await fetch(request)
        if (fresh && fresh.ok && fresh.type === 'basic') {
          const cache = await caches.open(SHELL_CACHE)
          cache.put('/', fresh.clone())
        }
        return fresh
      } catch (err) {
        const cache = await caches.open(SHELL_CACHE)
        return (await cache.match('/')) || (await cache.match(OFFLINE_URL)) || Response.error()
      }
    })())
    return
  }

  // Vite build output is content-hashed: cache first.
  if (url.pathname.startsWith('/assets/')) {
    event.respondWith((async () => {
      const cache = await caches.open(ASSET_CACHE)
      const hit = await cache.match(request)
      if (hit) return hit
      const res = await fetch(request)
      if (res && res.ok) cache.put(request, res.clone())
      return res
    })())
    return
  }

  // Icons, manifest, offline page: serve fast, refresh in the background.
  if (url.pathname.startsWith('/icons/') || url.pathname === '/manifest.webmanifest' || url.pathname === OFFLINE_URL) {
    event.respondWith((async () => {
      const cache = await caches.open(SHELL_CACHE)
      const hit = await cache.match(request)
      const network = fetch(request).then((res) => {
        if (res && res.ok) cache.put(request, res.clone())
        return res
      }).catch(() => hit)
      return hit || network
    })())
  }
})
