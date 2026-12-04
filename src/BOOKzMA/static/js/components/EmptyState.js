/**
 * EmptyState Component
 * Illustrated empty states with primary action
 */

import { el, icon } from "../utils.js";

const EMPTY_ILLUSTRATIONS = {
  default: "📭",
  books: "📚",
  search: "🔍",
  library: "📖",
  insights: "📊",
  friends: "🤝",
  notifications: "🔔",
  settings: "⚙️",
  error: "⚠️",
  offline: "📡",
  noResults: "📭",
  noBooks: "📚",
  noReading: "📖",
  noBadges: "🏅",
  noBuddies: "🤝",
  noTickets: "🎫",
  noReminders: "⏰",
  noMesbak: "🎯",
};

export function createEmptyState(options = {}) {
  const {
    illustration = "default",
    title = "موردی یافت نشد",
    description = "",
    actionLabel = null,
    actionIcon = null,
    onAction = null,
    className = "",
    showIllustration = true,
  } = options;

  const container = document.createElement("div");
  container.className = `empty-state ${className}`.trim();

  const illus = EMPTY_ILLUSTRATIONS[illustration] || EMPTY_ILLUSTRATIONS.default;

  let actionHtml = "";
  if (actionLabel && onAction) {
    const btn = el(
      "button",
      {
        class: "btn empty-state__action",
        type: "button",
        onclick: onAction,
      },
      actionIcon ? icon(actionIcon, 18) : null,
      actionLabel
    );
    actionHtml = btn.outerHTML;
  }

  container.innerHTML = `
    ${showIllustration ? `<div class="empty-state__illustration" aria-hidden="true">${escapeHtml(illus)}</div>` : ""}
    <div class="empty-state__content">
      <h3 class="empty-state__title">${escapeHtml(title)}</h3>
      ${description ? `<p class="empty-state__description">${escapeHtml(description)}</p>` : ""}
      <div class="empty-state__actions">${actionHtml}</div>
    </div>
  `;

  return container;
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

/**
 * Predefined empty states for common scenarios
 */
export const EmptyStates = {
  noBooks: (onAddBook) =>
    createEmptyState({
      illustration: "noBooks",
      title: "هنوز کتابی نداری",
      description: "اولین کتابت را اضافه کن تا اینجا دیده شود",
      actionLabel: "افزودن کتاب",
      actionIcon: "plus",
      onAction: onAddBook,
    }),

  noReadingBooks: (onAddBook) =>
    createEmptyState({
      illustration: "noReading",
      title: "کتابی در حال مطالعه نیست",
      description: "یک کتاب از کتابخانه‌ات را به حالت «در حال مطالعه» بگذار",
      actionLabel: "افزودن کتاب",
      actionIcon: "plus",
      onAction: onAddBook,
    }),

  noSearchResults: (query, onSearch) =>
    createEmptyState({
      illustration: "noResults",
      title: "نتیجه‌ای یافت نشد",
      description: query ? `هیچ کتابی برای «${query}» پیدا نشد` : "برای جستجو حداقل دو حرف بنویس",
      actionLabel: onSearch ? "جستجوی مجدد" : null,
      actionIcon: "search",
      onAction: onSearch,
    }),

  noBadges: () =>
    createEmptyState({
      illustration: "noBadges",
      title: "هنوز نشانی نگرفته‌ای",
      description: "با مطالعه روزانه و تکمیل چالش‌ها نشان بگیر",
    }),

  noBuddies: () =>
    createEmptyState({
      illustration: "noBuddies",
      title: "رفیق فعالی نداری",
      description: "از قسمت رفقای مطالعه کسی را دعوت کن",
    }),

  noTickets: () =>
    createEmptyState({
      illustration: "noTickets",
      title: "تیکتی نداری",
      description: "برای پشتیبانی یک تیکت جدید باز کن",
    }),

  noReminders: () =>
    createEmptyState({
      illustration: "noReminders",
      title: "یادآوری تنظیم نشده",
      description: "زمان مطالعه روزانه را تنظیم کن",
    }),

  noMesbak: (onConfigure) =>
    createEmptyState({
      illustration: "noMesbak",
      title: "مسباک فعال نیست",
      description: "هدف روزانه و زمان جلسات را تنظیم کن",
      actionLabel: "تنظیم مسباک",
      actionIcon: "target",
      onAction: onConfigure,
    }),

  error: (message, onRetry) =>
    createEmptyState({
      illustration: "error",
      title: "خطا رخ داد",
      description: message || "مشکلی پیش آمد، لطفاً دوباره تلاش کنید",
      actionLabel: "تلاش مجدد",
      actionIcon: "chevron",
      onAction: onRetry,
    }),

  offline: (onRetry) =>
    createEmptyState({
      illustration: "offline",
      title: "آفلاین هستی",
      description: "اتصال اینترنت برقرار نیست. تغییرات در صف ذخیره می‌شوند.",
      actionLabel: "تلاش مجدد",
      actionIcon: "chevron",
      onAction: onRetry,
    }),
};