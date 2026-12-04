/**
 * Search Engine
 * Handles autocomplete, filters, infinite scroll for catalog and library search
 */

import { api } from "./api.js";
import { debounce } from "./utils.js";
import { createEmptyState } from "./components/EmptyState.js";
import { createCatalogBookCard, createBookCard } from "./components/BookCard.js";
import { createInfiniteScroll } from "./infiniteScroll.js";

const RECENT_SEARCHES_KEY = "bookzma_recent_searches";
const MAX_RECENT_SEARCHES = 10;

/**
 * Search Manager Class
 */
export class SearchManager {
  constructor(options = {}) {
    this.container = options.container;
    this.type = options.type || "catalog"; // catalog, library
    this.onResultClick = options.onResultClick;
    this.onAddBook = options.onAddBook;

    this.currentQuery = "";
    this.currentFilters = {};
    this.currentPage = 0;
    this.hasMore = true;
    this.isLoading = false;
    this.debouncedSearch = debounce(this._performSearch.bind(this), 300);

    this.elements = {};
    this.infiniteScroll = null;
    this.recentSearches = this._loadRecentSearches();

    this._createElements();
    this._bindEvents();
  }

  _createElements() {
    this.elements = {
      wrapper: document.createElement("div"),
      input: document.createElement("input"),
      clearBtn: document.createElement("button"),
      autocomplete: document.createElement("div"),
      tabs: document.createElement("div"),
      filtersBtn: document.createElement("button"),
      results: document.createElement("div"),
      recentSection: document.createElement("div"),
    };

    this.elements.wrapper.className = "search-wrapper";
    this.elements.input.className = "input search-input";
    this.elements.input.placeholder = this.type === "catalog" ? "جستجوی کتاب در کاتالوگ..." : "جستجو در کتابخانه...";
    this.elements.input.setAttribute("autocomplete", "off");
    this.elements.input.setAttribute("aria-label", this.elements.input.placeholder);
    this.elements.input.setAttribute("aria-autocomplete", "list");
    this.elements.input.setAttribute("aria-controls", "search-autocomplete");

    this.elements.clearBtn.className = "search-clear";
    this.elements.clearBtn.innerHTML = `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6L6 18M6 6l12 12"/></svg>`;
    this.elements.clearBtn.setAttribute("aria-label", "پاک کردن جستجو");

    this.elements.autocomplete.id = "search-autocomplete";
    this.elements.autocomplete.className = "autocomplete-dropdown";
    this.elements.autocomplete.setAttribute("role", "listbox");

    // Tabs for catalog/library
    if (this.type === "catalog") {
      this.elements.tabs.className = "search-tabs";
      this.elements.tabs.innerHTML = `
        <button type="button" class="search-tab" data-tab="catalog" aria-selected="true">کاتالوگ</button>
        <button type="button" class="search-tab" data-tab="library" aria-selected="false">کتابخانه من</button>
      `;
    }

    this.elements.filtersBtn.className = "search-filters-btn";
    this.elements.filtersBtn.setAttribute("aria-label", "فیلترهای جستجو");
    this.elements.filtersBtn.innerHTML = `
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3L5 7v10M15 3l4 4v10"/></svg>
      <span>فیلترها</span>
      <span class="count" hidden>0</span>
    `;

    this.elements.results.className = "search-results stack";
    this.elements.recentSection.className = "search-recent";

    // Assemble
    this.elements.wrapper.appendChild(this.elements.input);
    this.elements.wrapper.appendChild(this.elements.clearBtn);
    this.elements.wrapper.appendChild(this.elements.autocomplete);

    if (this.elements.tabs) {
      this.container.appendChild(this.elements.tabs);
    }
    this.container.appendChild(this.elements.wrapper);
    this.container.appendChild(this.elements.autocomplete);
    this.container.appendChild(this.elements.filtersBtn);
    this.container.appendChild(this.elements.results);
    this.container.appendChild(this.elements.recentSection);
  }

  _bindEvents() {
    // Input events
    this.elements.input.addEventListener("input", (e) => {
      this.currentQuery = e.target.value.trim();
      this._toggleClearButton();
      this._updateAutocomplete();
      this.debouncedSearch();
    });

    this.elements.input.addEventListener("focus", () => {
      if (this.currentQuery.length < 2 && this.recentSearches.length > 0) {
        this._showRecentSearches();
      }
    });

    // Clear button
    this.elements.clearBtn.addEventListener("click", () => {
      this.elements.input.value = "";
      this.currentQuery = "";
      this._toggleClearButton();
      this._hideAutocomplete();
      this._clearResults();
      this.elements.input.focus();
    });

    // Tab switching
    if (this.elements.tabs) {
      this.elements.tabs.addEventListener("click", (e) => {
        const tab = e.target.closest(".search-tab");
        if (tab) {
          this._switchTab(tab.dataset.tab);
        }
      });
    }

    // Filters button
    this.elements.filtersBtn.addEventListener("click", () => {
      this._openFiltersModal();
    });

    // Click outside to close autocomplete
    document.addEventListener("click", (e) => {
      if (!this.container.contains(e.target)) {
        this._hideAutocomplete();
        this._hideRecentSearches();
      }
    });

    // Keyboard navigation for autocomplete
    this.elements.input.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        this._hideAutocomplete();
        this.elements.input.blur();
      } else if (e.key === "ArrowDown") {
        e.preventDefault();
        this._navigateAutocomplete(1);
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        this._navigateAutocomplete(-1);
      } else if (e.key === "Enter") {
        const highlighted = this.elements.autocomplete.querySelector(".autocomplete-item.highlighted");
        if (highlighted) {
          e.preventDefault();
          highlighted.click();
        }
      }
    });
  }

  _toggleClearButton() {
    if (this.currentQuery) {
      this.elements.clearBtn.hidden = false;
      this.elements.clearBtn.style.pointerEvents = "auto";
      this.elements.clearBtn.style.opacity = "1";
    } else {
      this.elements.clearBtn.hidden = true;
      this.elements.clearBtn.style.pointerEvents = "none";
      this.elements.clearBtn.style.opacity = "0";
    }
  }

  async _performSearch() {
    if (this.currentQuery.length < 2) {
      this._clearResults();
      this._showRecentSearches();
      return;
    }

    this._hideRecentSearches();
    this._hideAutocomplete();
    this.isLoading = true;
    this.currentPage = 0;
    this.hasMore = true;

    try {
      const results = await this._fetchResults(this.currentQuery, this.currentFilters, 0);
      this._renderResults(results, true);
      this._saveRecentSearch(this.currentQuery);

      // Setup infinite scroll
      if (this.infiniteScroll) {
        this.infiniteScroll.destroy();
      }
      this.infiniteScroll = createInfiniteScroll(this.elements.results, async () => {
        return this._loadMore();
      });
    } catch (error) {
      this._showError(error.message);
    } finally {
      this.isLoading = false;
    }
  }

  async _fetchResults(query, filters, page) {
    const limit = 20;
    const offset = page * limit;

    if (this.type === "catalog") {
      // Search catalog
      const params = new URLSearchParams({ q: query, offset, limit });
      if (filters.author) params.append("author", filters.author);
      if (filters.genre) params.append("genre", filters.genre);

      const response = await api.get(`/api/v1/me/catalog/search?${params.toString()}`);
      return {
        items: response.results || [],
        hasMore: response.has_next || false,
        total: response.total || 0,
      };
    } else {
      // Search library
      const params = new URLSearchParams({
        q: query,
        offset,
        limit,
        ...filters,
      });

      const response = await api.get(`/api/v1/me/library?${params.toString()}`);
      return {
        items: response || [],
        hasMore: response.length === limit,
        total: response.length,
      };
    }
  }

  async _loadMore() {
    if (!this.hasMore || this.isLoading) return { hasMore: false };

    this.currentPage++;
    this.isLoading = true;

    try {
      const results = await this._fetchResults(this.currentQuery, this.currentFilters, this.currentPage);
      this._renderResults(results, false);
      this.hasMore = results.hasMore;
      return { hasMore: results.hasMore };
    } catch (error) {
      this.currentPage--;
      this._showError(error.message);
      return { hasMore: false };
    } finally {
      this.isLoading = false;
    }
  }

  _renderResults(results, replace) {
    if (replace) {
      this.elements.results.innerHTML = "";
    }

    if (!results.items.length && this.currentPage === 0) {
      this.elements.results.appendChild(
        createEmptyState({
          illustration: "noResults",
          title: "نتیجه‌ای یافت نشد",
          description: this.currentQuery ? `هیچ کتابی برای «${this.currentQuery}» پیدا نشد` : "",
        })
      );
      return;
    }

    for (const item of results.items) {
      let card;
      if (this.type === "catalog") {
        card = createCatalogBookCard(item, (hit) => {
          if (this.onAddBook) this.onAddBook(hit);
        });
      } else {
        card = createBookCard(item, {
          variant: "default",
          onClick: (book) => {
            if (this.onResultClick) this.onResultClick(book);
          },
        });
      }
      this.elements.results.appendChild(card);
    }
  }

  _updateAutocomplete() {
    if (this.currentQuery.length < 2) {
      this._hideAutocomplete();
      return;
    }

    // For now, just show recent searches matching query
    const matches = this.recentSearches
      .filter((s) => s.toLowerCase().includes(this.currentQuery.toLowerCase()))
      .slice(0, 5);

    if (matches.length === 0) {
      this._hideAutocomplete();
      return;
    }

    this.elements.autocomplete.innerHTML = "";
    for (const match of matches) {
      const item = document.createElement("button");
      item.className = "autocomplete-item";
      item.setAttribute("role", "option");
      item.setAttribute("tabindex", "0");
      item.textContent = match;
      item.addEventListener("click", () => {
        this.elements.input.value = match;
        this.currentQuery = match;
        this._toggleClearButton();
        this._hideAutocomplete();
        this.debouncedSearch();
      });
      this.elements.autocomplete.appendChild(item);
    }

    this.elements.autocomplete.classList.add("show");
  }

  _hideAutocomplete() {
    this.elements.autocomplete.classList.remove("show");
  }

  _showRecentSearches() {
    if (this.recentSearches.length === 0) return;

    this.elements.recentSection.innerHTML = `
      <div class="search-recent-label">جستجوهای اخیر</div>
      <div class="search-recent-chips"></div>
    `;

    const chipsContainer = this.elements.recentSection.querySelector(".search-recent-chips");
    for (const search of this.recentSearches.slice(0, 8)) {
      const chip = document.createElement("button");
      chip.className = "search-recent-chip";
      chip.setAttribute("type", "button");
      chip.innerHTML = `
        <span>${escapeHtml(search)}</span>
        <button type="button" class="search-recent-chip__remove" aria-label="حذف ${escapeHtml(search)}">
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6L6 18M6 6l12 12"/></svg>
        </button>
      `;
      chip.querySelector("span").addEventListener("click", () => {
        this.elements.input.value = search;
        this.currentQuery = search;
        this._toggleClearButton();
        this._hideRecentSearches();
        this.debouncedSearch();
      });
      chip.querySelector(".search-recent-chip__remove").addEventListener("click", (e) => {
        e.stopPropagation();
        this._removeRecentSearch(search);
        this._showRecentSearches();
      });
      chipsContainer.appendChild(chip);
    }

    this.elements.recentSection.hidden = false;
  }

  _hideRecentSearches() {
    this.elements.recentSection.hidden = true;
  }

  _switchTab(tab) {
    // Update tab buttons
    this.elements.tabs.querySelectorAll(".search-tab").forEach((btn) => {
      const isActive = btn.dataset.tab === tab;
      btn.classList.toggle("active", isActive);
      btn.setAttribute("aria-selected", isActive);
    });

    // For now, just re-search with current query
    this.currentPage = 0;
    this._performSearch();
  }

  _openFiltersModal() {
    // TODO: Implement filters modal
    if (window.__BOOKZMA_MODAL__) {
      window.__BOOKZMA_MODAL__.alert({
        title: "فیلترها",
        message: "فیلترهای پیشرفته در نسخه بعدی اضافه خواهد شد.",
      });
    }
  }

  _navigateAutocomplete(direction) {
    const items = this.elements.autocomplete.querySelectorAll(".autocomplete-item");
    if (!items.length) return;

    const highlighted = this.elements.autocomplete.querySelector(".autocomplete-item.highlighted");
    let index = highlighted ? Array.from(items).indexOf(highlighted) : -1;

    index = (index + direction + items.length) % items.length;

    items.forEach((item, i) => {
      item.classList.toggle("highlighted", i === index);
    });

    if (items[index]) {
      items[index].scrollIntoView({ block: "nearest" });
    }
  }

  _showError(message) {
    this.elements.results.innerHTML = "";
    this.elements.results.appendChild(
      createEmptyState({
        illustration: "error",
        title: "خطا در جستجو",
        description: message,
        actionLabel: "تلاش مجدد",
        actionIcon: "chevron",
        onAction: () => this._performSearch(),
      })
    );
  }

  _clearResults() {
    this.elements.results.innerHTML = "";
    this.currentPage = 0;
    this.hasMore = true;
  }

  _loadRecentSearches() {
    try {
      return JSON.parse(localStorage.getItem(RECENT_SEARCHES_KEY) || "[]");
    } catch (e) {
      return [];
    }
  }

  _saveRecentSearch(query) {
    if (!query || query.length < 2) return;

    this.recentSearches = this.recentSearches.filter((s) => s !== query);
    this.recentSearches.unshift(query);
    this.recentSearches = this.recentSearches.slice(0, MAX_RECENT_SEARCHES);

    try {
      localStorage.setItem(RECENT_SEARCHES_KEY, JSON.stringify(this.recentSearches));
    } catch (e) {
      // Ignore storage errors
    }
  }

  _removeRecentSearch(query) {
    this.recentSearches = this.recentSearches.filter((s) => s !== query);
    try {
      localStorage.setItem(RECENT_SEARCHES_KEY, JSON.stringify(this.recentSearches));
    } catch (e) {
      // Ignore storage errors
    }
  }

  clearRecentSearches() {
    this.recentSearches = [];
    localStorage.removeItem(RECENT_SEARCHES_KEY);
  }

  destroy() {
    if (this.infiniteScroll) {
      this.infiniteScroll.destroy();
    }
  }
}

/**
 * Create search manager instance
 */
export function createSearchManager(container, options) {
  return new SearchManager({ container, ...options });
}

// Export for global access
window.__BOOKZMA_SEARCH__ = { createSearchManager, SearchManager };