/**
 * View Transitions Manager
 * Uses View Transitions API where available, falls back to CSS animations
 */

let useViewTransitions = false;
let isTransitioning = false;
const transitionCallbacks = new Set();

/**
 * Check if View Transitions API is supported
 */
function checkSupport() {
  if (typeof document !== "undefined" && document.startViewTransition) {
    // Check for prefers-reduced-motion
    const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!prefersReduced) {
      useViewTransitions = true;
    }
  }
  return useViewTransitions;
}

/**
 * Perform a transition with callback
 * @param {Function} callback - DOM manipulation to perform during transition
 * @param {Object} options - Transition options
 */
async function transition(callback, options = {}) {
  const { fallback = "slide", direction = "forward" } = options;

  // Check support on first use
  if (useViewTransitions === false && typeof document !== "undefined") {
    checkSupport();
  }

  // If already transitioning, queue or skip
  if (isTransitioning) {
    // For rapid navigation, just execute callback without animation
    return callback();
  }

  isTransitioning = true;

  try {
    if (useViewTransitions) {
      // Use View Transitions API
      const transition = document.startViewTransition(async () => {
        await callback();
      });
      await transition.finished;
    } else {
      // CSS fallback
      await cssFallbackTransition(callback, fallback, direction);
    }
  } finally {
    isTransitioning = false;
    // Notify listeners
    for (const cb of transitionCallbacks) {
      try {
        cb();
      } catch (e) {
        console.error("Transition callback error:", e);
      }
    }
  }
}

/**
 * CSS fallback transition
 */
function cssFallbackTransition(callback, type, direction) {
  return new Promise((resolve) => {
    const root = document.getElementById("content") || document.body;
    const oldContent = root.cloneNode(true);

    // Determine animation classes based on direction and RTL
    const isRTL = document.dir === "rtl";
    const forward = direction === "forward";

    let enterClass, exitClass;

    switch (type) {
      case "fade":
        enterClass = "fade entering";
        exitClass = "fade exiting";
        break;
      case "slide":
      default:
        if ((forward && !isRTL) || (!forward && isRTL)) {
          enterClass = "slide entering";
          exitClass = "slide exiting";
        } else {
          enterClass = "slide entering rtl";
          exitClass = "slide exiting rtl";
        }
        break;
    }

    // Apply exit animation to current content
    root.classList.add(exitClass);

    // Wait for exit animation
    setTimeout(() => {
      // Perform DOM update
      callback();

      // Apply enter animation to new content
      root.classList.remove(exitClass);
      root.classList.add(enterClass);

      // Force reflow
      root.offsetHeight;

      // Activate enter animation
      requestAnimationFrame(() => {
        root.classList.add("active");
      });

      // Wait for enter animation
      setTimeout(() => {
        root.classList.remove(enterClass, "active");
        resolve();
      }, 250); // Match CSS transition duration
    }, 150); // Exit animation duration
  });
}

/**
 * Subscribe to transition completion
 */
export function onTransitionEnd(callback) {
  transitionCallbacks.add(callback);
  return () => transitionCallbacks.delete(callback);
}

/**
 * Check if currently transitioning
 */
export function isTransitionActive() {
  return isTransitioning;
}

/**
 * Set transition preference (for testing or user preference)
 */
export function setUseViewTransitions(value) {
  useViewTransitions = value;
}

/**
 * Get current transition mode
 */
export function getTransitionMode() {
  return useViewTransitions ? "view-transitions" : "css-fallback";
}

/**
 * Navigate with transition
 * Wrapper for router navigation with transition
 */
export async function navigateWithTransition(navigateFn, options = {}) {
  return transition(() => navigateFn(), options);
}

// Initialize support check
if (typeof document !== "undefined") {
  checkSupport();

  // Listen for reduced motion changes
  const mediaQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  mediaQuery.addEventListener("change", (e) => {
    if (e.matches) {
      useViewTransitions = false;
    } else {
      checkSupport();
    }
  });
}

// Export transitions object for consumers expecting `transitions.transition()`
export const transitions = {
  transition,
  onTransitionEnd,
  isTransitionActive,
  setUseViewTransitions,
  getTransitionMode,
  navigateWithTransition,
};

// Export for global access
window.__BOOKZMA_TRANSITIONS__ = {
  transition,
  navigateWithTransition,
  onTransitionEnd,
  isTransitionActive,
  getTransitionMode,
};