/**
 * Theme Initialization Module
 * Runs early to prevent flash of wrong theme
 * This is loaded as a regular script (not module) in index.html head
 */

(function() {
  const THEMES = ['telegram', 'dark', 'light'];
  const STORAGE_KEY = 'bookzma_theme';
  const stored = localStorage.getItem(STORAGE_KEY);
  const theme = stored && THEMES.includes(stored) ? stored : 'telegram';
  document.documentElement.setAttribute('data-theme', theme);
})();