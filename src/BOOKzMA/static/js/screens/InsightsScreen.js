/**
 * Insights Screen
 * Weekly strip, stats cards, weekly card generation, previous weeks navigation
 */

import { api } from "../api.js";
import { haptics } from "../haptics.js";
import { createStatCard, createStatGrid } from "../components/StatCard.js";
import { createEmptyState } from "../components/EmptyState.js";
import { createSkeleton } from "../components/Skeleton.js";
import { createPullToRefresh } from "../pullToRefresh.js";
import { el, faNum, jalali, toast, icon } from "../utils.js";

let weeklySummary = null;
let cardImageUrl = null;
let previousWeeks = [];

export async function renderInsightsScreen() {
  const container = document.createElement("div");
  container.className = "screen insights-screen";
  container.setAttribute("role", "main");
  container.setAttribute("aria-label", "بینش مطالعه");

  // Initial skeleton
  container.appendChild(createInsightsSkeleton());

  try {
    weeklySummary = await api.get("/api/v1/me/weekly-summary");
    container.innerHTML = "";
    container.appendChild(createInsightsContent());
    setupPullToRefresh(container);
  } catch (error) {
    container.innerHTML = "";
    container.appendChild(
      createEmptyState({
        illustration: "error",
        title: "خطا در بارگذاری",
        description: error.message,
        actionLabel: "تلاش مجدد",
        actionIcon: "chevron",
        onAction: () => renderInsightsScreen().then((newContent) => container.replaceWith(newContent)),
      })
    );
  }

  return container;
}

function createInsightsContent() {
  const fragment = document.createDocumentFragment();

  // Header
  fragment.appendChild(
    el("div", { class: "insights-header" },
      el("h2", { class: "insights-title" }, "بینش مطالعه"),
      el("p", { class: "insights-subtitle" }, `${faNum(weeklySummary.days_read)} روز مطالعه این هفته`)
    )
  );

  // Week strip
  fragment.appendChild(createWeekStrip());

  // Stats cards
  fragment.appendChild(
    createStatGrid([
      { value: weeklySummary.days_read || 0, label: "روز مطالعه", tone: "accent" },
      { value: weeklySummary.streak || 0, label: "استریک فعلی", tone: "success" },
      { value: weeklySummary.longest_streak || 0, label: "بیشترین استریک", tone: "warn" },
    ])
  );

  // Weekly card button
  const cardBtn = el("button", {
    class: "btn weekly-card-btn",
    type: "button",
    onclick: generateWeeklyCard,
  }, icon("chart", 20), "ساخت کارت هفتگی");
  fragment.appendChild(cardBtn);

  // Card preview area
  const previewContainer = el("div", { class: "weekly-card-preview", hidden: true });
  fragment.appendChild(previewContainer);

  // Previous weeks navigator
  fragment.appendChild(createWeekNavigator());

  return fragment;
}

function createWeekStrip() {
  const strip = el("div", { class: "week-strip" });

  for (const day of weeklySummary.days) {
    const date = new Date(day.date);
    const isToday = day.date === weeklySummary.today;
    const cls = "week-cell" +
      (day.read ? " read" : "") +
      (day.frozen ? " frozen" : "") +
      (isToday ? " today" : "");

    strip.appendChild(
      el("div", { class: cls },
        el("div", { class: "week-cell__day" }, jalali(day.date)),
        el("div", { class: "week-cell__status" },
          day.read ? "✓" : day.frozen ? "🛡" : ""
        )
      )
    );
  }

  const card = el("div", { class: "card" }, strip);
  return card;
}

function createWeekNavigator() {
  const nav = el("div", { class: "week-nav" });
  // For now, just show current week
  // TODO: Implement previous weeks API
  const currentWeekBtn = el("button", {
    class: "week-nav-btn active",
    type: "button",
    onclick: () => loadWeek(weeklySummary.start),
  }, `هفته ${jalali(weeklySummary.start)}`);
  nav.appendChild(currentWeekBtn);

  const wrapper = el("div", { class: "card" },
    el("h3", { class: "muted", style: "font-size:13px;margin:0 0 12px" }, "هفته‌های قبل"),
    nav
  );
  return wrapper;
}

async function generateWeeklyCard() {
  const btn = document.querySelector(".weekly-card-btn");
  const previewContainer = document.querySelector(".weekly-card-preview");

  btn.disabled = true;
  btn.innerHTML = "";
  btn.appendChild(icon("chart", 20));
  btn.appendChild(document.createTextNode("در حال ساخت…"));

  try {
    const response = await api.get("/api/v1/me/insights/card", { responseType: "blob" });
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);

    if (cardImageUrl) {
      URL.revokeObjectURL(cardImageUrl);
    }
    cardImageUrl = url;

    previewContainer.innerHTML = "";
    previewContainer.appendChild(
      el("img", { class: "card-img", src: url, alt: "کارت هفتگی مطالعه" })
    );
    previewContainer.hidden = false;

    toast("کارت آماده شد");
    haptics.success();
  } catch (error) {
    toast(error.message, true);
    haptics.error();
  } finally {
    btn.disabled = false;
    btn.innerHTML = "";
    btn.appendChild(icon("chart", 20));
    btn.appendChild(document.createTextNode("ساخت کارت هفتگی"));
  }
}

async function loadWeek(startDate) {
  // TODO: Implement when API supports historical weekly summaries
  toast("این قابلیت در حال توسعه است");
}

function createInsightsSkeleton() {
  return createSkeleton({ variant: "hero" });
}

function setupPullToRefresh(container) {
  const content = container.querySelector(".insights-screen") || container;
  const scrollable = content; // The screen itself is scrollable

  const ptr = createPullToRefresh(scrollable, async () => {
    weeklySummary = await api.get("/api/v1/me/weekly-summary");
    container.innerHTML = "";
    container.appendChild(createInsightsContent());
    setupPullToRefresh(container);
    haptics.pullRelease();
  });
}

// Export for global access
window.__BOOKZMA_INSIGHTS_SCREEN__ = { render: renderInsightsScreen };