/**
 * Home Screen
 * Hero with streak, quick stats, reading books carousel, badges, action tiles
 */

import { api } from "../api.js";
import { haptics } from "../haptics.js";
import { createStatCard, createStatGrid } from "../components/StatCard.js";
import { createProgressRing } from "../components/ProgressRing.js";
import { createReadingBookCard } from "../components/BookCard.js";
import { createEmptyState } from "../components/EmptyState.js";
import { createSkeleton, createHomeSkeleton } from "../components/Skeleton.js";
import { el, faNum, jalali, toast, icon } from "../utils.js";
import { MainButton } from "../app.js";

let currentUser = null;
let statsCache = null;

export async function renderHomeScreen() {
  const container = document.createElement("div");
  container.className = "screen home-screen";
  container.setAttribute("role", "main");
  container.setAttribute("aria-label", "خانه");

  // Show skeleton while loading
  container.appendChild(createHomeSkeleton());

  try {
    const [stats, reading, books, user] = await Promise.all([
      api.get("/api/v1/me/stats"),
      api.get("/api/v1/me/reading"),
      api.get("/api/v1/me/library?limit=50"),
      api.get("/api/v1/me"),
    ]);

    statsCache = stats;
    currentUser = user; // from /api/v1/me endpoint

    container.innerHTML = "";
    container.appendChild(createHomeContent(stats, reading, books));
  } catch (error) {
    container.innerHTML = "";
    container.appendChild(
      createEmptyState({
        illustration: "error",
        title: "خطا در بارگذاری",
        description: error.message,
        actionLabel: "تلاش مجدد",
        actionIcon: "chevron",
        onAction: () => renderHomeScreen().then((newContent) => container.replaceWith(newContent)),
      })
    );
  }

  return container;
}

function createHomeContent(stats, reading, books) {
  const fragment = document.createDocumentFragment();
  const name = currentUser?.display_name || currentUser?.username || "دوست خوب";
  const hour = new Date().getHours();
  const greet = hour < 12 ? "صبح بخیر" : hour < 17 ? "ظهر بخیر" : "عصر بخیر";

  // Greeting + Date
  fragment.appendChild(
    el("div", { class: "home-greeting" },
      el("div", { class: "home-greeting__text" },
        el("span", { class: "muted" }, `${greet}، ${name}`),
        el("h1", { class: "home-greeting__name" }, name)
      ),
      el("div", { class: "home-date" }, jalali(reading.date))
    )
  );

  // Hero with streak ring
  const streak = stats.streak || 0;
  const longestStreak = stats.longest_streak || 0;
  let heroBtn;
  if (reading.read) {
    heroBtn = el("button", { class: "btn btn--ghost", type: "button", disabled: true }, icon("check", 20), "امروز ثبت شده");
  } else {
    heroBtn = el("button", { class: "btn", type: "button" }, icon("check", 20), "ثبت مطالعه امروز");
    heroBtn.addEventListener("click", async (e) => {
      e.target.disabled = true;
      try {
        await api.post("/api/v1/me/read");
        toast("امروز ثبت شد ✨");
        renderHomeScreen().then((newContent) => container.replaceWith(newContent));
      } catch (err) {
        toast(err.message, true);
        e.target.disabled = false;
      }
    });
  }
  fragment.appendChild(
    el("div", { class: "home-hero" },
      el("div", { class: "home-hero__main" },
        el("div", { class: "home-hero__eyebrow" }, "روزهای پیاپی مطالعه"),
        el("div", { class: "home-hero__streak" },
          el("span", { class: "home-hero__flame" }, "🔥 "),
          faNum(streak)
        ),
        el("div", { class: "home-hero__longest" }, `رکورد تو: ${faNum(longestStreak)} روز`),
        el("div", { class: "home-hero__cta" }, heroBtn,
          el("button", { class: "btn btn--ghost", type: "button", onclick: () => navigate("#insights") }, "این هفته"))
      ),
      el("div", { class: "home-hero__ring" }, createProgressRing(Math.min(100, streak * 10), { size: 92, showPercent: false }))
    )
  );

  // Quick stats grid
  fragment.appendChild(
    createStatGrid([
      { value: stats.reading_books || 0, label: "در حال مطالعه", tone: "accent", icon: "book" },
      { value: stats.finished_books || 0, label: "پایان‌یافته", tone: "success", icon: "check" },
      { value: stats.pages_read || 0, label: "صفحه خوانده", tone: "", icon: "grid" },
      { value: stats.freeze_balance || 0, label: "یخ استریک", tone: "warn", icon: "snow" },
    ])
  );

  // Reading books carousel
  const readingBooks = books.filter((b) => b.status === "reading");
  if (readingBooks.length > 0) {
    fragment.appendChild(
      el("div", { class: "section-head" },
        el("h2", {}, "کتاب‌های در حال مطالعه"),
        el("button", { class: "link", type: "button", onclick: () => navigate("#library") }, "همه")
      )
    );

    const carousel = el("div", { class: "scroll-x reading-carousel" });
    for (const book of readingBooks.slice(0, 8)) {
      carousel.appendChild(
        createReadingBookCard(book, (b) => navigate(`#book/${b.id}`))
      );
    }
    fragment.appendChild(carousel);
  } else {
    fragment.appendChild(
      createEmptyState({
        illustration: "noReading",
        title: "کتابی در حال مطالعه نیست",
        description: "اولین کتابت را اضافه کن تا اینجا دیده شود",
        actionLabel: "افزودن کتاب",
        actionIcon: "plus",
        onAction: () => navigate("#add-book"),
      })
    );
  }

  // Badges
  if ((stats.badges || []).length > 0) {
    fragment.appendChild(
      el("div", { class: "section-head" },
        el("h2", {}, "نشان‌های تو"),
        el("button", { class: "link", type: "button", onclick: () => navigate("#badges") }, "همه")
      )
    );
    const badgesRow = el("div", { class: "chips badges-row" });
    for (const badge of stats.badges) {
      badgesRow.appendChild(
        el("span", { class: "chip chip--accent" }, icon("trophy", 16), badge)
      );
    }
    fragment.appendChild(badgesRow);
  }

  // Action tiles
  fragment.appendChild(
    el("div", { class: "action-tiles" },
      el("button", { class: "action-tile", type: "button", onclick: () => navigate("#leaderboard") },
        el("div", { class: "action-tile__icon" }, icon("trophy", 24)),
        el("div", { class: "action-tile__label" }, "رتبة‌بندی")
      ),
      el("button", { class: "action-tile", type: "button", onclick: () => navigate("#mesbak") },
        el("div", { class: "action-tile__icon" }, icon("target", 24)),
        el("div", { class: "action-tile__label" }, "مسباک")
      )
    )
  );

  return fragment;
}

function createHomeSkeleton() {
  return createHomeSkeleton();
}

function navigate(hash) {
  if (window.__BOOKZMA_ROUTER__) {
    window.__BOOKZMA_ROUTER__.navigate(hash);
  } else {
    window.location.hash = hash;
  }
}

// Export for global access
window.__BOOKZMA_HOME_SCREEN__ = { render: renderHomeScreen };