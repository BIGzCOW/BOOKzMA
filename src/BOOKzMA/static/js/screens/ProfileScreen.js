/**
 * Profile Screen
 * Avatar, name, timezone, theme toggle, settings list, data export, delete account
 */

import { api } from "../api.js";
import { haptics } from "../haptics.js";
import { createEmptyState } from "../components/EmptyState.js";
import { createSkeleton } from "../components/Skeleton.js";
import { el, faNum, toast, icon } from "../utils.js";
import { getTheme, setTheme, getThemeLabel, getThemeIcon, THEMES } from "../theme.js";

let currentUser = null;

export async function renderProfileScreen() {
  const container = document.createElement("div");
  container.className = "screen profile-screen";
  container.setAttribute("role", "main");
  container.setAttribute("aria-label", "پروفایل");

  // Initial skeleton
  container.appendChild(createProfileSkeleton());

  try {
    currentUser = await api.get("/api/v1/me");
    container.innerHTML = "";
    container.appendChild(createProfileContent());
  } catch (error) {
    container.innerHTML = "";
    container.appendChild(
      createEmptyState({
        illustration: "error",
        title: "خطا در بارگذاری",
        description: error.message,
        actionLabel: "تلاش مجدد",
        actionIcon: "chevron",
        onAction: () => renderProfileScreen().then((newContent) => container.replaceWith(newContent)),
      })
    );
  }

  return container;
}

function createProfileContent() {
  const fragment = document.createDocumentFragment();
  const name = currentUser.display_name || currentUser.username || "خواننده";

  // Profile header
  fragment.appendChild(
    el("div", { class: "profile-header" },
      el("div", { class: "profile-avatar" }, name.trim().charAt(0)),
      el("div", { class: "profile-info" },
        el("h2", { class: "profile-name" }, name),
        el("div", { class: "profile-username" }, currentUser.username ? "@" + currentUser.username : "کاربر بوک‌زما")
      )
    )
  );

  // Timezone selector
  const zones = ["Asia/Tehran", "Asia/Kabul", "Europe/Istanbul", "Asia/Dubai", "Europe/Berlin", "Europe/London", "America/Toronto", "America/New_York"];
  const select = el("select", { class: "input" },
    zones.map((z) => el("option", { value: z, selected: z === currentUser.timezone ? true : null }, z))
  );

  fragment.appendChild(
    el("div", { class: "card" },
      el("div", { class: "field" },
        el("label", {}, "منطقهٔ زمانی"),
        select
      ),
      el("button", {
        class: "btn btn--secondary",
        type: "button",
        onclick: async (e) => {
          e.target.disabled = true;
          try {
            await api.put("/api/v1/me/timezone", { timezone: select.value });
            toast("ذخیره شد");
            haptics.success();
          } catch (err) {
            toast(err.message, true);
            haptics.error();
          } finally {
            e.target.disabled = false;
          }
        }
      }, "ذخیره منطقهٔ زمانی")
    )
  );

  // Theme toggle
  fragment.appendChild(createThemeToggle());

  // Settings sections
  fragment.appendChild(
    el("div", { class: "profile-section" },
      el("h3", { class: "profile-section-title" }, "ابزارها"),
      createSettingsList()
    )
  );

  // Data export
  fragment.appendChild(
    el("a", {
      class: "btn btn--secondary",
      href: "/api/v1/me/export",
      style: "text-decoration:none; display: inline-flex; align-items: center; justify-content: center;",
    }, icon("download", 20), "دریافت داده‌ها (CSV)")
  );

  // Delete account
  fragment.appendChild(
    el("button", {
      class: "btn btn--danger",
      type: "button",
      onclick: async () => {
        if (!confirm("حساب و همهٔ داده‌هایت برای همیشه حذف شود؟")) return;
        try {
          await api.delete("/api/v1/me");
          toast("حساب حذف شد");
          if (window.Telegram?.WebApp?.close) window.Telegram.WebApp.close();
        } catch (err) {
          toast(err.message, true);
        }
      }
    }, icon("trash", 20), "حذف حساب دائمی")
  );

  return fragment;
}

function createThemeToggle() {
  const currentTheme = getTheme();

  const container = el("div", { class: "card" },
    el("h3", { class: "profile-section-title" }, "تم برنامه"),
    el("div", { class: "theme-toggle" })
  );

  const toggleContainer = container.querySelector(".theme-toggle");

  for (const theme of THEMES) {
    const option = el("button", {
      class: `theme-option ${theme === currentTheme ? "active" : ""}`,
      type: "button",
      "aria-pressed": theme === currentTheme,
      onclick: () => {
        setTheme(theme);
        updateThemeToggle(theme);
        haptics.selection();
      },
    },
      el("div", { class: "theme-option__icon" }, getThemeIcon(theme)),
      el("span", { class: "theme-option__label" }, getThemeLabel(theme))
    );
    toggleContainer.appendChild(option);
  }

  return container;
}

function updateThemeToggle(activeTheme) {
  document.querySelectorAll(".theme-option").forEach((btn) => {
    const theme = btn.querySelector(".theme-option__label").textContent;
    const isActive = getThemeLabel(activeTheme) === theme;
    btn.classList.toggle("active", isActive);
    btn.setAttribute("aria-pressed", isActive);
  });
}

function createSettingsList() {
  const settings = [
    { icon: "clock", label: "یادآورها", screen: "reminders" },
    { icon: "target", label: "مسباک", screen: "mesbak" },
    { icon: "users", label: "رفقای مطالعه", screen: "buddies" },
    { icon: "trophy", label: "رتبه‌بندی مطالعه", screen: "leaderboard" },
    { icon: "trophy", label: "نشان‌ها", screen: "badges" },
    { icon: "help", label: "پشتیبانی", screen: "support" },
  ];

  const list = el("div", { class: "card settings" });

  for (const item of settings) {
    list.appendChild(
      el("button", {
        class: "settings-item",
        type: "button",
        onclick: () => navigate(`#${item.screen}`),
      },
        el("div", { class: "settings-item__icon" }, icon(item.icon, 20)),
        el("span", { class: "settings-item__label" }, item.label),
        el("div", { class: "settings-item__chevron" }, icon("chevron", 18))
      )
    );
  }

  return list;
}

function createProfileSkeleton() {
  const container = document.createElement("div");
  container.className = "content";
  container.innerHTML = `
    <div class="skeleton" style="display: flex; align-items: center; gap: 16px;">
      <div class="skel" style="width: 64px; height: 64px; border-radius: 50%;"></div>
      <div style="flex: 1;">
        <div class="skel" style="height: 22px; width: 120px;"></div>
        <div class="skel" style="height: 14px; width: 80px; margin-top: 4px;"></div>
      </div>
    </div>
    <div class="skeleton" style="height: 48px; margin-top: 16px;"></div>
    <div class="skeleton" style="height: 48px; margin-top: 16px;"></div>
    ${Array(6).fill(0).map(() => `<div class="skeleton list-item-skeleton"></div>`).join("")}
  `;
  return container;
}

function navigate(hash) {
  if (window.__BOOKZMA_ROUTER__) {
    window.__BOOKZMA_ROUTER__.navigate(hash);
  } else {
    window.location.hash = hash;
  }
}

// Export for global access
window.__BOOKZMA_PROFILE_SCREEN__ = { render: renderProfileScreen };