/**
 * Support Screen
 */

import { api } from "../api.js";
import { haptics } from "../haptics.js";
import { createEmptyState, EmptyStates } from "../components/EmptyState.js";
import { el, faNum, toast, icon } from "../utils.js";

export async function renderSupportScreen() {
  const container = document.createElement("div");
  container.className = "screen support-screen";
  container.setAttribute("role", "main");
  container.setAttribute("aria-label", "پشتیبانی");

  const categoryInput = el("input", { class: "input", maxlength: "32", placeholder: "موضوع (اختیاری)" });

  const list = el("div", { class: "support-ticket-list" });
  container.appendChild(list);

  container.appendChild(
    el("div", { class: "card support-ticket-form" },
      el("div", { class: "field" }, el("label", {}, "تیکت جدید"), categoryInput),
      el("button", {
        class: "btn",
        type: "button",
        onclick: async (e) => {
          e.target.disabled = true;
          try {
            const t = await api.post("/api/v1/me/support/tickets", { category: categoryInput.value || null });
            toast("تیکت #" + faNum(t.id) + " ساخته شد");
            haptics.success();
            renderSupportScreen().then((newContent) => container.replaceWith(newContent));
          } catch (err) {
            toast(err.message, true);
            haptics.error();
            e.target.disabled = false;
          }
        }
      }, icon("plus", 20), "ثبت تیکت")
    )
  );

  try {
    const tickets = await api.get("/api/v1/me/support/tickets");

    if (!tickets.length) {
      list.appendChild(EmptyStates.noTickets());
    } else {
      for (const t of tickets) {
        list.appendChild(
          el("div", {
            class: "support-ticket-item",
            onclick: () => navigate(`#support/${t.id}`)
          },
            el("div", { class: "support-ticket-icon" }, icon("help", 20)),
            el("div", { class: "support-ticket-info" },
              el("h3", { class: "support-ticket-id" }, "تیکت #" + faNum(t.id)),
              el("p", { class: "support-ticket-meta" }, (t.category || "عمومی") + " · " + t.status)
            ),
            el("div", { class: "support-ticket-chevron" }, icon("chevron", 18))
          )
        );
      }
    }
  } catch (error) {
    list.appendChild(EmptyStates.error(error.message));
  }

  return container;
}

function navigate(hash) {
  if (window.__BOOKZMA_ROUTER__) {
    window.__BOOKZMA_ROUTER__.navigate(hash);
  } else {
    window.location.hash = hash;
  }
}

window.__BOOKZMA_SUPPORT_SCREEN__ = { render: renderSupportScreen };