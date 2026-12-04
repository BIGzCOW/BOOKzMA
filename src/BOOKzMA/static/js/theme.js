/**
 * Theme System - Handles Telegram theme detection, manual toggle, and persistence
 */

export const THEME_STORAGE_KEY = "bookzma_theme";
export const THEMES = ["telegram", "dark", "light"];

/**
 * Detect initial theme from Telegram WebApp or system preference
 */
export function detectInitialTheme() {
  // Check localStorage first (manual override)
  const stored = localStorage.getItem(THEME_STORAGE_KEY);
  if (stored && THEMES.includes(stored)) {
    return stored;
  }

  // Check Telegram WebApp theme
  if (window.Telegram?.WebApp?.colorScheme) {
    return "telegram";
  }

  // Fallback to system preference
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

/**
 * Apply theme to document
 */
export function applyTheme(theme) {
  const html = document.documentElement;
  html.setAttribute("data-theme", theme);

  // Update Telegram WebApp header color if available
  if (window.Telegram?.WebApp) {
    const tg = window.Telegram.WebApp;
    const bgColor = getComputedStyle(html).getPropertyValue("--bg").trim();
    if (tg.setHeaderColor) {
      try {
        tg.setHeaderColor(bgColor);
      } catch (e) {
        // Ignore errors
      }
    }
    if (tg.setBackgroundColor) {
      try {
        tg.setBackgroundColor(bgColor);
      } catch (e) {
        // Ignore errors
      }
    }
  }

  // Dispatch custom event for other modules
  window.dispatchEvent(new CustomEvent("themechange", { detail: { theme } }));
}

/**
 * Toggle to next theme in cycle
 */
export function toggleTheme() {
  const current = document.documentElement.getAttribute("data-theme") || "telegram";
  const currentIndex = THEMES.indexOf(current);
  const nextIndex = (currentIndex + 1) % THEMES.length;
  const nextTheme = THEMES[nextIndex];
  setTheme(nextTheme);
  return nextTheme;
}

/**
 * Set specific theme
 */
export function setTheme(theme) {
  if (!THEMES.includes(theme)) {
    console.warn(`Invalid theme: ${theme}`);
    return false;
  }
  localStorage.setItem(THEME_STORAGE_KEY, theme);
  applyTheme(theme);
  return true;
}

/**
 * Get current theme
 */
export function getTheme() {
  return document.documentElement.getAttribute("data-theme") || "telegram";
}

/**
 * Initialize theme system
 */
export function initTheme() {
  // Apply initial theme
  const theme = detectInitialTheme();
  applyTheme(theme);

  // Listen for Telegram theme changes
  if (window.Telegram?.WebApp) {
    window.Telegram.WebApp.onEvent("themeChanged", () => {
      // Only auto-switch if user hasn't manually overridden
      const stored = localStorage.getItem(THEME_STORAGE_KEY);
      if (!stored) {
        applyTheme("telegram");
      }
    });
  }

  // Listen for system theme changes (when in telegram mode)
  const mediaQuery = window.matchMedia("(prefers-color-scheme: dark)");
  mediaQuery.addEventListener("change", () => {
    const stored = localStorage.getItem(THEME_STORAGE_KEY);
    const current = getTheme();
    if (!stored && current === "telegram") {
      applyTheme("telegram");
    }
  });

  // Expose theme API globally for inline handlers
  window.__BOOKZMA_THEME__ = {
    get: getTheme,
    set: setTheme,
    toggle: toggleTheme,
    themes: THEMES,
  };

  return theme;
}

/**
 * Get theme label in Persian
 */
export function getThemeLabel(theme) {
  const labels = {
    telegram: "تلگرام (خودکار)",
    dark: "تیره",
    light: "روشن",
  };
  return labels[theme] || theme;
}

/**
 * Get theme icon
 */
export function getThemeIcon(theme) {
  const icons = {
    telegram: "🤖",
    dark: "🌙",
    light: "☀️",
  };
  return icons[theme] || "🤖";
}