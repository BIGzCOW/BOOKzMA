/**
 * Service Worker for BOOKzMA Mini App
 * Simplified: Cache-first for static assets, network-first for API/navigation
 */

const CACHE_NAME = 'bookzma-v2';
const STATIC_ASSETS = [
  '/app/',
  '/app/index.html',
  '/app/manifest.json',
  '/app/css/theme.css',
  '/app/css/components.css',
  '/app/css/screens.css',
  '/app/css/animations.css',
  '/app/css/utilities.css',
  '/app/js/app.js',
  '/app/js/theme.js',
  '/app/js/router.js',
  '/app/js/api.js',
  '/app/js/transitions.js',
  '/app/js/haptics.js',
  '/app/js/pullToRefresh.js',
  '/app/js/infiniteScroll.js',
  '/app/js/search.js',
  '/app/js/utils.js',
  '/app/js/components/BookCard.js',
  '/app/js/components/StatCard.js',
  '/app/js/components/ProgressRing.js',
  '/app/js/components/Chip.js',
  '/app/js/components/EmptyState.js',
  '/app/js/components/Skeleton.js',
  '/app/js/components/Toast.js',
  '/app/js/components/Modal.js',
  '/app/js/components/TabBar.js',
  '/app/js/screens/HomeScreen.js',
  '/app/js/screens/LibraryScreen.js',
  '/app/js/screens/SearchScreen.js',
  '/app/js/screens/InsightsScreen.js',
  '/app/js/screens/ProfileScreen.js',
  '/app/js/screens/BookDetailScreen.js',
  '/app/js/screens/AddBookScreen.js',
  '/app/js/screens/RemindersScreen.js',
  '/app/js/screens/MesbakScreen.js',
  '/app/js/screens/BuddiesScreen.js',
  '/app/js/screens/SupportScreen.js',
  '/app/js/screens/LeaderboardScreen.js',
  '/app/js/screens/BadgesScreen.js',
  '/app/fonts/Vazirmatn-Regular.ttf',
  '/app/fonts/Vazirmatn-Medium.ttf',
  '/app/fonts/Vazirmatn-SemiBold.ttf',
  '/app/fonts/Vazirmatn-Bold.ttf',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      console.log('[SW] Precaching static assets');
      return cache.addAll(STATIC_ASSETS.map((url) => new Request(url, { credentials: 'same-origin' })));
    }).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames
          .filter((name) => name !== CACHE_NAME)
          .map((name) => caches.delete(name))
      );
    }).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);

  // Only handle GET requests
  if (request.method !== 'GET') {
    return;
  }

  // Static assets - Cache First
  if (url.pathname.startsWith('/app/') &&
    (url.pathname.endsWith('.js') ||
      url.pathname.endsWith('.css') ||
      url.pathname.endsWith('.ttf') ||
      url.pathname.endsWith('.json') ||
      url.pathname.endsWith('.html') ||
      url.pathname.endsWith('.png') ||
      url.pathname.endsWith('.ico') ||
      url.pathname.endsWith('.svg') ||
      url.pathname.endsWith('.woff2'))) {
    event.respondWith(cacheFirst(request, CACHE_NAME));
    return;
  }

  // API requests - Network First
  if (url.pathname.startsWith('/api/')) {
    event.respondWith(networkFirst(request, CACHE_NAME));
    return;
  }

  // Navigation requests - Network First with offline fallback
  if (request.mode === 'navigate') {
    event.respondWith(networkFirstWithOffline(request, CACHE_NAME));
    return;
  }

  // Default - Network First
  event.respondWith(networkFirst(request, CACHE_NAME));
});

async function cacheFirst(request, cacheName) {
  const cache = await caches.open(cacheName);
  const cached = await cache.match(request);

  if (cached) {
    return cached;
  }

  try {
    const response = await fetch(request);
    if (response.ok) {
      cache.put(request, response.clone());
    }
    return response;
  } catch (error) {
    return new Response('Offline', { status: 503, statusText: 'Service Unavailable' });
  }
}

async function networkFirst(request, cacheName) {
  try {
    const response = await fetch(request);
    if (response.ok) {
      const cache = await caches.open(cacheName);
      cache.put(request, response.clone());
    }
    return response;
  } catch (error) {
    const cache = await caches.open(cacheName);
    const cached = await cache.match(request);
    if (cached) return cached;
    throw error;
  }
}

async function networkFirstWithOffline(request, cacheName) {
  try {
    const response = await fetch(request);
    if (response.ok) {
      const cache = await caches.open(cacheName);
      cache.put(request, response.clone());
    }
    return response;
  } catch (error) {
    const cache = await caches.open(cacheName);
    const cached = await cache.match(request);
    if (cached) return cached;

    const offlinePage = await cache.match('/app/index.html');
    if (offlinePage) return offlinePage;

    return new Response('Offline', { status: 503, statusText: 'Service Unavailable' });
  }
}

self.addEventListener('message', (event) => {
  if (event.data === 'skipWaiting') {
    self.skipWaiting();
  }
});