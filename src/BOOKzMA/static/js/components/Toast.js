/**
 * Toast Component
 * Toast notifications with ARIA live region support
 */

let toastContainer = null;
let toastTimer = null;
const toasts = [];

/**
 * Initialize toast container
 */
function initContainer() {
  if (toastContainer) return toastContainer;

  toastContainer = document.createElement("div");
  toastContainer.id = "toast-container";
  toastContainer.className = "toast-container";
  toastContainer.setAttribute("role", "region");
  toastContainer.setAttribute("aria-live", "polite");
  toastContainer.setAttribute("aria-label", "اعلان‌ها");
  document.body.appendChild(toastContainer);

  return toastContainer;
}

/**
 * Show toast notification
 */
export function showToast(message, options = {}) {
  const {
    type = "info", // info, success, error, warning
    duration = 3000,
    action = null, // { label, onClick }
    persistent = false,
    id = null,
  } = options;

  initContainer();

  const toast = document.createElement("div");
  toast.className = `toast toast--${type}`;
  toast.setAttribute("role", "alert");
  toast.setAttribute("aria-live", "assertive");
  if (id) toast.dataset.id = id;

  const icons = {
    info: '<path d="M12 16v-4M12 8h.01"/>',
    success: '<path d="M5 13l4 4L19 7"/>',
    error: '<path d="M18 6L6 18M6 6l12 12"/>',
    warning: '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><path d="M12 9v4M12 17h.01"/>',
  };

  let actionHtml = "";
  if (action) {
    actionHtml = `
      <button type="button" class="toast__action" data-toast-action>
        ${action.label}
      </button>
    `;
  }

  toast.innerHTML = `
    <div class="toast__icon" aria-hidden="true">
      <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        ${icons[type] || icons.info}
      </svg>
    </div>
    <div class="toast__message">${escapeHtml(message)}</div>
    <div class="toast__actions">${actionHtml}</div>
    <button type="button" class="toast__close" aria-label="بستن">
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6L6 18M6 6l12 12"/></svg>
    </button>
  `;

  // Add to container
  toastContainer.appendChild(toast);
  toasts.push(toast);

  // Animate in
  requestAnimationFrame(() => {
    toast.classList.add("toast--show");
  });

  // Handle action click
  if (action) {
    const actionBtn = toast.querySelector("[data-toast-action]");
    actionBtn.addEventListener("click", () => {
      action.onClick();
      hideToast(toast);
    });
  }

  // Handle close button
  const closeBtn = toast.querySelector(".toast__close");
  closeBtn.addEventListener("click", () => hideToast(toast));

  // Auto hide
  if (!persistent && duration > 0) {
    toastTimer = setTimeout(() => hideToast(toast), duration);
  }

  // Haptic feedback
  if (window.__BOOKZMA_HAPTICS__) {
    if (type === "error") {
      window.__BOOKZMA_HAPTICS__.error();
    } else if (type === "success") {
      window.__BOOKZMA_HAPTICS__.success();
    } else {
      window.__BOOKZMA_HAPTICS__.tap();
    }
  }

  return toast;
}

/**
 * Hide specific toast
 */
export function hideToast(toast) {
  if (!toast || !toast.parentNode) return;

  toast.classList.remove("toast--show");
  toast.classList.add("toast--hide");

  toast.addEventListener(
    "transitionend",
    () => {
      if (toast.parentNode) {
        toast.remove();
      }
      const index = toasts.indexOf(toast);
      if (index > -1) toasts.splice(index, 1);
    },
    { once: true }
  );
}

/**
 * Hide all toasts
 */
export function hideAllToasts() {
  for (const toast of [...toasts]) {
    hideToast(toast);
  }
}

/**
 * Convenience methods
 */
export const toast = {
  info: (message, options) => showToast(message, { ...options, type: "info" }),
  success: (message, options) => showToast(message, { ...options, type: "success" }),
  error: (message, options) => showToast(message, { ...options, type: "error" }),
  warning: (message, options) => showToast(message, { ...options, type: "warning" }),
  show: showToast,
  hide: hideToast,
  hideAll: hideAllToasts,
};

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

// Export for global access
window.__BOOKZMA_TOAST__ = toast;