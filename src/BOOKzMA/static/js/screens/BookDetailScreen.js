/**
 * Book Detail Screen
 * Cover/progress ring, title, author, status, page logging, note, edit metadata, archive/restore
 */

import { api } from "../api.js";
import { haptics } from "../haptics.js";
import { createProgressRing } from "../components/ProgressRing.js";
import { createEmptyState } from "../components/EmptyState.js";
import { createSkeleton } from "../components/Skeleton.js";
import { el, faNum, toast, icon, newId } from "../utils.js";

let currentBook = null;
let pagesKey = null;

export async function renderBookDetailScreen(bookId) {
  const container = document.createElement("div");
  container.className = "screen book-detail-screen";
  container.setAttribute("role", "main");
  container.setAttribute("aria-label", "جزئیات کتاب");

  // Initial skeleton
  container.appendChild(createBookDetailSkeleton());

  try {
    currentBook = await api.get(`/api/v1/me/library/${bookId}`);
    pagesKey = newId();
    container.innerHTML = "";
    container.appendChild(createBookDetailContent());
  } catch (error) {
    container.innerHTML = "";
    container.appendChild(
      createEmptyState({
        illustration: "error",
        title: "خطا در بارگذاری",
        description: error.message,
        actionLabel: "بازگشت",
        actionIcon: "chevron",
        onAction: () => navigate("#library"),
      })
    );
  }

  return container;
}

function createBookDetailContent() {
  const fragment = document.createDocumentFragment();
  const book = currentBook;
  const progress = book.progress_percent || 0;
  const isArchived = book.status === "archived";

  // Cover + progress ring
  fragment.appendChild(
    el("div", { class: "book-detail-cover" },
      el("div", { class: "book-detail-main" },
        el("h2", { class: "book-detail-title" }, book.title),
        book.author ? el("div", { class: "book-detail-author" }, book.author) : null,
        el("div", { class: `book-detail-status book-detail-status--${book.status}` }, getStatusLabel(book.status))
      ),
      createProgressRing(progress, { size: 88, className: "book-detail-progress" })
    )
  );

  // Page logging
  fragment.appendChild(
    el("div", { class: "card book-detail-pages" },
      el("div", { class: "field" },
        el("label", {}, "ثبت مطالعه"),
        el("input", {
          class: "input",
          type: "number",
          min: "1",
          max: book.total_pages || 100000,
          inputmode: "numeric",
          placeholder: "چند صفحه خواندی؟",
          style: "text-align: center; font-size: 18px;",
        })
      ),
      el("button", {
        class: "btn",
        type: "button",
        onclick: async (e) => {
          const input = e.target.closest(".card").querySelector("input");
          const pages = Number(input.value);
          if (!pages || pages < 1) return;

          // Optimistic UI: immediately update progress
          const originalPagesRead = currentBook.pages_read;
          const originalProgress = currentBook.progress_percent;
          const originalStatus = currentBook.status;
          currentBook.pages_read += pages;
          if (currentBook.total_pages) {
            currentBook.progress_percent = Math.min(100, Math.round((currentBook.pages_read / currentBook.total_pages) * 100));
            if (currentBook.pages_read >= currentBook.total_pages) {
              currentBook.status = "finished";
            }
          }
          const progressRing = container.querySelector(".book-detail-progress");
          if (progressRing) {
            progressRing.style.setProperty("--progress", `${currentBook.progress_percent}%`);
            progressRing.querySelector("span").textContent = faNum(currentBook.progress_percent);
          }
          const pagesDisplay = container.querySelector(".book-detail-pages input");
          if (pagesDisplay) pagesDisplay.value = "";

          e.target.disabled = true;
          try {
            const result = await api.post(`/api/v1/me/library/${book.id}/pages`, {
              pages_read: pages,
              idempotency_key: pagesKey,
            });
            pagesKey = newId();
            const message = result.status === "duplicate"
              ? "قبلاً ثبت شده بود"
              : "مطالعه ثبت شد";
            const streakMsg = result.streak ? ` · ${faNum(result.streak)} روز` : "";
            toast(message + streakMsg);
            haptics.success();
            // Refresh book data from server
            currentBook = await api.get(`/api/v1/me/library/${book.id}`);
            renderBookDetailScreen(book.id).then((newContent) => container.replaceWith(newContent));
          } catch (err) {
            // Rollback optimistic update
            currentBook.pages_read = originalPagesRead;
            currentBook.progress_percent = originalProgress;
            currentBook.status = originalStatus;
            if (progressRing) {
              progressRing.style.setProperty("--progress", `${originalProgress}%`);
              progressRing.querySelector("span").textContent = faNum(originalProgress);
            }
            toast(err.message, true);
            haptics.error();
            e.target.disabled = false;
          }
        }
      }, icon("check", 20), "ثبت صفحات")
    )
  );

  // Note
  fragment.appendChild(
    el("div", { class: "card book-detail-note" },
      el("div", { class: "field" },
        el("label", {}, "یادداشت شخصی"),
        el("textarea", {
          class: "input",
          rows: "3",
          maxlength: "3500",
          placeholder: "یادداشت شخصی…",
        }, book.note || "")
      ),
      el("button", {
        class: "btn btn--secondary",
        type: "button",
        onclick: async (e) => {
          const textarea = e.target.closest(".card").querySelector("textarea");
          const originalNote = currentBook.note;
          // Optimistic UI: immediately update
          currentBook.note = textarea.value;
          e.target.disabled = true;
          try {
            await api.put(`/api/v1/me/library/${book.id}`, { note: textarea.value });
            toast("یادداشت ذخیره شد");
            haptics.success();
          } catch (err) {
            // Rollback
            currentBook.note = originalNote;
            textarea.value = originalNote || "";
            toast(err.message, true);
            haptics.error();
          } finally {
            e.target.disabled = false;
          }
        }
      }, "ذخیره یادداشت")
    )
  );

  // Edit metadata
  fragment.appendChild(
    el("div", { class: "card book-detail-edit-fields" },
      el("div", { class: "field" },
        el("label", {}, "عنوان"),
        el("input", { class: "input", maxlength: "200", value: book.title })
      ),
      el("div", { class: "field" },
        el("label", {}, "نویسنده"),
        el("input", { class: "input", maxlength: "200", value: book.author || "" })
      ),
      el("div", { class: "field" },
        el("label", {}, "تعداد صفحات"),
        el("input", {
          class: "input",
          type: "number",
          min: "1",
          max: "100000",
          inputmode: "numeric",
          value: book.total_pages || "",
        })
      ),
      el("button", {
        class: "btn btn--secondary",
        type: "button",
        onclick: async (e) => {
          const card = e.target.closest(".card");
          const inputs = card.querySelectorAll("input");
          const title = inputs[0].value;
          const author = inputs[1].value || null;
          const total_pages = inputs[2].value ? Number(inputs[2].value) : null;

          e.target.disabled = true;
          try {
            const body = { title, author };
            if (total_pages) body.total_pages = total_pages;
            await api.put(`/api/v1/me/library/${book.id}`, body);
            toast("کتاب به‌روزرسانی شد");
            haptics.success();
            currentBook = await api.get(`/api/v1/me/library/${book.id}`);
            renderBookDetailScreen(book.id).then((newContent) => container.replaceWith(newContent));
          } catch (err) {
            toast(err.message, true);
            haptics.error();
            e.target.disabled = false;
          }
        }
      }, icon("edit", 18), "ذخیره تغییرات")
    )
  );

  // Archive/Restore button
  fragment.appendChild(
    el("button", {
      class: `btn ${isArchived ? "btn--secondary" : "btn--danger"} book-detail-actions`,
      type: "button",
      onclick: async () => {
        const originalStatus = currentBook.status;
        // Optimistic UI
        currentBook.status = isArchived ? "reading" : "archived";
        const btn = container.querySelector(".book-detail-actions");
        if (btn) {
          btn.textContent = isArchived ? "بایگانی کتاب" : "بازگردانی به کتابخانه";
          btn.className = `btn ${isArchived ? "btn--danger" : "btn--secondary"} book-detail-actions`;
        }
        try {
          if (isArchived) {
            await api.post(`/api/v1/me/library/${book.id}/restore`);
            toast("به کتابخانه برگشت");
          } else {
            if (!confirm("این کتاب بایگانی شود؟")) return;
            await api.post(`/api/v1/me/library/${book.id}/archive`);
            toast("بایگانی شد");
          }
          haptics.success();
          navigate("#library");
        } catch (err) {
          // Rollback
          currentBook.status = originalStatus;
          if (btn) {
            btn.textContent = originalStatus === "archived" ? "بازگردانی به کتابخانه" : "بایگانی کتاب";
            btn.className = `btn ${originalStatus === "archived" ? "btn--secondary" : "btn--danger"} book-detail-actions`;
          }
          toast(err.message, true);
          haptics.error();
        }
      }
    }, isArchived ? "بازگردانی به کتابخانه" : "بایگانی کتاب")
  );

  return fragment;
}

function getStatusLabel(status) {
  const labels = {
    reading: "در حال مطالعه",
    finished: "پایان‌یافته",
    planned: "شروع‌نشده",
    archived: "بایگانی",
  };
  return labels[status] || status;
}

function createBookDetailSkeleton() {
  return createSkeleton({ variant: "book-detail" });
}

function navigate(hash) {
  if (window.__BOOKZMA_ROUTER__) {
    window.__BOOKZMA_ROUTER__.navigate(hash);
  } else {
    window.location.hash = hash;
  }
}

// Export for global access
window.__BOOKZMA_BOOK_DETAIL_SCREEN__ = { render: renderBookDetailScreen };