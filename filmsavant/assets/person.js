import {
  initChrome, getIndex, getPerson, getMeta, param, METRICS, ROLE_LABEL, esc, avatar, poster, money, num, int,
  percentileTable, chartDefaults, makeChart, series, css, sortableTable, scoped, scopeButtons, years, SCOPE_LABEL,
} from "./app.js";

const root = document.getElementById("person");
const PCT_KEYS = ["rar", "rar_per_film", "gar", "avg_score", "avg_critic", "avg_audience", "avg_gross_adj", "noms", "wins", "career_credits"];
let person, role, index, meta, scope = "all";

await initChrome(() => person && drawCharts());
try {
  [person, index, meta] = await Promise.all([getPerson(param("id")), getIndex(), getMeta()]);
} catch (e) {
  root.innerHTML = `<div class="empty">Nobody found with that id. <a href="index.html">Back to leaderboards</a></div>`;
  throw e;
}
const roles = Object.keys(person.roles).sort((a, b) => person.roles[b].films.length - person.roles[a].films.length);
role = roles.includes(param("role")) ? param("role") : roles[0];
if (["movie", "tv"].includes(param("scope"))) scope = param("scope");
const titles = () => person.roles[role].films.filter((f) => scope === "all" || f.kind === scope);
const kindsHere = () => new Set(person.roles[role].films.map((f) => f.kind));
document.title = `${person.name} — FilmSavant`;
render();


function render() {
  if (scope !== "all" && !kindsHere().has(scope)) scope = "all";
  const all = person.roles[role].summary;
  const s = { ...scoped(all, scope), career_credits: scope === "all" ? all.career_credits : null,
    rar_sd: scope === "all" ? all.rar_sd : null, gar_sd: scope === "all" ? all.gar_sd : null };
  const pct = percentileTable(index, role, 4, scope);
  const noGross = scope === "tv";
  const span = s.span ? `${s.span[0]}–${s.span[1]}` : "";
  root.innerHTML = `
  <div class="person-head">
    ${avatar(person, "avatar lg")}
    <div>
      <h1>${esc(person.name)}</h1>
      <div class="muted">${roles.map((r) => ROLE_LABEL[r]).join(" · ")} · ${span}
        ${person.imdb_id ? ` · <a href="https://www.imdb.com/name/${esc(person.imdb_id)}/" rel="noopener">IMDb</a>` : ""}
        ${/^\d+$/.test(person.id) && !meta.demo ? ` · <a href="https://www.themoviedb.org/person/${esc(person.id)}" rel="noopener">TMDb</a>` : ""}</div>
    </div>
    <div class="actions">
      ${roles.length > 1 ? `<div class="seg" role="group" aria-label="Role">${roles.map((r) => `<button type="button" data-role="${r}" aria-pressed="${r === role}">${ROLE_LABEL[r]}</button>`).join("")}</div>` : ""}
      ${kindsHere().size > 1 ? scopeButtons(scope) : ""}
      <a class="btn" href="compare.html?p=${esc(person.id)}:${role}&scope=${scope}">Compare…</a>
    </div>
  </div>

  <div class="tiles">
    ${tile("RAR", `${num(s.rar, 1)}${s.rar_sd != null ? `<span class="pm" title="Bootstrap standard error">±${num(s.rar_sd, 1)}</span>` : ""}`, `${num(s.rar_per_film, 2)} per film`, true)}
    ${noGross ? tile("GAR", "—", "TV has no box office", true) : tile("GAR", `${money(s.gar)}${s.gar_sd != null ? `<span class="pm" title="Bootstrap standard error">±${money(s.gar_sd)}</span>` : ""}`, `${money(s.gar_per_film)} per film`, true)}
    ${tile(scope === "all" ? "Credits" : `${SCOPE_LABEL[scope]} titles`, scope === "all" ? int(s.career_credits) : int(s.films),
      scope === "all" ? `${int(all.movies)} films · ${int(all.series)} series modeled` : "modeled")}
    ${tile("Awards", `${int(s.wins)} / ${int(s.noms)}`, "wins / nominations")}
    ${tile("Nominated titles", int(s.films_nominated), `${int(s.films_won)} won something`)}
    ${noGross ? "" : tile("Total gross", money(s.total_gross_adj), `${int(s.gross_films)} films with box office`)}
    ${noGross ? "" : tile("Avg gross", money(s.avg_gross_adj), "per film, today's $")}
    ${tile("FilmScore", num(s.avg_score, 1), "avg, 0–100")}
    ${tile("Critics", num(s.avg_critic, 0), `RT ${s.avg_rt == null ? "—" : s.avg_rt.toFixed(0) + "%"} · MC ${num(s.avg_mc, 0)}`)}
    ${tile("Audience", num(s.avg_audience, 0), `IMDb ${num(s.avg_imdb, 1)} · LB ${s.avg_lb == null ? "—" : num(s.avg_lb, 2) + "★"}`)}
  </div>

  <section class="section card">
    <div class="section-head"><h2>Signature work</h2><span class="muted">Highest RAR as ${ROLE_LABEL[role].toLowerCase()}</span></div>
    <div class="poster-grid">${titles().filter((f) => f.rar != null).sort((a, b) => b.rar - a.rar).slice(0, 6).map((f) => `
      <div class="poster-card">${poster(f)}<div class="t">${esc(f.title)}</div>
        <div class="m">${f.kind === "tv" ? "TV · " : ""}${years(f)} · RAR ${num(f.rar, 2)}${f.gross_adj ? ` · ${money(f.gross_adj)}` : ""}${f.film_wins ? " · won" : f.film_noms ? " · nom" : ""}</div></div>`).join("")}</div>
  </section>

  <section class="section grid two">
    <div class="card">
      <h2>Percentile rankings</h2>
      <p class="muted">Against every ${ROLE_LABEL[role].toLowerCase()} with 4+ modeled ${scope === "tv" ? "series" : scope === "movie" ? "films" : "titles"}.</p>
      <div class="pct-legend"><span>Poor</span><span>Average</span><span>Great</span></div>
      <div class="pct-list">${PCT_KEYS.map((k) => pctRow(k, s[k], pct(k, s[k]))).join("")}</div>
    </div>
    <div class="card">
      <h2>FilmScore by title</h2>
      <p class="muted">Each dot is a film or series. Hover a dot for the score its era, genre and medium predicted.</p>
      <div class="chart-box tall"><canvas id="c-score" aria-label="FilmScore for each film by year"></canvas></div>
    </div>
  </section>

  <section class="section grid two">
    <div class="card">
      <h2>RAR by title</h2>
      <p class="muted">Rating points added over a replacement-level ${ROLE_LABEL[role].toLowerCase()}.</p>
      <div class="chart-box"><canvas id="c-rar" aria-label="RAR per film"></canvas></div>
    </div>
    ${noGross ? "" : `    <div class="card">
      <h2>GAR by film</h2>
      <p class="muted">Box office added over replacement, today's dollars. Films only.</p>
      <div class="chart-box"><canvas id="c-gar" aria-label="GAR per film"></canvas></div>
    </div>`}
  </section>

  <section class="section card">
    <div class="section-head"><h2>Filmography</h2><span class="muted">Modeled films and series · click a column to sort</span></div>
    <div class="table-wrap" id="films"></div>
  </section>

  <section class="section card">
    <div class="section-head"><h2>Awards &amp; nominations</h2><span class="muted">Major ceremonies</span></div>
    <div class="table-wrap" id="awards"></div>
  </section>`;

  root.querySelectorAll("[data-role]").forEach((b) => b.addEventListener("click", () => {
    role = b.dataset.role;
    history.replaceState(null, "", `?id=${person.id}&role=${role}&scope=${scope}`);
    render();
  }));
  root.querySelectorAll("[data-scope]").forEach((b) => b.addEventListener("click", () => {
    scope = b.dataset.scope;
    history.replaceState(null, "", `?id=${person.id}&role=${role}&scope=${scope}`);
    render();
  }));

  const films = titles();
  sortableTable(document.getElementById("films"), films, [
    { key: "year", label: "Year", cls: "num", fmt: (v, r) => years(r) },
    { key: "title", label: "Title", html: (r) => `<span class="film">${poster(r, "poster sm")}<span>${esc(r.title)}${r.kind === "tv" ? ` <span class="badge">TV${r.seasons ? ` · ${r.seasons} season${r.seasons > 1 ? "s" : ""}` : ""}</span>` : ""}${r.film_wins ? ' <span class="badge win">won</span>' : r.film_noms ? ' <span class="badge">nom</span>' : ""}</span></span>` },
    ...(role === "actor" ? [{ key: "billing", label: "Billing", cls: "num" }] : []),
    { key: "score", label: "FilmScore", cls: "num", fmt: (v) => num(v, 1) },
    { key: "critic", label: "Critic", cls: "num", fmt: (v) => num(v, 0) },
    { key: "audience", label: "Audience", cls: "num", fmt: (v) => num(v, 0) },
    { key: "imdb", label: "IMDb", cls: "num", fmt: (v) => num(v, 1) },
    { key: "rt", label: "RT", cls: "num", fmt: (v) => (v == null ? "—" : `${v}%`) },
    { key: "gross_adj", label: "Gross (adj.)", cls: "num", fmt: (v) => money(v) },
    { key: "film_noms", label: "Film noms", cls: "num" },
    { key: "rar", label: "RAR", cls: "num", html: (r) => signed(r.rar, num(r.rar, 2)) },
    { key: "gar", label: "GAR", cls: "num", html: (r) => signed(r.gar, money(r.gar)) },
  ], { sortKey: "year" });

  const kindOf = (a) => (a.film_uid ? a.film_uid.split(":")[0] : null);
  const aw = person.awards.filter((a) => roleOfAward(a) === role && (scope === "all" || kindOf(a) === scope));
  const awEl = document.getElementById("awards");
  if (!aw.length) awEl.innerHTML = `<p class="muted">No major-ceremony nominations on record for this role.</p>`;
  else sortableTable(awEl, aw, [
    { key: "year", label: "Year", cls: "num" },
    { key: "award", label: "Award" },
    { key: "film", label: "Title", fmt: (v) => v ?? "—" },
    { key: "won", label: "Result", html: (r) => (r.won ? '<span class="badge win">Won</span>' : '<span class="badge">Nominated</span>') },
  ], { sortKey: "year" });

  drawCharts();
}

function roleOfAward(a) {
  // mirror of pipeline/assemble.py::_award_role, using this person's roles
  const roles = Object.keys(person.roles);
  if (/Director|Directing|Direction/.test(a.award) && roles.includes("director")) return "director";
  if (/Actor|Actress|Performance|Supporting|Cast|Ensemble/.test(a.award) && roles.includes("actor")) return "actor";
  const on = roles.filter((r) => person.roles[r].films.some((f) => f.uid === a.film_uid));
  if (on.length === 1) return on[0];
  return roles.sort((x, y) => person.roles[y].films.length - person.roles[x].films.length)[0];
}

function tile(k, v, sub, key) {
  return `<div class="tile${key ? " key" : ""}"><div class="k">${k}</div><div class="v">${v}</div><div class="s">${sub ?? ""}</div></div>`;
}
function signed(v, t) { return v == null ? "—" : `<span class="${v >= 0 ? "pos" : "neg"}">${esc(t)}</span>`; }

// diverging blue (low) -> gray -> red (high), interpolated in sRGB between the theme's poles
function divColor(p) {
  const hex = (h) => h.replace("#", "").match(/../g).map((x) => parseInt(x, 16));
  const lo = hex(css("--div-lo")), mid = hex(css("--mid")), hi = hex(css("--div-hi"));
  const t = Math.abs(p - 50) / 50, end = p < 50 ? lo : hi;
  const c = mid.map((m, i) => Math.round(m + (end[i] - m) * Math.min(1, t * 1.15)));
  return `rgb(${c.join(",")})`;
}
function pctRow(k, value, p) {
  const m = METRICS[k];
  if (p == null) return `<div class="pct-row"><span class="name">${m.label}</span><div class="pct-track"></div><span class="val">—</span></div>`;
  const col = divColor(p);
  return `<div class="pct-row" title="${esc(m.long)}: ${esc(m.fmt(value))} (${p}th percentile)">
    <span class="name">${m.label}</span>
    <div class="pct-track" role="img" aria-label="${esc(m.long)} ${p}th percentile">
      <div class="pct-fill" style="width:${p}%;background:${col};opacity:.35"></div>
      <div class="pct-dot" style="left:${p}%;background:${col}">${p}</div>
    </div>
    <span class="val">${esc(m.fmt(value))}</span></div>`;
}

function drawCharts() {
  if (!window.Chart) return void addEventListener("load", drawCharts, { once: true });
  chartDefaults();
  const films = titles();
  const sc = films.filter((f) => f.score != null);
  const sets = [["movie", "Film", "circle", 0], ["tv", "TV series", "rectRounded", 1]]
    .map(([k, label, shape, i]) => ({
      label, pointStyle: shape,
      data: sc.filter((f) => f.kind === k).map((f) => ({ x: f.year + (f.tmdb_id % 7) / 10 - 0.3, y: f.score, f })),
      backgroundColor: series(i), borderColor: css("--surface-1"), borderWidth: 2,
      pointRadius: 5, pointHoverRadius: 7, pointHitRadius: 8,
    })).filter((d) => d.data.length);
  makeChart(document.getElementById("c-score"), {
    type: "scatter",
    data: { datasets: sets },
    options: {
      maintainAspectRatio: false,
      plugins: { legend: { display: sets.length > 1, position: "top", align: "start" }, tooltip: { callbacks: {
        title: (it) => `${it[0].raw.f.title} (${it[0].raw.f.kind === "tv" ? "TV, " : ""}${years(it[0].raw.f)})`,
        label: (it) => {
          const f = it.raw.f;
          return [`FilmScore ${num(f.score, 1)} (expected ${num(f.expected_score, 1)})`,
            `Critic ${num(f.critic, 0)} · Audience ${num(f.audience, 0)}`,
            `${f.kind === "tv" ? "" : `Gross ${money(f.gross_adj)} · `}RAR ${num(f.rar, 2)}`];
        },
      } } },
      scales: {
        x: { ticks: { callback: (v) => Math.round(v), stepSize: 5 }, title: { display: true, text: "Release year" } },
        y: { title: { display: true, text: "FilmScore (0–100)" }, suggestedMin: 30, suggestedMax: 95 },
      },
    },
  });
  bars("c-rar", films.filter((f) => f.rar != null), "rar", (v) => num(v, 2), "RAR");
  if (document.getElementById("c-gar")) bars("c-gar", films.filter((f) => f.gar != null), "gar", (v) => money(v), "GAR", (v) => money(v, 1));
}

function bars(id, rows, key, fmt, label, tick) {
  makeChart(document.getElementById(id), {
    type: "bar",
    data: { labels: rows.map((f) => `${f.year} ${f.title}${f.kind === "tv" ? " (TV)" : ""}`), datasets: [{
      data: rows.map((f) => f[key]),
      backgroundColor: rows.map((f) => (f[key] >= 0 ? css("--pos") : css("--neg"))),
      borderRadius: 4, borderSkipped: false, maxBarThickness: 18, categoryPercentage: 0.9,
    }] },
    options: {
      maintainAspectRatio: false,
      plugins: { legend: { display: false }, tooltip: { callbacks: { label: (it) => `${label} ${fmt(it.raw)}` } } },
      scales: {
        x: { grid: { display: false }, ticks: { callback(v) { return this.getLabelForValue(v).slice(0, 4); }, maxRotation: 0, autoSkip: true, maxTicksLimit: 10 } },
        y: { ticks: tick ? { callback: tick } : {}, grid: { color: (c) => (c.tick.value === 0 ? css("--text-secondary") : css("--grid")) } },
      },
    },
  });
}
