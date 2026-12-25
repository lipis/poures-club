// Poures Club service worker: makes the site installable as an app, keeps the
// static files (/p/...) cached, and shows an offline page when there is no
// connection. Pages and the API always come from the network.
// Rendered by control/pwa.py with the deployed version, so every deploy ships a
// new worker. It takes over right away, with no prompt: pages always come from the
// network and static files are versioned (?<version>), so the next page load is the
// new version. Open pages are never reloaded mid-use (see site/install.ts).
const VERSION = {{version|tojson}};
const CACHE = 'poures-' + VERSION;
const OFFLINE = '/p/offline.html';

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE)
      .then((cache) => cache.addAll([OFFLINE, '/p/img/logo.svg?' + VERSION]))
      .then(() => self.skipWaiting())
  );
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

// Phone notifications (push.py): {"title", "body", "url", "tag", "again"} from the
// server. A newer one with the same tag replaces the old one, silently unless
// "again" is set (which needs a tag, or showNotification throws).
self.addEventListener('push', (event) => {
  let data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch (e) {
    data = {title: event.data ? event.data.text() : ''};
  }
  const shown = self.registration.showNotification(data.title || 'Poures Club', {
    body: data.body || '',
    tag: data.tag || undefined,
    renotify: Boolean(data.tag && data.again),
    icon: {{logo_png|tojson}},
    data: {url: data.url || '/'},
  });
  // The bell in the header rings on the pages that are open (site/push.ts).
  const rung = self.clients.matchAll({type: 'window', includeUncontrolled: true})
    .then((windows) => windows.forEach((client) => client.postMessage('push')))
    .catch(() => {});
  event.waitUntil(Promise.all([shown, rung]));
});

// A tap opens the page, in an open window of the site if there is one.
self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const url = new URL((event.notification.data && event.notification.data.url) || '/', self.location.origin).href;
  event.waitUntil(
    self.clients.matchAll({type: 'window', includeUncontrolled: true}).then((windows) => {
      for (const client of windows) {
        if (new URL(client.url).origin === self.location.origin && 'navigate' in client) {
          return client.focus().then(() => client.navigate(url));
        }
      }
      return self.clients.openWindow(url);
    })
  );
});
