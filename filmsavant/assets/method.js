import { initChrome, getMeta, esc } from "./app.js";
await initChrome();
const el = document.getElementById("model-stats");
try {
  const m = (await getMeta()).model;
  const r = m.ratings, g = m.gross;
  const pct = (x) => (x == null ? "—" : `${(x * 100).toFixed(1)}%`);
  el.innerHTML = `<h3>Current build</h3>
  <table><tbody>
    <tr><td>Directing share / cast share</td><td class="num">${r.scheme.director_share} / ${r.scheme.cast_share}</td></tr>
    <tr><td>Billing exponent α</td><td class="num">${r.scheme.alpha}</td></tr>
    <tr><td>Shrinkage (RAR): typical titles to keep half the signal, actors / directors</td><td class="num">${r.shrinkage_half_films.actor} / ${r.shrinkage_half_films.director}</td></tr>
    <tr><td>Shrinkage (GAR), actors / directors</td><td class="num">${g.shrinkage_half_films.actor} / ${g.shrinkage_half_films.director}</td></tr>
    <tr><td>Held-out variance explained, beyond era/genre/medium (RAR / GAR)</td><td class="num">${pct(r.holdout_r2)} / ${pct(g.holdout_r2)}</td></tr>
    <tr><td>Titles in the model (RAR / GAR)</td><td class="num">${r.films.toLocaleString()} / ${g.films.toLocaleString()}</td></tr>
  </tbody></table>`;
} catch (e) { el.remove(); }
