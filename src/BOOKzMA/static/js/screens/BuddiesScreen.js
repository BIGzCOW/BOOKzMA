/**
 * Buddies Screen
 */

import { api } from "../api.js";
import { haptics } from "../haptics.js";
import { createEmptyState, EmptyStates } from "../components/EmptyState.js";
import { el, faNum, toast, icon } from "../utils.js";

export async function renderBuddiesScreen() {
  const container = document.createElement("div");
  container.className = "screen buddies-screen";
  container.setAttribute("role", "main");
  container.setAttribute("aria-label", "رفقای مطالعه");

  try {
    const pairs = await api.get("/api/v1/me/buddies");

    if (!pairs.length) {
      container.appendChild(EmptyStates.noBuddies());
      return container;
    }

    const list = el("div", { class: "list" });
    for (const pair of pairs) {
      list.appendChild(
        el("div", { class: "buddy-item" },
          el("div", { class: "buddy-avatar" }, (pair.display_name || "کاربر").charAt(0)),
          el("div", { class: "buddy-info" },
            el("h3", { class: "buddy-name" }, pair.display_name || "کاربر"),
            el("div", { class: "buddy-type" }, pair.pair_type || "رفیق مطالعه")
          ),
          el("button", {
            class: "btn btn--danger btn--sm buddy-end",
            type: "button",
            onclick: async () => {
              if (!confirm("هم‌یاری تمام شود؟")) return;
              try {
                await api.delete(`/api/v1/me/buddies/${pair.pair_id}`);
                toast("تمام شد");
                haptics.success();
                renderBuddiesScreen().then((newContent) => container.replaceWith(newContent));
              } catch (err) {
                toast(err.message, true);
                haptics.error();
              }
            }
          }, "پایان")
        )
      );
    }
    container.appendChild(list);

  } catch (error) {
    container.appendChild(EmptyStates.error(error.message));
  }

  return container;
}

window.__BOOKZMA_BUDDIES_SCREEN__ = { render: renderBuddiesScreen };