/**
 * Main App Bootstrap
 * Initializes theme, router, API client, and registers screens
 */

import { initTheme } from "./theme.js";
import { initRouter } from "./router.js";
import { api } from "./api.js";
import { transitions } from "./transitions.js";
import { initHaptics } from "./haptics.js";
import { processOfflineQueue } from "./api.js";
import { toast } from "./utils.js";

// Import screen renderers
import { renderHomeScreen } from "./screens/HomeScreen.js";
import { renderLibraryScreen } from "./screens/LibraryScreen.js";
import { renderSearchScreen } from "./screens/SearchScreen.js";
import { renderInsightsScreen } from "./screens/InsightsScreen.js";
import { renderProfileScreen } from "./screens/ProfileScreen.js";
import { renderBookDetailScreen } from "./screens/BookDetailScreen.js";
import { renderAddBookScreen } from "./screens/AddBookScreen.js";
import { renderRemindersScreen } from "./screens/RemindersScreen.js";
import { renderMesbakScreen } from "./screens/MesbakScreen.js";
import { renderBuddiesScreen } from "./screens/BuddiesScreen.js";
import { renderSupportScreen } from "./screens/SupportScreen.js";
import { renderLeaderboardScreen } from "./screens/LeaderboardScreen.js";
import { renderBadgesScreen } from "./screens/BadgesScreen.js";

const SCREENS = {
  home: renderHomeScreen,
  library: renderLibraryScreen,
  search: renderSearchScreen,
  insights: renderInsightsScreen,
  profile: renderProfileScreen,
  bookDetail: renderBookDetailScreen,
  addBook: renderAddBookScreen,
  reminders: renderRemindersScreen,
  mesbak: renderMesbakScreen,
  buddies: renderBuddiesScreen,
  support: renderSupportScreen,
  leaderboard: renderLeaderboardScreen,
  badges: renderBadgesScreen,
};

let currentScreen = null;
let currentScreenElement = null;

/**
 * Render screen with transition
 */
async function renderScreen(screenName, params = {}) {
  const renderFn = SCREENS[screenName];
  if (!renderFn) {
    console.warn(`Unknown screen: ${screenName}`);
    return;
  }

  const content = document.getElementById("content");
  const newScreenElement = await renderFn(params);

  if (currentScreenElement) {
    // Use transition
    await transitions.transition(() => {
      content.replaceChildren(newScreenElement);
    }, { fallback: "slide" });
  } else {
    content.replaceChildren(newScreenElement);
  }

  currentScreen = screenName;
  currentScreenElement = newScreenElement;

  // Scroll to top
  content.scrollTop = 0;
}

/**
 * Handle route changes
 */
function onRouteChange(route) {
  const { name, params } = route;

  // Map route names to screen names
  const screenMap = {
    home: "home",
    library: "library",
    search: "search",
    book: "bookDetail",
    insights: "insights",
    profile: "profile",
    reminders: "reminders",
    mesbak: "mesbak",
    buddies: "buddies",
    support: "support",
    leaderboard: "leaderboard",
    badges: "badges",
    "add-book": "addBook",
  };

  const screenName = screenMap[name] || "home";
  renderScreen(screenName, params);
}

/**
 * Handle BackButton integration with Telegram WebApp
 * Wires Telegram.WebApp.BackButton to router history
 * Shows/hides back button based on navigation stack
 */
function handleBackButton() {
  const tg = window.Telegram?.WebApp;
  const tgVersion = tg?.version || "6.0";
  const hasBackButton = tg?.BackButton && parseFloat(tgVersion) >= 7.0;

  if (hasBackButton) {
    // Wire Telegram WebApp BackButton to router history
    tg.BackButton.onClick(() => {
      window.__BOOKZMA_ROUTER__.goBack();
    });
    // Show/hide based on navigation stack
    window.__BOOKZMA_ROUTER__.onRouteChange((route) => {
      if (route.name === "home") {
        tg.BackButton.hide();
      } else {
        tg.BackButton.show();
      }
    });
    // Initialize with current state
    const initialRoute = window.__BOOKZMA_ROUTER__.getCurrentRoute();
    if (initialRoute.name === "home") {
      tg.BackButton.hide();
    } else {
      tg.BackButton.show();
    }
  } else {
    // Fallback: use custom back button (in topbar)
    const backBtn = document.getElementById("backBtn");
    if (backBtn) {
      backBtn.addEventListener("click", () => {
        window.__BOOKZMA_ROUTER__.goBack();
      });
      // Show/hide custom back button
      window.__BOOKZMA_ROUTER__.onRouteChange((route) => {
        backBtn.hidden = route.name === "home";
      });
      const initialRoute = window.__BOOKZMA_ROUTER__.getCurrentRoute();
      backBtn.hidden = initialRoute.name === "home";
    }
  }
}

/**
 * MainButton manager for screen primary actions
 * Usage: MainButton.show("text", onClick) or MainButton.hide()
 */
window.__BOOKZMA_MAIN_BUTTON__ = {
  _tg: window.Telegram?.WebApp,
  show(text, onClick) {
    if (!this._tg) return;
    this._tg.MainButton.setParams({ text });
    this._tg.MainButton.onClick(async () => {
      if (onClick) {
        try {
          await onClick();
        } catch (e) {
          toast(e.message, true);
        }
      }
    });
    this._tg.MainButton.show();
  },
  hide() {
    if (!this._tg) return;
    this._tg.MainButton.hide();
  },
  setProgress(show) {
    if (!this._tg) return;
    if (show) {
      this._tg.MainButton.showProgress();
    } else {
      this._tg.MainButton.hideProgress();
    }
  },
};

/**
 * Initialize app
 */
async function initApp() {
  // Initialize Telegram WebApp
  const tg = window.Telegram?.WebApp;
  const tgVersion = tg?.version || "6.0"; // Default to 6.0 if unknown
  const isVersion7Plus = parseFloat(tgVersion) >= 7.0;

  if (tg) {
    tg.ready();
    tg.expand();

    // v7+ only APIs
    if (isVersion7Plus) {
      try { tg.setHeaderColor && tg.setHeaderColor(getComputedStyle(document.documentElement).getPropertyValue("--bg").trim()); } catch (e) { /* ignore */ }
      try { tg.setBackgroundColor && tg.setBackgroundColor(getComputedStyle(document.documentElement).getPropertyValue("--bg").trim()); } catch (e) { /* ignore */ }
    }

    // Initialize theme after WebApp is ready
    initTheme();

    // Listen for theme changes
    tg.onEvent("themeChanged", () => {
      const stored = localStorage.getItem("bookzma_theme");
      if (!stored) {
        initTheme(); // Re-detect
      }
    });
  } else {
    // Fallback if Telegram WebApp not available
    initTheme();
  }

  // Initialize haptics
  initHaptics();

  // Initialize router
  initRouter();

  // Subscribe to route changes
  window.__BOOKZMA_ROUTER__.onRouteChange(onRouteChange);

  // Handle back button
  handleBackButton();

  // Handle tab bar clicks
  const tabbar = document.getElementById("tabbar");
  if (tabbar) {
    tabbar.addEventListener("click", (e) => {
      const tab = e.target.closest(".tab");
      if (tab) {
        window.__BOOKZMA_ROUTER__.navigate(tab.dataset.tab);
      }
    });
  }

  // Set initial hash if none
  if (!window.location.hash) {
    window.location.hash = "#home";
  }

  // Authenticate
  try {
    const initData = tg?.initData || "";
    await api.auth(initData);
    const user = await api.get("/api/v1/me");
    api.setToken(api.jwt);

    // Update avatar
    const avatar = document.getElementById("avatar");
    if (avatar && user) {
      const name = user.display_name || user.username || "ب";
      avatar.textContent = name.trim().charAt(0) || "ب";
    }

    // Show tab bar
    if (tabbar) tabbar.hidden = false;

    // Setup online/offline handlers for offline queue sync
    let wasOffline = false;
    window.addEventListener("offline", () => {
      wasOffline = true;
      const toastEl = document.getElementById("toast");
      if (toastEl) {
        toastEl.textContent = "آفلاین شدی — تغییرات در صف ذخیره می‌شوند";
        toastEl.classList.add("show");
        toastEl.hidden = false;
      }
    });
    window.addEventListener("online", async () => {
      if (wasOffline) {
        wasOffline = false;
        const toastEl = document.getElementById("toast");
        if (toastEl) {
          toastEl.textContent = "آنلاین شدی — در حال همگام‌سازی...";
          toastEl.classList.add("show");
          toastEl.hidden = false;
        }
        try {
          await processOfflineQueue(api);
        } catch (e) {
          console.warn("Offline queue sync failed:", e);
        }
        if (toastEl) {
          toastEl.classList.remove("show");
          toastEl.hidden = true;
        }
      }
    });

  } catch (error) {
    console.error("Auth failed:", error);
    const content = document.getElementById("content");
    content.replaceChildren(
      el("div", { class: "empty" },
        el("div", { class: "em" }, "🔒"),
        el("div", {}, "اتصال ناموفق بود؛ برنامه را از داخل تلگرام باز کن")
      )
    );
  }
}

// Utility for creating elements (inline to avoid circular imports)
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") node.className = value;
    else if (key === "dataset") Object.assign(node.dataset, value);
    else if (key === "style") {
      if (typeof value === "object") Object.assign(node.style, value);
      else node.setAttribute("style", value);
    }
    else if (key.startsWith("on") && typeof value === "function") node.addEventListener(key.slice(2).toLowerCase(), value);
    else node.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children) {
    if (child === null || child === undefined || child === false) continue;
    if (Array.isArray(child)) {
      for (const c of child) if (c !== null && c !== undefined && c !== false) node.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    } else {
      node.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
    }
  }
  return node;
}

// Start app when DOM is ready
if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initApp);
} else {
  initApp();
}

// Export for global access
window.__BOOKZMA_APP__ = { renderScreen, navigate: (hash) => window.__BOOKZMA_ROUTER__.navigate(hash) };