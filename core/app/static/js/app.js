/* FitLife — веб-клиент (SPA без фреймворков). Все проверки прав дублируются на сервере. */
"use strict";

// ===================== Утилиты =====================
// replaceChildren: разворачиваем массивы и пропускаем пустые значения (как в h())
const _replaceChildren = Element.prototype.replaceChildren;
Element.prototype.replaceChildren = function (...kids) {
  return _replaceChildren.apply(this, kids.flat(9).filter((k) => k !== null && k !== undefined && k !== false));
};
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];

function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else if (k === "html") el.innerHTML = v;
    else if (k === "style") el.style.cssText = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const k of kids.flat(9)) {
    if (k === null || k === undefined || k === false) continue;
    el.append(k instanceof Node ? k : document.createTextNode(String(k)));
  }
  return el;
}

const ICONS = {
  home: '<path d="M3 11l9-8 9 8"/><path d="M5 10v10h14V10"/>',
  users: '<circle cx="9" cy="8" r="4"/><path d="M2 21c0-4 3-6 7-6s7 2 7 6"/><path d="M16 4a4 4 0 010 8M22 21c0-3-2-5-4-6"/>',
  card: '<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M2 10h20"/>',
  wallet: '<path d="M3 7h16a2 2 0 012 2v9a2 2 0 01-2 2H3z"/><path d="M3 7l12-4v4M16 14h2"/>',
  calendar: '<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M8 2v4M16 2v4M3 10h18"/>',
  check: '<path d="M4 12l5 5L20 6"/>',
  login: '<path d="M15 3h4a2 2 0 012 2v14a2 2 0 01-2 2h-4"/><path d="M10 17l5-5-5-5M15 12H3"/>',
  dumbbell: '<path d="M6 7v10M18 7v10M3 10v4M21 10v4M6 12h12"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-7 8-7s8 3 8 7"/>',
  building: '<rect x="4" y="3" width="16" height="18" rx="1"/><path d="M9 7h1M14 7h1M9 11h1M14 11h1M10 21v-4h4v4"/>',
  list: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
  tag: '<path d="M20 12l-8 8-9-9V3h8z"/><circle cx="7.5" cy="7.5" r="1.5"/>',
  wrench: '<path d="M14 6a4 4 0 005 5l-9 9a2 2 0 01-3-3z"/>',
  chart: '<path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/>',
  shield: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/>',
  log: '<path d="M6 3h9l5 5v13H6z"/><path d="M14 3v6h6M9 13h7M9 17h7"/>',
  database: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M19 12a7 7 0 00-.1-1.2l2-1.6-2-3.4-2.4 1a7 7 0 00-2-1.2L14 3h-4l-.5 2.6a7 7 0 00-2 1.2l-2.4-1-2 3.4 2 1.6a7 7 0 000 2.4l-2 1.6 2 3.4 2.4-1a7 7 0 002 1.2L10 21h4l.5-2.6a7 7 0 002-1.2l2.4 1 2-3.4-2-1.6c.1-.4.1-.8.1-1.2z"/>',
  palette: '<path d="M12 3a9 9 0 100 18c1 0 1.5-.8 1.5-1.5 0-1.2-1-1.5-1-2.5s.8-1.5 2-1.5H17a4 4 0 004-4c0-4.7-4-8.5-9-8.5z"/><circle cx="7.5" cy="11" r="1"/><circle cx="10" cy="7" r="1"/><circle cx="15" cy="7.5" r="1"/>',
  logout: '<path d="M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4M16 17l5-5-5-5M21 12H9"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  download: '<path d="M12 3v12M7 10l5 5 5-5M4 21h16"/>',
  upload: '<path d="M12 21V9M7 14l5-5 5 5M4 3h16"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  moon: '<path d="M21 13A9 9 0 1111 3a7 7 0 0010 10z"/>',
  menu: '<path d="M3 6h18M3 12h18M3 18h18"/>',
  x: '<path d="M18 6L6 18M6 6l12 12"/>',
  save: '<path d="M5 3h11l3 3v15H5z"/><path d="M8 3v5h8M8 21v-7h8v7"/>',
  star: '<path d="M12 3l2.8 5.7 6.2.9-4.5 4.4 1 6.2L12 17.3 6.5 20.2l1-6.2L3 9.6l6.2-.9z"/>',
  key: '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M17 6l3 3"/>',
  help: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 015 .5c0 1.5-2.5 2-2.5 3.5M12 17h.01"/>',
  image: '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="M21 15l-5-5L5 21"/>',
  snow: '<path d="M12 2v20M4 6l16 12M20 6L4 18"/>',
  swim: '<path d="M2 18c2 0 2-1 4-1s2 1 4 1 2-1 4-1 2 1 4 1 2-1 4-1"/><circle cx="16" cy="6" r="2"/><path d="M4 14l5-5 3 3 3-3"/>',
};
const icon = (n) => {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("class", "i"); s.innerHTML = ICONS[n] || ICONS.list;
  return s;
};

const LABELS = {
  ACTIVE: "Активен", BLOCKED: "Заблокирован", FROZEN: "Заморожен", EXPIRED: "Истёк", CANCELLED: "Отменён",
  PLANNED: "Запланировано", DONE: "Проведено", BOOKED: "Записан",
  PAID: "Оплачен", REFUNDED: "Возвращён", CASH: "Наличные", CARD: "Карта", ONLINE: "Онлайн",
  GYM: "Тренажёрный", STUDIO: "Студия", POOL: "Бассейн", MARTIAL: "Единоборства", OK: "Исправно",
  REPAIR: "В ремонте", DECOMMISSIONED: "Списано", M: "Муж.", F: "Жен.", INSERT: "Добавление",
  UPDATE: "Изменение", DELETE: "Удаление", director: "Управляющий", club_admin: "Адм. клуба", accountant: "Бухгалтер", trainer: "Тренер",
  client: "Клиент",
};
const BADGE_KEYS = new Set(["status", "method", "level", "operation"]);
const MONEY_KEYS = new Set(["price", "amount", "total", "revenue", "hourly_rate", "cash", "card", "online", "avg_check",
  "price_paid", "personal_revenue", "cost", "monthly_depreciation", "accumulated_depreciation", "residual_value"]);
const ROLE_NAMES = { director: "Управляющий", club_admin: "Адм. клуба", accountant: "Бухгалтер", trainer: "Тренер", client: "Клиент" };

const S = { token: null, me: null, meta: [], settings: { theme: "light", date_format: "DD.MM.YYYY", number_format: "ru", page_size: 20 }, views: {} };
try { S.token = sessionStorage.getItem("fl_token"); } catch (e) { /* хранилище недоступно */ }

function toast(msg, type = "ok") {
  const t = h("div", { class: "toast " + type, role: "status" }, msg);
  $("#toasts").append(t);
  setTimeout(() => t.remove(), type === "error" ? 6000 : 3500);
}

class ApiErr extends Error { constructor(status, body) { super(body?.error?.message || "Ошибка " + status); this.status = status; this.body = body; } }

async function api(method, path, body, opts = {}) {
  const headers = {};
  if (S.token) headers.Authorization = "Bearer " + S.token;
  let payload = body;
  if (body && !(body instanceof FormData)) { headers["Content-Type"] = "application/json"; payload = JSON.stringify(body); }
  const r = await fetch(path, { method, headers, body: payload });
  if (opts.raw) { if (!r.ok) throw new ApiErr(r.status, await r.json().catch(() => null)); return r; }
  const data = r.status === 204 ? null : await r.json().catch(() => null);
  if (r.status === 401 && path !== "/api/auth/login") { logout(true); throw new ApiErr(401, data); }
  if (!r.ok) throw new ApiErr(r.status, data);
  return data;
}

async function download(path, fallbackName) {
  try {
    const r = await api("GET", path, null, { raw: true });
    const cd = r.headers.get("content-disposition") || "";
    let name = fallbackName;
    const m = cd.match(/filename\*=UTF-8''([^;]+)/) || cd.match(/filename=([^;]+)/);
    if (m) name = decodeURIComponent(m[1].replace(/"/g, ""));
    const blob = await r.blob();
    const a = h("a", { href: URL.createObjectURL(blob), download: name });
    document.body.append(a); a.click(); a.remove();
    toast("Файл сформирован: " + name);
  } catch (e) { toast(e.message, "error"); }
}

// ===================== Форматирование по настройкам пользователя =====================
const pad = (n) => String(n).padStart(2, "0");
function fmtDate(v) {
  if (!v) return "";
  const d = new Date(v.length === 10 ? v + "T00:00:00" : v);
  if (isNaN(d)) return v;
  const [Y, M, D] = [d.getFullYear(), pad(d.getMonth() + 1), pad(d.getDate())];
  return { "YYYY-MM-DD": `${Y}-${M}-${D}`, "MM/DD/YYYY": `${M}/${D}/${Y}` }[S.settings.date_format] || `${D}.${M}.${Y}`;
}
function fmtDT(v) { if (!v) return ""; const d = new Date(v); return isNaN(d) ? v : fmtDate(v) + " " + pad(d.getHours()) + ":" + pad(d.getMinutes()); }
function fmtNum(v, digits) {
  if (v === null || v === undefined || v === "") return "";
  const loc = S.settings.number_format === "en" ? "en-US" : "ru-RU";
  return Number(v).toLocaleString(loc, { maximumFractionDigits: digits ?? 2 });
}
const money = (v) => v === null || v === undefined ? "" : fmtNum(v, 0) + " ₽";
const isoDate = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const addDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };

function cell(key, v) {
  if (v === null || v === undefined) return "";
  if (typeof v === "boolean") return h("span", { class: "badge " + (v ? "yes" : "no") }, v ? "Да" : "Нет");
  if (BADGE_KEYS.has(key)) return h("span", { class: "badge " + v }, LABELS[v] || v);
  if (["hall_type", "gender", "role_code"].includes(key)) return LABELS[v] || v;
  if (typeof v === "object") return h("span", { class: "mono" }, JSON.stringify(v).slice(0, 120));
  if (/(date|_until|month)$/.test(key) || key === "registered_at") return fmtDate(v);
  if (/(_at|starts_at|ends_at)$/.test(key)) return fmtDT(v);
  if (MONEY_KEYS.has(key)) return money(v);
  if (typeof v === "number") return fmtNum(v);
  return String(v);
}

// ===================== Модальные окна =====================
let modalStack = [];
function modal(title, body, buttons = [], opts = {}) {
  const footer = h("footer", {}, buttons);
  const box = h("div", { class: "modal " + (opts.cls || ""), role: "dialog", "aria-modal": "true", "aria-label": title },
    h("header", {}, h("h2", {}, title), h("button", { class: "btn ghost sm", title: "Закрыть (Esc)", onclick: () => close() }, icon("x"))),
    h("div", { class: "body" }, body), buttons.length ? footer : null);
  const bg = h("div", { class: "modal-bg", onmousedown: (e) => { if (e.target === bg) close(); } }, box);
  const close = () => { bg.remove(); modalStack = modalStack.filter((m) => m !== api_); };
  const api_ = { el: box, close, onSave: opts.onSave };
  modalStack.push(api_);
  document.body.append(bg);
  setTimeout(() => { const f = $("input,select,textarea", box); if (f) f.focus(); }, 30);
  return api_;
}
function confirmDlg(title, text, okText = "Подтвердить", danger = false) {
  return new Promise((res) => {
    const m = modal(title, h("p", {}, text), [
      h("button", { class: "btn", onclick: () => { m.close(); res(false); } }, "Отмена"),
      h("button", { class: "btn " + (danger ? "danger" : "primary"), onclick: () => { m.close(); res(true); } }, okText)]);
  });
}

// ===================== Формы =====================
async function buildForm(fields, values = {}, readonly = false) {
  const grid = h("div", { class: "form-grid" });
  const inputs = {};
  for (const f of fields) {
    let inp;
    const v = values[f.name];
    if (f.type === "enum") {
      inp = h("select", { class: "input" }, h("option", { value: "" }, "—"),
        Object.entries(f.choices || {}).map(([k, l]) => h("option", { value: k, selected: v === k }, l)));
    } else if (f.type === "bool") {
      inp = h("select", { class: "input" }, h("option", { value: "true", selected: v !== false }, "Да"),
        h("option", { value: "false", selected: v === false }, "Нет"));
    } else if (f.type === "ref") {
      inp = h("select", { class: "input" }, h("option", { value: "" }, "—"));
      try {
        const items = await api("GET", "/api/lookup/" + f.ref);
        items.forEach((it) => inp.append(h("option", { value: it.id, selected: Number(v) === it.id }, it.title)));
        if (v && !items.some((it) => it.id === Number(v))) inp.append(h("option", { value: v, selected: true }, "№ " + v));
      } catch (e) { /* справочник недоступен роли */ }
    } else if (f.type === "text") {
      inp = h("textarea", { class: "input", maxlength: f.max || null }, v ?? "");
    } else {
      const type = { int: "number", num: "number", date: "date", datetime: "datetime-local", password: "password" }[f.type] || "text";
      let val = v ?? "";
      if (f.type === "datetime" && val) { const d = new Date(val); val = isoDate(d) + "T" + pad(d.getHours()) + ":" + pad(d.getMinutes()); }
      inp = h("input", { class: "input", type, value: val, maxlength: f.max || null, min: f.min ?? null, max: f.maxv ?? null,
        step: f.type === "num" ? "0.01" : null, autocomplete: f.type === "password" ? "new-password" : "off",
        placeholder: f.type === "password" && values.id ? "оставьте пустым, чтобы не менять" : (f.pattern_msg || "") });
    }
    if (readonly) inp.disabled = true;
    inp.id = "f_" + f.name;
    const wrap = h("div", { class: "field" + (f.type === "text" ? " wide" : "") },
      h("label", { for: inp.id }, f.label, f.required ? h("span", { class: "req" }, " *") : ""), inp, h("div", { class: "err" }));
    grid.append(wrap);
    inputs[f.name] = { f, inp, wrap };
  }
  return { el: grid, inputs };
}

function readForm(form, original = {}) {
  const data = {}; let ok = true;
  for (const { f, inp, wrap } of Object.values(form.inputs)) {
    wrap.classList.remove("invalid"); $(".err", wrap).textContent = "";
    let v = inp.value.trim();
    let err = "";
    if (f.required && !v && !(f.type === "password" && original.id)) err = "обязательное поле";
    else if (v && f.pattern && !new RegExp(f.pattern).test(v)) err = f.pattern_msg || "неверный формат";
    else if (v && (f.type === "int" || f.type === "num")) {
      const n = Number(v);
      if (isNaN(n)) err = "ожидается число";
      else if (f.min !== null && f.min !== undefined && n < f.min) err = "не меньше " + f.min;
      else if (f.maxv !== null && f.maxv !== undefined && n > f.maxv) err = "не больше " + f.maxv;
    }
    if (err) { ok = false; wrap.classList.add("invalid"); $(".err", wrap).textContent = err; continue; }
    if (f.type === "password" && !v) continue;
    if (f.type === "datetime" && v) v = v.replace("T", " ");
    data[f.name] = v === "" ? null : (f.type === "bool" ? v === "true" : v);
  }
  return ok ? data : null;
}

function showServerErrors(form, e) {
  const det = e.body?.error?.details;
  if (det && typeof det === "object") {
    for (const [k, msg] of Object.entries(det)) {
      const x = form.inputs[k];
      if (x) { x.wrap.classList.add("invalid"); $(".err", x.wrap).textContent = msg; }
    }
  }
  toast(e.message, "error");
}

// ===================== Навигация =====================
function entityMeta(name) { return S.meta.find((m) => m.name === name); }
function can(entity, action) { return (S.me?.permissions?.[entity] || "").includes(action); }
function canOp(op) { return (S.me?.operations || []).includes(op); }

const ENTITY_ICONS = { clients: "users", memberships: "card", payments: "wallet", sessions: "calendar", bookings: "list",
  visits: "login", personal_trainings: "dumbbell", trainers: "user", halls: "building", activity_types: "star",
  membership_types: "tag", equipment: "wrench", users: "key", audit: "shield", action_log: "log" };

function navItems() {
  const r = S.me.role, items = [];
  const add = (group, href, label, ic) => items.push({ group, href, label, ic });
  if (["director", "club_admin"].includes(r)) add("Главное", "#/dashboard", "Дашборд", "home");
  if (canOp("checkin")) add("Главное", "#/checkin", "Ресепшн", "login");
  if (r === "trainer") add("Главное", "#/my-sessions", "Мои занятия", "calendar");
  if (r === "accountant") add("Главное", "#/assets", "Основные средства", "wrench");
  if (r === "client") { add("Главное", "#/cabinet", "Личный кабинет", "user"); add("Главное", "#/book", "Запись на занятия", "calendar"); }
  const groups = { clients: "Работа с клиентами", memberships: "Работа с клиентами", payments: "Работа с клиентами",
    visits: "Работа с клиентами", sessions: "Занятия", bookings: "Занятия", personal_trainings: "Занятия",
    trainers: "Справочники", halls: "Справочники", activity_types: "Справочники", membership_types: "Справочники",
    equipment: "Справочники", users: "Администрирование", audit: "Администрирование", action_log: "Администрирование" };
  if (r !== "client") for (const m of S.meta) add(groups[m.name] || "Прочее", "#/e/" + m.name, m.label, ENTITY_ICONS[m.name]);
  if (can("reports", "r") && r !== "accountant") add("Аналитика", "#/reports", "Отчёты", "chart");
  if (can("backups", "r")) add("Администрирование", "#/backups", "Резервные копии", "database");
  add("Система", "#/settings", "Настройки", "settings");
  add("Система", "#/brandbook", "Брендбук", "palette");
  const order = ["Главное", "Работа с клиентами", "Занятия", "Справочники", "Аналитика", "Администрирование", "Система", "Прочее"];
  return items.map((it, i) => ({ ...it, i })).sort((a, b) => order.indexOf(a.group) - order.indexOf(b.group) || a.i - b.i);
}

function renderShell() {
  const nav = h("nav", { class: "nav", "aria-label": "Разделы" });
  let group = null, i = 0;
  for (const it of navItems()) {
    if (it.group !== group) { nav.append(h("div", { class: "nav-group" }, it.group)); group = it.group; }
    i++;
    nav.append(h("a", { href: it.href, "data-href": it.href, title: it.label }, icon(it.ic), h("span", {}, it.label),
      i <= 6 ? h("span", { class: "kbd" }, "Alt+" + i) : null));
  }
  const initials = S.me.login.slice(0, 2).toUpperCase();
  $("#app").replaceChildren(h("div", { class: "layout" },
    h("aside", { class: "sidebar", id: "sidebar" }, h("a", { class: "logo", href: "#/" }, h("img", { src: "/static/img/logo-light.svg", alt: "FitLife" })), nav),
    h("div", { class: "main" },
      h("header", { class: "topbar" },
        h("button", { class: "btn ghost burger", title: "Меню", onclick: () => $("#sidebar").classList.toggle("open") }, icon("menu")),
        h("button", { class: "btn hide-sm", title: "Командная палитра (Ctrl+K)", onclick: openPalette }, icon("search"), "Поиск раздела", h("kbd", {}, "Ctrl K")),
        h("div", { class: "spacer" }),
        h("button", { class: "btn ghost", title: "Горячие клавиши (?)", onclick: showHotkeys }, icon("help")),
        h("button", { class: "btn ghost", id: "themeBtn", title: "Сменить тему (Alt+T)", onclick: toggleTheme }, icon(S.settings.theme === "dark" ? "sun" : "moon")),
        h("div", { class: "user-chip" }, h("div", { class: "avatar" }, initials),
          h("div", { class: "hide-sm" }, h("div", {}, S.me.login), h("div", { class: "muted", style: "font-size:12px" }, ROLE_NAMES[S.me.role]))),
        h("button", { class: "btn ghost", title: "Выйти", onclick: () => logout() }, icon("logout"))),
      h("main", { class: "content", id: "content" }))));
}

function setActiveNav() {
  const cur = location.hash || "#/";
  $$(".nav a").forEach((a) => a.classList.toggle("active", cur.startsWith(a.dataset.href)));
  $("#sidebar")?.classList.remove("open");
}

const ROUTES = {
  dashboard: renderDashboard, checkin: renderCheckin, "my-sessions": renderMySessions, cabinet: renderCabinet,
  book: renderBook, reports: renderReports, backups: renderBackups, settings: renderSettings, brandbook: renderBrandbook,
  assets: renderAssets,
};

// ===================== Бухгалтер: основные средства =====================
async function renderAssets() {
  const rep = await api("GET", "/api/reports/equipment_assets");
  const total = rep.rows.reduce((a, r) => ({ cost: a.cost + Number(r.cost || 0), dep: a.dep + Number(r.accumulated_depreciation || 0), res: a.res + Number(r.residual_value || 0) }), { cost: 0, dep: 0, res: 0 });
  $("#content").replaceChildren(h("h1", {}, "Основные средства по залам"),
    h("p", { class: "muted" }, "Линейная амортизация: первоначальная стоимость / срок полезного использования × месяцы эксплуатации. Перечень ведётся в реестре «Оборудование (ОС)»."),
    h("div", { class: "grid kpis" },
      h("div", { class: "card kpi" }, h("div", { class: "l" }, "Первоначальная стоимость"), h("div", { class: "v" }, money(total.cost))),
      h("div", { class: "card kpi" }, h("div", { class: "l" }, "Накопленная амортизация"), h("div", { class: "v" }, money(total.dep))),
      h("div", { class: "card kpi" }, h("div", { class: "l" }, "Остаточная стоимость"), h("div", { class: "v" }, money(total.res)))),
    h("div", { class: "card", style: "margin-top:16px" }, h("div", { class: "table-wrap" }, h("table", { class: "t" },
      h("thead", {}, h("tr", {}, rep.columns.map((c) => h("th", {}, c.label)))),
      h("tbody", {}, rep.rows.map((r) => h("tr", {}, rep.columns.map((c) => h("td", { "data-label": c.label }, cell(c.key, r[c.key]))))))))),
    h("p", { style: "margin-top:12px" }, h("a", { class: "btn primary", href: "#/e/equipment" }, icon("wrench"), "Реестр оборудования")));
}

async function route() {
  if (!S.me) return;
  const parts = (location.hash || "#/").slice(2).split("/");
  const c = $("#content");
  if (!parts[0]) { location.hash = navItems()[0].href; return; }
  setActiveNav();
  c.replaceChildren(h("div", { class: "empty" }, "Загрузка…"));
  try {
    if (parts[0] === "e" && entityMeta(parts[1])) await renderEntity(parts[1]);
    else if (ROUTES[parts[0]]) await ROUTES[parts[0]]();
    else c.replaceChildren(h("div", { class: "empty" }, "Раздел не найден или недоступен вашей роли"));
  } catch (e) { c.replaceChildren(h("div", { class: "empty" }, "Ошибка: " + e.message)); }
}

// ===================== Вход / выход =====================
function renderLogin() {
  const login = h("input", { class: "input", id: "lg", autocomplete: "username", required: true });
  const pwd = h("input", { class: "input", id: "pw", type: "password", autocomplete: "current-password", required: true });
  const err = h("div", { class: "err", style: "color:var(--danger)" });
  const submit = async (e) => {
    e?.preventDefault(); err.textContent = "";
    try {
      const r = await api("POST", "/api/auth/login", { login: login.value.trim(), password: pwd.value });
      S.token = r.access_token;
      try { sessionStorage.setItem("fl_token", S.token); } catch (x) { /* без хранилища */ }
      await boot();
    } catch (ex) { err.textContent = ex.message; }
  };
  const demo = [["director", "Director123!"], ["club_admin", "Admin123!"], ["accountant", "Account123!"], ["trainer", "Trainer123!"], ["client", "Client123!"]];
  $("#app").replaceChildren(h("div", { class: "login" },
    h("section", { class: "hero" }, h("img", { src: "/static/img/logo-light.svg", alt: "FitLife", style: "height:40px" }),
      h("div", {}, h("h1", {}, "Управление фитнес-клубом в одном окне"),
        h("p", { style: "opacity:.8;max-width:440px" }, "Клиенты, абонементы, расписание, посещения, оплаты и аналитика — с разграничением прав, шифрованием персональных данных и журналом аудита.")),
      h("div", { style: "opacity:.6;font-size:12px" }, "© FitLife, " + new Date().getFullYear())),
    h("section", { class: "form" }, h("form", { class: "box", onsubmit: submit },
      h("h1", {}, "Вход в систему"),
      h("div", { class: "field" }, h("label", { for: "lg" }, "Логин"), login),
      h("div", { class: "field" }, h("label", { for: "pw" }, "Пароль"), pwd), err,
      h("button", { class: "btn primary", type: "submit" }, icon("login"), "Войти"),
      h("p", { style: "margin-top:8px" }, h("button", { type: "button", class: "btn", onclick: registerDialog }, icon("plus"), "Регистрация клиента")),
      h("div", { class: "demo" }, "Демо-учётные записи: ", demo.map(([l, p]) => h("button", { type: "button", class: "btn sm",
        onclick: () => { login.value = l; pwd.value = p; } }, l)))))));
  login.focus();
}

async function registerDialog() {
  const form = await buildForm([
    { name: "last_name", label: "Фамилия", type: "str", required: true, max: 60 },
    { name: "first_name", label: "Имя", type: "str", required: true, max: 60 },
    { name: "middle_name", label: "Отчество", type: "str", max: 60 },
    { name: "birth_date", label: "Дата рождения", type: "date", required: true },
    { name: "gender", label: "Пол", type: "enum", required: true, choices: { M: "Мужской", F: "Женский" } },
    { name: "phone", label: "Телефон", type: "str", required: true, pattern: "^\\+?[78][\\d\\-\\s()]{10,16}$", pattern_msg: "формат +7 (999) 123-45-67" },
    { name: "email", label: "E-mail", type: "str", max: 120 },
    { name: "login", label: "Логин", type: "str", required: true, pattern: "^[A-Za-z0-9_.]{3,50}$", pattern_msg: "латиница, цифры, _ и ." },
    { name: "password", label: "Пароль (≥ 8 символов, буквы и цифры)", type: "password", required: true }]);
  const go = async () => {
    const d = readForm(form); if (!d) return;
    try {
      const r = await api("POST", "/api/auth/register", d);
      toast(`Вы зарегистрированы! Клубная карта: ${r.card_number}. Войдите с вашим логином.`);
      m.close();
    } catch (e) { showServerErrors(form, e); }
  };
  const m = modal("Самостоятельная регистрация клиента", h("div", {},
    h("p", { class: "muted" }, "Учётная запись, анкета и клубная карта создаются одной транзакцией. После регистрации войдите в личный кабинет."), form.el),
    [h("button", { class: "btn", onclick: () => m.close() }, "Отмена"), h("button", { class: "btn primary", onclick: go }, "Зарегистрироваться")], { onSave: go });
}

function logout(expired) {
  S.token = null; S.me = null;
  try { sessionStorage.removeItem("fl_token"); } catch (e) { /* */ }
  if (expired) toast("Сеанс завершён, войдите снова", "error");
  renderLogin();
}

function applyTheme() {
  document.documentElement.dataset.theme = S.settings.theme;
  const b = $("#themeBtn"); if (b) b.replaceChildren(icon(S.settings.theme === "dark" ? "sun" : "moon"));
}
async function toggleTheme() {
  S.settings.theme = S.settings.theme === "dark" ? "light" : "dark";
  applyTheme();
  try { await api("PUT", "/api/me/settings", { theme: S.settings.theme }); } catch (e) { toast(e.message, "error"); }
}

async function boot() {
  if (!S.token) return renderLogin();
  try {
    S.me = await api("GET", "/api/me");
    S.meta = await api("GET", "/api/meta");
    Object.assign(S.settings, S.me.settings || {});
  } catch (e) { return renderLogin(); }
  applyTheme();
  renderShell();
  route();
}

// ===================== Реестр (общий список) =====================
function viewState(name) {
  const m = entityMeta(name);
  if (!S.views[name]) S.views[name] = { q: "", filters: {}, date_from: "", date_to: "", sort: (m.default_order === "desc" ? "-" : "") + m.default_sort, page: 1, sel: -1 };
  return S.views[name];
}
function listQuery(name, st, extra = {}) {
  const p = new URLSearchParams();
  if (st.q) p.set("q", st.q);
  if (st.sort) p.set("sort", st.sort);
  if (st.date_from) p.set("date_from", st.date_from);
  if (st.date_to) p.set("date_to", st.date_to);
  for (const [k, v] of Object.entries(st.filters)) if (v) p.set("f_" + k, v);
  for (const [k, v] of Object.entries(extra)) p.set(k, v);
  return p.toString();
}

let currentEntity = null;
async function renderEntity(name) {
  const m = entityMeta(name), st = viewState(name);
  currentEntity = name;
  const c = $("#content");
  const search = h("input", { class: "input grow", id: "searchBox", type: "search", placeholder: "Поиск… ( / )", value: st.q, "aria-label": "Поиск" });
  let t; search.addEventListener("input", () => { clearTimeout(t); t = setTimeout(() => { st.q = search.value; st.page = 1; load(); }, 300); });
  const filterEls = [];
  for (const f of m.filters) {
    let sel;
    if (f.choices) sel = h("select", { class: "input", title: f.label }, h("option", { value: "" }, f.label + ": все"),
      Object.entries(f.choices).map(([k, l]) => h("option", { value: k, selected: st.filters[f.key] === k }, l)));
    else if (f.ref) {
      sel = h("select", { class: "input", title: f.label }, h("option", { value: "" }, f.label + ": все"));
      api("GET", "/api/lookup/" + f.ref).then((items) => items.forEach((it) => sel.append(h("option", { value: it.id, selected: String(st.filters[f.key]) === String(it.id) }, it.title)))).catch(() => sel.remove());
    } else continue;
    sel.addEventListener("change", () => { st.filters[f.key] = sel.value; st.page = 1; load(); });
    filterEls.push(sel);
  }
  const dateEls = m.date_field ? [
    h("input", { class: "input", type: "date", value: st.date_from, title: "Период с", onchange: (e) => { st.date_from = e.target.value; st.page = 1; load(); } }),
    h("input", { class: "input", type: "date", value: st.date_to, title: "Период по", onchange: (e) => { st.date_to = e.target.value; st.page = 1; load(); } })] : [];
  const saved = h("select", { class: "input", title: "Сохранённые фильтры" }, h("option", { value: "" }, "Сохранённые фильтры"));
  const loadSaved = async () => {
    const list = await api("GET", "/api/me/filters?section=" + name);
    saved.replaceChildren(h("option", { value: "" }, "Сохранённые фильтры"), list.map((f) => h("option", { value: JSON.stringify(f.params) }, f.name)));
  };
  saved.addEventListener("change", () => { if (!saved.value) return; Object.assign(st, { filters: {}, q: "", date_from: "", date_to: "" }, JSON.parse(saved.value)); st.page = 1; renderEntity(name); });
  const saveFilter = async () => {
    const nm = prompt("Название фильтра:"); if (!nm) return;
    try { await api("POST", "/api/me/filters", { section: name, name: nm, params: { q: st.q, filters: st.filters, date_from: st.date_from, date_to: st.date_to, sort: st.sort } }); toast("Фильтр сохранён на сервере"); loadSaved(); }
    catch (e) { toast(e.message, "error"); }
  };
  const actions = [];
  if (name === "memberships" && canOp("sell_membership")) actions.push(h("button", { class: "btn primary", onclick: () => sellDialog() }, icon("plus"), "Продать абонемент"));
  if (m.creatable && m.perms.includes("c")) actions.push(h("button", { class: "btn primary", title: "Ctrl+N", onclick: () => openCard(name, null) }, icon("plus"), "Добавить"));
  if (m.perms.includes("e")) actions.push(h("button", { class: "btn", title: "Экспорт CSV (Ctrl+E)", onclick: () => exportCurrent() }, icon("download"), "CSV"));
  if (m.importable && m.perms.includes("i")) actions.push(h("button", { class: "btn", title: "Импорт CSV (Ctrl+I)", onclick: () => importDialog(name) }, icon("upload"), "Импорт"));
  if (name === "memberships" && canOp("refresh_statuses")) actions.push(h("button", { class: "btn", onclick: async () => { const r = await api("POST", "/api/memberships/refresh-statuses"); toast(`Статусы обновлены: истекло ${r.expired}, разморожено ${r.unfrozen}`); load(); } }, "Обновить статусы"));
  const tableWrap = h("div", { class: "table-wrap" });
  const pager = h("div", { class: "pager" });
  c.replaceChildren(h("h1", {}, m.label),
    h("div", { class: "toolbar" }, m.search ? search : null, filterEls, dateEls, saved,
      h("button", { class: "btn ghost", title: "Сохранить текущий фильтр", onclick: saveFilter }, icon("save")),
      h("button", { class: "btn ghost", title: "Сбросить фильтры", onclick: () => { Object.assign(st, { q: "", filters: {}, date_from: "", date_to: "", page: 1 }); renderEntity(name); } }, icon("x")),
      actions), tableWrap, pager);
  loadSaved().catch(() => {});

  async function load() {
    const size = S.settings.page_size || 20;
    let data;
    try { data = await api("GET", `/api/${name}?` + listQuery(name, st, { page: st.page, size })); }
    catch (e) { tableWrap.replaceChildren(h("div", { class: "empty" }, e.message)); return; }
    const sorts = st.sort.split(",").filter(Boolean);
    const thead = h("thead", {}, h("tr", {}, m.columns.map((col) => {
      const idx = sorts.findIndex((s) => s.replace("-", "") === col.key);
      const arrow = idx >= 0 ? (sorts[idx].startsWith("-") ? "↓" : "↑") + (sorts.length > 1 ? idx + 1 : "") : "";
      return h("th", { class: "sortable", title: "Сортировка (Shift — по нескольким столбцам)", onclick: (e) => {
        const cur = sorts[idx];
        const next = !cur ? col.key : cur.startsWith("-") ? col.key : "-" + col.key;
        if (e.shiftKey) { if (idx >= 0) sorts[idx] = next; else sorts.push(col.key); st.sort = sorts.slice(0, 3).join(","); }
        else st.sort = next;
        load();
      } }, col.label, h("span", { class: "arrow" }, arrow));
    })));
    const tbody = h("tbody", {}, data.rows.map((r, i) => h("tr", { "data-i": i, onclick: () => openCard(name, r.id, load) },
      m.columns.map((col) => { const v = cell(col.key, r[col.key]); return h("td", { "data-label": col.label, class: typeof r[col.key] === "number" && !BADGE_KEYS.has(col.key) ? "num" : "" }, v); }))));
    tableWrap.replaceChildren(data.rows.length ? h("table", { class: "t" }, thead, tbody) : h("div", { class: "empty" }, "Записей не найдено"));
    st.rows = data.rows; st.sel = -1;
    const pages = Math.max(1, Math.ceil(data.total / data.size));
    pager.replaceChildren(h("span", { class: "muted" }, `Всего: ${fmtNum(data.total)} · стр. ${st.page} из ${pages}`),
      h("button", { class: "btn sm", disabled: st.page <= 1, onclick: () => { st.page = 1; load(); } }, "«"),
      h("button", { class: "btn sm", disabled: st.page <= 1, onclick: () => { st.page--; load(); } }, "‹ Назад"),
      h("button", { class: "btn sm", disabled: st.page >= pages, onclick: () => { st.page++; load(); } }, "Вперёд ›"),
      h("button", { class: "btn sm", disabled: st.page >= pages, onclick: () => { st.page = pages; load(); } }, "»"));
  }
  st.reload = load;
  await load();
}

function exportCurrent() {
  if (!currentEntity || !location.hash.startsWith("#/e/")) return toast("Экспорт доступен в разделе реестра", "error");
  const st = viewState(currentEntity);
  download(`/api/${currentEntity}/export?` + listQuery(currentEntity, st), currentEntity + ".csv");
}

// ===================== Карточка записи =====================
async function openCard(name, id, reload) {
  const m = entityMeta(name);
  const values = id ? await api("GET", `/api/${name}/${id}`) : {};
  const editable = id ? m.perms.includes("u") : m.perms.includes("c");
  const fields = m.fields;
  const form = await buildForm(fields, values, !editable);
  const tabs = h("div", { class: "tabs" });
  const pane = h("div");
  const info = h("div", { class: "grid", style: "grid-template-columns:repeat(auto-fit,minmax(180px,1fr));margin-bottom:12px" },
    id ? m.columns.filter((c) => !fields.some((f) => f.name === c.key)).map((c) => h("div", {}, h("div", { class: "muted", style: "font-size:12px" }, c.label), h("div", {}, cell(c.key, values[c.key])))) : null);
  const showTab = (k) => {
    $$("button", tabs).forEach((b) => b.classList.toggle("on", b.dataset.k === k));
    if (k === "data") pane.replaceChildren(info, fields.length ? form.el : h("p", { class: "muted" }, "Запись создаётся и изменяется только бизнес-операциями."));
    else if (k === "hist") loadHistory(name, id, pane);
    else if (k === "att") loadAttendees(id, pane);
    else if (k === "eq") loadSessionEquipment(id, pane);
    else if (k === "fr") loadFreezes(id, pane);
    else if (k === "act") loadTrainerActs(id, pane);
  };
  const tabDefs = [["data", "Данные"]];
  if (id && ["director", "club_admin"].includes(S.me.role) && !["audit", "action_log"].includes(name)) tabDefs.push(["hist", "Журнал изменений"]);
  if (id && name === "sessions" && can("bookings", "r")) tabDefs.push(["att", "Записанные"]);
  if (id && name === "sessions") tabDefs.push(["eq", "Оборудование"]);
  if (id && name === "memberships") tabDefs.push(["fr", "Заморозки"]);
  if (id && name === "trainers") tabDefs.push(["act", "Квалификация"]);
  tabDefs.forEach(([k, l]) => tabs.append(h("button", { "data-k": k, onclick: () => showTab(k) }, l)));
  const save = async () => {
    const data = readForm(form, values); if (!data) return toast("Исправьте ошибки в форме", "error");
    try {
      if (id) await api("PUT", `/api/${name}/${id}`, data); else await api("POST", `/api/${name}`, data);
      toast("Сохранено"); mdl.close(); (reload || viewState(name).reload)?.();
    } catch (e) { showServerErrors(form, e); }
  };
  const btns = [];
  if (id && m.perms.includes("d")) btns.push(h("button", { class: "btn danger", onclick: async () => {
    if (!await confirmDlg("Удаление", "Удалить запись безвозвратно? Действие фиксируется в журнале аудита.", "Удалить", true)) return;
    try { await api("DELETE", `/api/${name}/${id}`); toast("Запись удалена"); mdl.close(); (reload || viewState(name).reload)?.(); } catch (e) { toast(e.message, "error"); }
  } }, "Удалить"));
  btns.push(...entityActions(name, values, () => { mdl.close(); (reload || viewState(name).reload)?.(); }));
  btns.push(h("button", { class: "btn", onclick: () => mdl.close() }, "Закрыть"));
  if (editable && fields.length) btns.push(h("button", { class: "btn primary", title: "Ctrl+S", onclick: save }, icon("save"), "Сохранить"));
  const title = id ? `${m.label}: ${values.full_name || values.name || values.client_name || values.login || values.activity_name || "№ " + id}` : `${m.label}: новая запись`;
  const mdl = modal(title, h("div", {}, tabDefs.length > 1 ? tabs : null, pane), btns, { onSave: editable ? save : null });
  showTab("data");
}

function entityActions(name, v, done) {
  const out = [];
  if (!v.id) return out;
  if (name === "clients" && canOp("sell_membership")) out.push(h("button", { class: "btn mint", onclick: () => sellDialog(v.id, done) }, icon("card"), "Продать абонемент"));
  if (name === "clients" && canOp("checkin")) out.push(h("button", { class: "btn", onclick: async () => { try { await api("POST", "/api/visits/checkin", { client_id: v.id }); toast("Вход отмечен"); done(); } catch (e) { toast(e.message, "error"); } } }, icon("login"), "Вход в клуб"));
  if (name === "memberships" && canOp("freeze_membership") && v.status === "ACTIVE" &&
      (S.me.role !== "client" || v.client_id === S.me.client_id)) out.push(h("button", { class: "btn mint", onclick: () => freezeDialog(v, done) }, icon("snow"), "Заморозить"));
  if (name === "payments" && canOp("refund_payment") && v.status === "PAID") out.push(h("button", { class: "btn danger", onclick: async () => {
    const reason = prompt("Причина возврата:"); if (!reason) return;
    try { await api("POST", `/api/payments/${v.id}/refund`, { reason }); toast("Возврат оформлен"); done(); } catch (e) { toast(e.message, "error"); } } }, "Возврат"));
  if (name === "sessions" && v.status === "PLANNED") {
    if (canOp("book_any")) out.push(h("button", { class: "btn mint", onclick: () => bookDialog(v.id, done) }, icon("plus"), "Записать клиента"));
    if (canOp("complete_session") && new Date(v.starts_at) <= new Date() &&
        (S.me.role !== "trainer" || v.trainer_id === S.me.trainer_id)) out.push(h("button", { class: "btn", onclick: async () => { try { await api("POST", `/api/sessions/${v.id}/complete`); toast("Занятие завершено"); done(); } catch (e) { toast(e.message, "error"); } } }, icon("check"), "Завершить"));
  }
  if (name === "personal_trainings" && canOp("pay_personal") && v.status !== "CANCELLED") out.push(h("button", { class: "btn mint", onclick: async () => {
    try { await api("POST", `/api/personal_trainings/${v.id}/pay`, { method: "CARD" }); toast("Оплата принята"); done(); } catch (e) { toast(e.message, "error"); } } }, icon("wallet"), "Оплатить картой"));
  if (name === "personal_trainings" && canOp("complete_session") && v.status === "PLANNED" && new Date(v.starts_at) <= new Date() &&
      (S.me.role !== "trainer" || v.trainer_id === S.me.trainer_id)) out.push(h("button", { class: "btn", onclick: async () => {
    try { await api("POST", `/api/personal_trainings/${v.id}/complete`); toast("Тренировка завершена"); done(); } catch (e) { toast(e.message, "error"); } } }, icon("check"), "Завершить"));
  return out;
}

async function loadHistory(name, id, pane) {
  try {
    const rows = await api("GET", `/api/${name}/${id}/history`);
    pane.replaceChildren(rows.length ? h("div", { class: "table-wrap" }, h("table", { class: "t" },
      h("thead", {}, h("tr", {}, ["Когда", "Кто", "IP", "Операция", "Изменения"].map((x) => h("th", {}, x)))),
      h("tbody", {}, rows.map((r) => h("tr", {}, h("td", {}, fmtDT(r.changed_at)), h("td", {}, r.changed_by), h("td", {}, r.client_ip || ""),
        h("td", {}, cell("operation", r.operation)), h("td", { class: "mono" }, diff(r.old_data, r.new_data)))))))
      : h("p", { class: "muted" }, "Изменений не зафиксировано"));
  } catch (e) { pane.replaceChildren(h("p", {}, e.message)); }
}
function diff(o, n) {
  if (!o) return "создана";
  if (!n) return "удалена";
  return Object.keys(n).filter((k) => JSON.stringify(o[k]) !== JSON.stringify(n[k])).map((k) => `${k}: ${o[k] ?? "∅"} → ${n[k] ?? "∅"}`).join("; ") || "без изменений";
}
async function loadAttendees(sid, pane) {
  const rows = await api("GET", `/api/sessions/${sid}/bookings`);
  const cancel = async (bid) => { try { await api("POST", `/api/bookings/${bid}/cancel`); loadAttendees(sid, pane); } catch (e) { toast(e.message, "error"); } };
  pane.replaceChildren(h("p", { class: "muted" }, "Занятие проводится независимо от числа записавшихся — присутствие не отмечается."),
    rows.length ? h("div", { class: "table-wrap" }, h("table", { class: "t" },
    h("thead", {}, h("tr", {}, ["Карта", "Клиент", "Статус", ""].map((x) => h("th", {}, x)))),
    h("tbody", {}, rows.map((r) => h("tr", {}, h("td", {}, r.card_number), h("td", {}, r.client_name), h("td", {}, cell("status", r.status)),
      h("td", {}, r.status === "BOOKED" && canOp("book_any") ? h("button", { class: "btn sm danger", onclick: () => cancel(r.id) }, "Отменить") : null))))))
    : h("p", { class: "muted" }, "Записей нет"));
}
async function loadSessionEquipment(sid, pane) {
  const session = await api("GET", `/api/sessions/${sid}`);
  const [all, mine] = await Promise.all([
    api("GET", `/api/lookup/equipment?hall_id=${session.hall_id}&only_ok=true`),
    api("GET", `/api/sessions/${sid}/equipment`)]);
  const editable = can("sessions", "u") && (S.me.role !== "trainer" || session.trainer_id === S.me.trainer_id);
  const boxes = all.map((a) => h("label", { style: "display:flex;gap:8px;align-items:center" },
    h("input", { type: "checkbox", value: a.id, checked: mine.includes(a.id), disabled: !editable }), a.title));
  pane.replaceChildren(h("p", { class: "muted" }, "Оборудование выбирается из исправного, закреплённого за залом «" + session.hall_name + "». Занятость в другое занятие проверяется сервером."),
    boxes.length ? h("div", { class: "grid", style: "grid-template-columns:repeat(auto-fit,minmax(240px,1fr))" }, boxes) : h("p", { class: "muted" }, "В этом зале нет исправного оборудования"),
    editable ? h("p", {}, h("button", { class: "btn primary", onclick: async () => {
      const ids = boxes.map((b) => $("input", b)).filter((i) => i.checked).map((i) => Number(i.value));
      try { await api("PUT", `/api/sessions/${sid}/equipment`, { equipment_ids: ids }); toast("Оборудование занятия сохранено"); } catch (e) { toast(e.message, "error"); }
    } }, "Сохранить оборудование")) : null);
}
async function loadFreezes(mid, pane) {
  const rows = await api("GET", `/api/memberships/${mid}/freezes`);
  pane.replaceChildren(rows.length ? h("ul", {}, rows.map((r) => h("li", {}, `${fmtDate(r.date_from)} — ${fmtDate(r.date_to)}: ${r.reason}`))) : h("p", { class: "muted" }, "Заморозок не было"));
}
async function loadTrainerActs(tid, pane) {
  const [acts, mine] = await Promise.all([api("GET", "/api/lookup/activity_types"), api("GET", `/api/trainers/${tid}/activities`)]);
  const boxes = acts.map((a) => h("label", { style: "display:flex;gap:8px;align-items:center" },
    h("input", { type: "checkbox", value: a.id, checked: mine.includes(a.id), disabled: !canOp("trainer_activities") }), a.title));
  pane.replaceChildren(h("div", { class: "grid", style: "grid-template-columns:repeat(auto-fit,minmax(200px,1fr))" }, boxes),
    canOp("trainer_activities") ? h("p", {}, h("button", { class: "btn primary", onclick: async () => {
      const ids = boxes.map((b) => $("input", b)).filter((i) => i.checked).map((i) => Number(i.value));
      try { await api("PUT", `/api/trainers/${tid}/activities`, { activity_ids: ids }); toast("Квалификация сохранена"); } catch (e) { toast(e.message, "error"); }
    } }, "Сохранить квалификацию")) : null);
}

// ===================== Диалоги бизнес-операций =====================
async function sellDialog(clientId, done) {
  const fields = [
    { name: "client_id", label: "Клиент", type: "ref", ref: "clients", required: true },
    { name: "membership_type_id", label: "Тариф", type: "ref", ref: "membership_types", required: true },
    { name: "start_date", label: "Дата начала", type: "date", required: true },
    { name: "method", label: "Способ оплаты", type: "enum", required: true, choices: { CARD: "Карта", CASH: "Наличные", ONLINE: "Онлайн" } }];
  const form = await buildForm(fields, { client_id: clientId, start_date: isoDate(new Date()), method: "CARD" });
  const go = async () => {
    const d = readForm(form); if (!d) return;
    try { const r = await api("POST", "/api/memberships/sell", d); toast(`Продан абонемент №${r.id} «${r.type_name}» до ${fmtDate(r.end_date)}`); m.close(); done ? done() : viewState("memberships").reload?.(); }
    catch (e) { showServerErrors(form, e); }
  };
  const m = modal("Продажа абонемента", h("div", {}, h("p", { class: "muted" }, "Абонемент и оплата создаются одной транзакцией (процедура fn_sell_membership)."), form.el),
    [h("button", { class: "btn", onclick: () => m.close() }, "Отмена"), h("button", { class: "btn primary", onclick: go }, "Оформить продажу")], { onSave: go });
}
async function freezeDialog(v, done) {
  const left = v.freeze_days_left ?? 0;
  if (left <= 0) return toast("По этому тарифу дни заморозки исчерпаны или не предусмотрены", "error");
  const form = await buildForm([
    { name: "date_from", label: "С даты", type: "date", required: true },
    { name: "days", label: `Дней (доступно ${left})`, type: "int", required: true, min: 1, maxv: Math.min(left, 90) },
    { name: "reason", label: "Причина", type: "text", required: true, max: 200 }], { date_from: isoDate(new Date()) });
  const go = async () => {
    const d = readForm(form); if (!d) return;
    try { await api("POST", `/api/memberships/${v.id}/freeze`, d); toast("Абонемент заморожен, срок продлён"); m.close(); done(); } catch (e) { showServerErrors(form, e); }
  };
  const m = modal("Заморозка абонемента №" + v.id, form.el, [h("button", { class: "btn", onclick: () => m.close() }, "Отмена"), h("button", { class: "btn primary", onclick: go }, "Заморозить")], { onSave: go });
}
async function buyDialog(done) {
  const form = await buildForm([
    { name: "membership_type_id", label: "Тариф", type: "ref", ref: "membership_types", required: true },
    { name: "start_date", label: "Дата начала", type: "date", required: true }], { start_date: isoDate(new Date()) });
  const go = async () => {
    const d = readForm(form); if (!d) return;
    try { const r = await api("POST", "/api/me/buy", d); toast(`Абонемент «${r.type_name}» куплен онлайн, действует до ${fmtDate(r.end_date)}`); m.close(); done?.(); }
    catch (e) { showServerErrors(form, e); }
  };
  const m = modal("Онлайн-покупка абонемента", h("div", {}, h("p", { class: "muted" }, "Абонемент и онлайн-оплата создаются одной транзакцией."), form.el),
    [h("button", { class: "btn", onclick: () => m.close() }, "Отмена"), h("button", { class: "btn primary", onclick: go }, "Купить")], { onSave: go });
}
async function bookDialog(sid, done) {
  const form = await buildForm([{ name: "client_id", label: "Клиент", type: "ref", ref: "clients", required: true }]);
  const go = async () => {
    const d = readForm(form); if (!d) return;
    try { await api("POST", `/api/sessions/${sid}/book`, d); toast("Клиент записан"); m.close(); done(); } catch (e) { showServerErrors(form, e); }
  };
  const m = modal("Запись клиента на занятие", form.el, [h("button", { class: "btn", onclick: () => m.close() }, "Отмена"), h("button", { class: "btn primary", onclick: go }, "Записать")], { onSave: go });
}
function importDialog(name) {
  const m0 = entityMeta(name);
  const file = h("input", { type: "file", accept: ".csv,text/csv", class: "input" });
  const out = h("div");
  let lastFile = null;
  const send = async (commit) => {
    if (!file.files[0]) return toast("Выберите файл CSV", "error");
    lastFile = file.files[0];
    const fd = new FormData(); fd.append("file", lastFile);
    try {
      const r = await api("POST", `/api/${name}/import?commit=${commit}`, fd);
      out.replaceChildren(h("p", {}, `Строк: ${r.total}, корректных: ${r.valid}, ошибок: ${r.errors.length}` + (r.committed ? ` — загружено ${r.inserted}` : "")),
        r.errors.length ? h("div", { class: "table-wrap" }, h("table", { class: "t" }, h("thead", {}, h("tr", {}, ["Строка", "Поле", "Ошибка"].map((x) => h("th", {}, x)))),
          h("tbody", {}, r.errors.slice(0, 100).map((e) => h("tr", {}, h("td", {}, e.row), h("td", {}, e.field), h("td", {}, e.message)))))) : null,
        r.preview.length && !r.committed ? h("div", {}, h("h3", { style: "margin-top:12px" }, "Предпросмотр (первые 20 строк)"), h("div", { class: "table-wrap" }, h("table", { class: "t" },
          h("thead", {}, h("tr", {}, r.columns.map((c) => h("th", {}, c)))), h("tbody", {}, r.preview.map((p) => h("tr", {}, r.columns.map((c) => h("td", {}, p[c] ?? "")))))))) : null);
      if (r.committed) { toast(`Импортировано записей: ${r.inserted}`); viewState(name).reload?.(); }
    } catch (e) {
      const d = e.body?.error?.details;
      out.replaceChildren(h("p", { style: "color:var(--danger)" }, e.message), d?.errors ? h("p", {}, "Ошибок: " + d.errors.length) : null);
    }
  };
  const m = modal("Импорт CSV: " + m0.label, h("div", {},
    h("p", { class: "muted" }, "Первая строка — шапка с названиями полей (код или подпись): ", m0.fields.filter((f) => f.type !== "password").map((f) => f.name).join("; "),
      ". Разделитель «;» или «,», кодировка UTF-8 или Windows-1251. Загрузка выполняется одной транзакцией: при любой ошибке не сохраняется ни одна строка."),
    file, out), [h("button", { class: "btn", onclick: () => m.close() }, "Закрыть"), h("button", { class: "btn", onclick: () => send(false) }, "Проверить (предпросмотр)"),
    h("button", { class: "btn primary", onclick: () => send(true) }, "Загрузить")]);
}

// ===================== Дашборд =====================
async function renderDashboard() {
  const k = await api("GET", "/api/reports/dashboard");
  const delta = k.revenue_prev_same_period ? Math.round((k.revenue_month / k.revenue_prev_same_period - 1) * 100) : 0;
  const kpi = (l, v, d) => h("div", { class: "card kpi" }, h("div", { class: "l" }, l), h("div", { class: "v" }, v), d || null);
  const chartBox = h("div", { class: "chart-box" }, h("canvas", { id: "dashRev" }));
  $("#content").replaceChildren(h("h1", {}, "Дашборд"),
    h("div", { class: "grid kpis" },
      kpi("Выручка за месяц", money(k.revenue_month), h("div", { class: "d " + (delta >= 0 ? "up" : "down") }, (delta >= 0 ? "▲ " : "▼ ") + Math.abs(delta) + "% к прошлому месяцу")),
      kpi("Активных абонементов", fmtNum(k.active_memberships), h("div", { class: "muted" }, `клиентов: ${fmtNum(k.active_clients)}`)),
      kpi("Посещений сегодня", fmtNum(k.visits_today), h("div", { class: "muted" }, `сейчас в клубе: ${k.in_club_now}`)),
      kpi("Истекают за 14 дней", fmtNum(k.expiring_14d), h("div", { class: "muted" }, `занятий сегодня: ${k.sessions_today}`))),
    h("div", { class: "grid two", style: "margin-top:16px" },
      h("div", { class: "card" }, h("h2", {}, "Выручка по месяцам"), chartBox),
      h("div", { class: "card" }, h("h2", {}, "Ближайшие занятия"), h("div", { class: "grid", style: "gap:8px" },
        k.upcoming.map((s) => h("div", { class: "slot" }, h("div", { class: "time" }, fmtDT(s.starts_at).slice(-5), h("div", { class: "muted", style: "font-size:11px;font-weight:600" }, fmtDate(s.starts_at))),
          h("div", { style: "flex:1;min-width:0" }, h("div", { style: "font-weight:700" }, s.activity_name), h("div", { class: "muted", style: "font-size:12px" }, `${s.trainer_name} · ${s.hall_name}`),
            h("div", { class: "bar" }, h("i", { style: `width:${s.load_pct}%` }))), h("div", { class: "muted" }, `${s.booked}/${s.capacity}`)))))));
  const rev = await api("GET", "/api/reports/revenue?date_from=" + isoDate(addDays(new Date(), -365)));
  drawChart("dashRev", "bar", rev.rows.map((r) => monthName(r.month)), [
    { label: "Карта", data: rev.rows.map((r) => r.card), stack: "s" }, { label: "Наличные", data: rev.rows.map((r) => r.cash), stack: "s" },
    { label: "Онлайн", data: rev.rows.map((r) => r.online), stack: "s" }]);
}
const MONTHS = ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"];
const monthName = (v) => { const d = new Date(v); return MONTHS[d.getMonth()] + " " + String(d.getFullYear()).slice(2); };
const CHART_COLORS = ["#FF5A36", "#2EC4B6", "#FFB703", "#1F2430", "#8E9AAF", "#E0441F", "#0E7A72", "#B38600"];
const charts = {};
function drawChart(id, type, labels, datasets, opts = {}) {
  const el = document.getElementById(id);
  if (!el) return;
  if (!window.Chart) { el.replaceWith(h("p", { class: "muted" }, "Библиотека диаграмм недоступна (нет сети) — смотрите таблицу/CSV.")); return; }
  charts[id]?.destroy();
  const dark = S.settings.theme === "dark";
  Chart.defaults.color = dark ? "#C0C6D0" : "#475467";
  Chart.defaults.font.family = "Manrope, Segoe UI, sans-serif";
  datasets.forEach((d, i) => {
    const multi = type === "doughnut" || type === "pie";
    d.backgroundColor = d.backgroundColor || (multi ? CHART_COLORS : CHART_COLORS[i % CHART_COLORS.length]);
    d.borderColor = d.borderColor || (multi ? (dark ? "#1A1E27" : "#fff") : CHART_COLORS[i % CHART_COLORS.length]);
    d.borderRadius = type === "bar" ? 4 : undefined;
  });
  charts[id] = new Chart(el, { type, data: { labels, datasets }, options: Object.assign({ responsive: true, maintainAspectRatio: false, animation: false,
    plugins: { legend: { position: "bottom" } }, scales: type === "doughnut" ? {} : { x: { stacked: datasets.some((d) => d.stack), grid: { display: false } },
      y: { stacked: datasets.some((d) => d.stack), beginAtZero: true, grid: { color: dark ? "#2D3340" : "#EEF0F3" } } } }, opts) });
}

// ===================== Ресепшн: вход/выход =====================
async function renderCheckin() {
  const card = h("input", { class: "input", id: "cardInput", placeholder: "Номер карты FL000000", style: "font-size:20px;flex:1", autocomplete: "off" });
  const res = h("div");
  const list = h("div");
  const loadIn = async () => {
    const rows = await api("GET", "/api/visits/in-club");
    list.replaceChildren(rows.length ? h("div", { class: "table-wrap" }, h("table", { class: "t" }, h("thead", {}, h("tr", {}, ["Карта", "Клиент", "Вход", ""].map((x) => h("th", {}, x)))),
      h("tbody", {}, rows.map((r) => h("tr", {}, h("td", {}, r.card_number), h("td", {}, r.client_name), h("td", {}, fmtDT(r.checkin_at)),
        h("td", {}, h("button", { class: "btn sm", onclick: async () => { await api("POST", "/api/visits/checkout", { client_id: r.client_id }); toast("Выход отмечен"); loadIn(); } }, "Выход")))))))
      : h("p", { class: "muted" }, "В клубе никого нет"));
  };
  const act = async (kind) => {
    const v = card.value.trim().toUpperCase();
    if (!/^FL\d{6}$/.test(v)) { res.replaceChildren(h("div", { class: "checkin-res bad" }, "Введите номер карты в формате FL000000")); return; }
    try {
      if (kind === "in") {
        const r = await api("POST", "/api/visits/checkin", { card_number: v });
        res.replaceChildren(h("div", { class: "checkin-res ok" }, h("div", { style: "font-size:20px" }, "✔ Проход разрешён: " + r.client_name),
          h("div", {}, `Абонемент «${r.type_name}» до ${fmtDate(r.active_until)}` + (r.visits_left !== null ? `, осталось посещений: ${r.visits_left}` : ""))));
      } else { await api("POST", "/api/visits/checkout", { card_number: v }); res.replaceChildren(h("div", { class: "checkin-res ok" }, "Выход отмечен")); }
      card.value = ""; loadIn();
    } catch (e) { res.replaceChildren(h("div", { class: "checkin-res bad" }, "✖ " + e.message)); card.select(); }
  };
  card.addEventListener("keydown", (e) => { if (e.key === "Enter") act(e.shiftKey ? "out" : "in"); });
  $("#content").replaceChildren(h("h1", {}, "Ресепшн: вход и выход клиентов"),
    h("div", { class: "grid two" },
      h("div", { class: "card" }, h("h2", {}, "Сканирование карты"), h("p", { class: "muted" }, "Enter — вход, Shift+Enter — выход. Проверка абонемента и списание посещения выполняются в БД одной транзакцией."),
        h("div", { style: "display:flex;gap:8px;flex-wrap:wrap" }, card, h("button", { class: "btn primary", onclick: () => act("in") }, icon("login"), "Вход"), h("button", { class: "btn", onclick: () => act("out") }, "Выход")),
        h("div", { style: "margin-top:16px" }, res)),
      h("div", { class: "card" }, h("h2", {}, "Сейчас в клубе"), list)));
  card.focus(); loadIn();
}

// ===================== Тренер: мои занятия =====================
async function trainerSessionDialog(done) {
  const form = await buildForm([
    { name: "activity_type_id", label: "Вид занятия", type: "ref", ref: "activity_types", required: true },
    { name: "hall_id", label: "Зал", type: "ref", ref: "halls", required: true },
    { name: "starts_at", label: "Начало", type: "datetime", required: true },
    { name: "capacity", label: "Мест", type: "int", required: true, min: 1, maxv: 200 },
    { name: "description", label: "Программа занятия", type: "text", max: 500 },
    { name: "materials_url", label: "Видеоряд (ссылка)", type: "str", pattern: "^https?://.+$", pattern_msg: "ссылка http(s)://…" }]);
  const eqBox = h("div", { class: "grid", style: "grid-template-columns:repeat(auto-fit,minmax(240px,1fr));margin-top:8px" },
    h("p", { class: "muted" }, "Выберите зал — появится исправное оборудование этого зала."));
  let eqChecks = [];
  form.inputs.hall_id.inp.addEventListener("change", async () => {
    const hid = form.inputs.hall_id.inp.value;
    if (!hid) return;
    const items = await api("GET", `/api/lookup/equipment?hall_id=${hid}&only_ok=true`);
    eqChecks = items.map((a) => h("label", { style: "display:flex;gap:8px;align-items:center" },
      h("input", { type: "checkbox", value: a.id }), a.title));
    eqBox.replaceChildren(eqChecks.length ? eqChecks : h("p", { class: "muted" }, "В этом зале нет исправного оборудования"));
  });
  const go = async () => {
    const d = readForm(form); if (!d) return;
    d.equipment_ids = eqChecks.map((l) => $("input", l)).filter((i) => i.checked).map((i) => Number(i.value));
    try {
      const r = await api("POST", "/api/sessions", d);
      toast("Занятие создано");
      m.close(); done?.();
    } catch (e) { showServerErrors(form, e); }
  };
  const m = modal("Создать групповое занятие", h("div", {},
    h("p", { class: "muted" }, "Сервер проверит: свободен ли зал и тренер, есть ли квалификация, вместимость зала и доступность оборудования."),
    form.el, h("h3", {}, "Оборудование занятия"), eqBox),
    [h("button", { class: "btn", onclick: () => m.close() }, "Отмена"), h("button", { class: "btn primary", onclick: go }, "Создать")], { onSave: go });
}
async function trainerPtDialog(done) {
  const form = await buildForm([
    { name: "client_id", label: "Клиент", type: "ref", ref: "clients", required: true },
    { name: "starts_at", label: "Начало", type: "datetime", required: true },
    { name: "duration_min", label: "Длительность, мин", type: "int", required: true, min: 30, maxv: 180 },
    { name: "price", label: "Стоимость, ₽", type: "num", required: true, min: 1 }], { duration_min: 60 });
  const go = async () => {
    const d = readForm(form); if (!d) return;
    d.trainer_id = S.me.trainer_id;
    try { await api("POST", "/api/personal_trainings", d); toast("Персональная тренировка создана"); m.close(); done?.(); }
    catch (e) { showServerErrors(form, e); }
  };
  const m = modal("Создать персональную тренировку", form.el,
    [h("button", { class: "btn", onclick: () => m.close() }, "Отмена"), h("button", { class: "btn primary", onclick: go }, "Создать")], { onSave: go });
}
async function renderMySessions() {
  const from = isoDate(addDays(new Date(), -7)), to = isoDate(addDays(new Date(), 14));
  const d = await api("GET", `/api/sessions?f_trainer_id=${S.me.trainer_id || 0}&date_from=${from}&date_to=${to}&sort=starts_at&size=100`);
  const pt = await api("GET", `/api/personal_trainings?date_from=${from}&date_to=${to}&sort=starts_at&size=100`);
  $("#content").replaceChildren(h("h1", {}, "Мои занятия"),
    h("div", { class: "toolbar" },
      h("button", { class: "btn primary", onclick: () => trainerSessionDialog(renderMySessions) }, icon("plus"), "Создать занятие"),
      h("button", { class: "btn mint", onclick: () => trainerPtDialog(renderMySessions) }, icon("dumbbell"), "Создать персональную тренировку")),
    h("div", { class: "grid two" },
      h("div", { class: "card" }, h("h2", {}, "Групповые (неделя назад — 2 недели вперёд)"), h("div", { class: "grid", style: "gap:8px" },
        d.rows.length ? d.rows.map((s) => h("div", { class: "slot", style: "cursor:pointer", onclick: () => openCard("sessions", s.id, renderMySessions) },
          h("div", { class: "time" }, fmtDT(s.starts_at)), h("div", { style: "flex:1" }, h("b", {}, s.activity_name), " · ", s.hall_name,
            h("div", { class: "bar" }, h("i", { style: `width:${s.load_pct}%` }))), h("div", {}, `${s.booked}/${s.capacity} `, cell("status", s.status)))) : h("p", { class: "muted" }, "Занятий нет"))),
      h("div", { class: "card" }, h("h2", {}, "Персональные тренировки"), pt.rows.length ? h("div", { class: "grid", style: "gap:8px" }, pt.rows.map((p) => h("div", { class: "slot", style: "cursor:pointer", onclick: () => openCard("personal_trainings", p.id, renderMySessions) },
        h("div", { class: "time" }, fmtDT(p.starts_at)), h("div", { style: "flex:1" }, p.client_name), cell("status", p.status)))) : h("p", { class: "muted" }, "Нет тренировок"))));
}

// ===================== Клиент: кабинет и запись =====================
async function renderCabinet() {
  const d = await api("GET", "/api/me/cabinet");
  const p = d.profile;
  const tbl = (cols, rows) => rows.length ? h("div", { class: "table-wrap" }, h("table", { class: "t" }, h("thead", {}, h("tr", {}, cols.map(([, l]) => h("th", {}, l)))),
    h("tbody", {}, rows.map((r) => h("tr", {}, cols.map(([k, l]) => h("td", { "data-label": l }, cell(k, r[k])))))))) : h("p", { class: "muted" }, "Нет данных");
  const upcoming = d.bookings.filter((b) => b.status === "BOOKED" && new Date(b.starts_at) > new Date());
  $("#content").replaceChildren(h("h1", {}, "Личный кабинет"),
    h("div", { class: "grid kpis" },
      h("div", { class: "card kpi" }, h("div", { class: "l" }, "Клубная карта"), h("div", { class: "v" }, p.card_number), h("div", { class: "muted" }, p.full_name)),
      h("div", { class: "card kpi" }, h("div", { class: "l" }, "Текущий абонемент"), h("div", { class: "v", style: "font-size:18px" }, p.active_membership || "нет"), h("div", { class: "muted" }, (p.active_until ? "до " + fmtDate(p.active_until) : "") + (p.active_status === "FROZEN" ? " · заморожен" : ""))),
      h("div", { class: "card kpi" }, h("div", { class: "l" }, "Посещений осталось"), h("div", { class: "v" }, p.visits_left ?? "∞")),
      h("div", { class: "card kpi" }, h("div", { class: "l" }, "Ближайшие записи"), h("div", { class: "v" }, upcoming.length))),
    h("div", { class: "grid half", style: "margin-top:16px" },
      h("div", { class: "card" }, h("h2", {}, "Мои записи на занятия"), upcoming.length ? h("div", { class: "grid", style: "gap:8px" }, upcoming.map((b) => h("div", { class: "slot" },
        h("div", { class: "time" }, fmtDT(b.starts_at)), h("div", { style: "flex:1" }, h("b", {}, b.activity_name), h("div", { class: "muted" }, `${b.trainer_name} · ${b.hall_name}`)),
        h("button", { class: "btn sm danger", onclick: async () => { try { await api("POST", `/api/bookings/${b.id}/cancel`); toast("Запись отменена"); renderCabinet(); } catch (e) { toast(e.message, "error"); } } }, "Отменить"))))
        : h("p", { class: "muted" }, "Нет записей. ", h("a", { href: "#/book" }, "Записаться на занятие"))),
      h("div", { class: "card" }, h("h2", {}, "Абонементы"), tbl([["type_name", "Тариф"], ["start_date", "С"], ["end_date", "По"], ["visits_left", "Осталось"], ["status", "Статус"]], d.memberships),
        h("div", { class: "toolbar", style: "margin-top:8px" },
          h("button", { class: "btn primary", onclick: () => buyDialog(renderCabinet) }, icon("card"), "Купить абонемент онлайн"),
          p.active_membership_id && p.active_status === "ACTIVE" ? h("button", { class: "btn mint", onclick: async () => {
            const v = await api("GET", `/api/memberships/${p.active_membership_id}`);
            freezeDialog(v, renderCabinet);
          } }, icon("snow"), "Заморозить") : null))),
    h("div", { class: "grid half", style: "margin-top:16px" },
      h("div", { class: "card" }, h("h2", {}, "Посещения"), tbl([["checkin_at", "Вход"], ["checkout_at", "Выход"], ["duration_min", "Минут"]], d.visits)),
      h("div", { class: "card" }, h("h2", {}, "Оплаты"), tbl([["paid_at", "Дата"], ["amount", "Сумма"], ["method", "Способ"], ["status", "Статус"]], d.payments))),
    h("div", { class: "card", style: "margin-top:16px" }, h("h2", {}, "Заморозки"),
      tbl([["date_from", "С"], ["date_to", "По"], ["reason", "Причина"]], d.freezes || [])));
}
async function renderBook() {
  const from = isoDate(new Date()), to = isoDate(addDays(new Date(), 14));
  const d = await api("GET", `/api/sessions?f_status=PLANNED&date_from=${from}&date_to=${to}&sort=starts_at&size=100`);
  const byDay = {};
  d.rows.filter((s) => new Date(s.starts_at) > new Date()).forEach((s) => (byDay[fmtDate(s.starts_at)] ||= []).push(s));
  $("#content").replaceChildren(h("h1", {}, "Запись на групповые занятия"),
    h("p", { class: "muted" }, "Отменить запись можно не позднее чем за 2 часа до начала. Для записи нужен действующий абонемент."),
    ...Object.entries(byDay).map(([day, list]) => h("div", { class: "card", style: "margin-bottom:12px" }, h("h2", {}, day), h("div", { class: "grid", style: "gap:8px" },
      list.map((s) => h("div", { class: "slot" }, h("div", { class: "time" }, fmtDT(s.starts_at).slice(-5)),
        h("div", { style: "flex:1;min-width:0" }, h("b", {}, s.activity_name), h("div", { class: "muted", style: "font-size:12px" }, `${s.trainer_name} · ${s.hall_name} · свободно ${s.free_places} из ${s.capacity}`)),
        h("button", { class: "btn sm primary", disabled: s.free_places <= 0, onclick: async (e) => {
          try { await api("POST", `/api/sessions/${s.id}/book`); toast(`Вы записаны: ${s.activity_name}, ${fmtDT(s.starts_at)}`); e.target.disabled = true; e.target.textContent = "Записан"; }
          catch (x) { toast(x.message, "error"); } } }, "Записаться")))))));
}

// ===================== Отчёты =====================
async function renderReports() {
  const st = S.views.__reports ||= { from: isoDate(addDays(new Date(), -180)), to: isoDate(new Date()) };
  const from = h("input", { class: "input", type: "date", value: st.from }), to = h("input", { class: "input", type: "date", value: st.to });
  const body = h("div", { class: "grid half" });
  const q = () => `date_from=${st.from}&date_to=${st.to}`;
  const card = (name, title, canvasId, extra) => h("div", { class: "card", id: "rep_" + name },
    h("div", { style: "display:flex;gap:8px;align-items:center;margin-bottom:8px;flex-wrap:wrap" }, h("h2", { style: "flex:1;margin:0" }, title),
      can("reports", "e") ? h("button", { class: "btn sm", title: "Экспорт в CSV", onclick: () => download(`/api/reports/${name}?${q()}&format=csv`, name + ".csv") }, icon("download"), "CSV") : null,
      canvasId ? h("button", { class: "btn sm", title: "Сохранить диаграмму PNG", onclick: () => savePng(canvasId, title) }, icon("image"), "PNG") : null),
    canvasId ? h("div", { class: "chart-box" }, h("canvas", { id: canvasId })) : null, extra || null);
  const load = async () => {
    st.from = from.value; st.to = to.value;
    const heat = h("div", { style: "overflow-x:auto" }), exp = h("div");
    const assets = h("div");
    body.replaceChildren(card("revenue", "Выручка по месяцам", "chRevenue"), card("revenue_methods", "Способы оплаты", "chMethods"),
      card("sales", "Продажи абонементов по тарифам", "chSales"), card("trainer_load", "Загрузка тренеров", "chTrainers"),
      card("hall_load", "Загрузка залов", "chHalls"), card("attendance", "Посещаемость: дни недели × часы", null, heat),
      h("div", { class: "wide", style: "grid-column:1/-1" }, card("expiring", "Истекающие абонементы (14 дней)", null, exp)),
      h("div", { class: "wide", style: "grid-column:1/-1" }, card("equipment_assets", "Основные средства по залам (бухгалтерия)", null, assets)));
    try {
      const [rev, met, sal, tr, hl, att, ex, ea] = await Promise.all(["revenue", "revenue_methods", "sales", "trainer_load", "hall_load", "attendance", "expiring", "equipment_assets"]
        .map((n) => api("GET", `/api/reports/${n}?${q()}`)));
      assets.replaceChildren(ea.rows.length ? h("div", { class: "table-wrap" }, h("table", { class: "t" }, h("thead", {}, h("tr", {}, ea.columns.map((c) => h("th", {}, c.label)))),
        h("tbody", {}, ea.rows.map((r) => h("tr", {}, ea.columns.map((c) => h("td", { "data-label": c.label }, cell(c.key, r[c.key])))))))) : h("p", { class: "muted" }, "Нет данных"));
      drawChart("chRevenue", "bar", rev.rows.map((r) => monthName(r.month)), [{ label: "Выручка, ₽", data: rev.rows.map((r) => r.total) },
        { label: "Средний чек, ₽", data: rev.rows.map((r) => r.avg_check), type: "line", yAxisID: "y1" }],
        { scales: { y: { beginAtZero: true }, y1: { position: "right", beginAtZero: true, grid: { display: false } }, x: { grid: { display: false } } } });
      drawChart("chMethods", "doughnut", met.rows.map((r) => LABELS[r.method]), [{ data: met.rows.map((r) => r.total) }]);
      drawChart("chSales", "bar", sal.rows.map((r) => r.type_name), [{ label: "Выручка, ₽", data: sal.rows.map((r) => r.revenue) }], { indexAxis: "y" });
      const tt = tr.rows.slice(0, 12);
      drawChart("chTrainers", "bar", tt.map((r) => r.trainer_name), [{ label: "Групповых занятий", data: tt.map((r) => r.sessions) }, { label: "Персональных", data: tt.map((r) => r.personal_done) }]);
      drawChart("chHalls", "bar", hl.rows.map((r) => r.hall_name), [{ label: "Средняя заполненность, %", data: hl.rows.map((r) => r.avg_load_pct) }]);
      const max = Math.max(1, ...att.rows.map((r) => r.visits));
      const hours = [...new Set(att.rows.map((r) => r.hour))].sort((a, b) => a - b);
      const val = (d, hr) => att.rows.find((r) => r.dow === d && r.hour === hr)?.visits || 0;
      heat.replaceChildren(h("table", { class: "heat" }, h("tr", {}, h("th", {}), hours.map((hr) => h("th", {}, hr))),
        [1, 2, 3, 4, 5, 6, 7].map((d) => h("tr", {}, h("th", {}, ["", "Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"][d]),
          hours.map((hr) => { const v = val(d, hr); return h("td", { title: `${v} посещений`, style: `background:rgba(255,90,54,${(0.08 + 0.92 * v / max).toFixed(2)})` }, v || ""); })))));
      exp.replaceChildren(ex.rows.length ? h("div", { class: "table-wrap" }, h("table", { class: "t" }, h("thead", {}, h("tr", {}, ex.columns.map((c) => h("th", {}, c.label)))),
        h("tbody", {}, ex.rows.map((r) => h("tr", {}, ex.columns.map((c) => h("td", { "data-label": c.label }, cell(c.key, r[c.key])))))))) : h("p", { class: "muted" }, "Нет истекающих абонементов"));
    } catch (e) { toast(e.message, "error"); }
  };
  $("#content").replaceChildren(h("h1", {}, "Отчёты и аналитика"),
    h("div", { class: "toolbar" }, h("span", { class: "muted" }, "Период:"), from, to,
      [["Месяц", 30], ["Квартал", 90], ["Полгода", 180], ["Год", 365]].map(([l, n]) => h("button", { class: "btn sm", onclick: () => { from.value = isoDate(addDays(new Date(), -n)); to.value = isoDate(new Date()); load(); } }, l)),
      h("button", { class: "btn primary", onclick: load }, "Сформировать")), body);
  await load();
}
function savePng(id, title) {
  const ch = charts[id]; if (!ch) return toast("Диаграмма не построена", "error");
  const a = h("a", { href: ch.toBase64Image("image/png", 1), download: title + ".png" }); document.body.append(a); a.click(); a.remove();
}

// ===================== Резервные копии =====================
async function renderBackups() {
  const list = h("div"), health = h("div", { class: "muted" });
  const load = async () => {
    try {
      const [rows, hs] = await Promise.all([api("GET", "/api/admin/backups"), api("GET", "/api/admin/backup-service/health")]);
      health.textContent = `Сервис: ${hs.status} · автокопия каждые ${hs.interval_hours} ч · хранится ${hs.keep} автокопий · копий: ${hs.backups}` + (hs.last_error ? " · последняя ошибка: " + hs.last_error : "");
      list.replaceChildren(h("div", { class: "table-wrap" }, h("table", { class: "t" }, h("thead", {}, h("tr", {}, ["Файл", "Тип", "Размер", "Создана", "Кем", "Статус", ""].map((x) => h("th", {}, x)))),
        h("tbody", {}, rows.map((r) => h("tr", {}, h("td", { class: "mono" }, r.file_name), h("td", {}, r.kind), h("td", { class: "num" }, fmtNum(r.size_bytes / 1024, 0) + " КБ"),
          h("td", {}, fmtDT(r.created_at)), h("td", {}, r.created_by), h("td", {}, h("span", { class: "badge " + (r.status === "FAILED" ? "ERROR" : "OK") }, { OK: "Готова", RESTORED: "Восстановлена", FAILED: "Ошибка" }[r.status] || r.status)),
          h("td", {}, r.kind !== "SCHEMA" ? h("button", { class: "btn sm danger", onclick: () => restore(r.file_name) }, "Восстановить") : null)))))));
    } catch (e) { list.replaceChildren(h("p", {}, e.message)); }
  };
  const create = async (kind) => { try { const r = await api("POST", "/api/admin/backups", { kind }); toast(`Копия создана: ${r.file_name} (${r.seconds} с)`); load(); } catch (e) { toast(e.message, "error"); } };
  const restore = async (name) => {
    const word = prompt(`Восстановление заменит текущие данные содержимым копии ${name}.\nПеред восстановлением автоматически создаётся страховочная копия.\nДля подтверждения введите RESTORE:`);
    if (word !== "RESTORE") return;
    try { const r = await api("POST", `/api/admin/backups/${name}/restore`, { confirm: "RESTORE" }); toast(`База восстановлена за ${r.seconds} с. Страховочная копия: ${r.safety_copy}`); load(); } catch (e) { toast(e.message, "error"); }
  };
  $("#content").replaceChildren(h("h1", {}, "Резервное копирование и восстановление"), health,
    h("div", { class: "toolbar", style: "margin-top:12px" },
      h("button", { class: "btn primary", onclick: () => create("FULL") }, icon("database"), "Полная копия"),
      h("button", { class: "btn", onclick: () => create("SCHEMA") }, "Копия структуры"),
      h("button", { class: "btn", onclick: () => download("/api/admin/export-sql?mode=full", "fitlife.sql") }, icon("download"), "SQL-скрипт (структура + данные)"),
      h("button", { class: "btn", onclick: () => download("/api/admin/export-sql?mode=schema", "fitlife_schema.sql") }, icon("download"), "SQL-скрипт (структура)")), list);
  load();
}

// ===================== Настройки =====================
async function renderSettings() {
  const s = S.settings;
  const sel = (id, opts, v) => h("select", { class: "input", id }, Object.entries(opts).map(([k, l]) => h("option", { value: k, selected: String(v) === String(k) }, l)));
  const theme = sel("st_theme", { light: "Светлая", dark: "Тёмная" }, s.theme);
  const df = sel("st_df", { "DD.MM.YYYY": "31.12.2026", "YYYY-MM-DD": "2026-12-31", "MM/DD/YYYY": "12/31/2026" }, s.date_format);
  const nf = sel("st_nf", { ru: "1 234 567,89", en: "1,234,567.89" }, s.number_format);
  const ps = sel("st_ps", { 10: "10", 20: "20", 50: "50", 100: "100" }, s.page_size);
  const filters = h("div");
  const loadF = async () => {
    const list = await api("GET", "/api/me/filters");
    filters.replaceChildren(list.length ? h("ul", {}, list.map((f) => h("li", {}, `${f.section}: ${f.name} `, h("button", { class: "btn sm ghost", onclick: async () => { await api("DELETE", `/api/me/filters/${f.id}`); loadF(); } }, "удалить")))) : h("p", { class: "muted" }, "Сохранённых фильтров нет"));
  };
  const oldP = h("input", { class: "input", type: "password", autocomplete: "current-password" }), newP = h("input", { class: "input", type: "password", autocomplete: "new-password" });
  $("#content").replaceChildren(h("h1", {}, "Настройки"),
    h("div", { class: "grid half" },
      h("div", { class: "card" }, h("h2", {}, "Интерфейс (хранится на сервере)"), h("div", { class: "form-grid" },
        h("div", { class: "field" }, h("label", { for: "st_theme" }, "Тема"), theme), h("div", { class: "field" }, h("label", { for: "st_df" }, "Формат даты"), df),
        h("div", { class: "field" }, h("label", { for: "st_nf" }, "Формат чисел"), nf), h("div", { class: "field" }, h("label", { for: "st_ps" }, "Строк на странице"), ps)),
        h("p", {}, h("button", { class: "btn primary", onclick: async () => {
          const data = { theme: theme.value, date_format: df.value, number_format: nf.value, page_size: Number(ps.value) };
          try { await api("PUT", "/api/me/settings", data); Object.assign(S.settings, data); applyTheme(); toast("Настройки сохранены"); } catch (e) { toast(e.message, "error"); }
        } }, "Сохранить"))),
      h("div", { class: "card" }, h("h2", {}, "Смена пароля"), h("div", { class: "field" }, h("label", {}, "Текущий пароль"), oldP), h("div", { class: "field", style: "margin-top:8px" }, h("label", {}, "Новый пароль (≥ 8 символов, буквы и цифры)"), newP),
        h("p", {}, h("button", { class: "btn", onclick: async () => { try { await api("POST", "/api/auth/change-password", { old_password: oldP.value, new_password: newP.value }); toast("Пароль изменён"); oldP.value = newP.value = ""; } catch (e) { toast(e.message, "error"); } } }, icon("key"), "Сменить пароль")))),
    h("div", { class: "card", style: "margin-top:16px" }, h("h2", {}, "Сохранённые фильтры"), filters),
    h("div", { class: "card", style: "margin-top:16px" }, h("h2", {}, "Горячие клавиши"), hotkeyTable()));
  loadF();
}

// ===================== Брендбук =====================
function renderBrandbook() {
  const sw = [["Энергия", "#FF5A36", "основной акцент, кнопки действия"], ["Графит", "#1F2430", "текст, меню"], ["Мята", "#2EC4B6", "успех, фокус, вторичный акцент"],
    ["Туман", "#F4F6F8", "фон приложения"], ["Янтарь", "#FFB703", "предупреждения"]];
  $("#content").replaceChildren(h("h1", {}, "Брендбук FitLife"),
    h("div", { class: "card" }, h("h2", {}, "Логотип и фавикон"), h("div", { style: "display:flex;gap:24px;align-items:center;flex-wrap:wrap" },
      h("img", { src: "/static/img/logo.svg", alt: "Логотип", style: "height:56px" }), h("img", { src: "/static/img/favicon.svg", alt: "Фавикон", style: "height:48px" }),
      h("p", { class: "muted", style: "max-width:520px" }, "Знак — стилизованная гантель в квадрате со скруглением 9/32. Охранное поле — высота знака × 0,25. На тёмном фоне слово «Fit» белое."))),
    h("div", { class: "card", style: "margin-top:16px" }, h("h2", {}, "Палитра (5 тонов)"), h("div", { class: "swatches" },
      sw.map(([n, c, u]) => h("div", { class: "swatch", style: `background:${c};color:${c === "#F4F6F8" || c === "#FFB703" ? "#1F2430" : "#fff"};border:1px solid var(--border)` }, h("div", { style: "font-size:14px" }, n), c, h("div", { style: "font-weight:600;opacity:.85" }, u))))),
    h("div", { class: "grid half", style: "margin-top:16px" },
      h("div", { class: "card" }, h("h2", {}, "Типографика"), h("div", { style: "font-size:32px;font-weight:800" }, "Manrope 800 — заголовки"),
        h("div", { style: "font-size:18px;font-weight:700" }, "Manrope 700 — подзаголовки 18 px"), h("div", {}, "Manrope 400/600 — основной текст 14 px, межстрочный 1,5"),
        h("div", { class: "mono" }, "JetBrains Mono — коды, журналы, номера")),
      h("div", { class: "card" }, h("h2", {}, "Сетка и формы"), h("ul", {}, h("li", {}, "Шаг сетки 8 px, отступы 8/16/24 px"), h("li", {}, "Радиусы: 6 px — поля и кнопки, 12 px — карточки и окна"),
        h("li", {}, "Брейкпоинты: ≤ 600 px (телефон), 601–1024 px (планшет, меню-иконки), > 1024 px (десктоп)"), h("li", {}, "Иконки: линейные 24×24, толщина линии 2 px")))),
    h("div", { class: "card", style: "margin-top:16px" }, h("h2", {}, "Компоненты"), h("div", { class: "toolbar" },
      h("button", { class: "btn primary" }, "Основная"), h("button", { class: "btn mint" }, "Вторичная"), h("button", { class: "btn" }, "Обычная"), h("button", { class: "btn danger" }, "Опасная"),
      h("input", { class: "input", placeholder: "Поле ввода" }), ["ACTIVE", "FROZEN", "EXPIRED", "CANCELLED"].map((s) => h("span", { class: "badge " + s }, LABELS[s]))),
      h("div", { style: "display:flex;gap:12px;flex-wrap:wrap;margin-top:8px" }, Object.keys(ICONS).map((n) => h("span", { title: n, style: "display:inline-flex;padding:8px;border:1px solid var(--border);border-radius:6px" }, icon(n))))));
}

// ===================== Горячие клавиши и командная палитра =====================
const HOTKEYS = [["Ctrl + K", "Командная палитра: быстрый переход к разделу"], ["?", "Справка по горячим клавишам"], ["/", "Фокус в поле поиска реестра"],
  ["Ctrl + N", "Новая запись в текущем реестре"], ["Ctrl + S", "Сохранить открытую форму"], ["Esc", "Закрыть окно"], ["Ctrl + E", "Экспорт текущего реестра в CSV"],
  ["Ctrl + I", "Импорт CSV в текущий реестр"], ["Alt + C", "Ресепшн: вход клиента по карте"], ["Alt + T", "Сменить тему"], ["Alt + 1…6", "Переход к разделам меню"],
  ["↑ / ↓, Enter", "Выбор строки таблицы и открытие карточки"]];
function hotkeyTable() { return h("table", { class: "t" }, h("tbody", {}, HOTKEYS.map(([k, d]) => h("tr", {}, h("td", {}, h("kbd", {}, k)), h("td", {}, d))))); }
function showHotkeys() { modal("Горячие клавиши", hotkeyTable()); }
function openPalette() {
  const items = navItems();
  const inp = h("input", { class: "input", placeholder: "Введите название раздела…", style: "width:100%" });
  const list = h("div", { class: "list" });
  let sel = 0, shown = items;
  const draw = () => { list.replaceChildren(...shown.map((it, i) => h("div", { class: "item" + (i === sel ? " on" : ""), onclick: () => go(it) }, icon(it.ic), it.label, h("span", { class: "muted", style: "margin-left:auto;font-size:12px" }, it.group)))); };
  const go = (it) => { m.close(); location.hash = it.href; };
  inp.addEventListener("input", () => { const q = inp.value.toLowerCase(); shown = items.filter((i) => i.label.toLowerCase().includes(q) || i.group.toLowerCase().includes(q)); sel = 0; draw(); });
  inp.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") { sel = Math.min(sel + 1, shown.length - 1); draw(); e.preventDefault(); }
    if (e.key === "ArrowUp") { sel = Math.max(sel - 1, 0); draw(); e.preventDefault(); }
    if (e.key === "Enter" && shown[sel]) go(shown[sel]);
  });
  const m = modal("Командная палитра", h("div", {}, inp, list), [], { cls: "palette" });
  draw();
}

document.addEventListener("keydown", (e) => {
  if (!S.me) return;
  const tag = (e.target.tagName || "").toLowerCase();
  const typing = ["input", "textarea", "select"].includes(tag);
  const top = modalStack[modalStack.length - 1];
  const k = e.key.toLowerCase();
  if (e.key === "Escape" && top) { top.close(); e.preventDefault(); return; }
  if (e.ctrlKey && (k === "k" || k === "л")) { e.preventDefault(); openPalette(); return; }
  if (e.ctrlKey && (k === "s" || k === "ы")) { if (top?.onSave) { e.preventDefault(); top.onSave(); } return; }
  if (e.ctrlKey && (k === "n" || k === "т")) { e.preventDefault(); if (currentEntity && location.hash.startsWith("#/e/")) { const m = entityMeta(currentEntity); if (currentEntity === "memberships" && canOp("sell_membership")) sellDialog(); else if (m.creatable && m.perms.includes("c")) openCard(currentEntity, null); else toast("В этом реестре нельзя создать запись", "error"); } return; }
  if (e.ctrlKey && (k === "e" || k === "у")) { e.preventDefault(); exportCurrent(); return; }
  if (e.ctrlKey && (k === "i" || k === "ш")) { e.preventDefault(); if (currentEntity && location.hash.startsWith("#/e/") && entityMeta(currentEntity).importable && can(currentEntity, "i")) importDialog(currentEntity); else toast("Импорт недоступен в этом разделе", "error"); return; }
  if (e.altKey && e.code === "KeyT") { e.preventDefault(); toggleTheme(); return; }
  if (e.altKey && e.code === "KeyC") { e.preventDefault(); if (canOp("checkin")) location.hash = "#/checkin"; return; }
  if (e.altKey && /^Digit[1-6]$/.test(e.code)) { e.preventDefault(); const it = navItems()[Number(e.code.slice(5)) - 1]; if (it) location.hash = it.href; return; }
  if (typing || top) return;
  if (e.key === "?") { e.preventDefault(); showHotkeys(); return; }
  if (e.key === "/") { const s = $("#searchBox"); if (s) { e.preventDefault(); s.focus(); } return; }
  if ((e.key === "ArrowDown" || e.key === "ArrowUp" || e.key === "Enter") && currentEntity && location.hash.startsWith("#/e/")) {
    const st = viewState(currentEntity); const rows = $$("table.t tbody tr"); if (!rows.length) return;
    if (e.key === "Enter" && st.sel >= 0) { openCard(currentEntity, st.rows[st.sel].id); return; }
    st.sel = Math.max(0, Math.min(rows.length - 1, st.sel + (e.key === "ArrowDown" ? 1 : -1)));
    rows.forEach((r, i) => r.classList.toggle("sel", i === st.sel)); rows[st.sel].scrollIntoView({ block: "nearest" }); e.preventDefault();
  }
});

window.addEventListener("hashchange", route);
boot();
