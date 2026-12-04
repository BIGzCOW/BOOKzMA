/**
 * Chip Component
 * Small interactive labels for filters, tags, badges
 */

export function createChip(label, options = {}) {
  const {
    variant = "default", // default, accent, success, warning, destructive
    size = "md", // sm, md, lg
    icon = null,
    removable = false,
    onRemove,
    onClick,
    className = "",
    selected = false,
    disabled = false,
  } = options;

  const chip = document.createElement("button");
  chip.type = "button";
  chip.className = `chip chip--${variant} chip--${size} ${selected ? "chip--selected" : ""} ${disabled ? "chip--disabled" : ""} ${className}`.trim();
  chip.disabled = disabled;

  let iconHtml = "";
  if (icon) {
    const icons = {
      filter: '<path d="M9 3L5 7v10M15 3l4 4v10"/>',
      check: '<path d="M5 13l4 4L19 7"/>',
      x: '<path d="M18 6L6 18M6 6l12 12"/>',
      book: '<path d="M5 4h11a2 2 0 0 1 2 2v14H7a2 2 0 0 1-2-2z"/><path d="M7 4v16"/>',
      trophy: '<path d="M8 4h8v3a4 4 0 0 1-8 0z"/><path d="M8 5H5v2a3 3 0 0 0 3 3M16 5h3v2a3 3 0 0 1-3 3M10 14h4M9 20h6M12 14v3"/>',
      clock: '<circle cx="12" cy="12" r="8"/><path d="M12 8v4l3 2"/>',
    };
    iconHtml = `<span class="chip__icon"><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${icons[icon] || ""}</svg></span>`;
  }

  let removeHtml = "";
  if (removable && !disabled) {
    removeHtml = `
      <button type="button" class="chip__remove" aria-label="حذف">
        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6L6 18M6 6l12 12"/></svg>
      </button>
    `;
  }

  chip.innerHTML = `
    ${iconHtml}
    <span class="chip__label">${label}</span>
    ${removeHtml}
  `;

  if (onClick && !disabled) {
    chip.addEventListener("click", (e) => {
      if (!e.target.closest(".chip__remove")) {
        onClick(chip);
      }
    });
  }

  if (onRemove) {
    const removeBtn = chip.querySelector(".chip__remove");
    if (removeBtn) {
      removeBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        onRemove(chip);
      });
    }
  }

  // Haptic feedback on interaction
  chip.addEventListener("click", () => {
    if (window.__BOOKZMA_HAPTICS__) {
      window.__BOOKZMA_HAPTICS__.tap();
    }
  });

  return chip;
}

/**
 * Create filter chips group
 */
export function createFilterChips(filters, options = {}) {
  const { onChange, multiple = false, className = "" } = options;

  const container = document.createElement("div");
  container.className = `filter-chips ${className}`.trim();
  container.setAttribute("role", "group");
  container.setAttribute("aria-label", "فیلترها");

  const chips = {};

  for (const filter of filters) {
    const chip = createChip(filter.label, {
      variant: filter.variant || "default",
      selected: filter.selected,
      onClick: (chipEl) => {
        const newSelected = !filter.selected;

        if (!multiple) {
          // Deselect all others
          Object.values(chips).forEach((c) => {
            if (c !== chipEl) {
              c.classList.remove("chip--selected");
              c.dataset.selected = "false";
            }
          });
        }

        filter.selected = newSelected;
        chipEl.classList.toggle("chip--selected", newSelected);
        chipEl.dataset.selected = newSelected;

        if (onChange) {
          const selectedFilters = filters.filter((f) => f.selected).map((f) => f.value);
          onChange(selectedFilters, filter);
        }
      },
    });
    chip.dataset.value = filter.value;
    chips[filter.value] = chip;
    container.appendChild(chip);
  }

  container.getSelected = () => filters.filter((f) => f.selected).map((f) => f.value);
  container.setSelected = (values) => {
    for (const filter of filters) {
      const chip = chips[filter.value];
      const selected = values.includes(filter.value);
      filter.selected = selected;
      chip.classList.toggle("chip--selected", selected);
      chip.dataset.selected = selected;
    }
  };

  return container;
}

/**
 * Create badge chip (for achievements, etc.)
 */
export function createBadgeChip(label, options = {}) {
  return createChip(label, {
    variant: options.variant || "accent",
    size: "sm",
    icon: options.icon,
    className: "badge-chip",
    ...options,
  });
}