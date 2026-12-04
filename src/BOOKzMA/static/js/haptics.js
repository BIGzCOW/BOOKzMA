/**
 * Haptic Feedback Wrapper for Telegram WebApp
 * Provides typed methods for different haptic patterns
 */

let hapticFeedback = null;
let isAvailable = false;

/**
 * Initialize haptics
 */
export function initHaptics() {
  if (window.Telegram?.WebApp?.HapticFeedback) {
    hapticFeedback = window.Telegram.WebApp.HapticFeedback;
    isAvailable = true;
  }
  return isAvailable;
}

/**
 * Check if haptics are available
 */
export function isHapticsAvailable() {
  return isAvailable;
}

/**
 * Impact feedback - for taps, presses, collisions
 * @param {'light'|'medium'|'heavy'} style - Intensity of impact
 */
export function impact(style = "light") {
  if (!isAvailable) return;
  try {
    hapticFeedback.impactOccurred(style);
  } catch (e) {
    // Silently ignore
  }
}

/**
 * Notification feedback - for success, error, warning
 * @param {'success'|'error'|'warning'} type - Type of notification
 */
export function notify(type = "success") {
  if (!isAvailable) return;
  try {
    hapticFeedback.notificationOccurred(type);
  } catch (e) {
    // Silently ignore
  }
}

/**
 * Selection feedback - for picker changes, toggle switches
 */
export function selection() {
  if (!isAvailable) return;
  try {
    hapticFeedback.selectionChanged();
  } catch (e) {
    // Silently ignore
  }
}

/**
 * Convenience methods for common interactions
 */
export const haptics = {
  // Button presses
  tap: () => impact("light"),
  press: () => impact("medium"),
  longPress: () => impact("heavy"),

  // Navigation
  navigate: () => impact("light"),
  tabSwitch: () => selection(),
  back: () => impact("light"),

  // Form interactions
  toggle: () => selection(),
  slider: () => selection(),
  picker: () => selection(),

  // Actions
  success: () => notify("success"),
  error: () => notify("error"),
  warning: () => notify("warning"),

  // Pull to refresh
  pullStart: () => impact("light"),
  pullRelease: () => notify("success"),

  // List interactions
  itemSelect: () => selection(),
  itemDelete: () => impact("medium"),
  swipeAction: () => impact("light"),
};

// Initialize on load
if (typeof window !== "undefined") {
  initHaptics();
}

// Export for global access
window.__BOOKZMA_HAPTICS__ = {
  init: initHaptics,
  available: isHapticsAvailable,
  impact,
  notify,
  selection,
  ...haptics,
};