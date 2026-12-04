/**
 * Hash-based Router for Mini App
 * Supports routes like: #home, #library, #search?q=foo&status=reading, #book/123, #profile
 */

export const ROUTES = {
  home: { pattern: /^#home$/, screen: "home" },
  library: { pattern: /^#library(?:\?(.*))?$/, screen: "library" },
  search: { pattern: /^#search(?:\?(.*))?$/, screen: "search" },
  book: { pattern: /^#book\/(\d+)(?:\?(.*))?$/, screen: "bookDetail" },
  insights: { pattern: /^#insights$/, screen: "insights" },
  profile: { pattern: /^#profile$/, screen: "profile" },
  reminders: { pattern: /^#reminders$/, screen: "reminders" },
  mesbak: { pattern: /^#mesbak$/, screen: "mesbak" },
  buddies: { pattern: /^#buddies$/, screen: "buddies" },
  support: { pattern: /^#support$/, screen: "support" },
  leaderboard: { pattern: /^#leaderboard$/, screen: "leaderboard" },
  badges: { pattern: /^#badges$/, screen: "badges" },
  addBook: { pattern: /^#add-book$/, screen: "addBook" },
};

const listeners = new Set();
let currentRoute = null;
let currentParams = {};
let lastFocusedElement = null;
let isGoingBack = false;

/**
 * Parse query string into object
 */
function parseQuery(queryString) {
  const params = {};
  if (!queryString) return params;
  for (const pair of queryString.split("&")) {
    const [key, value] = pair.split("=");
    if (key) {
      params[decodeURIComponent(key)] = value ? decodeURIComponent(value) : true;
    }
  }
  return params;
}

/**
 * Build query string from object
 */
function buildQuery(params) {
  const pairs = [];
  for (const [key, value] of Object.entries(params)) {
    if (value === true) {
      pairs.push(encodeURIComponent(key));
    } else if (value !== undefined && value !== null && value !== "") {
      pairs.push(`${encodeURIComponent(key)}=${encodeURIComponent(value)}`);
    }
  }
  return pairs.length ? "?" + pairs.join("&") : "";
}

/**
 * Match current hash to a route
 */
function matchRoute(hash) {
  for (const [name, route] of Object.entries(ROUTES)) {
    const match = hash.match(route.pattern);
    if (match) {
      const queryString = match[match.length - 1]; // Last capture group is query string
      const params = parseQuery(queryString);
      // For book route, first capture is book ID
      if (name === "book" && match[1]) {
        params.id = parseInt(match[1], 10);
      }
      return { name, screen: route.screen, params };
    }
  }
  return { name: "home", screen: "home", params: {} };
}

/**
 * Navigate to a route
 */
export function navigate(routeName, params = {}, options = {}) {
  const route = ROUTES[routeName];
  if (!route) {
    console.warn(`Unknown route: ${routeName}`);
    return false;
  }

  let hash = `#${routeName}`;
  if (routeName === "book" && params.id) {
    hash = `#book/${params.id}`;
    const { id, ...queryParams } = params;
    if (Object.keys(queryParams).length) {
      hash += buildQuery(queryParams);
    }
  } else if (Object.keys(params).length) {
    hash += buildQuery(params);
  }

  // Store currently focused element before navigation
  if (document.activeElement && document.activeElement !== document.body) {
    lastFocusedElement = document.activeElement;
  }

  if (options.replace) {
    history.replaceState(null, "", hash);
  } else {
    history.pushState(null, "", hash);
  }

  handleHashChange();
  return true;
}

/**
 * Go back in history
 */
export function goBack() {
  isGoingBack = true;
  history.back();
}

/**
 * Restore focus to last focused element
 */
function restoreFocus() {
  if (isGoingBack && lastFocusedElement && lastFocusedElement.focus) {
    // Check if element is still in DOM
    if (document.body.contains(lastFocusedElement)) {
      lastFocusedElement.focus({ preventScroll: true });
    }
    lastFocusedElement = null;
  }
  isGoingBack = false;
}

/**
 * Get current route info
 */
export function getCurrentRoute() {
  return { ...currentRoute, params: { ...currentParams } };
}

/**
 * Subscribe to route changes
 */
export function onRouteChange(callback) {
  listeners.add(callback);
  // Call immediately with current route
  if (currentRoute) {
    callback(getCurrentRoute());
  }
  return () => listeners.delete(callback);
}

/**
 * Handle hash change event
 */
function handleHashChange() {
  const hash = window.location.hash || "#home";
  const matched = matchRoute(hash);

  // Only notify if actually changed
  if (
    currentRoute !== matched.name ||
    JSON.stringify(currentParams) !== JSON.stringify(matched.params)
  ) {
    currentRoute = matched.name;
    currentParams = matched.params;
    for (const listener of listeners) {
      try {
        listener(getCurrentRoute());
      } catch (e) {
        console.error("Route change listener error:", e);
      }
    }
    // Restore focus after route change (for back navigation)
    setTimeout(restoreFocus, 0);
  }
}

/**
 * Initialize router
 */
export function initRouter() {
  // Handle initial load
  handleHashChange();

  // Listen for hash changes
  window.addEventListener("hashchange", handleHashChange);

  // Handle browser back/forward
  window.addEventListener("popstate", handleHashChange);

  // Expose globally for inline handlers
  window.__BOOKZMA_ROUTER__ = {
    navigate,
    goBack,
    getCurrentRoute,
    onRouteChange,
  };

  return getCurrentRoute();
}

/**
 * Build URL for a route (useful for sharing)
 */
export function buildUrl(routeName, params = {}) {
  const route = ROUTES[routeName];
  if (!route) return "#home";

  let hash = `#${routeName}`;
  if (routeName === "book" && params.id) {
    hash = `#book/${params.id}`;
    const { id, ...queryParams } = params;
    if (Object.keys(queryParams).length) {
      hash += buildQuery(queryParams);
    }
  } else if (Object.keys(params).length) {
    hash += buildQuery(params);
  }

  return window.location.origin + window.location.pathname + hash;
}