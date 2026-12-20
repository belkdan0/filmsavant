import {
  initChrome, getIndex, getPerson, attachSearch, param, METRICS, ROLE_LABEL, esc, avatar, money, num,
  percentileTable, chartDefaults, makeChart, series, css, endLabels, scoped, scopeButtons,
} from "./app.js";

const MAX = 4;
let picks = (param("p") || "").split(",").filter(Boolean).map((s) => {
  const [id, role] = s.split(":");
  return { id, role };
}).slice(0, MAX);
let index, people = {};
let scope = ["movie", "tv"].includes(param("scope")) ? param("scope") : "all";

await initChrome(() => drawCharts());
index = await getIndex();
attachSearch(document.getElementById("add-person"), (p) => {
  if (picks.length >= MAX || picks.some((x) => x.id === p.id)) return;
  const role = Object.keys(p.roles).sort((a, b) => p.roles[b].films - p.roles[a].films)[0];
  picks.push({ id: p.id, role });
  update();
});
update();

async function update() {
  history.replaceState(null, "", picks.length ? `?p=${picks.map((x) => `${x.id}:${x.role}`).join(",")}&scope=${scope}` : location.pathname);
  await Promise.all(picks.map(async (x) => { people[x.id] ??= await getPerson(x.id); }));
  picks = picks.filter((x) => people[x.id]).map((x) => ({ ...x, role: people[x.id].roles[x.role] ? x.role : Object.keys(people[x.id].roles)[0] }));
  renderChips();
  render();
}

function renderChips() {
  const el = document.getElementById("chips");
  el.innerHTML = picks.map((x, i) => {
    const p = people[x.id], roles = Object.keys(p.roles);
    return `<span class="chip"><span class="swatch" style="background:${series(i)}"></span>${avatar(p, "avatar sm")}<strong>${esc(p.name)}</strong>
      ${roles.length > 1 ? `<select data-i="${i}" aria-label="Role for ${esc(p.name)}">${roles.map((r) => `<option value="${r}" ${r === x.role ? "selected" : ""}>${ROLE_LABEL[r]}</option>`).join("")}</select>` : `<small>${ROLE_LABEL[x.role]}</small>`}
      <button data-rm="${i}" aria-label="Remove ${esc(p.name)}">×</button></span>`;
  }).join("") || `<span class="muted">Nobody added yet.</span>`;
  el.insertAdjacentHTML("afterbegin", `<span style="margin-right:8px">${scopeButtons(scope)}</span>`);
  el.querySelectorAll("[data-scope]").forEach((b) => b.addEventListener("click", () => { scope = b.dataset.scope; update(); }));
  el.querySelectorAll("select").forEach((s) => s.addEventListener("change", () => { picks[+s.dataset.i].role = s.value; update(); }));
  el.querySelectorAll("[data-rm]").forEach((b) => b.addEventListener("click", () => { picks.splice(+b.dataset.rm, 1); update(); }));
  document.getElementById("add-person").disabled = picks.length >= MAX;
}

const ROWS = [
  ["Value", ["rar", "rar_per_film", "gar", "gar_per_film"]],
  ["Work", ["movies", "series"]],
  ["Ratings", ["avg_score", "avg_critic", "avg_audience", "avg_imdb", "avg_rt", "avg_mc", "avg_lb"]],
  ["Box office", ["total_gross_adj", "avg_gross_adj"]],
  ["Recognition", ["wins", "noms", "films_nominated", "films_won"]],
  ["Volume", ["career_credits", "films"]],
];
const PROFILE_ALL = ["rar", "gar", "avg_score", "avg_critic", "avg_audience", "avg_gross_adj", "noms", "wins"];
const profileKeys = () => (scope === "tv" ? PROFILE_ALL.filter((k) => !/gar|gross/.test(k)) : PROFILE_ALL);

function render() {
  const body = document.getElementById("compare-body");
  if (picks.length < 2) {
    body.innerHTML = `<div class="empty card section">Add at least two people to compare.${picks.length ? "" : " Tip: tick people on the leaderboard and press <em>Compare selected</em>."}</div>`;
    return;
  }
  const S = picks.map((x) => {
    const all = people[x.id].roles[x.role].summary;
    const s = scoped(all, scope) || { films: 0 };
    return { ...s, movies: scope === "tv" ? 0 : all.movies, series: scope === "movie" ? 0 : all.series,
      career_credits: scope === "all" ? all.career_credits : null };
  });
  const head = `<tr><th></th>${picks.map((x, i) => `<th scope="col"><a class="who" href="person.html?id=${x.id}&role=${x.role}"><span class="chip-swatch" style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${series(i)}"></span>${esc(people[x.id].name)}</a><div class="muted" style="text-transform:none;letter-spacing:0">${ROLE_LABEL[x.role]}</div></th>`).join("")}</tr>`;
  const rows = ROWS.map(([g, keys]) => [g, keys.filter((k) => !(scope === "tv" && /gross|gar/.test(k)))
    .filter((k) => !(scope !== "all" && k === "career_credits"))]).filter(([, keys]) => keys.length).map(([group, keys]) =>
    `<tr><th colspan="${picks.length + 1}" scope="colgroup" style="padding-top:16px">${group}</th></tr>` +
    keys.filter((k) => !(scope === "tv" && /gross|gar/.test(k))).map((k) => {
      const vals = S.map((s) => s[k]);
      const best = Math.max(...vals.filter((v) => v != null));
      return `<tr><td>${esc(METRICS[k].long)}</td>${vals.map((v) =>
        `<td class="num ${v != null && v === best && vals.filter((x) => x === best).length === 1 ? "best" : ""}">${esc(METRICS[k].fmt(v))}</td>`).join("")}</tr>`;
    }).join("")).join("");

  body.innerHTML = `
  <section class="section grid two">
    <div class="card"><h2>Cumulative RAR</h2><p class="muted">By year of career, counted from each person's first modeled title.</p>
      <div class="chart-box tall"><canvas id="c-cum-rar" aria-label="Cumulative RAR by career year"></canvas></div></div>
    ${scope === "tv" ? "" : `<div class="card"><h2>Cumulative GAR</h2><p class="muted">Box office added over replacement, today's dollars. Films only: TV has no box office.</p>
      <div class="chart-box tall"><canvas id="c-cum-gar" aria-label="Cumulative GAR by career year"></canvas></div></div>`}
  </section>
  <section class="section card"><h2>Percentile profile</h2><p class="muted">Each person against their own role's peers (4+ titles${scope === "all" ? "" : `, ${scope === "tv" ? "TV" : "film"} only`}). 50 is average.</p>
    <div class="chart-box tall"><canvas id="c-profile" aria-label="Percentile profile"></canvas></div></section>
  <section class="section card"><h2>Side by side</h2><p class="muted"><span style="color:var(--accent)">●</span> marks the leader on each row.</p>
    <div class="table-wrap"><table><thead>${head}</thead><tbody>${rows}</tbody></table></div></section>`;
  drawCharts();
}

function cumulative(films, key) {
  if (!films.length) return [];
  const first = Math.min(...films.map((f) => f.year));
  const byYear = new Map();
  films.forEach((f) => { if (f[key] != null) byYear.set(f.year - first, (byYear.get(f.year - first) || 0) + f[key]); });
  const last = Math.max(0, ...byYear.keys());
  let run = 0;
  const pts = [];
  for (let y = 0; y <= last; y++) { run += byYear.get(y) || 0; pts.push({ x: y + 1, y: run }); }
  return pts;
}

function drawCharts() {
  if (picks.length < 2 || !document.getElementById("c-cum-rar")) return;
  if (!window.Chart) return void addEventListener("load", drawCharts, { once: true });
  chartDefaults();
  const line = (id, key, fmt, tick) => makeChart(document.getElementById(id), {
    type: "line",
    data: { datasets: picks.map((x, i) => ({
      label: people[x.id].name,
      data: cumulative(people[x.id].roles[x.role].films.filter((f) => scope === "all" || f.kind === scope), key),
      borderColor: series(i), backgroundColor: series(i), borderWidth: 2, pointRadius: 0, pointHoverRadius: 5, tension: 0.15,
    })) },
    options: {
      maintainAspectRatio: false, layout: { padding: { right: 120 } },
      interaction: { mode: "index", intersect: false },
      plugins: { legend: { position: "top", align: "start" }, tooltip: { callbacks: {
        title: (it) => `Career year ${it[0].parsed.x}`, label: (it) => `${it.dataset.label}: ${fmt(it.parsed.y)}`,
      } } },
      scales: {
        x: { type: "linear", title: { display: true, text: "Career year" }, ticks: { stepSize: 5 }, grid: { display: false } },
        y: { ticks: tick ? { callback: tick } : {}, grid: { color: (c) => (c.tick.value === 0 ? css("--text-secondary") : css("--grid")) } },
      },
    },
    plugins: [endLabels],
  });
  line("c-cum-rar", "rar", (v) => num(v, 1));
  if (document.getElementById("c-cum-gar")) line("c-cum-gar", "gar", (v) => money(v), (v) => money(v, 1));

  const pct = {};
  makeChart(document.getElementById("c-profile"), {
    type: "bar",
    data: {
      labels: profileKeys().map((k) => METRICS[k].label),
      datasets: picks.map((x, i) => {
        pct[x.role] ??= percentileTable(index, x.role, 4, scope);
        const s = scoped(people[x.id].roles[x.role].summary, scope) || {};
        return {
          label: `${people[x.id].name} (${ROLE_LABEL[x.role]})`,
          data: profileKeys().map((k) => pct[x.role](k, s[k])),
          raw: profileKeys().map((k) => METRICS[k].fmt(s[k])),
          backgroundColor: series(i), borderColor: css("--surface-1"), borderWidth: { right: 0, top: 1, bottom: 1 },
          borderRadius: 4, borderSkipped: "left", categoryPercentage: 0.8, barPercentage: 0.9,
        };
      }),
    },
    options: {
      indexAxis: "y", maintainAspectRatio: false,
      plugins: { legend: { position: "top", align: "start" }, tooltip: { callbacks: {
        label: (it) => `${it.dataset.label}: ${it.raw ?? "—"}th pct (${it.dataset.raw[it.dataIndex]})`,
      } } },
      scales: { x: { min: 0, max: 100, title: { display: true, text: "Percentile" }, grid: { color: (c) => (c.tick.value === 50 ? css("--text-secondary") : css("--grid")) } }, y: { grid: { display: false } } },
    },
  });
}
