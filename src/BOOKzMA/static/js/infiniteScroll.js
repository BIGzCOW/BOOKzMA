/**
 * Infinite Scroll Implementation
 * Uses IntersectionObserver to load more content when user scrolls near bottom
 */

export class InfiniteScroll {
  constructor(container, options = {}) {
    this.container = container;
    this.loadMore = options.loadMore;
    this.threshold = options.threshold || 200; // pixels from bottom
    this.rootMargin = options.rootMargin || `${this.threshold}px`;

    this.isLoading = false;
    this.hasMore = true;
    this.sentinel = null;
    this.observer = null;

    this._createSentinel();
    this._initObserver();
  }

  _createSentinel() {
    this.sentinel = document.createElement("div");
    this.sentinel.className = "infinite-sentinel";
    this.sentinel.innerHTML = `
      <div class="spinner" aria-hidden="true"></div>
      <span class="sr-only">در حال بارگذاری...</span>
    `;
    this.container.appendChild(this.sentinel);
  }

  _initObserver() {
    const options = {
      root: this.container,
      rootMargin: this.rootMargin,
      threshold: 0,
    };

    this.observer = new IntersectionObserver((entries) => {
      const entry = entries[0];
      if (entry.isIntersecting && !this.isLoading && this.hasMore) {
        this._loadMore();
      }
    }, options);

    this.observer.observe(this.sentinel);
  }

  async _loadMore() {
    if (this.isLoading || !this.hasMore) return;

    this.isLoading = true;
    this.sentinel.classList.add("loading");

    try {
      const result = await this.loadMore();
      this.hasMore = result?.hasMore ?? false;
    } catch (e) {
      console.error("Infinite scroll load error:", e);
    } finally {
      this.isLoading = false;
      this.sentinel.classList.remove("loading");
    }
  }

  /**
   * Reset scroll state (e.g., after pull-to-refresh)
   */
  reset() {
    this.hasMore = true;
    this.isLoading = false;
    this.sentinel.classList.remove("loading");
  }

  /**
   * Set hasMore manually
   */
  setHasMore(hasMore) {
    this.hasMore = hasMore;
  }

  /**
   * Manually trigger load
   */
  trigger() {
    this._loadMore();
  }

  destroy() {
    if (this.observer) {
      this.observer.disconnect();
    }
    if (this.sentinel && this.sentinel.parentNode) {
      this.sentinel.remove();
    }
  }
}

/**
 * Factory function
 */
export function createInfiniteScroll(container, loadMore, options = {}) {
  return new InfiniteScroll(container, { loadMore, ...options });
}

// Export for global access
window.__BOOKZMA_INFINITE_SCROLL__ = { createInfiniteScroll, InfiniteScroll };