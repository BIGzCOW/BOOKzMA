/**
 * Search Screen
 * Persistent search input with autocomplete, tabs (Catalog/My Library), filters, infinite scroll
 */

import { api } from "../api.js";
import { haptics } from "../haptics.js";
import { createSearchManager } from "../search.js";
import { createCatalogBookCard, createBookCard } from "../components/BookCard.js";
import { createEmptyState } from "../components/EmptyState.js";
import { createSkeleton } from "../components/Skeleton.js";
import { createPullToRefresh } from "../pullToRefresh.js";
import { el, faNum, toast, icon } from "../utils.js";

let searchManager = null;
let currentTab = "catalog"; // catalog, library

export async function renderSearchScreen() {
  const container = document.createElement("div");
  container.className = "screen search-screen";
  container.setAttribute("role", "main");
  container.setAttribute("aria-label", "جستجو");

  // Initial skeleton
  container.appendChild(createSearchSkeleton());

  // Create search manager
  searchManager = createSearchManager(container, {
    type: "catalog",
    onResultClick: (book) => navigate(`#book/${book.id}`),
    onAddBook: async (hit) => {
      try {
        await api.post(`/api/v1/me/catalog/add/${hit.message_id}`);
        toast("به کتابخانه افزوده شد");
        haptics.success();
      } catch (error) {
        toast(error.message, true);
        haptics.error();
      }
    },
  });

  // Add tabs
  const tabs = createTabs();
  container.insertBefore(tabs, container.firstChild);

  // Setup tab switching
  tabs.addEventListener("click", (e) => {
    const tab = e.target.closest(".search-tab");
    if (tab) {
      switchTab(tab.dataset.tab);
    }
  });

  // Setup pull-to-refresh on results
  setupPullToRefresh(container);

  return container;
}

function createTabs() {
  const tabs = el("div", { class: "search-tabs", role: "tablist" },
    el("button", {
      class: "search-tab",
      type: "button",
      role: "tab",
      "aria-selected": "true",
      "aria-controls": "panel-catalog",
      id: "tab-catalog",
      "data-tab": "catalog",
    }, "کاتالوگ"),
    el("button", {
      class: "search-tab",
      type: "button",
      role: "tab",
      "aria-selected": "false",
      "aria-controls": "panel-library",
      id: "tab-library",
      "data-tab": "library",
    }, "کتابخانه من")
  );
  return tabs;
}

function switchTab(tab) {
  if (tab === currentTab) return;

  currentTab = tab;

  // Update tab buttons
  document.querySelectorAll(".search-tab").forEach((btn) => {
    const isActive = btn.dataset.tab === tab;
    btn.classList.toggle("active", isActive);
    btn.setAttribute("aria-selected", isActive);
  });

  // Recreate search manager with new type
  if (searchManager) {
    searchManager.destroy();
  }

  const container = document.querySelector(".search-screen");
  if (!container) return;

  // Clear existing search UI (keep tabs)
  const searchWrapper = container.querySelector(".search-wrapper");
  const autocomplete = container.querySelector(".autocomplete-dropdown");
  const filtersBtn = container.querySelector(".search-filters-btn");
  const results = container.querySelector(".search-results");
  const recentSection = container.querySelector(".search-recent");

  [searchWrapper, autocomplete, filtersBtn, results, recentSection].forEach((el) => el?.remove());

  // Create new search manager
  searchManager = createSearchManager(container, {
    type: tab,
    onResultClick: (book) => navigate(`#book/${book.id}`),
    onAddBook: async (hit) => {
      try {
        await api.post(`/api/v1/me/catalog/add/${hit.message_id}`);
        toast("به کتابخانه افزوده شد");
        haptics.success();
      } catch (error) {
        toast(error.message, true);
        haptics.error();
      }
    },
  });
}

function navigate(hash) {
  if (window.__BOOKZMA_ROUTER__) {
    window.__BOOKZMA_ROUTER__.navigate(hash);
  } else {
    window.location.hash = hash;
  }
}

function createSearchSkeleton() {
  const container = document.createElement("div");
  container.className = "content";
  container.innerHTML = `
    <div class="skeleton" style="height: 48px;"></div>
    <div class="skeleton" style="height: 48px;"></div>
    ${Array(3).fill(0).map(() => `<div class="skeleton list-item-skeleton"></div>`).join("")}
  `;
  return container;
}

function setupPullToRefresh(container) {
  // Wait for search manager to create results element
  const checkResults = () => {
    const results = container.querySelector(".search-results");
    if (results && searchManager) {
      const ptr = createPullToRefresh(results, async () => {
        if (searchManager) {
          searchManager.currentPage = 0;
          searchManager.hasMore = true;
          await searchManager._performSearch();
        }
        haptics.pullRelease();
      });
    } else {
      setTimeout(checkResults, 100);
    }
  };
  checkResults();
}

// Export for global access
window.__BOOKZMA_SEARCH_SCREEN__ = { render: renderSearchScreen };