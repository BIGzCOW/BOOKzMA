/**
 * Pull-to-Refresh Implementation
 * Custom touch-based pull to refresh for scrollable containers
 */

export class PullToRefresh {
  constructor(container, options = {}) {
    this.container = container;
    this.onRefresh = options.onRefresh;
    this.threshold = options.threshold || 80;
    this.resistance = options.resistance || 2.5;

    this.isPulling = false;
    this.isRefreshing = false;
    this.startY = 0;
    this.currentY = 0;
    this.pullDistance = 0;

    this.indicator = null;
    this.content = null;

    this._bindEvents();
    this._createIndicator();
  }

  _createIndicator() {
    this.indicator = document.createElement("div");
    this.indicator.className = "pull-to-refresh";
    this.indicator.innerHTML = `
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
        <path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8"/>
        <path d="M3 3v5h5"/>
      </svg>
    `;
    this.container.insertBefore(this.indicator, this.container.firstChild);
  }

  _bindEvents() {
    this.container.addEventListener("touchstart", this._onTouchStart.bind(this), { passive: true });
    this.container.addEventListener("touchmove", this._onTouchMove.bind(this), { passive: false });
    this.container.addEventListener("touchend", this._onTouchEnd.bind(this), { passive: true });
    this.container.addEventListener("touchcancel", this._onTouchEnd.bind(this), { passive: true });
  }

  _onTouchStart(e) {
    if (this.isRefreshing) return;

    // Only trigger when at top of scroll
    if (this.container.scrollTop > 0) return;

    this.isPulling = true;
    this.startY = e.touches[0].clientY;
    this.currentY = this.startY;
    this.pullDistance = 0;

    // Add transition class for smooth return
    this.indicator.style.transition = "none";
  }

  _onTouchMove(e) {
    if (!this.isPulling || this.isRefreshing) return;

    this.currentY = e.touches[0].clientY;
    this.pullDistance = (this.currentY - this.startY) / this.resistance;

    if (this.pullDistance <= 0) {
      this.isPulling = false;
      this._resetIndicator();
      return;
    }

    // Prevent overscroll
    if (this.pullDistance > this.threshold * 1.5) {
      this.pullDistance = this.threshold * 1.5;
    }

    e.preventDefault();

    // Update indicator position
    this.indicator.style.transform = `translateX(-50%) translateY(${this.pullDistance}px)`;
    this.indicator.classList.add("visible");

    // Rotate arrow based on progress
    const progress = Math.min(this.pullDistance / this.threshold, 1);
    const arrow = this.indicator.querySelector("svg");
    if (arrow) {
      arrow.style.transform = `rotate(${progress * 180}deg)`;
      arrow.style.transition = "transform 0.1s";
    }

    // Show "release to refresh" when threshold reached
    if (this.pullDistance >= this.threshold) {
      this.indicator.classList.add("ready");
    } else {
      this.indicator.classList.remove("ready");
    }
  }

  _onTouchEnd() {
    if (!this.isPulling || this.isRefreshing) return;

    this.isPulling = false;

    if (this.pullDistance >= this.threshold) {
      this._triggerRefresh();
    } else {
      this._resetIndicator();
    }
  }

  _triggerRefresh() {
    this.isRefreshing = true;
    this.indicator.classList.remove("ready", "visible");
    this.indicator.classList.add("refreshing");

    // Haptic feedback
    if (window.__BOOKZMA_HAPTICS__) {
      window.__BOOKZMA_HAPTICS__.pullRelease();
    }

    // Call refresh callback
    Promise.resolve(this.onRefresh())
      .then(() => {
        this._finishRefresh();
      })
      .catch(() => {
        this._finishRefresh();
      });
  }

  _finishRefresh() {
    this.isRefreshing = false;
    this.indicator.classList.remove("refreshing");
    this._resetIndicator();
  }

  _resetIndicator() {
    this.indicator.style.transition = "transform 0.3s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.2s";
    this.indicator.style.transform = "translateX(-50%) translateY(-20px)";
    this.indicator.classList.remove("visible", "ready");

    const arrow = this.indicator.querySelector("svg");
    if (arrow) {
      arrow.style.transform = "rotate(0deg)";
    }

    setTimeout(() => {
      this.indicator.style.transition = "none";
    }, 300);
  }

  destroy() {
    this.container.removeEventListener("touchstart", this._onTouchStart);
    this.container.removeEventListener("touchmove", this._onTouchMove);
    this.container.removeEventListener("touchend", this._onTouchEnd);
    this.container.removeEventListener("touchcancel", this._onTouchEnd);
    if (this.indicator && this.indicator.parentNode) {
      this.indicator.remove();
    }
  }
}

/**
 * Factory function to create pull-to-refresh on a container
 */
export function createPullToRefresh(container, onRefresh, options = {}) {
  return new PullToRefresh(container, { onRefresh, ...options });
}

// Export for global access
window.__BOOKZMA_PULL_TO_REFRESH__ = { createPullToRefresh, PullToRefresh };