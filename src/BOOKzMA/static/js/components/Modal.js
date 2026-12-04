/**
 * Modal Component
 * Accessible modal dialog with focus trapping
 */

let activeModal = null;
const modalStack = [];

/**
 * Create and show modal
 */
export function showModal(options = {}) {
  const {
    title = "",
    content = "",
    size = "md", // sm, md, lg, xl, full
    closeOnOverlay = true,
    closeOnEscape = true,
    showClose = true,
    footer = null,
    className = "",
    onClose,
    onOpen,
    trapFocus = true,
  } = options;

  // Create modal elements
  const overlay = document.createElement("div");
  overlay.className = "modal-overlay";
  overlay.setAttribute("role", "dialog");
  overlay.setAttribute("aria-modal", "true");
  overlay.setAttribute("aria-labelledby", "modal-title");

  const modal = document.createElement("div");
  modal.className = `modal modal--${size} ${className}`.trim();

  let closeHtml = "";
  if (showClose) {
    closeHtml = `
      <button type="button" class="modal__close" aria-label="بستن">
        <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6L6 18M6 6l12 12"/></svg>
      </button>
    `;
  }

  let footerHtml = "";
  if (footer) {
    if (typeof footer === "string") {
      footerHtml = `<div class="modal__footer">${footer}</div>`;
    } else if (Array.isArray(footer)) {
      footerHtml = `<div class="modal__footer">${footer.map((btn) => btn.outerHTML).join("")}</div>`;
    }
  }

  modal.innerHTML = `
    <div class="modal__header">
      <h2 id="modal-title" class="modal__title">${escapeHtml(title)}</h2>
      ${closeHtml}
    </div>
    <div class="modal__content">${content}</div>
    ${footerHtml}
  `;

  overlay.appendChild(modal);
  document.body.appendChild(overlay);

  // Focus management
  let lastFocusedElement = null;
  const focusableElements = modal.querySelectorAll(
    'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
  );
  const firstFocusable = focusableElements[0];
  const lastFocusable = focusableElements[focusableElements.length - 1];

  function trapFocusHandler(e) {
    if (!trapFocus || e.key !== "Tab") return;

    if (e.shiftKey) {
      if (document.activeElement === firstFocusable) {
        e.preventDefault();
        lastFocusable?.focus();
      }
    } else {
      if (document.activeElement === lastFocusable) {
        e.preventDefault();
        firstFocusable?.focus();
      }
    }
  }

  function escapeHandler(e) {
    if (closeOnEscape && e.key === "Escape") {
      hideModal(overlay);
    }
  }

  function overlayClickHandler(e) {
    if (closeOnOverlay && e.target === overlay) {
      hideModal(overlay);
    }
  }

  // Event listeners
  if (showClose) {
    modal.querySelector(".modal__close").addEventListener("click", () => hideModal(overlay));
  }

  if (closeOnOverlay) {
    overlay.addEventListener("click", overlayClickHandler);
  }

  if (closeOnEscape) {
    document.addEventListener("keydown", escapeHandler);
  }

  if (trapFocus) {
    document.addEventListener("keydown", trapFocusHandler);
  }

  // Store modal state
  const modalState = {
    overlay,
    modal,
    lastFocusedElement: document.activeElement,
    handlers: { trapFocusHandler, escapeHandler, overlayClickHandler },
    onClose,
  };

  modalStack.push(modalState);
  activeModal = modalState;

  // Animate in
  requestAnimationFrame(() => {
    overlay.classList.add("modal-overlay--show");
    modal.classList.add("modal--show");
  });

  // Focus first element
  setTimeout(() => {
    firstFocusable?.focus();
  }, 100);

  // Call onOpen callback
  if (onOpen) onOpen(modal);

  // Return API
  return {
    close: () => hideModal(overlay),
    element: modal,
    overlay,
    updateContent: (newContent) => {
      modal.querySelector(".modal__content").innerHTML = newContent;
    },
    updateTitle: (newTitle) => {
      modal.querySelector(".modal__title").textContent = newTitle;
    },
  };
}

/**
 * Hide modal
 */
export function hideModal(overlay) {
  const index = modalStack.findIndex((m) => m.overlay === overlay);
  if (index === -1) return;

  const modalState = modalStack[index];
  const { overlay: modalOverlay, modal, handlers, onClose } = modalState;

  // Remove event listeners
  document.removeEventListener("keydown", handlers.escapeHandler);
  document.removeEventListener("keydown", handlers.trapFocusHandler);
  modalOverlay.removeEventListener("click", handlers.overlayClickHandler);

  // Animate out
  modalOverlay.classList.remove("modal-overlay--show");
  modal.classList.remove("modal--show");

  // Restore focus
  if (modalState.lastFocusedElement) {
    modalState.lastFocusedElement.focus();
  }

  // Clean up after animation
  setTimeout(() => {
    if (modalOverlay.parentNode) {
      modalOverlay.remove();
    }
    modalStack.splice(index, 1);
    activeModal = modalStack[modalStack.length - 1] || null;

    if (onClose) onClose();
  }, 200);
}

/**
 * Hide all modals
 */
export function hideAllModals() {
  for (const modalState of [...modalStack]) {
    hideModal(modalState.overlay);
  }
}

/**
 * Get active modal
 */
export function getActiveModal() {
  return activeModal;
}

/**
 * Confirm dialog
 */
export function confirm(options = {}) {
  const {
    title = "تأیید",
    message = "آیا مطمئن هستی؟",
    confirmLabel = "تأیید",
    cancelLabel = "انصراف",
    confirmVariant = "danger", // danger, primary, secondary
    onConfirm,
    onCancel,
  } = options;

  return new Promise((resolve) => {
    const cancelBtn = document.createElement("button");
    cancelBtn.type = "button";
    cancelBtn.className = "btn btn--secondary";
    cancelBtn.textContent = cancelLabel;
    cancelBtn.addEventListener("click", () => {
      modalApi.close();
      resolve(false);
      if (onCancel) onCancel();
    });

    const confirmBtn = document.createElement("button");
    confirmBtn.type = "button";
    confirmBtn.className = `btn btn--${confirmVariant}`;
    confirmBtn.textContent = confirmLabel;
    confirmBtn.addEventListener("click", () => {
      modalApi.close();
      resolve(true);
      if (onConfirm) onConfirm();
    });

    const modalApi = showModal({
      title,
      content: `<p class="modal__message">${escapeHtml(message)}</p>`,
      footer: [cancelBtn, confirmBtn],
      onClose: () => resolve(false),
    });
  });
}

/**
 * Alert dialog
 */
export function alert(options = {}) {
  const { title = "اطلاع", message = "", confirmLabel = "باشه", onConfirm } = options;

  return new Promise((resolve) => {
    const confirmBtn = document.createElement("button");
    confirmBtn.type = "button";
    confirmBtn.className = "btn btn--primary";
    confirmBtn.textContent = confirmLabel;
    confirmBtn.addEventListener("click", () => {
      modalApi.close();
      resolve(true);
      if (onConfirm) onConfirm();
    });

    const modalApi = showModal({
      title,
      content: `<p class="modal__message">${escapeHtml(message)}</p>`,
      footer: [confirmBtn],
      onClose: () => resolve(false),
    });
  });
}

/**
 * Prompt dialog
 */
export function prompt(options = {}) {
  const {
    title = "ورودی",
    message = "",
    placeholder = "",
    defaultValue = "",
    confirmLabel = "تأیید",
    cancelLabel = "انصراف",
    inputType = "text",
    onConfirm,
  } = options;

  return new Promise((resolve) => {
    const input = document.createElement("input");
    input.type = inputType;
    input.className = "input";
    input.placeholder = placeholder;
    input.value = defaultValue;

    const cancelBtn = document.createElement("button");
    cancelBtn.type = "button";
    cancelBtn.className = "btn btn--secondary";
    cancelBtn.textContent = cancelLabel;
    cancelBtn.addEventListener("click", () => {
      modalApi.close();
      resolve(null);
    });

    const confirmBtn = document.createElement("button");
    confirmBtn.type = "button";
    confirmBtn.className = "btn btn--primary";
    confirmBtn.textContent = confirmLabel;
    confirmBtn.addEventListener("click", () => {
      modalApi.close();
      resolve(input.value);
      if (onConfirm) onConfirm(input.value);
    });

    const modalApi = showModal({
      title,
      content: `<p class="modal__message">${escapeHtml(message)}</p>`,
      footer: [cancelBtn, confirmBtn],
      onOpen: (modal) => {
        modal.querySelector(".modal__content").appendChild(input);
        input.focus();
        input.select();
      },
      onClose: () => resolve(null),
    });
  });
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

// Export for global access
window.__BOOKZMA_MODAL__ = {
  show: showModal,
  hide: hideModal,
  hideAll: hideAllModals,
  confirm,
  alert,
  prompt,
  getActive: getActiveModal,
};