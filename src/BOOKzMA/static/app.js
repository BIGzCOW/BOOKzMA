"use strict";

const tg = window.Telegram && window.Telegram.WebApp ? window.Telegram.WebApp : null;
if (tg) {
  tg.ready();
  tg.expand();
  try { tg.setHeaderColor && tg.setHeaderColor("#0e1014"); } catch (e) { /* ignore */ }
}

const state = { jwt: null, tab: "home", stack: [], pagesKey: null, user: null };

const content = document.getElementById("content");
const topbar = document.getElementById("topbar");
const screenTitle = document.getElementById("screenTitle");
const backBtn = document.getElementById("backBtn");
const tabbar = document.getElementById("tabbar");
const avatar = document.getElementById("avatar");
const toastEl = document.getElementById("toast");

const ICONS = {
  plus: '<path d="M12 5v14M5 12h14"/>',
  flame: '<path d="M12 3c1 3 3 4 3 7a3 3 0 0 1-6 0c0-1 .4-2 1-2.5C9 10 8 12 8 14a4 4 0 0 0 8 0c0-4-2-6-4-11z"/>',
  check: '<path d="M5 13l4 4L19 7"/>',
  clock: '<circle cx="12" cy="12" r="8"/><path d="M12 8v4l3 2"/>',
  trophy: '<path d="M8 4h8v3a4 4 0 0 1-8 0z"/><path d="M8 5H5v2a3 3 0 0 0 3 3M16 5h3v2a3 3 0 0 1-3 3M10 14h4M9 20h6M12 14v3"/>',
  book: '<path d="M5 4h11a2 2 0 0 1 2 2v14H7a2 2 0 0 1-2-2z"/><path d="M7 4v16"/>',
  chart: '<path d="M4 19V9M10 19V5M16 19v-7M22 19H2"/>',
  user: '<circle cx="12" cy="8" r="3.4"/><path d="M5.5 20a6.5 6.5 0 0 1 13 0"/>',
  users: '<circle cx="9" cy="8" r="3"/><path d="M3 19a6 6 0 0 1 12 0"/><path d="M16 6a3 3 0 0 1 0 6M17 19a6 6 0 0 0-2-4.5"/>',
  grid: '<rect x="4" y="4" width="7" height="7" rx="2"/><rect x="13" y="4" width="7" height="7" rx="2"/><rect x="4" y="13" width="7" height="7" rx="2"/><rect x="13" y="13" width="7" height="7" rx="2"/>',
  help: '<circle cx="12" cy="12" r="8"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.8.4-1 .9-1 1.7"/><path d="M12 17h.01"/>',
  trash: '<path d="M5 7h14M9 7V5h6v2M7 7l1 12h8l1-12"/>',
  edit: '<path d="M4 20h4L18 10l-4-4L4 16z"/><path d="M13 5l4 4"/>',
  download: '<path d="M12 4v10M8 12l4 4 4-4M5 20h14"/>',
  search: '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-3.2-3.2"/>',
  snow: '<path d="M12 3v18M4.5 7.5l15 9M19.5 7.5l-15 9"/>',
  chevron: '<path d="M15 6l-6 6 6 6"/>',
  target: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/>',
};

function icon(name, size) {
  const span = document.createElement("span");
  span.style.display = "inline-flex";
  span.innerHTML =
    '<svg viewBox="0 0 24 24" width="' + (size || 22) + '" height="' + (size || 22) +
    '" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
    (ICONS[name] || "") + "</svg>";
  return span;
}

function faNum(value) {
  return Number(value).toLocaleString("fa-IR");
}

function jalali(value) {
  if (!value) return "";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return "";
  return new Intl.DateTimeFormat("fa-IR-u-ca-persian", { day: "numeric", month: "long" }).format(d);
}

function el(tag, props) {
  const node = document.createElement(tag);
  if (props) {
    for (const [key, value] of Object.entries(props)) {
      if (value === null || value === undefined || value === false) continue;
      if (key === "class") node.className = value;
      else if (key === "dataset") Object.assign(node.dataset, value);
      else if (key === "style") node.setAttribute("style", value);
      else if (key.startsWith("on") && typeof value === "function") node.addEventListener(key.slice(2).toLowerCase(), value);
      else node.setAttribute(key, value === true ? "" : value);
    }
  }
  for (let i = 2; i < arguments.length; i++) {
    const child = arguments[i];
    if (child === null || child === undefined || child === false) continue;
    if (Array.isArray(child)) {
      for (const c of child) if (c !== null && c !== undefined && c !== false) node.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    } else {
      node.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
    }
  }
  return node;
}

let toastTimer = null;
function toast(message, isError) {
  toastEl.textContent = message;
  toastEl.className = "toast" + (isError ? " err" : "");
  void toastEl.offsetWidth;
  toastEl.classList.add("show");
  toastEl.hidden = false;
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toastEl.classList.remove("show"), 2400);
}

async function auth() {
  const initData = tg && tg.initData ? tg.initData : "";
  const response = await fetch("/api/v1/auth/telegram", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ init_data: initData }),
  });
  if (!response.ok) throw new Error("auth failed");
  const data = await response.json();
  state.jwt = data.access_token;
}

async function api(path, options) {
  const opts = Object.assign({}, options || {});
  opts.headers = Object.assign({}, (options && options.headers) || {});
  if (opts.body && typeof opts.body !== "string") {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(opts.body);
  }
  const send = () => fetch(path, Object.assign({}, opts, { headers: Object.assign({}, opts.headers, { Authorization: "Bearer " + state.jwt }) }));
  let response = await send();
  if (response.status === 401) {
    await auth();
    response = await send();
  }
  if (!response.ok) {
    let detail = "خطا رخ داد";
    try { const body = await response.json(); detail = body.detail || detail; } catch (e) { /* ignore */ }
    const error = new Error(detail);
    error.status = response.status;
    throw error;
  }
  if (response.status === 204) return null;
  const type = response.headers.get("content-type") || "";
  return type.includes("application/json") ? response.json() : response;
}

function openScreen(title, renderFn) {
  state.stack.push({ title, renderFn });
  render();
}
function goBack() {
  if (state.stack.length) { state.stack.pop(); render(); }
}
function setTab(tab) {
  state.tab = tab;
  state.stack = [];
  render();
}

const TAB_TITLES = { home: "خانه", library: "کتابخانه", search: "جستجو", insights: "بینش", profile: "پروفایل" };
const ROOT = { home: homeScreen, library: libraryScreen, search: searchScreen, insights: insightsScreen, profile: profileScreen };

function renderChrome() {
  const onRoot = state.stack.length === 0;
  if (onRoot) {
    topbar.hidden = true;
    tabbar.hidden = false;
  } else {
    topbar.hidden = false;
    tabbar.hidden = true;
    screenTitle.textContent = state.stack[state.stack.length - 1].title;
  }
  for (const b of tabbar.querySelectorAll(".tab")) b.classList.toggle("active", b.dataset.tab === state.tab && onRoot);
  if (state.user) {
    const name = state.user.display_name || state.user.username || "ب";
    avatar.textContent = name.trim().charAt(0) || "ب";
  }
}

function render() {
  renderChrome();
  content.replaceChildren();
  const current = state.stack.length ? state.stack[state.stack.length - 1] : null;
  content.appendChild(current ? current.renderFn() : ROOT[state.tab]());
}

function card(props) {
  const rest = Array.prototype.slice.call(arguments, 2);
  return el.apply(null, ["div", Object.assign({ class: "card" }, props || {})].concat(rest));
}
function sectionHead(title, linkLabel, onClick) {
  return el("div", { class: "section-head" },
    el("h2", {}, title),
    linkLabel ? el("button", { class: "link", type: "button", onclick: onClick }, linkLabel) : null);
}
function statCard(num, label, tone) {
  return el("div", { class: "stat " + (tone || "") },
    el("div", { class: "num" }, faNum(num)),
    el("div", { class: "lbl" }, label));
}
function ring(pct, size, cls) {
  return el("div", { class: "ring " + (cls || ""), style: "--p:" + Math.max(0, Math.min(100, pct)) + ";" }, el("span", {}, faNum(pct) + "٪"));
}
function emptyState(em, text) {
  return el("div", { class: "empty" }, el("div", { class: "em" }, em), el("div", {}, text));
}
function skeletons(n) {
  const wrap = el("div", { class: "stack" });
  for (let i = 0; i < (n || 3); i++) wrap.appendChild(el("div", { class: "skel h" }));
  return wrap;
}
function loading() { return el("div", { class: "content" }, skeletons(3)); }

function settingsRow(ic, label, onClick, danger) {
  return el("div", { class: "item", onclick: onClick },
    el("div", { class: "ic", style: danger ? "color:var(--destructive);background:color-mix(in srgb,var(--destructive) 16%,transparent)" : null }, icon(ic, 20)),
    el("div", { class: "grow" }, el("h3", { style: "font-size:15px" }, label)),
    el("div", { class: "chev" }, icon("chevron", 18)));
}

/* ---------------- Home ---------------- */
function homeScreen() {
  const wrap = el("div", { class: "content" });
  wrap.appendChild(skeletons(2));
  const hour = new Date().getHours();
  const greet = hour < 12 ? "صبح بخیر" : hour < 17 ? "ظهر بخیر" : "عصر بخیر";
  const name = (state.user && (state.user.display_name || state.user.username)) || "دوست خوب";
  Promise.all([api("/api/v1/me/stats"), api("/api/v1/me/reading"), api("/api/v1/me/library?limit=50")])
    .then(([stats, reading, books]) => {
      wrap.replaceChildren();
      const homeAvatar = el("div", { class: "avatar" }, name.trim().charAt(0) || "ب");
      wrap.appendChild(el("div", { class: "row" },
        el("div", {}, el("div", { class: "muted" }, greet + "، " + name), el("h2", { style: "margin:2px 0 0;font-size:22px;font-weight:900" }, jalali(reading.date))),
        homeAvatar));
      const heroBtn = reading.read
        ? el("button", { class: "btn ghost", type: "button", disabled: true }, icon("check", 20), "امروز خوانده شد")
        : el("button", { class: "btn", type: "button", onclick: async (e) => {
            e.target.disabled = true;
            try { await api("/api/v1/me/read", { method: "POST" }); toast("امروز ثبت شد ✨"); render(); }
            catch (err) { toast(err.message, true); e.target.disabled = false; }
          } }, icon("check", 20), "ثبت مطالعه امروز");
      wrap.appendChild(el("div", { class: "hero" },
        el("div", { class: "eyebrow" }, "روزهای پیاپی مطالعه"),
        el("div", { class: "big" }, el("span", { class: "flame" }, "🔥 "), faNum(stats.streak)),
        el("div", { class: "sub" }, "رکورد تو: " + faNum(stats.longest_streak) + " روز"),
        el("div", { class: "hero-cta" }, heroBtn,
          el("button", { class: "btn ghost", type: "button", onclick: () => setTab("insights") }, "این هفته"))));
      wrap.appendChild(el("div", { class: "stat-grid" },
        statCard(stats.reading_books, "در حال مطالعه", "accent"),
        statCard(stats.finished_books, "پایان‌یافته", "success"),
        statCard(stats.pages_read, "صفحه خوانده‌شده"),
        statCard(stats.freeze_balance, "یخ استریک", "warn")));
      const reading_books = books.filter((b) => b.status === "reading");
      wrap.appendChild(sectionHead("کتاب‌های در حال مطالعه", books.length ? "همه" : null, () => setTab("library")));
      if (reading_books.length) {
        const sx = el("div", { class: "scroll-x" });
        for (const b of reading_books.slice(0, 8)) {
          sx.appendChild(el("div", { class: "book-mini", onclick: () => openScreen(b.title, () => bookDetailScreen(b.id)) },
            ring(b.progress_percent || 0, 52),
            el("h4", {}, b.title),
            el("div", { class: "muted" }, b.total_pages ? faNum(b.pages_read) + " / " + faNum(b.total_pages) : "بدون صفحه")));
        }
        wrap.appendChild(sx);
      } else {
        wrap.appendChild(card({}, emptyState("📚", "اولین کتابت را اضافه کن تا اینجا دیده شود")));
      }
      if ((stats.badges || []).length) {
        wrap.appendChild(sectionHead("نشان‌های تو", "همه", () => openScreen("نشان‌ها", badgesScreen)));
        const chips = el("div", { class: "chips" });
        for (const b of stats.badges) chips.appendChild(el("span", { class: "chip accent" }, icon("trophy", 16), b));
        wrap.appendChild(chips);
      }
      wrap.appendChild(el("div", { class: "stat-grid", style: "grid-template-columns:repeat(2,1fr)" },
        settingsTile("trophy", "رتبه‌بندی", leaderboardScreen),
        settingsTile("grid", "مسباک", mesbakScreen)));
      return wrap;
    })
    .catch((err) => { wrap.replaceChildren(card({}, emptyState("⚠️", err.message))); return wrap; });
  return wrap;
}

function settingsTile(ic, label, screen) {
  return el("div", { class: "item", onclick: () => openScreen(label, screen) },
    el("div", { class: "ic" }, icon(ic, 20)),
    el("div", { class: "grow" }, el("h3", { style: "font-size:14px" }, label)),
    el("div", { class: "chev" }, icon("chevron", 16)));
}

/* ---------------- Library ---------------- */
function libraryScreen() {
  const wrap = el("div", { class: "content" });
  wrap.appendChild(skeletons(3));
  api("/api/v1/me/library?limit=50").then((books) => {
    wrap.replaceChildren();
    wrap.appendChild(el("div", { class: "row" },
      el("div", {}, el("h2", { style: "margin:0;font-size:22px;font-weight:900" }, "کتابخانه من"), el("div", { class: "muted" }, faNum(books.length) + " کتاب")),
      el("button", { class: "iconbtn", type: "button", "aria-label": "افزودن", onclick: () => openScreen("افزودن کتاب", addBookScreen) }, icon("plus", 22))));
    if (!books.length) { wrap.appendChild(card({}, emptyState("📖", "هنوز کتابی نداری. اولین کتاب را اضافه کن."))); return; }
    const list = el("div", { class: "list" });
    for (const b of books) {
      const statusLabel = { reading: "در حال مطالعه", finished: "پایان‌یافته", planned: "شروع‌نشده", archived: "بایگانی" }[b.status] || b.status;
      list.appendChild(el("div", { class: "item", onclick: () => openScreen(b.title, () => bookDetailScreen(b.id)) },
        ring(b.progress_percent || 0, 48),
        el("div", { class: "grow" }, el("h3", {}, b.title), el("p", {}, [b.author, statusLabel].filter(Boolean).join(" · "))),
        el("div", { class: "chev" }, icon("chevron", 18))));
    }
    wrap.appendChild(list);
  }).catch((err) => wrap.replaceChildren(card({}, emptyState("⚠️", err.message))));
  return wrap;
}

function addBookScreen() {
  const wrap = el("div", { class: "content" });
  const title = el("input", { class: "input", maxlength: "200", placeholder: "مثلاً سواد و زندگی" });
  const author = el("input", { class: "input", maxlength: "200", placeholder: "نام نویسنده" });
  const total = el("input", { class: "input", type: "number", min: "1", max: "100000", inputmode: "numeric", placeholder: "تعداد صفحات" });
  wrap.appendChild(card({}, el("div", { class: "field" }, el("label", {}, "عنوان کتاب"), title)));
  wrap.appendChild(card({}, el("div", { class: "field" }, el("label", {}, "نویسنده (اختیاری)"), author)));
  wrap.appendChild(card({}, el("div", { class: "field" }, el("label", {}, "تعداد صفحات (اختیاری)"), total)));
  wrap.appendChild(el("button", { class: "btn", type: "button", onclick: async (e) => {
    e.target.disabled = true;
    try {
      const body = { title: title.value, author: author.value || null };
      if (total.value) body.total_pages = Number(total.value);
      await api("/api/v1/me/library", { method: "POST", body });
      toast("کتاب افزوده شد");
      state.stack.pop();
      render();
    } catch (err) { toast(err.message, true); e.target.disabled = false; }
  } }, icon("plus", 20), "افزودن کتاب"));
  return wrap;
}

function bookDetailScreen(bookId) {
  const wrap = el("div", { class: "content" });
  wrap.appendChild(skeletons(3));
  api("/api/v1/me/library/" + bookId).then((book) => {
    wrap.replaceChildren();
    if (!state.pagesKey) state.pagesKey = newId();
    wrap.appendChild(card({}, el("div", { class: "row" },
      el("div", {}, el("h2", { style: "margin:0;font-size:20px;font-weight:900" }, book.title), el("div", { class: "muted" }, book.author || "")),
      ring(book.progress_percent || 0, 76, "lg"))));
    const pages = el("input", { class: "input", type: "number", min: "1", max: "100000", inputmode: "numeric", placeholder: "چند صفحه خواندی؟" });
    wrap.appendChild(card({}, el("div", { class: "field" }, el("label", {}, "ثبت مطالعه"), pages),
      el("button", { class: "btn", type: "button", onclick: async (e) => {
        e.target.disabled = true;
        try {
          const result = await api("/api/v1/me/library/" + bookId + "/pages", { method: "POST", body: { pages_read: Number(pages.value), idempotency_key: state.pagesKey } });
          state.pagesKey = newId();
          if (result.streak) toast((result.status === "duplicate" ? "قبلاً ثبت شده بود" : "مطالعه ثبت شد") + " · " + faNum(result.streak) + " روز");
          else toast(result.status === "duplicate" ? "قبلاً ثبت شده بود" : "مطالعه ثبت شد");
          render();
        } catch (err) { toast(err.message, true); e.target.disabled = false; }
      } }, icon("check", 20), "ثبت صفحات")));
    const note = el("textarea", { class: "input", rows: "3", maxlength: "3500", placeholder: "یادداشت شخصی…" });
    note.value = book.note || "";
    wrap.appendChild(card({}, el("div", { class: "field" }, el("label", {}, "یادداشت"), note),
      el("button", { class: "btn secondary", type: "button", onclick: async (e) => {
        e.target.disabled = true;
        try { await api("/api/v1/me/library/" + bookId, { method: "PUT", body: { note: note.value } }); toast("یادداشت ذخیره شد"); }
        catch (err) { toast(err.message, true); } finally { e.target.disabled = false; }
      } }, "ذخیره یادداشت")));
    const titleInput = el("input", { class: "input", maxlength: "200" }); titleInput.value = book.title;
    const authorInput = el("input", { class: "input", maxlength: "200" }); authorInput.value = book.author || "";
    const totalInput = el("input", { class: "input", type: "number", min: "1", max: "100000", inputmode: "numeric" });
    if (book.total_pages) totalInput.value = book.total_pages;
    wrap.appendChild(card({}, el("div", { class: "field" }, el("label", {}, "عنوان"), titleInput),
      el("div", { class: "field" }, el("label", {}, "نویسنده"), authorInput),
      el("div", { class: "field" }, el("label", {}, "تعداد صفحات"), totalInput),
      el("button", { class: "btn secondary", type: "button", onclick: async (e) => {
        e.target.disabled = true;
        try {
          const body = { title: titleInput.value, author: authorInput.value || null };
          if (totalInput.value) body.total_pages = Number(totalInput.value);
          await api("/api/v1/me/library/" + bookId, { method: "PUT", body });
          toast("کتاب به‌روزرسانی شد"); render();
        } catch (err) { toast(err.message, true); e.target.disabled = false; }
      } }, icon("edit", 18), "ذخیره تغییرات")));
    const archived = book.status === "archived";
    wrap.appendChild(el("button", { class: "btn " + (archived ? "secondary" : "danger"), type: "button", onclick: async () => {
      try {
        if (archived) { await api("/api/v1/me/library/" + bookId + "/restore", { method: "POST" }); toast("به کتابخانه برگشت"); }
        else { if (!confirm("این کتاب بایگانی شود؟")) return; await api("/api/v1/me/library/" + bookId + "/archive", { method: "POST" }); toast("بایگانی شد"); }
        state.stack.pop(); render();
      } catch (err) { toast(err.message, true); }
    } }, archived ? "بازگردانی به کتابخانه" : "بایگانی کتاب"));
  }).catch((err) => wrap.replaceChildren(card({}, emptyState("⚠️", err.message))));
  return wrap;
}

/* ---------------- Search ---------------- */
function searchScreen() {
  const wrap = el("div", { class: "content" });
  const input = el("input", { class: "input", placeholder: "جستجوی کتاب در کاتالوگ", inputmode: "search" });
  const results = el("div", { class: "stack" });
  wrap.appendChild(el("div", { style: "position:relative" }, input));
  wrap.appendChild(results);
  let timer = null;
  input.addEventListener("input", () => { if (timer) clearTimeout(timer); timer = setTimeout(() => runSearch(input.value.trim()), 350); });
  async function runSearch(q) {
    results.replaceChildren();
    if (q.length < 2) { results.appendChild(card({}, emptyState("🔍", "برای جستجو حداقل دو حرف بنویس"))); return; }
    results.appendChild(skeletons(2));
    try {
      const data = await api("/api/v1/me/catalog/search?q=" + encodeURIComponent(q));
      results.replaceChildren();
      if (!data.results.length) { results.appendChild(card({}, emptyState("📭", "نتیجه‌ای یافت نشد"))); return; }
      for (const hit of data.results) results.appendChild(catalogItem(hit));
    } catch (err) { results.replaceChildren(card({}, emptyState("⚠️", err.message))); }
  }
  results.appendChild(card({}, emptyState("🔍", "برای جستجو حداقل دو حرف بنویس")));
  return wrap;
}

function catalogItem(hit) {
  return el("div", { class: "item static" },
    el("div", { class: "ic" }, icon("book", 20)),
    el("div", { class: "grow" }, el("h3", {}, hit.file_name || hit.caption_preview || "کتاب"), el("p", {}, hit.mime_type || "")),
    el("button", { class: "btn secondary sm", type: "button", style: "width:auto", onclick: async (e) => {
      e.target.disabled = true;
      try { await api("/api/v1/me/catalog/add/" + hit.message_id, { method: "POST" }); toast("به کتابخانه افزوده شد"); }
      catch (err) { toast(err.message, true); } finally { e.target.disabled = false; }
    } }, icon("plus", 16), "افزودن"));
}

/* ---------------- Insights ---------------- */
function insightsScreen() {
  const wrap = el("div", { class: "content" });
  wrap.appendChild(skeletons(2));
  api("/api/v1/me/weekly-summary").then((summary) => {
    wrap.replaceChildren();
    wrap.appendChild(el("div", {}, el("h2", { style: "margin:0;font-size:22px;font-weight:900" }, "بینش مطالعه"), el("div", { class: "muted" }, faNum(summary.days_read) + " روز مطالعه این هفته")));
    const strip = el("div", { class: "week-strip" });
    for (const day of summary.days) {
      const cls = "week-cell" + (day.read ? " read" : day.frozen ? " frozen" : day.date === summary.today ? " today" : "");
      strip.appendChild(el("div", { class: cls }, el("div", { class: "d" }, jalali(day.date)), el("div", {}, day.read ? "✓" : day.frozen ? "🛡" : "")));
    }
    wrap.appendChild(card({}, strip));
    wrap.appendChild(el("button", { class: "btn", type: "button", onclick: async (e) => {
      e.target.disabled = true; e.target.textContent = "در حال ساخت…";
      try {
        const response = await api("/api/v1/me/insights/card");
        const blob = await response.blob();
        const url = URL.createObjectURL(blob);
        wrap.appendChild(el("img", { class: "card-img", src: url, alt: "کارت هفتگی" }));
        toast("کارت آماده شد");
      } catch (err) { toast(err.message, true); }
      finally { e.target.disabled = false; e.target.innerHTML = ""; e.target.appendChild(icon("chart", 20)); e.target.appendChild(document.createTextNode("ساخت کارت هفتگی")); }
    } }, icon("chart", 20), "ساخت کارت هفتگی"));
  }).catch((err) => wrap.replaceChildren(card({}, emptyState("⚠️", err.message))));
  return wrap;
}

/* ---------------- Profile ---------------- */
function profileScreen() {
  const wrap = el("div", { class: "content" });
  wrap.appendChild(skeletons(2));
  api("/api/v1/me").then((user) => {
    state.user = user;
    wrap.replaceChildren();
    const zones = ["Asia/Tehran", "Asia/Kabul", "Europe/Istanbul", "Asia/Dubai", "Europe/Berlin", "Europe/London", "America/Toronto", "America/New_York"];
    const name = user.display_name || user.username || "خواننده";
    wrap.appendChild(card({}, el("div", { class: "row" },
      el("div", { class: "avatar", style: "width:56px;height:56px;font-size:24px" }, name.trim().charAt(0)),
      el("div", { class: "grow" }, el("h2", { style: "margin:0;font-size:18px;font-weight:900" }, name), el("div", { class: "muted" }, user.username ? "@" + user.username : "کاربر بوک‌زما")))));
    const select = el("select", { class: "input" }, zones.map((z) => el("option", { value: z, selected: z === user.timezone ? true : null }, z)));
    wrap.appendChild(card({}, el("div", { class: "field" }, el("label", {}, "منطقهٔ زمانی"), select),
      el("button", { class: "btn secondary", type: "button", onclick: async (e) => {
        e.target.disabled = true;
        try { await api("/api/v1/me/timezone", { method: "PUT", body: { timezone: select.value } }); toast("ذخیره شد"); }
        catch (err) { toast(err.message, true); } finally { e.target.disabled = false; }
      } }, "ذخیره منطقهٔ زمانی")));
    wrap.appendChild(sectionHead("ابزارها"));
    const s = el("div", { class: "card settings" });
    s.appendChild(settingsRow("clock", "یادآورها", () => openScreen("یادآورها", remindersScreen)));
    s.appendChild(settingsRow("grid", "مسباک", () => openScreen("مسباک", mesbakScreen)));
    s.appendChild(settingsRow("users", "رفقای مطالعه", () => openScreen("رفقای مطالعه", buddiesScreen)));
    s.appendChild(settingsRow("trophy", "رتبه‌بندی مطالعه", () => openScreen("رتبه‌بندی", leaderboardScreen)));
    s.appendChild(settingsRow("trophy", "نشان‌ها", () => openScreen("نشان‌ها", badgesScreen)));
    s.appendChild(settingsRow("help", "پشتیبانی", () => openScreen("پشتیبانی", supportScreen)));
    wrap.appendChild(s);
    wrap.appendChild(el("a", { class: "btn secondary", href: "/api/v1/me/export", style: "text-decoration:none" }, icon("download", 20), "دریافت داده‌ها (CSV)"));
    wrap.appendChild(el("button", { class: "btn danger", type: "button", onclick: async () => {
      if (!confirm("حساب و همهٔ داده‌هایت برای همیشه حذف شود؟")) return;
      try { await api("/api/v1/me", { method: "DELETE" }); toast("حساب حذف شد"); if (tg && tg.close) tg.close(); }
      catch (err) { toast(err.message, true); }
    } }, icon("trash", 20), "حذف حساب دائمی"));
  }).catch((err) => wrap.replaceChildren(card({}, emptyState("⚠️", err.message))));
  return wrap;
}

/* ---------------- Reminders ---------------- */
function remindersScreen() {
  const wrap = el("div", { class: "content" });
  wrap.appendChild(skeletons(2));
  api("/api/v1/me/reminders").then((items) => {
    wrap.replaceChildren();
    if (!items.length) wrap.appendChild(card({}, emptyState("⏰", "یادآوری نداری")));
    const list = el("div", { class: "list" });
    for (const item of items) {
      list.appendChild(el("div", { class: "item" },
        el("div", { class: "ic" }, icon("clock", 20)),
        el("div", { class: "grow" }, el("h3", {}, item.time)),
        el("button", { class: "btn danger sm", style: "width:auto", type: "button", onclick: async () => {
          try { await api("/api/v1/me/reminders/" + item.id, { method: "DELETE" }); toast("حذف شد"); render(); } catch (err) { toast(err.message, true); }
        } }, icon("trash", 16))));
    }
    wrap.appendChild(list);
    const time = el("input", { class: "input", type: "time" });
    wrap.appendChild(card({}, el("div", { class: "field" }, el("label", {}, "افزودن یادآور"), time),
      el("button", { class: "btn", type: "button", onclick: async (e) => {
        e.target.disabled = true;
        try { await api("/api/v1/me/reminders", { method: "POST", body: { time: time.value } }); toast("افزوده شد"); render(); }
        catch (err) { toast(err.message, true); e.target.disabled = false; }
      } }, icon("plus", 20), "افزودن")));
  }).catch((err) => wrap.replaceChildren(card({}, emptyState("⚠️", err.message))));
  return wrap;
}

/* ---------------- Mesbak ---------------- */
function mesbakScreen() {
  const wrap = el("div", { class: "content" });
  wrap.appendChild(skeletons(2));
  Promise.all([api("/api/v1/me/mesbak/profile"), api("/api/v1/me/mesbak/stats"), api("/api/v1/me/mesbak/reminders")])
    .then(([profile, stats, reminders]) => {
      wrap.replaceChildren();
      wrap.appendChild(el("div", { class: "hero" },
        el("div", { class: "eyebrow" }, "مسباک"),
        el("div", { class: "big" }, faNum(stats.completed_count)),
        el("div", { class: "sub" }, profile.enabled ? "روز کامل · هدف روزانه " + faNum(profile.daily_goal) : "فعال نیست")));
      if (profile.enabled) {
        const slots = el("div", { class: "row", style: "flex-wrap:wrap;gap:10px" });
        for (let i = 1; i <= profile.daily_goal; i++) {
          slots.appendChild(el("button", { class: "btn secondary", style: "width:auto;flex:1;min-width:90px", type: "button", onclick: async (e) => {
            e.target.disabled = true;
            try { await api("/api/v1/me/mesbak/entries", { method: "POST", body: { slot: i } }); toast("جلسه ثبت شد"); render(); }
            catch (err) { toast(err.message, true); e.target.disabled = false; }
          } }, "جلسه " + faNum(i)));
        }
        wrap.appendChild(card({}, el("div", { class: "field" }, el("label", {}, "ثبت جلسه"), slots)));
      }
      const goalSelect = el("select", { class: "input" }, [1, 2, 3, 4, 5].map((g) => el("option", { value: g, selected: g === profile.daily_goal ? true : null }, faNum(g))));
      const timeInputs = [];
      const timesWrap = el("div", {});
      for (let i = 0; i < 5; i++) {
        const t = el("input", { class: "input", type: "time" });
        if (reminders[i]) t.value = reminders[i].time;
        timeInputs.push(t);
        timesWrap.appendChild(el("div", { class: "field" }, el("label", {}, "زمان " + faNum(i + 1)), t));
      }
      wrap.appendChild(card({}, el("div", { class: "field" }, el("label", {}, "هدف روزانه"), goalSelect), timesWrap,
        el("button", { class: "btn", type: "button", onclick: async (e) => {
          e.target.disabled = true;
          try { const times = timeInputs.map((x) => x.value).filter(Boolean); await api("/api/v1/me/mesbak/profile", { method: "POST", body: { daily_goal: Number(goalSelect.value), times } }); toast("تنظیمات ذخیره شد"); render(); }
          catch (err) { toast(err.message, true); e.target.disabled = false; }
        } }, "ذخیره تنظیمات")));
      if (reminders.length) {
        const list = el("div", { class: "list" });
        reminders.forEach((r) => list.appendChild(el("div", { class: "item" },
          el("div", { class: "ic" }, icon("clock", 20)),
          el("div", { class: "grow" }, el("h3", {}, "جلسه " + faNum(r.slot) + " · " + r.time)),
          el("button", { class: "btn danger sm", style: "width:auto", type: "button", onclick: async () => { await api("/api/v1/me/mesbak/reminders/" + r.slot, { method: "DELETE" }); toast("حذف شد"); render(); } }, icon("trash", 16)))));
        wrap.appendChild(card({}, list));
      }
    }).catch((err) => wrap.replaceChildren(card({}, emptyState("⚠️", err.message))));
  return wrap;
}

/* ---------------- Buddies ---------------- */
function buddiesScreen() {
  const wrap = el("div", { class: "content" });
  wrap.appendChild(skeletons(2));
  api("/api/v1/me/buddies").then((pairs) => {
    wrap.replaceChildren();
    if (!pairs.length) { wrap.appendChild(card({}, emptyState("🤝", "رفیق فعالی نداری"))); return; }
    const list = el("div", { class: "list" });
    for (const pair of pairs) {
      list.appendChild(el("div", { class: "item" },
        el("div", { class: "ic" }, icon("users", 20)),
        el("div", { class: "grow" }, el("h3", {}, pair.display_name || "کاربر")),
        el("button", { class: "btn danger sm", style: "width:auto", type: "button", onclick: async () => {
          if (!confirm("هم‌یاری تمام شود؟")) return;
          try { await api("/api/v1/me/buddies/" + pair.pair_id, { method: "DELETE" }); toast("تمام شد"); render(); } catch (err) { toast(err.message, true); }
        } }, "پایان")));
    }
    wrap.appendChild(list);
  }).catch((err) => wrap.replaceChildren(card({}, emptyState("⚠️", err.message))));
  return wrap;
}

/* ---------------- Support ---------------- */
function supportScreen() {
  const wrap = el("div", { class: "content" });
  wrap.appendChild(skeletons(2));
  api("/api/v1/me/support/tickets").then((tickets) => {
    wrap.replaceChildren();
    const category = el("input", { class: "input", maxlength: "32", placeholder: "موضوع (اختیاری)" });
    wrap.appendChild(card({}, el("div", { class: "field" }, el("label", {}, "تیکت جدید"), category),
      el("button", { class: "btn", type: "button", onclick: async (e) => {
        e.target.disabled = true;
        try { const t = await api("/api/v1/me/support/tickets", { method: "POST", body: { category: category.value || null } }); toast("تیکت #" + faNum(t.id) + " ساخته شد"); render(); }
        catch (err) { toast(err.message, true); e.target.disabled = false; }
      } }, icon("plus", 20), "ثبت تیکت")));
    if (!tickets.length) { wrap.appendChild(card({}, emptyState("🎫", "تیکتی نداری"))); return; }
    const list = el("div", { class: "list" });
    for (const t of tickets) {
      list.appendChild(el("div", { class: "item", onclick: () => openScreen("تیکت #" + faNum(t.id), () => supportDetailScreen(t.id)) },
        el("div", { class: "ic" }, icon("help", 20)),
        el("div", { class: "grow" }, el("h3", {}, "تیکت #" + faNum(t.id)), el("p", {}, (t.category || "عمومی") + " · " + t.status)),
        el("div", { class: "chev" }, icon("chevron", 18))));
    }
    wrap.appendChild(list);
  }).catch((err) => wrap.replaceChildren(card({}, emptyState("⚠️", err.message))));
  return wrap;
}

function supportDetailScreen(ticketId) {
  const wrap = el("div", { class: "content" });
  wrap.appendChild(skeletons(2));
  api("/api/v1/me/support/tickets/" + ticketId).then((t) => {
    wrap.replaceChildren();
    wrap.appendChild(card({}, el("div", { class: "row" },
      el("div", {}, el("h2", { style: "margin:0;font-size:18px;font-weight:900" }, "تیکت #" + faNum(t.id)), el("div", { class: "muted" }, (t.category || "عمومی") + " · " + t.status)),
      el("div", { class: "ic" }, icon("help", 22)))));
    wrap.appendChild(card({}, el("p", { class: "muted" }, faNum(t.message_count) + " پیام رد و بدل شده")));
    if (t.status !== "open") {
      wrap.appendChild(el("button", { class: "btn secondary", type: "button", onclick: async (e) => {
        e.target.disabled = true;
        try { await api("/api/v1/me/support/tickets/" + ticketId + "/reopen", { method: "PUT" }); toast("تیکت بازگشایی شد"); render(); }
        catch (err) { toast(err.message, true); e.target.disabled = false; }
      } }, "بازگشایی تیکت"));
    }
  }).catch((err) => wrap.replaceChildren(card({}, emptyState("⚠️", err.message))));
  return wrap;
}

/* ---------------- Leaderboard ---------------- */
function leaderboardScreen() {
  const wrap = el("div", { class: "content" });
  wrap.appendChild(skeletons(2));
  api("/api/v1/me/leaderboard").then((data) => {
    wrap.replaceChildren();
    if (!data.entries.length) { wrap.appendChild(card({}, emptyState("🏆", "هنوز کسی رکوردی ثبت نکرده"))); return; }
    const top = data.entries.slice(0, 3);
    const medals = ["🥇", "🥈", "🥉"];
    const order = [1, 0, 2];
    const podium = el("div", { class: "podium" });
    for (const idx of order) {
      const item = top[idx];
      if (!item) { podium.appendChild(el("div", {})); continue; }
      podium.appendChild(el("div", { class: "pos p" + (idx + 1) },
        el("div", { class: "medal" }, medals[idx]),
        el("div", { class: "nm" }, item.display_name || "کاربر"),
        el("div", { class: "st" }, faNum(item.streak) + " روز")));
    }
    wrap.appendChild(card({}, podium));
    const list = el("div", { class: "list" });
    data.entries.forEach((item, i) => {
      list.appendChild(el("div", { class: "item" + (item.is_me ? " me" : "") },
        el("div", { class: "ic", style: "font-weight:900" }, faNum(item.rank)),
        el("div", { class: "grow" }, el("h3", {}, (item.display_name || "کاربر") + (item.is_me ? " (تو)" : ""))),
        el("div", { class: "muted" }, faNum(item.streak) + " روز")));
    });
    wrap.appendChild(list);
    if (data.my_rank) wrap.appendChild(el("div", { class: "muted", style: "text-align:center" }, "رتیب تو: " + faNum(data.my_rank)));
  }).catch((err) => wrap.replaceChildren(card({}, emptyState("⚠️", err.message))));
  return wrap;
}

/* ---------------- Badges ---------------- */
function badgesScreen() {
  const wrap = el("div", { class: "content" });
  wrap.appendChild(skeletons(2));
  api("/api/v1/me/badges").then((badges) => {
    wrap.replaceChildren();
    if (!badges.length) { wrap.appendChild(card({}, emptyState("🏅", "هنوز نشانی نگرفته‌ای"))); return; }
    const grid = el("div", { class: "stat-grid", style: "grid-template-columns:repeat(2,1fr)" });
    for (const b of badges) {
      grid.appendChild(el("div", { class: "badge-card" }, el("div", { class: "em" }, "🏅"), el("div", { style: "font-weight:800;font-size:14px" }, b.label || b.code)));
    }
    wrap.appendChild(grid);
  }).catch((err) => wrap.replaceChildren(card({}, emptyState("⚠️", err.message))));
  return wrap;
}

function newId() {
  if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    return (c === "x" ? r : (r & 0x3) | 0x8).toString(16);
  });
}

backBtn.addEventListener("click", goBack);
for (const b of tabbar.querySelectorAll(".tab")) b.addEventListener("click", () => setTab(b.dataset.tab));

auth()
  .then(() => api("/api/v1/me"))
  .then((user) => { state.user = user; tabbar.hidden = false; render(); })
  .catch(() => { content.replaceChildren(el("div", { class: "empty" }, el("div", { class: "em" }, "🔒"), el("div", {}, "اتصال ناموفق بود؛ برنامه را از داخل تلگرام باز کن"))); });