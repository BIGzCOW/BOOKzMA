/**
 * ProgressRing Component
 * Circular progress indicator with percentage
 */

import { faNum } from "../utils.js";

export function createProgressRing(percent, options = {}) {
  const {
    size = 56, // px
    strokeWidth = 6,
    showPercent = true,
    className = "",
    color = "var(--accent)",
    backgroundColor = "var(--line-2)",
    animate = true,
  } = options;

  const clampedPercent = Math.max(0, Math.min(100, percent));
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference * (1 - clampedPercent / 100);

  const ring = document.createElement("div");
  ring.className = `progress-ring ${className}`.trim();
  ring.style.cssText = `
    --ring-size: ${size}px;
    --ring-stroke: ${strokeWidth}px;
    --ring-color: ${color};
    --ring-bg: ${backgroundColor};
    --ring-radius: ${radius}px;
    --ring-circumference: ${circumference}px;
    --ring-offset: ${offset}px;
    width: ${size}px;
    height: ${size}px;
  `;

  ring.innerHTML = `
    <svg class="progress-ring__svg" width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">
      <circle
        class="progress-ring__bg"
        cx="${size / 2}"
        cy="${size / 2}"
        r="${radius}"
        stroke="var(--ring-bg)"
        stroke-width="var(--ring-stroke)"
        fill="none"
      />
      <circle
        class="progress-ring__progress"
        cx="${size / 2}"
        cy="${size / 2}"
        r="${radius}"
        stroke="var(--ring-color)"
        stroke-width="var(--ring-stroke)"
        stroke-linecap="round"
        fill="none"
        stroke-dasharray="var(--ring-circumference)"
        stroke-dashoffset="var(--ring-offset)"
        style="transition: stroke-dashoffset ${animate ? "0.5s" : "0s"} cubic-bezier(0.22, 1, 0.36, 1); transform: rotate(-90deg); transform-origin: center;"
      />
    </svg>
    ${showPercent ? `<span class="progress-ring__label">${faNum(clampedPercent)}%</span>` : ""}
  `;

  // Method to update progress
  ring.setProgress = (newPercent, animate = true) => {
    const clamped = Math.max(0, Math.min(100, newPercent));
    const newOffset = circumference * (1 - clamped / 100);
    const progressEl = ring.querySelector(".progress-ring__progress");
    const labelEl = ring.querySelector(".progress-ring__label");

    if (progressEl) {
      progressEl.style.transition = `stroke-dashoffset ${animate ? "0.5s" : "0s"} cubic-bezier(0.22, 1, 0.36, 1)`;
      progressEl.style.strokeDashoffset = newOffset;
    }
    if (labelEl) {
      labelEl.textContent = faNum(clamped) + "%";
    }
  };

  return ring;
}

/**
 * Create streak ring (large version for home screen)
 */
export function createStreakRing(streak, options = {}) {
  return createProgressRing(streak > 0 ? Math.min(100, streak * 10) : 0, {
    size: 92,
    strokeWidth: 8,
    showPercent: false,
    className: "streak-ring",
    ...options,
  });
}

/**
 * Create reading progress ring for book cards
 */
export function createReadingProgressRing(percent, options = {}) {
  return createProgressRing(percent, {
    size: 48,
    strokeWidth: 4,
    showPercent: true,
    className: "reading-progress-ring",
    ...options,
  });
}