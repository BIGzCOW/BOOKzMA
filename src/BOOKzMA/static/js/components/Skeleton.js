/**
 * Skeleton Component
 * Loading placeholders matching final layout
 */

export function createSkeleton(options = {}) {
  const { variant = "text", width = "100%", height = null, className = "", count = 1 } = options;

  const container = document.createElement("div");
  container.className = `skeleton-container ${className}`.trim();

  const skeletons = [];
  for (let i = 0; i < count; i++) {
    const skel = document.createElement("div");
    skel.className = "skel";
    skel.style.width = width;
    if (height) skel.style.height = height;

    if (variant === "circle") {
      skel.style.borderRadius = "50%";
      skel.style.width = height || "40px";
      skel.style.height = height || "40px";
    } else if (variant === "rect") {
      skel.style.borderRadius = "var(--r-md)";
    }

    if (variant === "card") {
      skel.innerHTML = `
        <div class="skel" style="height: 120px; border-radius: var(--r-md);"></div>
        <div class="skel" style="height: 16px; width: 80%; margin-top: 12px;"></div>
        <div class="skel" style="height: 12px; width: 60%; margin-top: 8px;"></div>
      `;
    } else if (variant === "book-card") {
      skel.innerHTML = `
        <div class="skel" style="height: 160px; border-radius: var(--r-md);"></div>
        <div class="skel" style="height: 16px; width: 90%; margin-top: 10px;"></div>
        <div class="skel" style="height: 12px; width: 60%; margin-top: 6px;"></div>
        <div class="skel" style="height: 12px; width: 40%; margin-top: 4px;"></div>
      `;
    } else if (variant === "list-item") {
      skel.innerHTML = `
        <div class="skel" style="width: 48px; height: 48px; border-radius: 50%; flex-shrink: 0;"></div>
        <div style="flex: 1; min-width: 0;">
          <div class="skel" style="height: 16px; width: 70%;"></div>
          <div class="skel" style="height: 12px; width: 50%; margin-top: 6px;"></div>
        </div>
        <div class="skel" style="width: 48px; height: 48px; border-radius: 50%; flex-shrink: 0;"></div>
      `;
      skel.style.display = "flex";
      skel.style.alignItems = "center";
      skel.style.gap = "12px";
    } else if (variant === "stat") {
      skel.innerHTML = `
        <div class="skel" style="height: 24px; width: 50px; margin: 0 auto;"></div>
        <div class="skel" style="height: 10px; width: 60px; margin: 8px auto 0;"></div>
      `;
    } else if (variant === "hero") {
      skel.innerHTML = `
        <div class="skel" style="height: 14px; width: 100px;"></div>
        <div class="skel" style="height: 56px; width: 150px; margin: 8px 0;"></div>
        <div class="skel" style="height: 14px; width: 200px;"></div>
        <div style="display: flex; gap: 10px; margin-top: 16px;">
          <div class="skel" style="height: 48px; flex: 1; border-radius: var(--r-md);"></div>
          <div class="skel" style="height: 48px; flex: 1; border-radius: var(--r-md);"></div>
        </div>
      `;
    }

    container.appendChild(skel);
  }

  return container;
}

/**
 * Create skeleton for home screen
 */
export function createHomeSkeleton() {
  const container = document.createElement("div");
  container.className = "content";
  container.innerHTML = `
    <div class="skeleton hero-skeleton"></div>
    <div class="skeleton stat-grid-skeleton"></div>
    <div class="skeleton reading-carousel-skeleton"></div>
  `;
  return container;
}

/**
 * Create skeleton for library screen
 */
export function createLibrarySkeleton(count = 5) {
  const container = document.createElement("div");
  container.className = "content";
  container.innerHTML = `
    <div class="skeleton" style="height: 48px; width: 50%;"></div>
    ${Array(count)
      .fill(0)
      .map(() => `<div class="skeleton list-item-skeleton"></div>`)
      .join("")}
  `;
  return container;
}

/**
 * Create skeleton for search screen
 */
export function createSearchSkeleton() {
  const container = document.createElement("div");
  container.className = "content";
  container.innerHTML = `
    <div class="skeleton" style="height: 48px;"></div>
    <div class="skeleton" style="height: 48px;"></div>
    ${Array(3)
      .fill(0)
      .map(() => `<div class="skeleton list-item-skeleton"></div>`)
      .join("")}
  `;
  return container;
}

/**
 * Create skeleton for insights screen
 */
export function createInsightsSkeleton() {
  const container = document.createElement("div");
  container.className = "content";
  container.innerHTML = `
    <div class="skeleton" style="height: 48px; width: 60%;"></div>
    <div class="skeleton week-strip-skeleton"></div>
    <div class="skeleton stat-grid-skeleton" style="grid-template-columns: repeat(3, 1fr);"></div>
    <div class="skeleton" style="height: 48px;"></div>
  `;
  return container;
}

/**
 * Create skeleton for profile screen
 */
export function createProfileSkeleton() {
  const container = document.createElement("div");
  container.className = "content";
  container.innerHTML = `
    <div class="skeleton" style="display: flex; align-items: center; gap: 16px;">
      <div class="skel" style="width: 64px; height: 64px; border-radius: 50%;"></div>
      <div style="flex: 1;">
        <div class="skel" style="height: 22px; width: 120px;"></div>
        <div class="skel" style="height: 14px; width: 80px; margin-top: 4px;"></div>
      </div>
    </div>
    <div class="skeleton" style="height: 48px;"></div>
    ${Array(6)
      .fill(0)
      .map(() => `<div class="skeleton list-item-skeleton"></div>`)
      .join("")}
  `;
  return container;
}

/**
 * Create skeleton for book detail screen
 */
export function createBookDetailSkeleton() {
  const container = document.createElement("div");
  container.className = "content";
  container.innerHTML = `
    <div class="skeleton" style="display: flex; align-items: center; gap: 16px;">
      <div style="flex: 1;">
        <div class="skel" style="height: 24px; width: 60%;"></div>
        <div class="skel" style="height: 14px; width: 40%; margin-top: 4px;"></div>
      </div>
      <div class="skel" style="width: 88px; height: 88px; border-radius: 50%;"></div>
    </div>
    <div class="skeleton" style="height: 48px; margin-top: 8px;"></div>
    <div class="skeleton" style="height: 84px; margin-top: 16px;"></div>
    ${Array(3)
      .fill(0)
      .map(() => `<div class="skeleton" style="height: 48px; margin-top: 16px;"></div>`)
      .join("")}
  `;
  return container;
}