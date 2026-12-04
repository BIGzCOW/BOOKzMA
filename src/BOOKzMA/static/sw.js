/**
 * Service Worker for BOOKzMA Mini App
 * Handles offline caching, background sync, and API caching
 */

const CACHE_NAME = "bookzma-v1";
const STATIC_CACHE = "bookzma-static-v1";
const API_CACHE = "bookzma-api-v1";
const FONT_CACHE = "bookzma-fonts-v1";

// Assets to precache
const PRECACHE_ASSETS = [
  "/app/",
  "/app/index.html",
  "/app/css/theme.css",
  "/app/css/components.css",
  "/app/css/screens.css",
  "/app/css/animations.css",
  "/app/css/utilities.css",
  "/app/js/app.js",
  "/app/js/theme.js",
  "/app/js/router.js",
  "/app/js/api.js",
  "/app/js/transitions.js",
  "/app/js/haptics.js",
  "/app/js/pullToRefresh.js",
  "/app/js/infiniteScroll.js",
  "/app/js/search.js",
  "/app/js/utils.js",
  "/app/js/components/BookCard.js",
  "/app/js/components/StatCard.js",
  "/app/js/components/ProgressRing.js",
  "/app/js/components/Chip.js",
  "/app/js/components/EmptyState.js",
  "/app/js/components/Skeleton.js",
  "/app/js/components/Toast.js",
  "/app/js/components/Modal.js",
  "/app/js/components/TabBar.js",
  "/app/js/screens/HomeScreen.js",
  "/app/js/screens/LibraryScreen.js",
  "/app/js/screens/SearchScreen.js",
  "/app/js/screens/InsightsScreen.js",
  "/app/js/screens/ProfileScreen.js",
  "/app/js/screens/BookDetailScreen.js",
  "/app/js/screens/AddBookScreen.js",
  "/app/js/screens/RemindersScreen.js",
  "/app/js/screens/MesbakScreen.js",
  "/app/js/screens/BuddiesScreen.js",
  "/app/js/screens/SupportScreen.js",
  "/app/js/screens/LeaderboardScreen.js",
  "/app/js/screens/BadgesScreen.js",
  "/app/fonts/Vazirmatn-Regular.ttf",
  "/app/fonts/Vazirmatn-Medium.ttf",
  "/app/fonts/Vazirmatn-SemiBold.ttf",
  "/app/fonts/Vazirmatn-Bold.ttf",
  "/app/manifest.json",
];

// API endpoints to cache (GET only)
const CACHEABLE_API_PATHS = [
  "/api/v1/me/stats",
  "/api/v1/me/reading",
  "/api/v1/me/library",
  "/api/v1/me/weekly-summary",
  "/api/v1/me/badges",
  "/api/v1/me/leaderboard",
  "/api/v1/me/mesbak/profile",
  "/api/v1/me/mesbak/stats",
  "/api/v1/me/mesbak/entries",
  "/api/v1/me/mesbak/reminders",
  "/api/v1/me/buddies",
  "/api/v1/me/support/tickets",
  "/api/v1/me/reminders",
  "/api/v1/me/catalog/search",
];

const API_CACHE_TTL = 5 * 60 * 1000; // 5 minutes
const STALE_WHILE_REVALIDATE_TTL = 30 * 60 * 1000; // 30 minutes

/**
 * Check if request is for a cacheable API endpoint
 */
function isCacheableApiRequest(request) {
  const url = new URL(request.url);
  return CACHEABLE_API_PATHS.some((path) => url.pathname.startsWith(path)) && request.method === "GET";
}

/**
 * Check if request is for static assets
 */
function isStaticAsset(request) {
  const url = new URL(request.url);
  return url.pathname.startsWith("/app/") &&
    (url.pathname.endsWith(".js") ||
     url.pathname.endsWith(".css") ||
     url.pathname.endsWith(".ttf") ||
     url.pathname.endsWith(".json") ||
     url.pathname.endsWith(".html") ||
     url.pathname.endsWith(".png") ||
     url.pathname.endsWith(".ico"));
}

/**
 * Check if request is for fonts
 */
function isFontRequest(request) {
  const url = new URL(request.url);
  return url.pathname.includes("/fonts/") && url.pathname.endsWith(".ttf");
}

/**
 * Install event - precache static assets
 */
self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(STATIC_CACHE).then((cache) => {
      console.log("[SW] Precaching static assets");
      return cache.addAll(PRECACHE_ASSETS.map((url) => new Request(url, { credentials: "same-origin" })));
    }).then(() => self.skipWaiting())
  );
});

/**
 * Activate event - clean up old caches
 */
self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames
          .filter((name) => name !== STATIC_CACHE && name !== API_CACHE && name !== FONT_CACHE)
          .map((name) => caches.delete(name))
      );
    }).then(() => self.clients.claim())
  );
});

/**
 * Fetch event - handle requests with caching strategies
 */
self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);

  // Skip non-GET requests for caching (but allow them to pass through)
  if (request.method !== "GET") {
    // For mutations, always try to queue for background sync if fetch fails
    // (We can't reliably detect offline in SW, so we let fetch handle it)
    return;
  }

  // Static assets - Cache First
  if (isStaticAsset(request)) {
    event.respondWith(cacheFirst(request, STATIC_CACHE));
    return;
  }

  // Fonts - Cache First (long TTL)
  if (isFontRequest(request)) {
    event.respondWith(cacheFirst(request, FONT_CACHE));
    return;
  }

  // API requests - Stale While Revalidate
  if (isCacheableApiRequest(request)) {
    event.respondWith(staleWhileRevalidate(request, API_CACHE));
    return;
  }

  // Navigation requests - Network First with offline fallback
  if (request.mode === "navigate") {
    event.respondWith(networkFirstWithOffline(request));
    return;
  }

  // Default - Network First
  event.respondWith(networkFirst(request));
});

/**
 * Cache First Strategy
 */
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
    return new Response("Offline", { status: 503, statusText: "Service Unavailable" });
  }
}

/**
 * Stale While Revalidate Strategy
 */
async function staleWhileRevalidate(request, cacheName) {
  const cache = await caches.open(cacheName);
  const cached = await cache.match(request);

  // Fetch fresh in background
  const fetchPromise = fetch(request).then((response) => {
    if (response.ok) {
      // Store with timestamp
      const responseToCache = response.clone();
      const headers = new Headers(responseToCache.headers);
      headers.set("sw-cached-at", Date.now().toString());
      const newResponse = new Response(await responseToCache.blob(), {
        status: responseToCache.status,
        statusText: responseToCache.statusText,
        headers,
      });
      cache.put(request, newResponse);
    }
    return response;
  }).catch(() => {
    // Ignore network errors for background fetch
  });

  // Return cached immediately if available
  if (cached) {
    // Check if cached response is stale
    const cachedAt = cached.headers.get("sw-cached-at");
    if (cachedAt && Date.now() - parseInt(cachedAt) > STALE_WHILE_REVALIDATE_TTL) {
      // Too stale, wait for network
      return fetchPromise;
    }
    return cached;
  }

  // No cache, wait for network
  return fetchPromise;
}

/**
 * Network First with Offline Fallback
 */
async function networkFirstWithOffline(request) {
  try {
    const response = await fetch(request);
    if (response.ok) {
      const cache = await caches.open(STATIC_CACHE);
      cache.put(request, response.clone());
    }
    return response;
  } catch (error) {
    // Try cache
    const cache = await caches.open(STATIC_CACHE);
    const cached = await cache.match(request);
    if (cached) return cached;

    // Return offline page
    const offlinePage = await cache.match("/app/index.html");
    if (offlinePage) return offlinePage;

    return new Response("Offline", { status: 503, statusText: "Service Unavailable" });
  }
}

/**
 * Network First Strategy
 */
async function networkFirst(request) {
  try {
    const response = await fetch(request);
    return response;
  } catch (error) {
    const cache = await caches.open(STATIC_CACHE);
    const cached = await cache.match(request);
    if (cached) return cached;
    throw error;
  }
}

/**
 * Queue mutation for background sync
 */
async function queueMutationForSync(request) {
  try {
    const clone = request.clone();
    const body = await clone.text();
    const mutation = {
      url: request.url,
      method: request.method,
      headers: [...request.headers.entries()],
      body,
      timestamp: Date.now(),
    };

    // Store in IndexedDB for background sync
    const db = await openDB();
    const tx = db.transaction("mutations", "readwrite");
    await tx.objectStore("mutations").add(mutation);
    await tx.done;

    // Register for background sync
    if (self.registration.sync) {
      await self.registration.sync.register("sync-mutations");
    }

    return new Response(JSON.stringify({ queued: true }), {
      headers: { "Content-Type": "application/json" },
    });
  } catch (error) {
    return new Response("Failed to queue", { status: 500 });
  }
}

/**
 * Open IndexedDB for mutations
 */
function openDB() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open("bookzma-offline", 1);
    request.onupgradeneeded = (event) => {
      const db = event.target.result;
      if (!db.objectStoreNames.contains("mutations")) {
        db.createObjectStore("mutations", { keyPath: "id", autoIncrement: true });
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

/**
 * Background Sync Event
 */
self.addEventListener("sync", (event) => {
  if (event.tag === "sync-mutations") {
    event.waitUntil(syncMutations());
  }
});

/**
 * Process queued mutations
 */
async function syncMutations() {
  const db = await openDB();
  const tx = db.transaction("mutations", "readwrite");
  const store = tx.objectStore("mutations");
  const mutations = await store.getAll();

  for (const mutation of mutations) {
    try {
      const headers = new Headers(mutation.headers);
      const response = await fetch(mutation.url, {
        method: mutation.method,
        headers,
        body: mutation.body || undefined,
      });

      if (response.ok) {
        await store.delete(mutation.id);
      }
    } catch (error) {
      console.log("[SW] Sync failed for:", mutation.url, error);
      // Keep in queue for next sync
    }
  }
}

/**
 * Push Notification Event (for future use)
 */
self.addEventListener("push", (event) => {
  if (!event.data) return;

  const data = event.data.json();
  const options = {
    body: data.body || "اعلان جدید",
    icon: "/app/icons/icon-192.png",
    badge: "/app/icons/icon-72.png",
    vibrate: [100, 50, 100],
    data: data.data || {},
    actions: data.actions || [],
  };

  event.waitUntil(
    self.registration.showNotification(data.title || "بوک‌زما", options)
  );
});

/**
 * Notification Click Event
 */
self.addEventListener("notificationclick", (event) => {
  event.notification.close();

  if (event.action) {
    // Handle action buttons
    console.log("[SW] Notification action:", event.action);
  } else {
    // Default click - open app
    event.waitUntil(
      clients.matchAll({ type: "window", includeUncontrolled: true }).then((clientList) => {
        for (const client of clientList) {
          if (client.url.includes("/app/") && "focus" in client) {
            return client.focus();
          }
        }
        return clients.openWindow("/app/");
      })
    );
  }
});

/**
 * Message Event (for communication with app)
 */
self.addEventListener("message", (event) => {
  if (event.data === "skipWaiting") {
    self.skipWaiting();
  }
});