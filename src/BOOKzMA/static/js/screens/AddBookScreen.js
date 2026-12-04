/**
 * Add Book Screen
 */

import { api } from "../api.js";
import { haptics } from "../haptics.js";
import { createEmptyState } from "../components/EmptyState.js";
import { el, toast, icon } from "../utils.js";

export async function renderAddBookScreen() {
  const container = document.createElement("div");
  container.className = "screen add-book-screen";
  container.setAttribute("role", "main");
  container.setAttribute("aria-label", "افزودن کتاب");

  const titleInput = el("input", { class: "input", maxlength: "200", placeholder: "مثلاً سواد و زندگی" });
  const authorInput = el("input", { class: "input", maxlength: "200", placeholder: "نام نویسنده" });
  const totalInput = el("input", { class: "input", type: "number", min: "1", max: "100000", inputmode: "numeric", placeholder: "تعداد صفحات" });

  container.appendChild(
    el("div", { class: "card" },
      el("div", { class: "field" }, el("label", {}, "عنوان کتاب"), titleInput)
    )
  );
  container.appendChild(
    el("div", { class: "card" },
      el("div", { class: "field" }, el("label", {}, "نویسنده (اختیاری)"), authorInput)
    )
  );
  container.appendChild(
    el("div", { class: "card" },
      el("div", { class: "field" }, el("label", {}, "تعداد صفحات (اختیاری)"), totalInput)
    )
  );
  container.appendChild(
    el("button", {
      class: "btn",
      type: "button",
      onclick: async (e) => {
        e.target.disabled = true;
        try {
          const body = { title: titleInput.value, author: authorInput.value || null };
          if (totalInput.value) body.total_pages = Number(totalInput.value);
          await api.post("/api/v1/me/library", body);
          toast("کتاب افزوده شد");
          haptics.success();
          navigate("#library");
        } catch (err) {
          toast(err.message, true);
          haptics.error();
          e.target.disabled = false;
        }
      }
    }, icon("plus", 20), "افزودن کتاب")
  );

  return container;
}

function navigate(hash) {
  if (window.__BOOKZMA_ROUTER__) {
    window.__BOOKZMA_ROUTER__.navigate(hash);
  } else {
    window.location.hash = hash;
  }
}

window.__BOOKZMA_ADD_BOOK_SCREEN__ = { render: renderAddBookScreen };