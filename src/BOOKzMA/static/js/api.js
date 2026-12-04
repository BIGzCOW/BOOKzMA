/**
 * Enhanced API Client
 * Features: request deduplication, retry with backoff, offline queue, response caching
 */

// In-flight request cache for deduplication
const inflightCache = new Map();

// Response cache for GET requests (stale-while-revalidate)
const responseCache = new Map();
const MAX_CACHE_SIZE = 100;
const CACHE_TTL = 5 * 60 * 1000; // 5 minutes
const STALE_TTL = 30 * 60 * 1000; // 30 minutes

// Offline mutation queue (IndexedDB)
let dbPromise = null;
const OFFLINE_STORE = "offline_mutations";
const MAX_OFFLINE_QUEUE_SIZE = 500;

/**
 * Initialize IndexedDB for offline queue
 */
function getDB() {
  if (!dbPromise) {
    dbPromise = new Promise((resolve, reject) => {
      const request = indexedDB.open("BookzmaOffline", 1);
      request.onupgradeneeded = (event) => {
        const db = event.target.result;
        if (!db.objectStoreNames.contains(OFFLINE_STORE)) {
          db.createObjectStore(OFFLINE_STORE, { keyPath: "id", autoIncrement: true });
        }
      };
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
  }
  return dbPromise;
}

/**
 * Queue a mutation for offline sync
 */
export async function queueMutation(method, path, body, options = {}) {
  const db = await getDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(OFFLINE_STORE, "readwrite");
    const store = tx.objectStore(OFFLINE_STORE);
    
    // Check current queue size and remove oldest if at capacity
    const countRequest = store.count();
    countRequest.onsuccess = () => {
      if (countRequest.result >= MAX_OFFLINE_QUEUE_SIZE) {
        // Remove oldest entry
        const cursorRequest = store.openCursor();
        cursorRequest.onsuccess = () => {
          const cursor = cursorRequest.result;
          if (cursor) {
            cursor.delete();
          }
        };
      }
      
      const request = store.add({
        method,
        path,
        body,
        options,
        timestamp: Date.now(),
        retries: 0,
        idempotencyKey: options.idempotencyKey || null,
      });
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    };
    countRequest.onerror = () => reject(countRequest.error);
  });
}

/**
 * Get all queued mutations
 */
export async function getQueuedMutations() {
  const db = await getDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(OFFLINE_STORE, "readonly");
    const store = tx.objectStore(OFFLINE_STORE);
    const request = store.getAll();
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

/**
 * Remove a mutation from queue
 */
export async function removeMutation(id) {
  const db = await getDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(OFFLINE_STORE, "readwrite");
    const store = tx.objectStore(OFFLINE_STORE);
    const request = store.delete(id);
    request.onsuccess = () => resolve();
    request.onerror = () => reject(request.error);
  });
}

/**
 * Process offline queue when online
 */
export async function processOfflineQueue(apiClient) {
  const mutations = await getQueuedMutations();
  for (const mutation of mutations) {
    try {
      await apiClient.request(mutation.method, mutation.path, mutation.body, mutation.options);
      await removeMutation(mutation.id);
    } catch (e) {
      // Increment retry count
      const db = await getDB();
      const tx = db.transaction(OFFLINE_STORE, "readwrite");
      const store = tx.objectStore(OFFLINE_STORE);
      const getReq = store.get(mutation.id);
      getReq.onsuccess = () => {
        const mut = getReq.result;
        if (mut) {
          mut.retries = (mut.retries || 0) + 1;
          if (mut.retries >= 5) {
            // Max retries exceeded, remove
            store.delete(mutation.id);
          } else {
            store.put(mut);
          }
        }
      };
      break; // Stop processing on first failure
    }
  }
}

/**
 * Generate cache key
 */
function cacheKey(method, path, body) {
  return `${method}:${path}:${JSON.stringify(body || {})}`;
}

/**
 * Check if cached response is fresh
 */
function isFresh(cached) {
  if (Date.now() - cached.timestamp >= CACHE_TTL) {
    return false;
  }
  return true;
}

/**
 * Check if cached response is stale but usable
 */
function isStale(cached) {
  const age = Date.now() - cached.timestamp;
  if (age >= STALE_TTL) {
    // Expired, remove from cache
    return false;
  }
  return true;
}

/**
 * Evict expired entries from cache
 */
function evictExpiredCache() {
  const now = Date.now();
  for (const [key, cached] of responseCache.entries()) {
    if (now - cached.timestamp >= STALE_TTL) {
      responseCache.delete(key);
    }
  }
  // Also enforce max size
  while (responseCache.size > MAX_CACHE_SIZE) {
    const firstKey = responseCache.keys().next().value;
    responseCache.delete(firstKey);
  }
}

/**
 * Main API Client Class
 */
export class ApiClient {
  constructor(options = {}) {
    this.baseUrl = options.baseUrl || "";
    this.jwt = null;
    this.defaultHeaders = {
      "Content-Type": "application/json",
      ...options.headers,
    };
    this.retryAttempts = options.retryAttempts || 3;
    this.retryDelay = options.retryDelay || 1000; // base delay in ms
    this.timeout = options.timeout || 30000;
  }

  setToken(token) {
    this.jwt = token;
  }

  clearToken() {
    this.jwt = null;
  }

  async auth(initData) {
    const response = await fetch(`${this.baseUrl}/api/v1/auth/telegram`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ init_data: initData }),
    });
    if (!response.ok) throw new Error("auth failed");
    const data = await response.json();
    this.jwt = data.access_token;
    return data;
  }

  /**
   * Core request method with deduplication, retry, caching
   */
  async request(method, path, body, options = {}) {
    const url = `${this.baseUrl}${path}`;
    const isMutation = ["POST", "PUT", "PATCH", "DELETE"].includes(method.toUpperCase());
    const key = cacheKey(method, path, body);

    // Deduplication: return existing promise for identical in-flight GET requests
    if (!isMutation && inflightCache.has(key)) {
      return inflightCache.get(key);
    }

    // Check cache for GET requests
    if (!isMutation && responseCache.has(key)) {
      evictExpiredCache(); // Periodic cleanup
      const cached = responseCache.get(key);
      if (isFresh(cached)) {
        return cached.data;
      }
      // Stale-while-revalidate: return stale data but fetch fresh in background
      if (isStale(cached)) {
        this._fetchFresh(method, path, body, options, key).catch(() => {});
        return cached.data;
      }
    }

    // Execute request
    const promise = this._fetchWithRetry(method, path, body, options, key);
    inflightCache.set(key, promise);

    try {
      const result = await promise;
      // Cache successful GET responses
      if (!isMutation && (method === "GET" || method === "HEAD")) {
        // Enforce max cache size
        if (responseCache.size >= MAX_CACHE_SIZE) {
          const firstKey = responseCache.keys().next().value;
          responseCache.delete(firstKey);
        }
        responseCache.set(key, { data: result, timestamp: Date.now() });
      }
      return result;
    } finally {
      inflightCache.delete(key);
    }
  }

  async _fetchFresh(method, path, body, options, key) {
    try {
      const result = await this._fetchWithRetry(method, path, body, options, key);
      responseCache.set(key, { data: result, timestamp: Date.now() });
      return result;
    } catch (e) {
      // Keep stale cache on background fetch failure
      return null;
    }
  }

  async _fetchWithRetry(method, path, body, options, key) {
    const url = `${this.baseUrl}${path}`;
    let lastError;

    for (let attempt = 0; attempt <= this.retryAttempts; attempt++) {
      try {
        const headers = { ...this.defaultHeaders };
        if (this.jwt) {
          headers.Authorization = `Bearer ${this.jwt}`;
        }
        if (options.headers) {
          Object.assign(headers, options.headers);
        }

        const fetchOptions = {
          method: method.toUpperCase(),
          headers,
          signal: AbortSignal.timeout(this.timeout),
        };

        if (body && method !== "GET" && method !== "HEAD") {
          fetchOptions.body = typeof body === "string" ? body : JSON.stringify(body);
        }

        const response = await fetch(url, fetchOptions);

        // Handle 401 - token expired, try to re-auth if initData available
        if (response.status === 401 && window.Telegram?.WebApp?.initData) {
          try {
            await this.auth(window.Telegram.WebApp.initData);
            // Retry with new token (recursive call with attempt reset)
            return this._fetchWithRetry(method, path, body, options, key);
          } catch (authError) {
            throw new Error("Authentication failed");
          }
        }

        if (!response.ok) {
          let detail = "خطا رخ داد";
          try {
            const errorBody = await response.json();
            detail = errorBody.detail || detail;
          } catch (e) {
            // Ignore parse errors
          }
          const error = new Error(detail);
          error.status = response.status;
          error.response = response;
          throw error;
        }

        if (response.status === 204) return null;

        const contentType = response.headers.get("content-type") || "";
        if (contentType.includes("application/json")) {
          return await response.json();
        }
        return response;
      } catch (error) {
        lastError = error;

        // Don't retry on client errors (4xx except 429)
        if (error.status >= 400 && error.status < 500 && error.status !== 429) {
          throw error;
        }

        // Don't retry on abort
        if (error.name === "AbortError" || error.name === "TimeoutError") {
          throw error;
        }

        // Wait before retry (exponential backoff with jitter)
        if (attempt < this.retryAttempts) {
          const delay = this.retryDelay * Math.pow(2, attempt) + Math.random() * 500;
          await new Promise((resolve) => setTimeout(resolve, delay));
        }
      }
    }

    throw lastError;
  }

  // Convenience methods
  get(path, options) {
    return this.request("GET", path, null, options);
  }

  post(path, body, options) {
    return this.request("POST", path, body, options);
  }

  put(path, body, options) {
    return this.request("PUT", path, body, options);
  }

  patch(path, body, options) {
    return this.request("PATCH", path, body, options);
  }

  delete(path, options) {
    return this.request("DELETE", path, null, options);
  }

  /**
   * Clear response cache
   */
  clearCache(pattern) {
    if (pattern) {
      for (const key of responseCache.keys()) {
        if (key.includes(pattern)) {
          responseCache.delete(key);
        }
      }
    } else {
      responseCache.clear();
    }
  }

  /**
   * Invalidate cache for a path
   */
  invalidate(path) {
    for (const key of responseCache.keys()) {
      if (key.includes(path)) {
        responseCache.delete(key);
      }
    }
  }
}

// Singleton instance
export const api = new ApiClient();

// Export for global access
window.__BOOKZMA_API__ = api;