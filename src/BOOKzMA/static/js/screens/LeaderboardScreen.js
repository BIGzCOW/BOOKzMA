/**
 * Leaderboard Screen
 */

import { api } from "../api.js";
import { createEmptyState, EmptyStates } from "../components/EmptyState.js";
import { el, faNum, icon } from "../utils.js";

export async function renderLeaderboardScreen() {
  const container = document.createElement("div");
  container.className = "screen leaderboard-screen";
  container.setAttribute("role", "main");
  container.setAttribute("aria-label", "رتبه‌بندی");

  try {
    const data = await api.get("/api/v1/me/leaderboard");

    if (!data.entries.length) {
      container.appendChild(
        createEmptyState({
          illustration: "noResults",
          title: "هنوز کسی رکوردی ثبت نکرده",
          description: "اولین نفر باش که استریک ثبت می‌کند",
        })
      );
      return container;
    }

    // Podium
    const top = data.entries.slice(0, 3);
    const medals = ["🥇", "🥈", "🥉"];
    const order = [1, 0, 2]; // 2nd, 1st, 3rd for visual layout
    const podium = el("div", { class: "podium" });
    for (const idx of order) {
      const item = top[idx];
      if (!item) { podium.appendChild(el("div", {})); continue; }
      podium.appendChild(
        el("div", { class: `pos p${idx + 1}` },
          el("div", { class: "medal" }, medals[idx]),
          el("div", { class: "nm" }, item.display_name || "کاربر"),
          el("div", { class: "st" }, faNum(item.streak) + " روز")
        )
      );
    }
    container.appendChild(el("div", { class: "card leaderboard-podium" }, podium));

    // List
    const list = el("div", { class: "leaderboard-list" });
    data.entries.forEach((item, i) => {
      list.appendChild(
        el("div", { class: `leaderboard-item ${item.is_me ? "me" : ""}` },
          el("div", { class: "leaderboard-rank" }, faNum(item.rank)),
          el("div", { class: "leaderboard-name" }, (item.display_name || "کاربر") + (item.is_me ? " (تو)" : "")),
          el("div", { class: "leaderboard-streak" }, faNum(item.streak) + " روز")
        )
      );
    });
    container.appendChild(list);

    if (data.my_rank) {
      container.appendChild(
        el("div", { class: "leaderboard-my-rank" }, "رتیب تو: " + faNum(data.my_rank))
      );
    }

  } catch (error) {
    container.appendChild(EmptyStates.error(error.message));
  }

  return container;
}

window.__BOOKZMA_LEADERBOARD_SCREEN__ = { render: renderLeaderboardScreen };