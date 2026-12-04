/**
 * Library Screen
 * Search/filter bar, infinite scroll list, pull-to-refresh
 */

import { api } from "../api.js";
import { haptics } from "../haptics.js";
import { createBookCard } from "../components/BookCard.js";
import { createEmptyState } from "../components/EmptyState.js";
import { createSkeleton } from "../components/Skeleton.js";
import { createPullToRefresh } from "../pullToRefresh.js";
import { createInfiniteScroll } from "../infiniteScroll.js";
import { el, faNum, toast, icon, debounce } from "../utils.js";

let currentBooks = [];
let currentPage = 0;
let hasMore = true;
let isLoading = false;
let pullToRefresh = null;
let infiniteScroll = null;
let currentFilters = { status: "", sort: "created_desc" };

export async function renderLibraryScreen() {
  const container = document.createElement("div");
  container.className = "screen library-screen";
  container.setAttribute("role", "main");
  container.setAttribute("aria-label", "کتابخانه");

  // Initial skeleton
  container.appendChild(createLibrarySkeleton());

  try {
    await loadBooks(true);
    container.innerHTML = "";
    container.appendChild(createLibraryContent());
    setupPullToRefresh(container);
    setupInfiniteScroll(container);
  } catch (error) {
    container.innerHTML = "";
    container.appendChild(
      createEmptyState({
        illustration: "error",
        title: "خطا در بارگذاری",
        description: error.message,
        actionLabel: "تلاش مجدد",
        actionIcon: "chevron",
        onAction: () => renderLibraryScreen().then((newContent) => container.replaceWith(newContent)),
      })
    );
  }

  return container;
}

function createLibraryContent() {
  const fragment = document.createDocumentFragment();

  // Header with title, count, add button
  fragment.appendChild(
    el("div", { class: "library-header" },
      el("div", {},
        el("h2", { class: "library-title" }, "کتابخانه من"),
        el("div", { class: "library-count" }, `${faNum(currentBooks.length)} کتاب`)
      ),
      el("button", { class: "iconbtn", type: "button", "aria-label": "افزودن کتاب", onclick: () => navigate("#add-book") },
        icon("plus", 22)
      )
    )
  );

  // Search and filter bar
  fragment.appendChild(
    el("div", { class: "library-search-bar" },
      el("div", { class: "search-wrapper", style: "flex: 1;" },
        el("input", {
          class: "input search-input",
          type: "search",
          placeholder: "جستجو در کتابخانه...",
          "aria-label": "جستجو در کتابخانه",
        }),
        el("button", { class: "search-clear", type: "button", "aria-label": "پاک کردن" },
          icon("close", 18)
        )
      )
    )
  );

  // Filter chips
  fragment.appendChild(createFilterChips());

  // Results list
  const list = el("div", { class: "list library-list", id: "library-list" });
  fragment.appendChild(list);

  return fragment;
}

function createFilterChips() {
  const container = el("div", { class: "library-filters" });

  const statusFilters = [
    { value: "", label: "همه", selected: !currentFilters.status },
    { value: "reading", label: "در حال مطالعه", selected: currentFilters.status === "reading" },
    { value: "finished", label: "پایان‌یافته", selected: currentFilters.status === "finished" },
    { value: "planned", label: "شروع‌نشده", selected: currentFilters.status === "planned" },
    { value: "archived", label: "بایگانی", selected: currentFilters.status === "archived" },
  ];

  for (const filter of statusFilters) {
    const chip = el("button", {
      class: `filter-chip ${filter.selected ? "active" : ""}`,
      type: "button",
      "aria-pressed": filter.selected,
      "data-value": filter.value,
      onclick: () => applyFilter("status", filter.value),
    }, filter.label);
    container.appendChild(chip);
  }

  // Sort select
  const sortSelect = el("select", {
    class: "input filter-select",
    "aria-label": "مرتب‌سازی",
    onchange: (e) => applyFilter("sort", e.target.value),
  },
    el("option", { value: "created_desc", selected: currentFilters.sort === "created_desc" }, "جدیدترین"),
    el("option", { value: "created_asc", selected: currentFilters.sort === "created_asc" }, "قدیمی‌ترین"),
    el("option", { value: "title_asc", selected: currentFilters.sort === "title_asc" }, "عنوان (الف-ی)"),
    el("option", { value: "pages_desc", selected: currentFilters.sort === "pages_desc" }, "بیشترین صفحات"),
  );
  container.appendChild(sortSelect);

  return container;
}

function applyFilter(key, value) {
  currentFilters[key] = value;
  currentPage = 0;
  hasMore = true;
  loadBooks(true);
}

async function loadBooks(replace = false) {
  if (isLoading) return;
  isLoading = true;

  try {
    const params = new URLSearchParams({
      offset: currentPage * 20,
      limit: 20,
      archived: currentFilters.status === "archived" ? "true" : "false",
    });

    if (currentFilters.status && currentFilters.status !== "archived") {
      params.append("status", currentFilters.status);
    }

    // Note: backend needs to support q, status, sort params
    // For now, we'll filter client-side for search
    const books = await api.get(`/api/v1/me/library?${params.toString()}`);

    if (replace) {
      currentBooks = books;
    } else {
      currentBooks = [...currentBooks, ...books];
    }

    hasMore = books.length === 20;
    renderBookList();
    updateFilterChips();
  } catch (error) {
    toast(error.message, true);
  } finally {
    isLoading = false;
    if (pullToRefresh) pullToRefresh.finish();
  }
}

function renderBookList() {
  const list = document.getElementById("library-list");
  if (!list) return;

  list.innerHTML = "";

  if (currentBooks.length === 0) {
    list.appendChild(
      createEmptyState({
        illustration: "noBooks",
        title: "هنوز کتابی نداری",
        description: "اولین کتاب را اضافه کن",
        actionLabel: "افزودن کتاب",
        actionIcon: "plus",
        onAction: () => navigate("#add-book"),
      })
    );
    return;
  }

  for (const book of currentBooks) {
    list.appendChild(
      createBookCard(book, {
        variant: "default",
        onClick: (b) => navigate(`#book/${b.id}`),
        onLongPress: (b) => showBookContextMenu(b),
      })
    );
  }
}

function updateFilterChips() {
  const container = document.querySelector(".library-filters");
  if (!container) return;

  container.querySelectorAll(".filter-chip").forEach((chip) => {
    const value = chip.dataset.value || "";
    const isActive = value === currentFilters.status;
    chip.classList.toggle("active", isActive);
    chip.setAttribute("aria-pressed", isActive);
  });

  const sortSelect = container.querySelector(".filter-select");
  if (sortSelect) {
    sortSelect.value = currentFilters.sort;
  }
}

function setupPullToRefresh(container) {
  const list = container.querySelector(".library-list");
  if (!list) return;

  pullToRefresh = createPullToRefresh(list, async () => {
    currentPage = 0;
    hasMore = true;
    await loadBooks(true);
    haptics.pullRelease();
  });
}

function setupInfiniteScroll(container) {
  const list = container.querySelector(".library-list");
  if (!list) return;

  infiniteScroll = createInfiniteScroll(list, async () => {
    if (!hasMore) return { hasMore: false };
    currentPage++;
    await loadBooks(false);
    return { hasMore };
  });
}

function showBookContextMenu(book) {
  haptics.longPress();
  // TODO: Implement context menu
}

function navigate(hash) {
  if (window.__BOOKZMA_ROUTER__) {
    window.__BOOKZMA_ROUTER__.navigate(hash);
  } else {
    window.location.hash = hash;
  }
}

function createLibrarySkeleton() {
  const container = document.createElement("div");
  container.className = "content";
  container.innerHTML = `
    <div class="skeleton library-header-skeleton"></div>
    <div class="skeleton library-header-skeleton"></div>
    ${Array(5).fill(0).map(() => `
      <div class="skeleton library-item-skeleton">
        <div class="skel library-progress-skeleton"></div>
        <div class="library-content-skeleton">
          <div class="skel library-title-skeleton"></div>
          <div class="skel library-meta-skeleton"></div>
          <div class="skel library-pages-skeleton"></div>
        </div>
        <div class="skel library-chevron-skeleton"></div>
      </div>
    `).join("")}
  `;
  return container;
}

// Export for global access
window.__BOOKZMA_LIBRARY_SCREEN__ = { render: renderLibraryScreen };