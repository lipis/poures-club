// Poures Club service worker: makes the site installable as an app, keeps the
// static files (/p/...) cached, and shows an offline page when there is no
// connection. Pages and the API always come from the network.
// Rendered by control/pwa.py with the deployed version, so every deploy ships a
// new worker; the page then offers to reload into it (site/install.js).
const VERSION = {{version|tojson}};
const CACHE = 'poures-' + VERSION;
const OFFLINE = '/p/offline.html';

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE)
      .then((cache) => cache.addAll([OFFLINE, '/p/img/logo.svg']))
  );
});

// The page asks the new worker to take over when the player taps "Reload".
self.addEventListener('message', (event) => {
  if (event.data === 'skip-waiting') self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  if (request.mode === 'navigate') {
    event.respondWith(fetch(request).catch(() => caches.match(OFFLINE)));
    return;
  }

  if (url.pathname.startsWith('/p/')) {
    // Stale-while-revalidate: fast from the cache, refreshed in the background.
    event.respondWith(
      caches.open(CACHE).then((cache) =>
        cache.match(request).then((cached) => {
          const network = fetch(request).then((response) => {
            if (response.ok) cache.put(request, response.clone());
            return response;
          }).catch(() => cached);
          return cached || network;
        })
      )
    );
  }
});
