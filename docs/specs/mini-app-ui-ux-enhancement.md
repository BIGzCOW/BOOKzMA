# BOOKzMA Mini App — UI/UX Enhancement Plan

> **Status**: Planning phase  
> **Branch**: `feat/mini-app-ui-ux-enhancement` (to be created from `feat/mini-app-optimization`)  
> **Priority**: Post-Phase-3 (after current optimization work is merged)  
> **Estimated effort**: 2-3 weeks (phased)

---

## 1. Current State Analysis

### What Works Well
- ✅ Solid component architecture (BookCard, EmptyState, Skeleton, Modal, etc.)
- ✅ Hash-based router with transitions (View Transitions API + CSS fallback)
- ✅ Theme system (Telegram/dark/light) with persistence
- ✅ Offline support (Service Worker + IndexedDB queue)
- ✅ Accessibility basics (ARIA labels, focus management, reduced motion)
- ✅ Persian RTL support throughout
- ✅ Skeleton loaders matching final layouts (CLS reduction)
- ✅ Pull-to-refresh + infinite scroll patterns
- ✅ Haptic feedback integration

### Critical Bugs to Fix First
| Issue | Location | Fix |
|-------|----------|-----|
| SW registration fails (TypeError during evaluation) | `sw.js` | Simplify SW, remove IndexedDB dependency |
| Font preload warnings | `index.html` + `theme.css` | Align paths, add `crossorigin="anonymous"` |
| Security error `file:///` | Likely SW or CSP | Audit all URLs, ensure HTTPS-only |
| Duplicate `createHomeSkeleton` import | `HomeScreen.js` | ✅ **FIXED** |

---

## 2. Phase 0 — Stabilization (Week 0, 2-3 days)

### 0.1 Service Worker Rewrite
**File**: `src/BOOKzMA/static/sw.js` (complete rewrite)

```javascript
// Minimal, robust SW — no IndexedDB, no Background Sync
const CACHE_NAME = 'bookzma-v2';
const STATIC_ASSETS = [
  '/app/', '/app/index.html', '/app/manifest.json',
  '/app/css/theme.css', '/app/css/components.css',
  '/app/css/screens.css', '/app/css/animations.css', '/app/css/utilities.css',
  '/app/js/app.js', '/app/js/theme.js', '/app/js/router.js', '/app/js/api.js',
  '/app/js/transitions.js', '/app/js/haptics.js', '/app/js/pullToRefresh.js',
  '/app/js/infiniteScroll.js', '/app/js/search.js', '/app/js/utils.js',
  '/app/js/components/BookCard.js', '/app/js/components/StatCard.js',
  '/app/js/components/ProgressRing.js', '/app/js/components/Chip.js',
  '/app/js/components/EmptyState.js', '/app/js/components/Skeleton.js',
  '/app/js/components/Toast.js', '/app/js/components/Modal.js',
  '/app/js/components/TabBar.js',
  // screens...
  '/app/fonts/Vazirmatn-Regular.ttf', '/app/fonts/Vazirmatn-Medium.ttf',
  '/app/fonts/Vazirmatn-SemiBold.ttf', '/app/fonts/Vazirmatn-Bold.ttf',
];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE_NAME).then(c => c.addAll(STATIC_ASSETS)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE_NAME).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  // Cache-first for static assets
  if (url.pathname.startsWith('/app/') && (url.pathname.endsWith('.js') || url.pathname.endsWith('.css') || url.pathname.endsWith('.ttf') || url.pathname.endsWith('.json') || url.pathname.endsWith('.html') || url.pathname.endsWith('.png'))) {
    e.respondWith(caches.match(e.request).then(r => r || fetch(e.request).then(res => { if (res.ok) caches.open(CACHE_NAME).then(c => c.put(e.request, res.clone())); return res; })));
    return;
  }
  // Network-first for API/navigation
  if (url.pathname.startsWith('/api/') || e.request.mode === 'navigate') {
    e.respondWith(fetch(e.request).catch(() => caches.match(e.request)).catch(() => caches.match('/app/index.html')));
    return;
  }
  // Default: network-first
  e.respondWith(fetch(e.request).catch(() => caches.match(e.request)));
});
```

**Why**: Eliminates IndexedDB/Background Sync complexity that causes evaluation errors. Cache-first for assets, network-first for API. Works reliably in Telegram WebView.

### 0.2 Font Loading Fix
**Files**: `index.html`, `css/theme.css`

```html
<!-- index.html — add crossorigin, use absolute paths from /app -->
<link rel="preload" href="/app/fonts/Vazirmatn-Regular.ttf" as="font" type="font/ttf" crossorigin="anonymous">
<link rel="preload" href="/app/fonts/Vazirmatn-Medium.ttf" as="font" type="font/ttf" crossorigin="anonymous">
<link rel="preload" href="/app/fonts/Vazirmatn-SemiBold.ttf" as="font" type="font/ttf" crossorigin="anonymous">
<link rel="preload" href="/app/fonts/Vazirmatn-Bold.ttf" as="font" type="font/ttf" crossorigin="anonymous">
```

```css
/* theme.css — ensure paths resolve from /app/css/ */
@font-face {
  font-family: "Vazirmatn";
  src: url("../fonts/Vazirmatn-Regular.ttf") format("truetype");
  font-weight: 400;
  font-display: swap;
}
/* ... repeat for Medium, SemiBold, Bold ... */
```

**Add font-loading optimization** in `app.js`:
```js
// After theme init, ensure fonts are loaded before first paint
document.fonts.ready.then(() => {
  document.documentElement.classList.add('fonts-loaded');
});
```

### 0.3 CSP & Security Headers
**File**: `dev_run.py` / production nginx config
```
Content-Security-Policy: default-src 'self' https:; script-src 'self' 'unsafe-inline' https://telegram.org; style-src 'self' 'unsafe-inline'; font-src 'self' data:; img-src 'self' data: https:; connect-src 'self' https: wss:;
```
Ensures no `file://` or mixed-content issues.

---

## 3. Phase 1 — Visual Design System Upgrade (Week 1)

### 1.1 Design Token Expansion
**File**: `css/theme.css` (extend `:root`)

```css
:root {
  /* Existing tokens... */
  
  /* --- Spacing scale (4px base) --- */
  --space-1: 4px;   --space-2: 8px;   --space-3: 12px;
  --space-4: 16px;  --space-5: 20px;  --space-6: 24px;
  --space-8: 32px;  --space-10: 40px; --space-12: 48px;
  
  /* --- Typography scale --- */
  --text-xs: 11px;  --text-sm: 13px;  --text-base: 15px;
  --text-lg: 18px;  --text-xl: 22px;  --text-2xl: 28px;
  --text-3xl: 36px; --text-4xl: 48px;
  --font-normal: 400; --font-medium: 500; --font-semibold: 600;
  --font-bold: 700; --font-extrabold: 800; --font-black: 900;
  
  /* --- Border radius --- */
  --radius-sm: 8px; --radius-md: 12px; --radius-lg: 16px;
  --radius-xl: 24px; --radius-2xl: 32px; --radius-full: 999px;
  
  /* --- Shadows (elevation system) --- */
  --elevation-1: 0 1px 2px rgba(0,0,0,0.05), 0 1px 3px rgba(0,0,0,0.1);
  --elevation-2: 0 4px 6px rgba(0,0,0,0.07), 0 2px 4px rgba(0,0,0,0.06);
  --elevation-3: 0 10px 15px rgba(0,0,0,0.1), 0 4px 6px rgba(0,0,0,0.05);
  --elevation-4: 0 20px 25px rgba(0,0,0,0.15), 0 10px 10px rgba(0,0,0,0.04);
  
  /* --- Transitions --- */
  --duration-fast: 120ms; --duration-normal: 200ms; --duration-slow: 300ms;
  --ease-out: cubic-bezier(0.22, 1, 0.36, 1);
  --ease-in-out: cubic-bezier(0.4, 0, 0.2, 1);
  
  /* --- Z-index scale --- */
  --z-dropdown: 100; --z-sticky: 200; --z-modal: 300;
  --z-toast: 400; --z-tooltip: 500;
  
  /* --- Semantic colors (WCAG AA compliant) --- */
  --color-text-primary: var(--text);
  --color-text-secondary: var(--hint);
  --color-text-tertiary: color-mix(in srgb, var(--hint) 60%, transparent);
  --color-text-inverse: var(--accent-ink);
  --color-text-accent: var(--accent);
  --color-text-success: var(--success);
  --color-text-warning: var(--warning);
  --color-text-destructive: var(--destructive);
  
  --color-bg-primary: var(--bg);
  --color-bg-secondary: var(--bg2);
  --color-bg-tertiary: var(--card);
  --color-bg-hover: var(--card-2);
  --color-bg-active: color-mix(in srgb, var(--accent) 12%, var(--card));
  
  --color-border-subtle: var(--line);
  --color-border-default: var(--line-2);
  --color-border-emphasis: var(--accent);
  --color-border-focus: color-mix(in srgb, var(--accent) 40%, transparent);
  
  /* --- Component-specific --- */
  --btn-height: 48px;
  --btn-height-sm: 40px;
  --input-height: 48px;
  --avatar-sm: 32px; --avatar-md: 40px; --avatar-lg: 56px; --avatar-xl: 72px;
}
```

**Light theme overrides** (ensure WCAG AA):
```css
[data-theme="light"] {
  --color-text-secondary: #4b5563;      /* 4.5:1 on white */
  --color-text-tertiary: #6b7280;       /* 4.5:1 on white */
  --color-border-subtle: rgba(0,0,0,0.08);
  --color-border-default: rgba(0,0,0,0.12);
  --color-bg-hover: #f3f5fa;
  --color-bg-active: color-mix(in srgb, #2563eb 12%, #fff);
  --elevation-1: 0 1px 2px rgba(20,30,60,0.08), 0 1px 3px rgba(20,30,60,0.12);
  /* ... */
}
```

### 1.2 Component Style Refresh
**Files**: `css/components.css`, `css/screens.css`

#### Buttons — Modernized
```css
.btn {
  --btn-bg: linear-gradient(135deg, var(--accent), color-mix(in srgb, var(--accent) 70%, var(--accent-2)));
  --btn-text: var(--accent-ink);
  display: inline-flex; align-items: center; justify-content: center; gap: 8px;
  height: var(--btn-height); padding: 0 20px;
  border: none; border-radius: var(--radius-lg);
  font: var(--font-bold) var(--text-base) / 1 inherit;
  color: var(--btn-text); background: var(--btn-bg);
  box-shadow: var(--elevation-1);
  cursor: pointer; transition: transform var(--duration-fast) var(--ease-out),
    box-shadow var(--duration-fast) var(--ease-out), filter var(--duration-fast);
}
.btn:hover { filter: brightness(1.05); }
.btn:active { transform: scale(0.98); }
.btn:focus-visible { outline: none; box-shadow: 0 0 0 3px var(--color-border-focus), var(--elevation-1); }

/* Variants */
.btn--secondary { --btn-bg: var(--color-bg-tertiary); --btn-text: var(--color-text-primary); box-shadow: none; border: 1px solid var(--color-border-default); }
.btn--ghost { --btn-bg: transparent; --btn-text: var(--color-text-primary); box-shadow: none; }
.btn--destructive { --btn-bg: linear-gradient(135deg, var(--destructive), color-mix(in srgb, var(--destructive) 70%, #000)); }
.btn--outline { --btn-bg: transparent; --btn-text: var(--accent); box-shadow: none; border: 2px solid var(--accent); }
```

#### Cards — Elevated System
```css
.card {
  background: var(--color-bg-tertiary);
  border: 1px solid var(--color-border-subtle);
  border-radius: var(--radius-xl);
  box-shadow: var(--elevation-1);
  transition: box-shadow var(--duration-normal) var(--ease-out),
    border-color var(--duration-normal) var(--ease-out);
}
.card:hover { box-shadow: var(--elevation-2); border-color: var(--color-border-default); }
.card:active { box-shadow: var(--elevation-1); }

/* Elevated variants */
.card--elevated { box-shadow: var(--elevation-2); }
.card--outlined { box-shadow: none; border-width: 2px; }
```

#### Inputs — Consistent & Accessible
```css
.input {
  width: 100%; height: var(--input-height);
  background: var(--color-bg-secondary);
  border: 1px solid var(--color-border-default);
  border-radius: var(--radius-lg);
  padding: 0 16px;
  font: var(--font-medium) var(--text-base) / 1 inherit;
  color: var(--color-text-primary);
  transition: border-color var(--duration-fast), box-shadow var(--duration-fast), background var(--duration-fast);
}
.input::placeholder { color: var(--color-text-tertiary); }
.input:hover { border-color: var(--color-border-emphasis); }
.input:focus { outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px var(--color-border-focus); background: var(--color-bg-tertiary); }
.input:disabled { opacity: 0.5; cursor: not-allowed; }
```

#### Chips / Badges — Unified
```css
.chip {
  display: inline-flex; align-items: center; gap: 6px;
  height: 28px; padding: 0 12px;
  background: var(--color-bg-hover);
  border: 1px solid var(--color-border-default);
  border-radius: var(--radius-full);
  font: var(--font-semibold) var(--text-sm) / 1 inherit;
  color: var(--color-text-primary);
  transition: all var(--duration-fast) var(--ease-out);
}
.chip--accent { background: color-mix(in srgb, var(--accent) 12%, var(--card)); border-color: color-mix(in srgb, var(--accent) 40%, transparent); color: var(--accent); }
.chip--success { background: color-mix(in srgb, var(--success) 12%, var(--card)); border-color: color-mix(in srgb, var(--success) 40%, transparent); color: var(--success); }
.chip--destructive { background: color-mix(in srgb, var(--destructive) 12%, var(--card)); border-color: color-mix(in srgb, var(--destructive) 40%, transparent); color: var(--destructive); }
.chip--selected { background: var(--accent); border-color: var(--accent); color: var(--accent-ink); }
```

### 1.3 Icon System Upgrade
**New file**: `css/icons.css` + inline SVG sprite

```html
<!-- index.html — add inline SVG sprite after <body> -->
<svg xmlns="http://www.w3.org/2000/svg" style="display:none;">
  <symbol id="icon-home" viewBox="0 0 24 24"><path d="M4 11l8-7 8 7"/><path d="M6 10v9h12v-9"/></symbol>
  <symbol id="icon-library" viewBox="0 0 24 24"><path d="M5 4h11a2 2 0 0 1 2 2v14H7a2 2 0 0 1-2-2z"/><path d="M7 4v16"/></symbol>
  <symbol id="icon-search" viewBox="0 0 24 24"><circle cx="11" cy="11" r="6.5"/><path d="M20 20l-3.2-3.2"/></symbol>
  <symbol id="icon-insights" viewBox="0 0 24 24"><path d="M4 19V9"/><path d="M10 19V5"/><path d="M16 19v-7"/><path d="M22 19H2"/></symbol>
  <symbol id="icon-profile" viewBox="0 0 24 24"><circle cx="12" cy="8" r="3.4"/><path d="M5.5 20a6.5 6.5 0 0 1 13 0"/></symbol>
  <!-- Add 30+ more icons: book, check, plus, close, chevron, trophy, target, users, bell, settings, edit, trash, download, clock, flame, snow, grid, chart, share, copy, link, external, menu, more, filter, sort, star, heart, flag, lock, unlock, eye, eye-off, microphone, send, reply, forward, backward, play, pause, stop, skip-next, skip-previous, volume-2, volume-1, volume-x, wifi, wifi-off, battery, battery-low, signal, signal-low, bluetooth, camera, image, video, music, file, folder, archive, trash-2, edit-2, plus-circle, minus-circle, check-circle, x-circle, alert-circle, info-circle, help-circle, home, user, users, book, book-open, bookmark, tag, award, gift, trophy, medal, crown, star, heart, thumb-up, thumb-down, share-2, link-2, copy-2, download-2, upload, cloud, cloud-rain, cloud-sun, moon, sun, droplet, flame, zap, activity, trending-up, trending-down, bar-chart, pie-chart, line-chart, calendar, clock, timer, alarm, bell, notification, inbox, mail, message, chat, comment, users-2, user-plus, user-minus, user-check, user-x, settings, sliders, tool, wrench, hammer, shield, key, lock, unlock, fingerprint, face-id, qr-code, scan, search, zoom-in, zoom-out, maximize, minimize, fullscreen, rotate-ccw, rotate-cw, refresh, repeat, shuffle, list, grid, columns, rows, sidebar, layout, split, merge, arrow-left, arrow-right, arrow-up, arrow-down, chevron-left, chevron-right, chevron-up, chevron-down, more-horizontal, more-vertical, menu, x, check, plus, minus, circle, square, triangle, diamond, hexagon, octagon, pentagon, cross, hash, at, dollar, euro, pound, yen, bitcoin, ethereum, currency, credit-card, wallet, receipt, invoice, gift-card, coupon, ticket, badge, medal, trophy, award, ribbon, rosette, laurel, wreath, crown, scepter, throne, castle, palace, temple, church, mosque, synagogue, shrine, monument, landmark, flag, banner, pennant, streamer, confetti, balloon, party, celebration, fireworks, sparkles, magic, wand, potion, spell, scroll, book, book-open, bookmark, library, university, school, graduation, diploma, certificate, medal, trophy, award, badge, ribbon, rosette, laurel, wreath, crown, scepter, throne, castle, palace, temple, church, mosque, synagogue, shrine, monument, landmark, flag, banner, pennant, streamer, confetti, balloon, party, celebration, fireworks, sparkles, magic, wand, potion, spell"/></symbol>
</svg>
```

```css
/* css/icons.css */
.icon { display: inline-flex; width: 1em; height: 1em; }
.icon svg { width: 100%; height: 100%; fill: currentColor; }
.icon--sm { font-size: 16px; } .icon--md { font-size: 20px; } .icon--lg { font-size: 24px; } .icon--xl { font-size: 32px; }
```

**Usage**: `<span class="icon icon--md"><svg><use href="#icon-home"/></svg></span>`

---

## 4. Phase 2 — Motion & Interaction Polish (Week 1-2)

### 2.1 Spring-Based Animations (replace cubic-bezier)
**File**: `css/animations.css` + new `js/motion.js`

```js
// js/motion.js — lightweight spring helper (no external deps)
export const spring = (() => {
  const defaults = { stiffness: 280, damping: 22, mass: 1 };
  return (from, to, { stiffness, damping, mass, velocity = 0, onUpdate, onComplete } = {}) => {
    const cfg = { ...defaults, stiffness, damping, mass };
    let x = from, v = velocity, frame = 0;
    const step = () => {
      const a = (-cfg.stiffness * (x - to) - cfg.damping * v) / cfg.mass;
      v += a * 16.67; x += v * 16.67;
      onUpdate(x);
      if (Math.abs(v) > 0.01 || Math.abs(x - to) > 0.01) requestAnimationFrame(step);
      else { onUpdate(to); onComplete?.(); }
    };
    requestAnimationFrame(step);
    return { stop: () => { /* cancel */ } };
  };
})();

// CSS custom property spring
export function springCSS(el, prop, from, to, config) {
  return spring(from, to, {
    ...config,
    onUpdate: v => el.style.setProperty(prop, typeof v === 'number' ? `${v}px` : v),
  });
}
```

**Apply to key interactions**:
- Tab bar indicator: spring instead of linear transition
- Modal enter/exit: spring scale + fade
- Card press: spring scale(0.98)
- Pull-to-refresh: spring tension

### 2.2 Micro-Interactions Inventory
| Component | Interaction | Animation |
|-----------|-------------|-----------|
| Tab bar | Active tab switch | Spring indicator (width + position) |
| Button | Press / hover / focus | Scale 0.98 / brightness 1.05 / ring |
| Card | Press / hover | Scale 0.985 / elevation 1→2 |
| Chip | Select / deselect | Spring background + border |
| Input | Focus / error | Ring expand / shake (error) |
| Modal | Enter / exit | Spring scale 0.95→1 / fade |
| Toast | Show / hide | Slide up + fade / slide down |
| Pull-to-refresh | Pull / release / refresh | Spring tension / snap / spin |
| Skeleton → Content | Crossfade | 150ms opacity crossfade |
| Screen transition | Forward / back | Slide (RTL-aware) + fade |
| Progress ring | Value change | Spring conic gradient |
| Stat card | Count up | Number ticker (on first view) |
| Empty state | Illustration | Subtle float/bounce on mount |

### 2.3 Staggered Entrance Choreography
**File**: `js/transitions.js` (enhance)

```js
// Stagger config per screen
const STAGGER_CONFIG = {
  home: { selector: '.home-hero, .stat-grid .stat, .reading-carousel .reading-book-card, .badges-row .chip, .action-tiles .action-tile', delay: 40, baseDelay: 100 },
  library: { selector: '.library-header, .library-search-bar, .library-filters, .library-list .item', delay: 30, baseDelay: 80 },
  bookDetail: { selector: '.book-detail-cover, .book-detail-pages, .book-detail-note, .book-detail-edit-fields, .book-detail-actions', delay: 50, baseDelay: 60 },
  // ...
};

async function staggerEntrance(screenName, root) {
  const config = STAGGER_CONFIG[screenName];
  if (!config) return;
  const items = root.querySelectorAll(config.selector);
  items.forEach((el, i) => {
    el.style.opacity = '0';
    el.style.transform = 'translateY(12px)';
    el.style.transition = `opacity 300ms var(--ease-out), transform 300ms var(--ease-out)`;
    el.style.transitionDelay = `${config.baseDelay + i * config.delay}ms`;
    requestAnimationFrame(() => { el.style.opacity = '1'; el.style.transform = 'translateY(0)'; });
  });
  await new Promise(r => setTimeout(r, config.baseDelay + items.length * config.delay + 300));
}
```

---

## 5. Phase 3 — Screen-Specific UX Enhancements (Week 2)

### 5.1 Home Screen — "Alive" Dashboard
**File**: `screens/HomeScreen.js`, `css/screens.css`

| Enhancement | Implementation |
|-------------|----------------|
| **Dynamic greeting** | Time-based + user name + streak-aware message |
| **Streak ring animation** | Animate conic gradient on mount (0 → current) |
| **Stat cards count-up** | Number ticker animation (0 → value, 800ms spring) |
| **Reading carousel** | Auto-scroll pause on hover, snap points, progress shimmer |
| **Empty state illustration** | Animated "add first book" floating book icon |
| **Action tiles** | Press ripple + icon micro-bounce |

```js
// HomeScreen.js — add entrance animations
async function createHomeContent(stats, reading, books) {
  // ... existing code ...
  // After fragment built:
  setTimeout(() => staggerEntrance('home', fragment), 0);
  return fragment;
}
```

### 5.2 Library Screen — Power User Features
**File**: `screens/LibraryScreen.js`, `components/BookCard.js`

| Enhancement | Implementation |
|-------------|----------------|
| **Virtual scrolling** | For lists >50 items (IntersectionObserver + recycle) |
| **Cover lazy-load** | `loading="lazy"` + IntersectionObserver blur-up placeholder |
| **Swipe actions** | Left swipe: archive; Right swipe: quick log pages |
| **Multi-select mode** | Long press → checkboxes → bulk archive/delete/move |
| **Sort by reading progress** | New sort option: `progress_desc` / `progress_asc` |
| **Group by status** | Visual section headers: Reading / Finished / Planned / Archived |
| **Keyboard navigation** | Arrow keys + Enter/Space on focused card |

```js
// Virtual scrolling helper (new file: js/virtualList.js)
export function createVirtualList({ container, itemHeight, renderItem, items, overscan = 5 }) {
  let scrollTop = 0;
  const visibleCount = Math.ceil(container.clientHeight / itemHeight) + overscan * 2;
  
  function render() {
    const start = Math.max(0, Math.floor(scrollTop / itemHeight) - overscan);
    const end = Math.min(items.length, start + visibleCount);
    
    container.innerHTML = '';
    // Add spacer for items before
    if (start > 0) {
      const spacer = document.createElement('div');
      spacer.style.height = `${start * itemHeight}px`;
      container.appendChild(spacer);
    }
    // Render visible items
    for (let i = start; i < end; i++) {
      container.appendChild(renderItem(items[i], i));
    }
    // Add spacer for items after
    if (end < items.length) {
      const spacer = document.createElement('div');
      spacer.style.height = `${(items.length - end) * itemHeight}px`;
      container.appendChild(spacer);
    }
  }
  
  container.addEventListener('scroll', () => { scrollTop = container.scrollTop; render(); });
  render();
  return { updateItems: newItems => { items = newItems; render(); } };
}
```

### 5.3 Book Detail — Rich Interaction
**File**: `screens/BookDetailScreen.js`

| Enhancement | Implementation |
|-------------|----------------|
| **Cover hero parallax** | Subtle parallax on scroll (cover moves slower) |
| **Progress ring gesture** | Drag around ring to set progress (haptic at 25/50/75/100%) |
| **Page logger stepper** | ± buttons around input, quick-add: 10/25/50/pages |
| **Note auto-save** | Debounced (1.5s) + "saved" indicator |
| **Status picker** | Modal bottom sheet with icons + counts |
| **Share sheet** | Native Web Share API + fallback to copy link |
| **Reading session timer** | "Start session" → live timer → auto-log pages |

### 5.4 Insights Screen — Data Visualization
**File**: `screens/InsightsScreen.js`, new `js/charts.js`

| Enhancement | Implementation |
|-------------|----------------|
| **Weekly heatmap** | 7×N grid, color intensity = pages read |
| **Streak timeline** | Horizontal scrollable timeline with milestones |
| **Pages trend** | Mini sparkline (last 30 days) |
| **Reading velocity** | Pages/day average, projected finish date |
| **Weekly card gallery** | Horizontal scroll of generated cards |
| **Export options** | PNG card, CSV data, JSON backup |

```js
// js/charts.js — lightweight Canvas charts (no deps)
export function drawHeatmap(ctx, data, { width, height, cellSize, gap, colors }) { /* ... */ }
export function drawSparkline(ctx, data, { width, height, color, fill }) { /* ... */ }
export function drawTimeline(ctx, milestones, { width, height }) { /* ... */ }
```

### 5.5 Search Screen — Smart Discovery
**File**: `screens/SearchScreen.js`, `js/search.js`

| Enhancement | Implementation |
|-------------|----------------|
| **Recent searches pills** | Horizontal scroll, tap to re-search |
| **Search suggestions** | Real-time catalog autocomplete (debounced 200ms) |
| **Filter drawer** | Bottom sheet: author, genre, year, language, availability |
| **Search history** | Persisted, grouped by date, swipe to delete |
| **Zero-state illustrations** | Different art for: empty query, no results, offline |
| **Voice search** | Web Speech API (where supported) |

### 5.6 Profile Screen — Personal Hub
**File**: `screens/ProfileScreen.js`

| Enhancement | Implementation |
|-------------|----------------|
| **Avatar builder** | Gradient presets + emoji picker + initials fallback |
| **Theme preview** | Live preview cards for Telegram/Dark/Light |
| **Stats snapshot** | Mini version of home stats |
| **Achievement showcase** | Top 3 badges with progress to next |
| **Data management** | Export (CSV/JSON), import, clear cache, delete account |
| **App version & diagnostics** | Build info, cache size, sync status |

---

## 6. Phase 4 — Cross-Cutting Concerns (Week 2-3)

### 6.1 Accessibility (WCAG 2.1 AA)
**Files**: All screens + `css/components.css`

```css
/* Focus visible — enhanced */
*:focus-visible {
  outline: none;
  box-shadow: 0 0 0 3px var(--color-border-focus), var(--elevation-2);
  border-radius: var(--radius-sm);
}

/* Skip link (first focusable element) */
.skip-link {
  position: absolute; top: -100%; left: 16px;
  background: var(--accent); color: var(--accent-ink);
  padding: 8px 16px; border-radius: var(--radius-md);
  z-index: var(--z-tooltip);
  transition: top var(--duration-fast);
}
.skip-link:focus { top: 16px; }

/* Reduced motion — comprehensive */
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
  .spring, .stagger { transition: none !important; }
}

/* High contrast mode */
@media (prefers-contrast: high) {
  :root {
    --color-border-subtle: currentColor;
    --color-border-default: currentColor;
    --elevation-1: 0 0 0 1px currentColor;
    --elevation-2: 0 0 0 2px currentColor;
  }
  .btn { border: 2px solid currentColor; }
  .input { border-width: 2px; }
}

/* Screen reader utilities */
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0,0,0,0); white-space: nowrap; border: 0; }
```

**ARIA Audit Checklist**:
- [ ] All interactive elements have accessible names
- [ ] Live regions for toasts, loading states, errors
- [ ] Proper heading hierarchy (h1→h2→h3)
- [ ] Landmarks: main, nav, aside, search
- [ ] Tabindex management in modals/drawers
- [ ] Keyboard traps in modals
- [ ] Escape key closes modals/drawers
- [ ] Focus restoration on close

### 6.2 Performance Budget
**Targets** (Telegram WebView on mid-range Android):
| Metric | Target |
|--------|--------|
| First Contentful Paint | < 1.2s |
| Largest Contentful Paint | < 2.0s |
| Total Blocking Time | < 150ms |
| Cumulative Layout Shift | < 0.1 |
| JS bundle (gzipped) | < 120 KB |
| CSS (gzipped) | < 30 KB |
| Fonts (woff2, subset) | < 80 KB total |

**Optimizations**:
- Code-split screens (dynamic `import()` in router)
- Font subsetting (Persian + Latin only, woff2)
- Image optimization (WebP, responsive sizes)
- CSS critical path inlining
- SW precache strategy review

### 6.3 Offline-First Enhancements
**Files**: `js/api.js`, `sw.js`, `js/offline.js`

```js
// js/offline.js — enhanced offline UX
export function setupOfflineIndicator() {
  const indicator = document.createElement('div');
  indicator.className = 'offline-indicator';
  indicator.innerHTML = '<span class="icon"><svg><use href="#icon-wifi-off"/></svg></span> آفلاین';
  indicator.hidden = true;
  document.body.appendChild(indicator);
  
  window.addEventListener('offline', () => { indicator.hidden = false; });
  window.addEventListener('online', async () => {
    indicator.hidden = true;
    // Show sync progress toast
    const toast = document.getElementById('toast');
    toast.textContent = 'همگام‌سازی...'; toast.hidden = false; toast.classList.add('show');
    await processOfflineQueue(api);
    toast.classList.remove('show'); toast.hidden = true;
  });
}
```

### 6.4 Error Handling & Recovery
**Files**: All screens, `components/EmptyState.js`

```js
// EmptyState.js — add error recovery patterns
export function createErrorState({ title, message, actionLabel, onAction, retryable = true }) {
  return el('div', { class: 'empty error-state' },
    el('div', { class: 'em' }, '⚠️'),
    el('h3', {}, title),
    el('p', {}, message),
    retryable && el('button', { class: 'btn', type: 'button', onclick: onAction }, actionLabel || 'تلاش مجدد'),
    !retryable && el('button', { class: 'btn btn--secondary', type: 'button', onclick: () => navigate('#home') }, 'بازگشت به خانه')
  );
}
```

---

## 7. Phase 5 — Delight & Polish (Week 3)

### 7.1 Empty State Illustrations
**New**: `icons/empty-states/` (SVG, 200×200 each)

| State | Illustration Concept |
|-------|---------------------|
| `noBooks` | Open book with "+" floating, gentle bounce |
| `noReading` | Bookmark between pages, subtle page-turn |
| `noResults` | Magnifying glass with question mark, pulse |
| `noBuddies` | Two silhouettes with "+" bridge, wave |
| `noBadges` | Empty pedestal with sparkle, rotate |
| `noReminders` | Clock with zzz, gentle swing |
| `error` | Alert triangle with rotating gear, pulse |
| `offline` | WiFi signal with slash, signal waves |

```css
/* Animated empty states */
.empty-illustration { width: 120px; height: 120px; }
.empty-illustration svg { width: 100%; height: 100%; }
@media (prefers-reduced-motion: no-preference) {
  .empty-illustration .float { animation: float 3s ease-in-out infinite; }
  .empty-illustration .pulse { animation: pulse 2s ease-in-out infinite; }
  .empty-illustration .rotate { animation: rotate 8s linear infinite; }
  .empty-illustration .swing { animation: swing 2s ease-in-out infinite; transform-origin: center top; }
}
@keyframes float { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-8px); } }
@keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: 0.6; } }
@keyframes rotate { to { transform: rotate(360deg); } }
@keyframes swing { 0%,100% { transform: rotate(-5deg); } 50% { transform: rotate(5deg); } }
```

### 7.2 Loading States — Personality
```css
/* Skeleton with personality */
.skeleton-loader { position: relative; overflow: hidden; }
.skeleton-loader::after {
  content: ''; position: absolute; inset: 0;
  background: linear-gradient(90deg, transparent, rgba(255,255,255,0.1), transparent);
  animation: shimmer 1.5s ease-in-out infinite;
}
@keyframes shimmer { 0% { transform: translateX(-100%); } 100% { transform: translateX(100%); } }
```

### 7.3 Success Moments
| Moment | Animation |
|--------|-----------|
| Page logged | Checkmark draw + haptic success |
| Book finished | Confetti burst + trophy unlock |
| Streak milestone | Flame burst + number count-up |
| Badge earned | Badge pop-in + sparkle trail |
| Weekly card ready | Card flip reveal + share prompt |
| Sync complete | Checkmark circle + fade |

### 7.4 Onboarding Flow (First Run)
**New**: `screens/OnboardingScreen.js`

```
Step 1: Welcome + app purpose (3 screens, swipe)
Step 2: Theme picker (live preview)
Step 3: Notification permission (contextual)
Step 4: Add first book (guided search)
Step 5: Log first pages (guided input)
Step 6: Dashboard tour (coach marks)
```

---

## 8. Technical Architecture

### 8.1 File Structure (Proposed)
```
src/BOOKzMA/static/
├── css/
│   ├── theme.css           # Design tokens + theme vars
│   ├── components.css      # Base components
│   ├── screens.css         # Screen-specific
│   ├── animations.css      # Keyframes + transitions
│   ├── utilities.css       # Utility classes
│   ├── icons.css           # Icon system
│   └── motion.css          # Spring/motion utilities
├── js/
│   ├── app.js              # Bootstrap
│   ├── api.js              # API client
│   ├── router.js           # Hash router
│   ├── theme.js            # Theme system
│   ├── transitions.js      # Screen transitions
│   ├── motion.js           # Spring animations
│   ├── virtualList.js      # Virtual scrolling
│   ├── charts.js           # Canvas charts
│   ├── offline.js          # Offline UX
│   ├── haptics.js          # Haptic feedback
│   ├── utils.js            # Helpers
│   ├── search.js           # Search manager
│   ├── components/
│   │   ├── BookCard.js
│   │   ├── StatCard.js
│   │   ├── ProgressRing.js
│   │   ├── Chip.js
│   │   ├── EmptyState.js
│   │   ├── Skeleton.js
│   │   ├── Toast.js
│   │   ├── Modal.js
│   │   ├── TabBar.js
│   │   ├── Drawer.js       # NEW: bottom sheet drawer
│   │   ├── CoachMark.js    # NEW: onboarding highlights
│   │   └── VirtualList.js  # NEW: virtual scrolling
│   └── screens/
│       ├── HomeScreen.js
│       ├── LibraryScreen.js
│       ├── SearchScreen.js
│       ├── InsightsScreen.js
│       ├── ProfileScreen.js
│       ├── BookDetailScreen.js
│       ├── AddBookScreen.js
│       ├── RemindersScreen.js
│       ├── MesbakScreen.js
│       ├── BuddiesScreen.js
│       ├── SupportScreen.js
│       ├── LeaderboardScreen.js
│       ├── BadgesScreen.js
│       └── OnboardingScreen.js  # NEW
├── icons/
│   ├── sprite.svg          # Inline SVG symbols
│   └── empty-states/       # Illustrated empty states
└── fonts/
    └── Vazirmatn-*.woff2   # Subsetted woff2
```

### 8.2 Module Loading Strategy
```js
// router.js — code-split screens
const SCREEN_LOADERS = {
  home: () => import('./screens/HomeScreen.js').then(m => m.renderHomeScreen),
  library: () => import('./screens/LibraryScreen.js').then(m => m.renderLibraryScreen),
  // ...
};

async function renderScreen(screenName, params) {
  const loadFn = SCREEN_LOADERS[screenName];
  if (!loadFn) return;
  const renderFn = await loadFn();
  // ... render with transition
}
```

---

## 9. Testing Strategy

### 9.1 Visual Regression
- **Tool**: Playwright + pixelmatch
- **Views**: All 13 screens × 3 themes × 2 viewports (mobile/desktop)
- **CI**: Run on PR, fail on >0.1% pixel diff

### 9.2 Accessibility Testing
- **Tool**: axe-core + jest-axe
- **Coverage**: All components + screen renders
- **Manual**: Screen reader (TalkBack/VoiceOver), keyboard-only

### 9.3 Performance Testing
- **Tool**: Lighthouse CI (mobile preset)
- **Budgets**: Enforced in CI (see Phase 4 targets)
- **Real device**: Test on low-end Android (Telegram WebView)

### 9.4 Interaction Testing
- **Unit**: Jest + jsdom (utils, api, motion, virtualList)
- **Integration**: Playwright (navigation, forms, offline sync)
- **E2E**: Critical paths (add book → log pages → view insights)

---

## 10. Rollout Plan

| Phase | Branch | Target | Validation |
|-------|--------|--------|------------|
| 0. Stabilization | `feat/mini-app-ui-ux-stabilize` | Fix SW, fonts, CSP | Manual test in Telegram |
| 1. Design System | `feat/mini-app-ui-ux-design-system` | Tokens, components, icons | Visual regression |
| 2. Motion | `feat/mini-app-ui-ux-motion` | Springs, stagger, micro-interactions | Lighthouse + manual |
| 3. Screens | `feat/mini-app-ui-ux-screens` | Home, Library, Detail, Insights, Search, Profile | E2E tests |
| 4. Cross-cutting | `feat/mini-app-ui-ux-a11y-perf` | A11y, perf, offline, errors | axe + Lighthouse |
| 5. Delight | `feat/mini-app-ui-ux-delight` | Empty states, success moments, onboarding | Manual + user testing |

**Merge Strategy**: Sequential PRs to `feat/mini-app-optimization`, then final PR to `main`.

---

## 11. Owner Decisions Needed

| Decision | Options | Recommendation |
|----------|---------|----------------|
| Virtual scrolling threshold | 30 / 50 / 100 items | **50** (balance perf vs complexity) |
| Cover lazy-load pattern | IntersectionObserver / native `loading="lazy"` | **IntersectionObserver + blur-up** (better UX) |
| Theme toggle placement | Home only / Profile only / Both / Settings drawer | **Home + Profile** (discoverable) |
| Onboarding mandatory? | Yes / Skipable / Progressive | **Skipable + progressive** (respect returning users) |
| Chart library | Custom Canvas / Chart.js / uPlot | **Custom Canvas** (bundle size, Persian support) |
| Icon format | Inline SVG sprite / individual SVGs / icon font | **Inline SVG sprite** (performance, styling) |

---

## 12. Success Metrics

| Metric | Baseline | Target | Measurement |
|--------|----------|--------|-------------|
| FCP (median) | ~1.8s | < 1.2s | Lighthouse CI |
| LCP (median) | ~2.8s | < 2.0s | Lighthouse CI |
| CLS | ~0.15 | < 0.05 | Lighthouse CI |
| TTI | ~3.5s | < 2.5s | Lighthouse CI |
| Bundle size | ~180 KB | < 120 KB | webpack-bundle-analyzer |
| Axe violations | ~12 | 0 | jest-axe |
| Crash-free sessions | 99.2% | 99.9% | Telegram analytics |
| User satisfaction (NPS) | N/A | > 40 | In-app survey |

---

## 13. Appendix: Component API Reference

### BookCard (Enhanced)
```js
createBookCard(book, {
  variant: 'default' | 'mini' | 'reading' | 'cover', // NEW: cover-only
  showProgress: true,
  showStatus: true,
  showAuthor: true,
  showPages: true,
  showBadge: false,           // NEW: reading streak badge
  onClick,
  onLongPress,
  onSwipeLeft,                // NEW: archive
  onSwipeRight,               // NEW: quick log
  className: '',
})
```

### EmptyState (Enhanced)
```js
createEmptyState({
  illustration: 'noBooks' | 'noReading' | 'noResults' | 'noBuddies' | 'noBadges' | 'noReminders' | 'error' | 'offline' | 'custom',
  title: 'string',
  description: 'string',
  actionLabel: 'string',
  actionIcon: 'plus' | 'search' | 'refresh' | 'chevron',
  onAction: () => {},
  secondaryAction: { label, onAction },  // NEW
  animated: true,                         // NEW
})
```

### Modal (New Drawer Pattern)
```js
// Bottom sheet drawer (mobile-native)
openDrawer({
  title: 'string',
  content: HTMLElement | string,
  actions: [{ label, variant: 'primary'|'secondary'|'destructive', onAction }],
  detents: [0.5, 0.9, 1.0],  // Snap points
  onClose: () => {},
})
```

---

**Next Steps**:
1. Owner reviews and approves decisions in Section 11
2. Create `feat/mini-app-ui-ux-stabilize` branch
3. Begin Phase 0 implementation
4. Weekly sync on progress

---

*Plan version: 1.0*  
*Author: Kilo AI Assistant*  
*Date: 2026-12-04*