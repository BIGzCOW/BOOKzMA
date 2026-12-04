/**
 * StatCard Component
 * Reusable stat display card
 */

import { faNum } from "../utils.js";

export function createStatCard(value, label, options = {}) {
  const { tone = "", className = "", icon: iconName = null, trend = null } = options;

  const card = document.createElement("div");
  card.className = `stat ${tone} ${className}`.trim();

  let iconHtml = "";
  if (iconName) {
    const icons = {
      book: '<path d="M5 4h11a2 2 0 0 1 2 2v14H7a2 2 0 0 1-2-2z"/><path d="M7 4v16"/>',
      flame: '<path d="M12 3c1 3 3 4 3 7a3 3 0 0 1-6 0c0-1 .4-2 1-2.5C9 10 8 12 8 14a4 4 0 0 0 8 0c0-4-2-6-4-11z"/>',
      check: '<path d="M5 13l4 4L19 7"/>',
      clock: '<circle cx="12" cy="12" r="8"/><path d="M12 8v4l3 2"/>',
      trophy: '<path d="M8 4h8v3a4 4 0 0 1-8 0z"/><path d="M8 5H5v2a3 3 0 0 0 3 3M16 5h3v2a3 3 0 0 1-3 3M10 14h4M9 20h6M12 14v3"/>',
      users: '<circle cx="9" cy="8" r="3"/><path d="M3 19a6 6 0 0 1 12 0"/><path d="M16 6a3 3 0 0 1 0 6M17 19a6 6 0 0 0-2-4.5"/>',
      grid: '<rect x="4" y="4" width="7" height="7" rx="2"/><rect x="13" y="4" width="7" height="7" rx="2"/><rect x="4" y="13" width="7" height="7" rx="2"/><rect x="13" y="13" width="7" height="7" rx="2"/>',
      snow: '<path d="M12 3v18M4.5 7.5l15 9M19.5 7.5l-15 9"/>',
      target: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/>',
    };
    iconHtml = `<div class="stat__icon"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${icons[iconName] || ""}</svg></div>`;
  }

  let trendHtml = "";
  if (trend !== null) {
    const isPositive = trend > 0;
    trendHtml = `
      <div class="stat__trend ${isPositive ? "positive" : "negative"}">
        <svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
          <path d="M5 12l5-5 5 5M12 19V5"/>
        </svg>
        <span>${faNum(Math.abs(trend))}%</span>
      </div>
    `;
  }

  card.innerHTML = `
    ${iconHtml}
    <div class="stat__value">${faNum(value)}</div>
    <div class="stat__label">${label}</div>
    ${trendHtml}
  `;

  return card;
}

/**
 * Create stat grid with multiple cards
 */
export function createStatGrid(stats, columns = 4) {
  const grid = document.createElement("div");
  grid.className = "stat-grid";
  grid.style.gridTemplateColumns = `repeat(${columns}, 1fr)`;

  for (const stat of stats) {
    grid.appendChild(createStatCard(stat.value, stat.label, stat));
  }

  return grid;
}