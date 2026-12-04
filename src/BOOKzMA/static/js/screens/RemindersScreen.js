/**
 * Reminders Screen
 */

import { api } from "../api.js";
import { haptics } from "../haptics.js";
import { createEmptyState, EmptyStates } from "../components/EmptyState.js";
import { el, toast, icon } from "../utils.js";

export async function renderRemindersScreen() {
  const container = document.createElement("div");
  container.className = "screen reminders-screen";
  container.setAttribute("role", "main");
  container.setAttribute("aria-label", "یادآورها");

  const timeInput = el("input", { class: "input", type: "time" });

  const list = el("div", { class: "list" });
  container.appendChild(list);

  try {
    const items = await api.get("/api/v1/me/reminders");
    if (!items.length) {
      list.appendChild(EmptyStates.noReminders());
    } else {
      for (const item of items) {
        list.appendChild(
          el("div", { class: "reminder-item" },
            el("div", { class: "reminder-item__icon" }, icon("clock", 20)),
            el("div", { class: "reminder-time" }, item.time),
            el("button", {
              class: "btn btn--danger btn--sm reminder-delete",
              type: "button",
              onclick: async () => {
                try {
                  await api.delete(`/api/v1/me/reminders/${item.id}`);
                  toast("حذف شد");
                  haptics.success();
                  renderRemindersScreen().then((newContent) => container.replaceWith(newContent));
                } catch (err) {
                  toast(err.message, true);
                  haptics.error();
                }
              }
            }, icon("trash", 16))
          )
        );
      }
    }
  } catch (error) {
    list.appendChild(EmptyStates.error(error.message));
  }

  container.appendChild(
    el("div", { class: "card" },
      el("div", { class: "field" }, el("label", {}, "افزودن یادآور"), timeInput),
      el("button", {
        class: "btn",
        type: "button",
        onclick: async (e) => {
          e.target.disabled = true;
          try {
            await api.post("/api/v1/me/reminders", { time: timeInput.value });
            toast("افزوده شد");
            haptics.success();
            renderRemindersScreen().then((newContent) => container.replaceWith(newContent));
          } catch (err) {
            toast(err.message, true);
            haptics.error();
            e.target.disabled = false;
          }
        }
      }, icon("plus", 20), "افزودن")
    )
  );

  return container;
}

window.__BOOKZMA_REMINDERS_SCREEN__ = { render: renderRemindersScreen };