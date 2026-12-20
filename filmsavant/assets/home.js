import {
  initChrome, getIndex, attachSearch, METRICS, ROLE_LABEL, esc, avatar, money, num,
  chartDefaults, makeChart, series, css, sortableTable, scoped, scopeButtons,
} from "./app.js";

const SORTS = ["rar", "rar_per_film", "gar", "gar_per_film", "avg_score", "avg_critic",
  "avg_audience", "avg_gross_adj", "total_gross_adj", "wins", "noms", "films_nominated", "career_credits"];
const state = { role: "actor", scope: "all", sort: "rar", min: 8, limit: 100, picked: new Set() };
let index = [];

await initChrome(drawCharts);
index = await getIndex();
attachSearch(document.getElementById("hero-search"), (p) => (location.href = `person.html?id=${p.id}`));

const sortSel = document.getElementById("lb-sort");
sortSel.innerHTML = SORTS.map((k) => `<option value="${k}">${METRICS[k].long}</option>`).join("");
sortSel.addEventListener("change", () => { state.sort = sortSel.value; draw(); });
document.getElementById("lb-min").addEventListener("change", (e) => { state.min = +e.target.value; draw(); });
document.querySelectorAll("[data-role]").forEach((b) =>
  b.addEventListener("click", () => {
    state.role = b.dataset.role;
    document.querySelectorAll("[data-role]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    state.picked.clear();
    draw();
  }));
const scopeHolder = document.getElementById("scope-holder");
function drawScope() {
  scopeHolder.innerHTML = scopeButtons(state.scope);
  scopeHolder.querySelectorAll("[data-scope]").forEach((b) => b.addEventListener("click", () => {
    state.scope = b.dataset.scope;
    drawScope();
    draw();
  }));
}
drawScope();
const go = document.getElementById("compare-go");
go.addEventListener("click", () => {
  const ids = [...state.picked].map((id) => `${id}:${state.role}`).join(",");
  location.href = `compare.html?p=${ids}&scope=${state.scope}`;
});

function rows() {
  return index
    .map((p) => ({ p, s: scoped(p.roles[state.role], state.scope) }))
    .filter(({ s }) => s && s.films >= state.min)
    .map(({ p, s }) => ({ id: p.id, name: p.name, photo: p.photo, ...s }));
}

function draw() {
  const all = rows().sort((a, b) => (b[state.sort] ?? -Infinity) - (a[state.sort] ?? -Infinity));
  all.forEach((r, i) => (r.rank = i + 1));
  const shown = all.slice(0, state.limit);
  document.getElementById("lb-title").textContent =
    `${ROLE_LABEL[state.role]} leaderboard${state.scope === "all" ? "" : ` · ${state.scope === "tv" ? "TV" : "Film"} only`}`;
  const holder = document.getElementById("lb-table");
  const fresh = document.createElement("div");
  holder.replaceChildren(fresh);
  const signed = (k, f) => (v) => (v == null ? "—" : f(v));
  sortableTable(fresh, shown, [
    { key: "pick", label: "", html: (r) => `<input type="checkbox" aria-label="Compare ${esc(r.name)}" data-pick="${r.id}" ${state.picked.has(r.id) ? "checked" : ""}>` },
    { key: "rank", label: "#", cls: "num" },
    { key: "name", label: state.role === "actor" ? "Actor" : "Director", html: (r) => `<a class="who" href="person.html?id=${r.id}">${avatar(r, "avatar sm")}${esc(r.name)}</a>` },
    { key: "films", label: "Titles", cls: "num", html: (r) => `${r.films}${state.scope === "all" && r.series ? `<small> (${r.series} TV)</small>` : ""}` },
    { key: "rar", label: "RAR", cls: "num", html: (r) => colored(r.rar, num(r.rar, 1)) },
    { key: "rar_per_film", label: "RAR/film", cls: "num", fmt: signed("", (v) => num(v, 2)) },
    { key: "gar", label: "GAR", cls: "num", html: (r) => colored(r.gar, money(r.gar)) },
    { key: "avg_score", label: "FilmScore", cls: "num", fmt: (v) => num(v, 1) },
    { key: "avg_critic", label: "Critic", cls: "num", fmt: (v) => num(v, 0) },
    { key: "avg_audience", label: "Audience", cls: "num", fmt: (v) => num(v, 0) },
    { key: "avg_gross_adj", label: "Avg gross", cls: "num", fmt: (v) => money(v) },
    { key: "wins", label: "Wins", cls: "num" },
    { key: "noms", label: "Noms", cls: "num" },
  ].filter((c) => !(state.scope === "tv" && ["gar", "avg_gross_adj"].includes(c.key))), { sortKey: "rank", desc: false });
  fresh.addEventListener("change", (e) => {
    const id = e.target.dataset.pick;
    if (!id) return;
    if (e.target.checked) {
      if (state.picked.size >= 4) { e.target.checked = false; return; }
      state.picked.add(id);
    } else state.picked.delete(id);
    go.disabled = state.picked.size < 2;
    go.textContent = state.picked.size ? `Compare selected (${state.picked.size})` : "Compare selected";
  });
  go.disabled = true;
  go.textContent = "Compare selected";
  const more = document.getElementById("lb-more");
  more.innerHTML = all.length > state.limit
    ? `Showing ${state.limit} of ${all.length}. <a href="#" id="show-more">Show all</a>` : `${all.length} people`;
  document.getElementById("show-more")?.addEventListener("click", (e) => { e.preventDefault(); state.limit = 1e9; draw(); });
  drawCharts();
}

function colored(v, text) {
  if (v == null) return "—";
  return `<span class="${v >= 0 ? "pos" : "neg"}">${esc(text)}</span>`;
}

function drawCharts() {
  if (!window.Chart) return void addEventListener("load", drawCharts, { once: true });
  chartDefaults();
  const data = rows().filter((r) => r.rar != null && r.gar != null);
  document.getElementById("scatter-note").textContent = state.scope === "tv"
    ? "TV has no box office, so there's no GAR to plot. Switch to Film or Film + TV."
    : "Each dot is one person. Up and right adds both critical and commercial value. GAR counts films only: TV has no box office.";
  makeChart(document.getElementById("scatter"), {
    type: "scatter",
    data: { datasets: [{
      data: data.map((r) => ({ x: r.rar, y: r.gar, r })),
      backgroundColor: series(0) + "b3", borderColor: css("--surface-1"), borderWidth: 1,
      pointRadius: 4.5, pointHoverRadius: 7, pointHitRadius: 8,
    }] },
    options: {
      maintainAspectRatio: false,
      plugins: { legend: { display: false }, tooltip: { callbacks: {
        title: (it) => it[0].raw.r.name,
        label: (it) => [`RAR ${num(it.raw.x, 1)}`, `GAR ${money(it.raw.y)}`, `${it.raw.r.films} titles`],
      } } },
      scales: {
        x: { title: { display: true, text: "RAR (FilmScore points)" }, grid: { color: (c) => (c.tick.value === 0 ? css("--text-secondary") : css("--grid")) } },
        y: { title: { display: true, text: "GAR (today's $)" }, ticks: { callback: (v) => money(v, 1) }, grid: { color: (c) => (c.tick.value === 0 ? css("--text-secondary") : css("--grid")) } },
      },
      onClick: (_, els) => { if (els[0]) location.href = `person.html?id=${data[els[0].index].id}`; },
    },
  });

  const vals = data.map((r) => r.rar);
  if (!vals.length) return;
  const lo = Math.floor(Math.min(...vals) / 5) * 5, hi = Math.ceil(Math.max(...vals) / 5) * 5;
  const step = Math.max(2, Math.ceil((hi - lo) / 24 / 2) * 2);
  const bins = [];
  for (let b = lo; b < hi; b += step) bins.push({ b, n: 0 });
  vals.forEach((v) => { const i = Math.min(bins.length - 1, Math.floor((v - lo) / step)); bins[i].n++; });
  makeChart(document.getElementById("hist"), {
    type: "bar",
    data: { labels: bins.map((x) => `${x.b} to ${x.b + step}`), datasets: [{
      data: bins.map((x) => x.n),
      backgroundColor: bins.map((x) => (x.b + step / 2 >= 0 ? css("--pos") : css("--neg"))),
      borderRadius: { topLeft: 4, topRight: 4 }, borderSkipped: "bottom", categoryPercentage: 0.92, barPercentage: 1,
    }] },
    options: {
      maintainAspectRatio: false,
      plugins: { legend: { display: false }, tooltip: { callbacks: { title: (it) => `RAR ${it[0].label}`, label: (it) => `${it.raw} people` } } },
      scales: { x: { grid: { display: false }, ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 8 } }, y: { title: { display: true, text: "People" }, beginAtZero: true } },
    },
  });
}

draw();
