const CACHE_NAME = 'tripsync-shell-v9';
const APP_SHELL = [
  '/',
  '/offline.html',
  '/assets/styles.css?v=20261213-3',
  '/assets/landing.css?v=20261213-3',
  '/assets/app.js?v=20261213-3',
  '/assets/landing-munnar.webp',
  '/assets/keyboard-submit.js?v=20261212',
  '/assets/offline-vault.js?v=20261212',
  '/assets/offline-page.js?v=20261212-5',
  '/assets/mfe/mfe-loader.js?v=20261212',
  '/assets/mfe/places-ai-mfe.js?v=20261213',
  '/assets/mfe/ops-observability-mfe.js?v=20261212-3',
];

self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE_NAME).then(cache => cache.addAll(APP_SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(key => key.startsWith('tripsync-shell-') && key !== CACHE_NAME).map(key => caches.delete(key))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener('fetch', event => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/') || url.pathname === '/graphql' || url.pathname === '/metrics') return;

  if (request.mode === 'navigate') {
    event.respondWith(fetch(request).catch(async () => (await caches.match('/offline.html')) || Response.error()));
    return;
  }

  if (APP_SHELL.includes(url.pathname + url.search)) {
    event.respondWith(caches.match(request).then(cached => cached || fetch(request)));
  }
});
