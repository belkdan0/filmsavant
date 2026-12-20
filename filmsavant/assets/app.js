// FilmSavant shared helpers: data loading, formatting, theme, search, charts.
export const SITE = { name: "FilmSavant" };

const cache = {};
export async function getJSON(path) {
  if (!cache[path]) {
    cache[path] = fetch(path).then((r) => {
      if (!r.ok) throw new Error(`${path}: ${r.status}`);
      return r.json();
    });
  }
  return cache[path];
}
export const getMeta = () => getJSON("data/meta.json");
export const getIndex = () => getJSON("data/people.json");
export const getPerson = (id) => getJSON(`data/people/${encodeURIComponent(id)}.json`);

// ------------------------------------------------------------------ format
export const ROLE_LABEL = { actor: "Actor", director: "Director" };
export const SCOPE_LABEL = { all: "Film + TV", movie: "Film", tv: "TV" };

// summary for a role restricted to films, TV, or both
export function scoped(summary, scope = "all") {
  if (!summary) return null;
  if (scope === "all") return summary;
  return summary.by_kind?.[scope] ?? null;
}
export function scopeButtons(current) {
  return `<div class="seg" role="group" aria-label="Medium">${Object.entries(SCOPE_LABEL).map(([k, v]) =>
    `<button type="button" data-scope="${k}" aria-pressed="${k === current}">${v}</button>`).join("")}</div>`;
}
export function years(f) {
  return f.kind === "tv" && f.end_year && f.end_year !== f.year ? `${f.year}–${String(f.end_year).slice(2)}` : `${f.year}`;
}
export function money(n, digits = 1) {
  if (n == null) return "—";
  const a = Math.abs(n), s = n < 0 ? "−" : "";
  const t = (x) => x.toFixed(digits).replace(/\.0+$/, "");
  if (a >= 1e9) return `${s}$${t(a / 1e9)}B`;
  if (a >= 1e6) return `${s}$${t(a / 1e6)}M`;
  if (a >= 1e3) return `${s}$${(a / 1e3).toFixed(0)}K`;
  return `${s}$${a.toFixed(0)}`;
}
export function num(n, d = 1) {
  if (n == null) return "—";
  return (n < 0 ? "−" : "") + Math.abs(n).toFixed(d);
}
export const int = (n) => (n == null ? "—" : n.toLocaleString());
export const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
export const photo = (path, size = "w185") => (path ? `https://image.tmdb.org/t/p/${size}${path}` : null);
export function initials(name) {
  return name.split(/\s+/).filter((w) => /^[A-Za-z]/.test(w) && !/\.$/.test(w)).map((w) => w[0]).slice(0, 2).join("");
}
// TMDb image sizes: profiles w45/w185/h632, posters w92/w154/w185/w342/w500
export function avatar(p, cls = "avatar") {
  const big = cls.includes("lg");
  const src = photo(p.photo, big ? "h632" : "w185");
  const fallback = `<span class="${cls} avatar-fallback" aria-hidden="true">${esc(initials(p.name))}</span>`;
  if (!src) return fallback;
  // if the image fails, swap in the initials
  return `<img class="${cls}" src="${src}" alt="${big ? esc(p.name) : ""}" loading="${big ? "eager" : "lazy"}" decoding="async"
    onerror="this.outerHTML=this.nextElementSibling?.innerHTML||''"><template>${fallback}</template>`;
}

function hue(seed) { let h = 0; for (const c of String(seed)) h = (h * 31 + c.charCodeAt(0)) % 360; return h; }
export function poster(f, cls = "poster") {
  const src = photo(f.poster, cls.includes("sm") ? "w92" : "w342");
  const h = hue(f.tmdb_id ?? f.title);
  const fallback = `<span class="${cls} poster-fallback" style="--h:${h}" aria-hidden="true"><span>${esc(f.title)}</span></span>`;
  if (!src) return fallback;
  return `<img class="${cls}" src="${src}" alt="${cls.includes("sm") ? "" : `Poster: ${esc(f.title)}`}" loading="lazy" decoding="async"
    onerror="this.outerHTML=this.nextElementSibling?.innerHTML||''"><template>${fallback}</template>`;
}
export const param = (k) => new URLSearchParams(location.search).get(k);

// ------------------------------------------------------------------ metrics catalog
// higher = better for all of these; `fmt` renders a value.
export const METRICS = {
  rar: { label: "RAR", long: "Ratings Above Replacement", fmt: (v) => num(v, 1) },
  rar_per_film: { label: "RAR / title", long: "RAR per title", fmt: (v) => num(v, 2) },
  gar: { label: "GAR", long: "Grossing Above Replacement (today's $)", fmt: (v) => money(v) },
  gar_per_film: { label: "GAR / film", long: "GAR per film", fmt: (v) => money(v) },
  avg_score: { label: "FilmScore", long: "Average FilmScore (critic + audience, 0–100)", fmt: (v) => num(v, 1) },
  avg_critic: { label: "Critic avg", long: "Average critic score (Tomatometer + Metacritic)", fmt: (v) => num(v, 1) },
  avg_audience: { label: "Audience avg", long: "Average audience score (IMDb, TMDb, Letterboxd)", fmt: (v) => num(v, 1) },
  avg_imdb: { label: "IMDb avg", long: "Average IMDb user rating", fmt: (v) => num(v, 2) },
  avg_rt: { label: "Tomatometer", long: "Average Rotten Tomatoes Tomatometer", fmt: (v) => (v == null ? "—" : `${v.toFixed(0)}%`) },
  avg_mc: { label: "Metacritic", long: "Average Metascore", fmt: (v) => num(v, 0) },
  avg_lb: { label: "Letterboxd", long: "Average Letterboxd rating (★)", fmt: (v) => num(v, 2) },
  total_gross_adj: { label: "Total gross", long: "Total worldwide gross (today's $)", fmt: (v) => money(v) },
  avg_gross_adj: { label: "Avg gross", long: "Average worldwide gross per film (today's $)", fmt: (v) => money(v) },
  career_credits: { label: "Credits", long: "Career credits (film + TV)", fmt: int },
  films: { label: "Titles modeled", long: "Films + series in the modeled universe", fmt: int },
  movies: { label: "Films", long: "Films modeled", fmt: int },
  series: { label: "Series", long: "TV series modeled", fmt: int },
  wins: { label: "Wins", long: "Major award wins", fmt: int },
  noms: { label: "Noms", long: "Major award nominations (incl. wins)", fmt: int },
  films_nominated: { label: "Nom'd titles", long: "Titles that received any major nomination", fmt: int },
  films_won: { label: "Winning titles", long: "Titles that won any major award", fmt: int },
};

// percentile of `value` within role peers (people with >= minFilms)
export function percentileTable(index, role, minFilms = 4, scope = "all") {
  const peers = index.map((p) => scoped(p.roles[role], scope)).filter((s) => s && s.films >= minFilms);
  const sorted = {};
  for (const k of Object.keys(METRICS)) {
    sorted[k] = peers.map((s) => s[k]).filter((v) => v != null).sort((a, b) => a - b);
  }
  return (key, value) => {
    const arr = sorted[key];
    if (value == null || !arr || arr.length < 2) return null;
    let lo = 0, hi = arr.length;
    while (lo < hi) { const m = (lo + hi) >> 1; arr[m] < value ? (lo = m + 1) : (hi = m); }
    let eq = lo; while (eq < arr.length && arr[eq] === value) eq++;
    return Math.round((((lo + eq) / 2) / (arr.length - 1)) * 100);
  };
}

// ------------------------------------------------------------------ theme
export function css(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}
export function initTheme(onChange) {
  const btn = document.querySelector("[data-theme-toggle]");
  let saved = null;
  try { saved = localStorage.getItem("fs-theme"); } catch (e) {}
  if (saved) document.documentElement.dataset.theme = saved;
  const current = () =>
    document.documentElement.dataset.theme ||
    (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  const label = () => { if (btn) btn.textContent = current() === "dark" ? "Light mode" : "Dark mode"; };
  label();
  btn?.addEventListener("click", () => {
    const next = current() === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("fs-theme", next); } catch (e) {}
    label();
    onChange?.();
  });
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { label(); onChange?.(); });
}

// ------------------------------------------------------------------ chrome
export async function initChrome(onTheme) {
  initTheme(onTheme);
  try {
    const meta = await getMeta();
    const banner = document.querySelector("[data-demo-banner]");
    if (meta.demo && banner) banner.hidden = false;
    const upd = document.querySelector("[data-updated]");
    if (upd) upd.textContent = `Data updated ${new Date(meta.generated).toLocaleDateString()} · ${int(meta.films)} films · ${int(meta.series ?? 0)} series · ${int(meta.people)} people · dollars in ${meta.dollar_year} US$`;
  } catch (e) {
    console.warn(e);
  }
  const box = document.querySelector("[data-global-search]");
  if (box) attachSearch(box, (p) => { location.href = `person.html?id=${encodeURIComponent(p.id)}`; });
}

export async function attachSearch(input, onPick) {
  const index = await getIndex();
  const list = document.createElement("ul");
  list.className = "search-results";
  list.setAttribute("role", "listbox");
  list.hidden = true;
  input.after(list);
  input.setAttribute("role", "combobox");
  input.setAttribute("aria-autocomplete", "list");
  input.setAttribute("aria-expanded", "false");
  let items = [], active = -1;
  const norm = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const render = () => {
    list.innerHTML = items.map((p, i) => {
      const roles = Object.entries(p.roles).map(([r, s]) => `${ROLE_LABEL[r]} · ${s.films} titles`).join(" / ");
      return `<li role="option" data-i="${i}" class="${i === active ? "active" : ""}">${avatar(p, "avatar sm")}<span><strong>${esc(p.name)}</strong><small>${roles}</small></span></li>`;
    }).join("");
    list.hidden = !items.length;
    input.setAttribute("aria-expanded", String(!!items.length));
  };
  input.addEventListener("input", () => {
    const q = norm(input.value.trim());
    active = -1;
    items = q.length < 2 ? [] : index.filter((p) => norm(p.name).includes(q)).slice(0, 8);
    render();
  });
  input.addEventListener("keydown", (e) => {
    if (!items.length) return;
    if (e.key === "ArrowDown") { active = (active + 1) % items.length; render(); e.preventDefault(); }
    else if (e.key === "ArrowUp") { active = (active - 1 + items.length) % items.length; render(); e.preventDefault(); }
    else if (e.key === "Enter") { pick(items[Math.max(active, 0)]); e.preventDefault(); }
    else if (e.key === "Escape") { items = []; render(); }
  });
  list.addEventListener("mousedown", (e) => {
    const li = e.target.closest("li");
    if (li) pick(items[+li.dataset.i]);
  });
  input.addEventListener("blur", () => setTimeout(() => { items = []; render(); }, 150));
  function pick(p) { items = []; render(); input.value = ""; onPick(p); }
}

// ------------------------------------------------------------------ charts
export function series(i) { return css(`--series-${i + 1}`); }

export function chartDefaults() {
  const C = window.Chart;
  C.defaults.font.family = css("--font-ui");
  C.defaults.font.size = 12;
  C.defaults.color = css("--text-secondary");
  C.defaults.borderColor = css("--grid");
  C.defaults.plugins.legend.labels.usePointStyle = true;
  C.defaults.plugins.legend.labels.boxWidth = 8;
  C.defaults.plugins.legend.labels.boxHeight = 8;
  C.defaults.plugins.legend.labels.color = css("--text-primary");
  Object.assign(C.defaults.plugins.tooltip, {
    backgroundColor: css("--tooltip-bg"), titleColor: css("--tooltip-text"),
    bodyColor: css("--tooltip-text"), borderColor: css("--border"), borderWidth: 1,
    padding: 10, cornerRadius: 6, displayColors: true, boxPadding: 4,
  });
  C.defaults.animation = matchMedia("(prefers-reduced-motion: reduce)").matches ? false : { duration: 300 };
}

const live = new Map();
export function makeChart(canvas, config) {
  live.get(canvas)?.destroy();
  const ch = new window.Chart(canvas, config);
  live.set(canvas, ch);
  return ch;
}

// Draws each line's name at its last point (direct labels).
export const endLabels = {
  id: "endLabels",
  afterDatasetsDraw(chart) {
    const { ctx, chartArea } = chart;
    const placed = [];
    chart.data.datasets.forEach((ds, i) => {
      const meta = chart.getDatasetMeta(i);
      if (meta.hidden || !meta.data.length) return;
      const pt = meta.data[meta.data.length - 1];
      let y = pt.y;
      for (const p of placed) if (Math.abs(p - y) < 14) y = p + (y >= p ? 14 : -14);
      placed.push(y);
      ctx.save();
      ctx.font = `600 12px ${css("--font-ui")}`;
      ctx.fillStyle = css("--text-primary");
      ctx.textBaseline = "middle";
      const x = Math.min(pt.x + 8, chartArea.right + 4);
      ctx.fillText(ds.label, x, Math.max(chartArea.top + 6, Math.min(chartArea.bottom - 6, y)));
      ctx.restore();
    });
  },
};

// Simple sortable table. cols: [{key, label, fmt, cls}]
export function sortableTable(el, rows, cols, { sortKey, desc = true, rowHref } = {}) {
  let key = sortKey ?? cols[0].key, dir = desc ? -1 : 1;
  const draw = () => {
    const sorted = [...rows].sort((a, b) => {
      const va = a[key], vb = b[key];
      if (va == null && vb == null) return 0;
      if (va == null) return 1;
      if (vb == null) return -1;
      return (va > vb ? 1 : va < vb ? -1 : 0) * dir;
    });
    el.innerHTML = `<table><thead><tr>${cols.map((c) =>
      `<th scope="col" class="${c.cls || ""}" aria-sort="${c.key === key ? (dir < 0 ? "descending" : "ascending") : "none"}"><button data-k="${c.key}">${esc(c.label)}${c.key === key ? (dir < 0 ? " ▾" : " ▴") : ""}</button></th>`).join("")}</tr></thead>
      <tbody>${sorted.map((r) => `<tr${rowHref ? ` data-href="${esc(rowHref(r))}" tabindex="0"` : ""}>${cols.map((c) =>
        `<td class="${c.cls || ""}">${c.html ? c.html(r) : esc(c.fmt ? c.fmt(r[c.key], r) : r[c.key] ?? "—")}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
  };
  el.addEventListener("click", (e) => {
    const b = e.target.closest("th button");
    if (b) {
      if (b.dataset.k === key) dir = -dir; else { key = b.dataset.k; dir = -1; }
      draw();
      return;
    }
    const tr = e.target.closest("tr[data-href]");
    if (tr && !e.target.closest("a")) location.href = tr.dataset.href;
  });
  el.addEventListener("keydown", (e) => {
    const tr = e.target.closest("tr[data-href]");
    if (tr && e.key === "Enter") location.href = tr.dataset.href;
  });
  draw();
}
