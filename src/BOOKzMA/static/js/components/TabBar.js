/**
 * TabBar Component
 * Bottom navigation tab bar
 */

export function createTabBar(tabs, options = {}) {
  const { activeTab = null, onChange, className = "", showLabels = true } = options;

  const tabBar = document.createElement("nav");
  tabBar.className = `tabbar ${className}`.trim();
  tabBar.setAttribute("role", "tablist");
  tabBar.setAttribute("aria-label", "ناوبری اصلی");

  const tabElements = {};

  for (const tab of tabs) {
    const { id, label, icon, badge = null } = tab;

    const button = document.createElement("button");
    button.type = "button";
    button.className = `tab ${id === activeTab ? "tab--active" : ""}`;
    button.setAttribute("role", "tab");
    button.setAttribute("aria-selected", id === activeTab ? "true" : "false");
    button.setAttribute("aria-controls", `panel-${id}`);
    button.id = `tab-${id}`;
    button.dataset.tab = id;

    const icons = {
      home: '<path d="M4 11l8-7 8 7"/><path d="M6 10v9h12v-9"/>',
      library: '<path d="M5 4h11a2 2 0 0 1 2 2v14H7a2 2 0 0 1-2-2z"/><path d="M7 4v16"/>',
      search: '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-3.2-3.2"/>',
      insights: '<path d="M4 19V9"/><path d="M10 19V5"/><path d="M16 19v-7"/><path d="M22 19H2"/>',
      profile: '<circle cx="12" cy="8" r="3.4"/><path d="M5.5 20a6.5 6.5 0 0 1 13 0"/>',
      book: '<path d="M5 4h11a2 2 0 0 1 2 2v14H7a2 2 0 0 1-2-2z"/><path d="M7 4v16"/>',
      chart: '<path d="M4 19V9"/><path d="M10 19V5"/><path d="M16 19v-7"/><path d="M22 19H2"/>',
      user: '<circle cx="12" cy="8" r="3.4"/><path d="M5.5 20a6.5 6.5 0 0 1 13 0"/>',
    };

    let badgeHtml = "";
    if (badge !== null && badge !== undefined && badge !== "") {
      badgeHtml = `<span class="tab__badge" aria-label="${badge} اعلان">${badge > 9 ? "9+" : badge}</span>`;
    }

    button.innerHTML = `
      <span class="tab__icon" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
          ${icons[icon] || ""}
        </svg>
      </span>
      ${showLabels ? `<span class="tab__label">${escapeHtml(label)}</span>` : ""}
      ${badgeHtml}
    `;

    button.addEventListener("click", () => {
      setActiveTab(tabBar, id);
      if (onChange) onChange(id, tab);
      if (window.__BOOKZMA_HAPTICS__) {
        window.__BOOKZMA_HAPTICS__.tabSwitch();
      }
    });

    tabElements[id] = button;
    tabBar.appendChild(button);
  }

  function setActiveTab(tabBarEl, tabId) {
    for (const [id, btn] of Object.entries(tabElements)) {
      const isActive = id === tabId;
      btn.classList.toggle("tab--active", isActive);
      btn.setAttribute("aria-selected", isActive);
    }
  }

  tabBar.setActiveTab = setActiveTab.bind(null, tabBar);
  tabBar.getActiveTab = () => activeTab;

  return tabBar;
}

/**
 * Create top tab bar (for sub-navigation within screens)
 */
export function createTopTabBar(tabs, options = {}) {
  const { activeTab = null, onChange, className = "", variant = "segmented" } = options;

  const tabBar = document.createElement("div");
  tabBar.className = `top-tabbar top-tabbar--${variant} ${className}`.trim();
  tabBar.setAttribute("role", "tablist");

  const tabElements = {};

  for (const tab of tabs) {
    const { id, label, icon, count = null } = tab;

    const button = document.createElement("button");
    button.type = "button";
    button.className = `top-tab ${id === activeTab ? "top-tab--active" : ""}`;
    button.setAttribute("role", "tab");
    button.setAttribute("aria-selected", id === activeTab ? "true" : "false");
    button.dataset.tab = id;

    let countHtml = "";
    if (count !== null && count !== undefined) {
      countHtml = `<span class="top-tab__count" aria-label="${count} مورد">${count > 99 ? "99+" : count}</span>`;
    }

    let iconHtml = "";
    if (icon) {
      const icons = {
        catalog: '<path d="M5 4h11a2 2 0 0 1 2 2v14H7a2 2 0 0 1-2-2z"/><path d="M7 4v16"/>',
        library: '<path d="M5 4h11a2 2 0 0 1 2 2v14H7a2 2 0 0 1-2-2z"/><path d="M7 4v16"/>',
        all: '<rect x="4" y="4" width="7" height="7" rx="2"/><rect x="13" y="4" width="7" height="7" rx="2"/><rect x="4" y="13" width="7" height="7" rx="2"/><rect x="13" y="13" width="7" height="7" rx="2"/>',
        reading: '<path d="M12 3c1 3 3 4 3 7a3 3 0 0 1-6 0c0-1 .4-2 1-2.5C9 10 8 12 8 14a4 4 0 0 0 8 0c0-4-2-6-4-11z"/>',
      };
      iconHtml = `<span class="top-tab__icon" aria-hidden="true"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${icons[icon] || ""}</svg></span>`;
    }

    button.innerHTML = `
      ${iconHtml}
      <span class="top-tab__label">${escapeHtml(label)}</span>
      ${countHtml}
    `;

    button.addEventListener("click", () => {
      setActiveTopTab(tabBar, id);
      if (onChange) onChange(id, tab);
      if (window.__BOOKZMA_HAPTICS__) {
        window.__BOOKZMA_HAPTICS__.tabSwitch();
      }
    });

    tabElements[id] = button;
    tabBar.appendChild(button);
  }

  function setActiveTopTab(tabBarEl, tabId) {
    for (const [id, btn] of Object.entries(tabElements)) {
      const isActive = id === tabId;
      btn.classList.toggle("top-tab--active", isActive);
      btn.setAttribute("aria-selected", isActive);
    }
  }

  tabBar.setActiveTab = setActiveTopTab.bind(null, tabBar);
  tabBar.getActiveTab = () => activeTab;

  return tabBar;
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

// Export for global access
window.__BOOKZMA_TABBAR__ = {
  create: createTabBar,
  createTop: createTopTabBar,
};