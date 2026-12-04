/**
 * Badges Screen
 */

import { api } from "../api.js";
import { createEmptyState, EmptyStates } from "../components/EmptyState.js";
import { el, faNum, icon } from "../utils.js";

export async function renderBadgesScreen() {
  const container = document.createElement("div");
  container.className = "screen badges-screen";
  container.setAttribute("role", "main");
  container.setAttribute("aria-label", "نشان‌ها");

  try {
    const badges = await api.get("/api/v1/me/badges");

    if (!badges.length) {
      container.appendChild(EmptyStates.noBadges());
      return container;
    }

    const grid = el("div", { class: "badges-grid" });
    for (const b of badges) {
      grid.appendChild(
        el("div", { class: "badge-item" },
          el("div", { class: "badge-icon" }, "🏅"),
          el("div", { class: "badge-label" }, b.label || b.code)
        )
      );
    }
    container.appendChild(grid);

  } catch (error) {
    container.appendChild(EmptyStates.error(error.message));
  }

  return container;
}

window.__BOOKZMA_BADGES_SCREEN__ = { render: renderBadgesScreen };