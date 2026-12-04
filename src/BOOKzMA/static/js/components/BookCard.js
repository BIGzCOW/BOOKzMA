/**
 * BookCard Component
 * Reusable book card for library, search results, and carousels
 */

import { faNum, jalali } from "../utils.js";

export function createBookCard(book, options = {}) {
  const {
    variant = "default", // default, mini, reading
    showProgress = true,
    showStatus = true,
    showAuthor = true,
    showPages = true,
    onClick,
    onLongPress,
    className = "",
  } = options;

  const progress = book.progress_percent || 0;
  const isReading = book.status === "reading";
  const statusLabels = {
    reading: "در حال مطالعه",
    finished: "پایان‌یافته",
    planned: "شروع‌نشده",
    archived: "بایگانی",
  };

  const card = document.createElement("div");
  card.className = `book-card book-card--${variant} ${className}`.trim();

  if (variant === "mini") {
    card.innerHTML = `
      <div class="book-card__cover" style="--progress: ${progress}%">
        <div class="book-card__progress-bar" style="width: ${progress}%"></div>
        ${book.cover_url ? `<img src="${book.cover_url}" alt="" loading="lazy">` : `<span class="book-card__placeholder">📖</span>`}
      </div>
      <h4 class="book-card__title">${escapeHtml(book.title)}</h4>
      ${showAuthor && book.author ? `<p class="book-card__author">${escapeHtml(book.author)}</p>` : ""}
      ${showPages && book.total_pages ? `<p class="book-card__pages">${faNum(book.pages_read)} / ${faNum(book.total_pages)}</p>` : ""}
    `;
  } else if (variant === "reading") {
    card.innerHTML = `
      <div class="book-card__cover reading" style="--progress: ${progress}%">
        <div class="book-card__progress-bar" style="width: ${progress}%"></div>
        ${book.cover_url ? `<img src="${book.cover_url}" alt="" loading="lazy">` : `<span class="book-card__placeholder">📖</span>`}
      </div>
      <h4 class="book-card__title">${escapeHtml(book.title)}</h4>
      ${showAuthor && book.author ? `<p class="book-card__author">${escapeHtml(book.author)}</p>` : ""}
      ${showPages && book.total_pages ? `<p class="book-card__meta">${faNum(book.pages_read)} / ${faNum(book.total_pages)}</p>` : ""}
      ${showProgress ? `<div class="book-card__progress-ring" style="--p: ${progress}"><span>${faNum(progress)}%</span></div>` : ""}
    `;
  } else {
    // Default variant - list item style
    card.innerHTML = `
      ${showProgress ? `<div class="book-card__progress-ring" style="--p: ${progress}"><span>${faNum(progress)}%</span></div>` : ""}
      <div class="book-card__content">
        <h3 class="book-card__title">${escapeHtml(book.title)}</h3>
        <p class="book-card__meta">
          ${showAuthor && book.author ? `<span>${escapeHtml(book.author)}</span>` : ""}
          ${showStatus ? `<span class="book-card__status book-card__status--${book.status}">${statusLabels[book.status] || book.status}</span>` : ""}
        </p>
        ${showPages && book.total_pages ? `<p class="book-card__pages">${faNum(book.pages_read)} / ${faNum(book.total_pages)}</p>` : ""}
      </div>
      <button class="book-card__chevron" aria-label="مشاهده جزئیات ${escapeHtml(book.title)}">
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 6l-6 6 6 6"/></svg>
      </button>
    `;
  }

  // Add accessibility attributes for clickable card
  if (onClick) {
    card.setAttribute("role", "button");
    card.setAttribute("tabindex", "0");
    card.setAttribute("aria-label", `مشاهده جزئیات ${escapeHtml(book.title)}`);
    card.style.cursor = "pointer";
    card.addEventListener("click", (e) => {
      // Don't trigger if clicking on interactive elements
      if (!e.target.closest("button, a, input, textarea, select")) {
        onClick(book, e);
      }
    });
    card.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        onClick(book, e);
      }
    });
  }

  // Add long press handler
  if (onLongPress) {
    let pressTimer = null;
    card.addEventListener("touchstart", () => {
      pressTimer = setTimeout(() => {
        onLongPress(book);
        if (window.__BOOKZMA_HAPTICS__) {
          window.__BOOKZMA_HAPTICS__.longPress();
        }
      }, 500);
    });
    card.addEventListener("touchend", () => clearTimeout(pressTimer));
    card.addEventListener("touchmove", () => clearTimeout(pressTimer));
  }

  return card;
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

/**
 * Create reading book card for horizontal carousel
 */
export function createReadingBookCard(book, onClick) {
  const progress = book.progress_percent || 0;

  const card = document.createElement("div");
  card.className = "reading-book-card";
  card.innerHTML = `
    <div class="reading-book-cover" style="--progress: ${progress}%">
      <div class="reading-book-progress" style="width: ${progress}%"></div>
      ${book.cover_url ? `<img src="${book.cover_url}" alt="${escapeHtml(book.title)}" loading="lazy">` : `<span class="reading-book-placeholder" aria-hidden="true">📖</span>`}
    </div>
    <h4 class="reading-book-title">${escapeHtml(book.title)}</h4>
    ${book.total_pages ? `<p class="reading-book-meta">${faNum(book.pages_read)} / ${faNum(book.total_pages)}</p>` : ""}
  `;

  if (onClick) {
    card.setAttribute("role", "button");
    card.setAttribute("tabindex", "0");
    card.setAttribute("aria-label", `مشاهده جزئیات ${escapeHtml(book.title)}`);
    card.addEventListener("click", () => onClick(book));
    card.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        onClick(book);
      }
    });
  }

  return card;
}

/**
 * Create book card for search results (catalog)
 */
export function createCatalogBookCard(hit, onAdd) {
  const card = document.createElement("div");
  card.className = "catalog-book-card";
  card.innerHTML = `
    <div class="catalog-book-icon">
      <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4h11a2 2 0 0 1 2 2v14H7a2 2 0 0 1-2-2z"/><path d="M7 4v16"/></svg>
    </div>
    <div class="catalog-book-info">
      <h4 class="catalog-book-title">${escapeHtml(hit.file_name || hit.caption_preview || "کتاب")}</h4>
      <p class="catalog-book-meta">${escapeHtml(hit.mime_type || "")}</p>
    </div>
    <button class="btn btn--secondary btn--sm catalog-book-add" type="button">
      <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"/></svg>
      افزودن
    </button>
  `;

  const addBtn = card.querySelector(".catalog-book-add");
  if (onAdd) {
    addBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      onAdd(hit);
    });
  }

  return card;
}