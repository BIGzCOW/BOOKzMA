/**
 * Mesbak Screen
 */

import { api } from "../api.js";
import { haptics } from "../haptics.js";
import { createEmptyState, EmptyStates } from "../components/EmptyState.js";
import { el, faNum, toast, icon } from "../utils.js";

export async function renderMesbakScreen() {
  const container = document.createElement("div");
  container.className = "screen mesbak-screen";
  container.setAttribute("role", "main");
  container.setAttribute("aria-label", "مسباک");

  try {
    const [profile, stats, reminders] = await Promise.all([
      api.get("/api/v1/me/mesbak/profile"),
      api.get("/api/v1/me/mesbak/stats"),
      api.get("/api/v1/me/mesbak/reminders"),
    ]);

    container.appendChild(
      el("div", { class: "mesbak-hero" },
        el("div", { class: "mesbak-hero__eyebrow" }, "مسباک"),
        el("div", { class: "mesbak-hero__count" }, faNum(stats.completed_count)),
        el("div", { class: "mesbak-hero__status" },
          profile.enabled ? `روز کامل · هدف روزانه ${faNum(profile.daily_goal)}` : "فعال نیست"
        )
      )
    );

    if (profile.enabled) {
      const slots = el("div", { class: "mesbak-slots" });
      for (let i = 1; i <= profile.daily_goal; i++) {
        const completed = stats.completed_days?.some?.(d => d.slot === i) || false;
        slots.appendChild(
          el("button", {
            class: `mesbak-slot-btn ${completed ? "completed" : ""}`,
            type: "button",
            onclick: async (e) => {
              e.target.disabled = true;
              try {
                await api.post("/api/v1/me/mesbak/entries", { slot: i });
                toast("جلسه ثبت شد");
                haptics.success();
                renderMesbakScreen().then((newContent) => container.replaceWith(newContent));
              } catch (err) {
                toast(err.message, true);
                haptics.error();
                e.target.disabled = false;
              }
            }
          }, `جلسه ${faNum(i)}`)
        );
      }
      container.appendChild(
        el("div", { class: "card" },
          el("div", { class: "field" }, el("label", {}, "ثبت جلسه"), slots)
        )
      );
    } else {
      // Show empty state for disabled mesbak
      container.appendChild(
        EmptyStates.noMesbak(() => {
          // Scroll to config section
          const configSection = container.querySelector(".mesbak-config");
          if (configSection) configSection.scrollIntoView({ behavior: "smooth" });
        })
      );
    }

    // Configuration
    const goalSelect = el("select", { class: "input" },
      [1, 2, 3, 4, 5].map((g) => el("option", { value: g, selected: g === profile.daily_goal ? true : null }, faNum(g)))
    );

    const timeInputs = [];
    const timesWrap = el("div", {});
    for (let i = 0; i < 5; i++) {
      const t = el("input", { class: "input", type: "time" });
      if (reminders[i]) t.value = reminders[i].time;
      timeInputs.push(t);
      timesWrap.appendChild(el("div", { class: "field" }, el("label", {}, "زمان " + faNum(i + 1)), t));
    }

    container.appendChild(
      el("div", { class: "card mesbak-config" },
        el("div", { class: "field" }, el("label", {}, "هدف روزانه"), goalSelect),
        timesWrap,
        el("button", {
          class: "btn",
          type: "button",
          onclick: async (e) => {
            e.target.disabled = true;
            try {
              const times = timeInputs.map((x) => x.value).filter(Boolean);
              await api.post("/api/v1/me/mesbak/profile", { daily_goal: Number(goalSelect.value), times });
              toast("تنظیمات ذخیره شد");
              haptics.success();
              renderMesbakScreen().then((newContent) => container.replaceWith(newContent));
            } catch (err) {
              toast(err.message, true);
              haptics.error();
              e.target.disabled = false;
            }
          }
        }, "ذخیره تنظیمات")
      )
    );

    if (reminders.length) {
      const list = el("div", { class: "list mesbak-reminders-list" });
      reminders.forEach((r) => list.appendChild(
        el("div", { class: "reminder-item" },
          el("div", { class: "reminder-item__icon" }, icon("clock", 20)),
          el("div", { class: "reminder-time" }, `جلسه ${faNum(r.slot)} · ${r.time}`),
          el("button", {
            class: "btn btn--danger btn--sm reminder-delete",
            type: "button",
            onclick: async () => {
              await api.delete(`/api/v1/me/mesbak/reminders/${r.slot}`);
              toast("حذف شد");
              haptics.success();
              renderMesbakScreen().then((newContent) => container.replaceWith(newContent));
            }
          }, icon("trash", 16))
        )
      ));
      container.appendChild(el("div", { class: "card" }, list));
    }

  } catch (error) {
    container.appendChild(createEmptyState({ illustration: "error", title: "خطا", description: error.message }));
  }

  return container;
}

window.__BOOKZMA_MESBAK_SCREEN__ = { render: renderMesbakScreen };