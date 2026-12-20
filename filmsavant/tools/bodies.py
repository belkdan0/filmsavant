HOME = """
<section class="hero">
  <h1>The numbers behind the names.</h1>
  <p>Credits, awards, box office and critic and audience ratings for actors and directors across film and TV, plus
  <strong>RAR</strong> and <strong>GAR</strong>: how much better a film rates and grosses with them than with a replacement-level stand-in.</p>
  <div class="hero-search"><input type="search" placeholder="Try a name…" aria-label="Search people" id="hero-search"></div>
</section>

<section class="section card">
  <div class="section-head">
    <h2 id="lb-title">Leaderboard</h2>
    <div class="chips">
      <div class="seg" role="group" aria-label="Role">
        <button type="button" data-role="actor" aria-pressed="true">Actors</button>
        <button type="button" data-role="director" aria-pressed="false">Directors</button>
      </div>
      <div id="scope-holder"></div>
      <label class="muted">Sort <select id="lb-sort"></select></label>
      <label class="muted">Min titles <select id="lb-min"><option>4</option><option selected>8</option><option>15</option><option>25</option></select></label>
      <button class="btn primary" id="compare-go" disabled>Compare selected</button>
    </div>
  </div>
  <div class="table-wrap" id="lb-table"></div>
  <p class="muted" id="lb-more"></p>
</section>

<section class="section grid two">
  <div class="card">
    <h2>Ratings value vs. box-office value</h2>
    <p class="muted" id="scatter-note">Each dot is one person. Up and right adds both critical and commercial value. GAR counts films only: TV has no box office.</p>
    <div class="chart-box tall"><canvas id="scatter" aria-label="Scatter of RAR against GAR"></canvas></div>
  </div>
  <div class="card">
    <h2>How RAR is spread</h2>
    <p class="muted">Career RAR across everyone in the current filter. Replacement level sits at 0.</p>
    <div class="chart-box tall"><canvas id="hist" aria-label="Histogram of RAR"></canvas></div>
  </div>
</section>
"""

PERSON = """
<div id="person"><div class="empty">Loading…</div></div>
"""

COMPARE = """
<h1>Compare</h1>
<p class="muted">Add two to four people. Pick the role to compare for anyone who both acts and directs.</p>
<div class="chips section" id="chips"></div>
<div class="compare-add section"><input type="search" id="add-person" placeholder="Add a person…" aria-label="Add a person to compare"></div>
<div id="compare-body"></div>
"""

METHOD = """
<article class="prose">
<h1>Methodology</h1>
<p>FilmSavant borrows the structure of baseball's Wins Above Replacement and applies it to film. A replacement-level player is the kind a team can sign for the minimum at any time. A replacement-level actor or director is the film-industry equivalent: someone a studio could hire in the same slot for a typical project, with no star power or particular talent.</p>

<h2>Data</h2>
<ul>
  <li><strong>Universe:</strong> the most-voted films on TMDb per release year (default 1990 onward, 300 a year) and the most-voted TV series per first-air year (80 a year), plus every reasonably known title of each person in <code>pipeline/seeds.json</code>. Each film keeps its director(s) and its top 8 billed cast.</li>
  <li><strong>TV series:</strong> a whole series counts as one title. Its cast is the regulars (in at least 20% of episodes), in billing order. Directors are those who directed at least 10% of its episodes, and they split the directing share by episodes directed. Guest spots and talk-show appearances are left out.</li>
  <li><strong>Audience score (0–100):</strong> the mean of the IMDb user rating ×10, the TMDb rating ×10 (when it has 50+ votes) and the Letterboxd average ×20 (when API access is granted).</li>
  <li><strong>Critic score (0–100):</strong> the mean of the Rotten Tomatoes Tomatometer and the Metascore, via OMDb. No public API offers the Rotten Tomatoes audience score, so FilmSavant does not use it.</li>
  <li><strong>FilmScore:</strong> the mean of the critic and audience scores (or whichever one exists).</li>
  <li><strong>Grossing:</strong> TMDb worldwide revenue, adjusted to today's dollars with US CPI-U. Films with unknown revenue are left out of GAR, not counted as zero. TV has no box office, so <strong>GAR covers films only</strong>. Series count toward RAR, ratings, credits and awards.</li>
  <li><strong>Awards:</strong> Wikidata wins and nominations, filtered to major ceremonies: Oscars, Emmys, Globes, BAFTA, SAG, Critics' Choice (film and TV), DGA, Spirit, Peabody, TCA, Cannes, Venice, Berlin, César, Goya, Gotham and Saturn. A win also counts as a nomination. "Nominated films" counts films that got a nomination for anyone involved.</li>
</ul>

<h2>Step 1 — Context (the "park and era" adjustment)</h2>
<p>A baseline regression predicts each title's FilmScore from its era (5-year bucket), primary genre and medium (film or TV). The medium term matters because series average noticeably higher user ratings than films, so a show shouldn't look above expectation just for being TV. For grossing, the target is the log of inflation-adjusted worldwide gross, and the baseline also controls for log budget, because a $200M tentpole is expected to out-gross a $5M drama whoever is in it.</p>
<span class="formula">residual = actual − expected(era, genre[, budget])</span>

<h2>Step 2 — Playing time</h2>
<p>Each credit carries a share of the title's result. The director(s) split a directing share and the top-billed cast splits a cast share in proportion to 1/billing<sup>α</sup>. About <strong>0.20</strong> goes to writers, crew, studio and luck, and nobody is credited with it. Instead of being fixed by hand, the directing share and α are <strong>chosen by cross-validation</strong>: the settings that best predict films the model hasn't seen win.</p>

<h2>Step 3 — Above average (a regularized plus-minus)</h2>
<p>Every film's residual is split among all its credited people at once with a ridge regression, like basketball's RAPM. Because co-stars are solved together, an actor who keeps working with a great director doesn't take that director's credit. The ridge penalty pulls people with few films toward average (0). Someone with about 8 films keeps roughly half of their raw signal.</p>
<span class="formula">residual_film ≈ Σ weight_person × effect_person      (ridge-penalized)</span>
<p>Three refinements matter most for actors, whose individual signal is smaller and more tangled with their co-stars' than a director's:</p>
<ul>
  <li><strong>Informed prior.</strong> A newcomer isn't shrunk to "exactly average". They're shrunk toward what their casting history predicts: how often they're billed first or second, how much they work, and how often they're individually nominated. Basketball analysts use the same trick with box-score priors for RAPM.</li>
  <li><strong>Separate shrinkage for actors and directors,</strong> each tuned on held-out titles.</li>
  <li><strong>Reliability weighting.</strong> A film rated by 500 people is a noisier measurement than one rated by 500,000, so it counts for less.</li>
</ul>
<p>On the demo data, where each fictional person's true talent is known, these refinements took the correlation between estimated and true actor ability from 0.15 to 0.19. Adding TV series lifted it to 0.22, and a universe twice as big lifted it further, to about 0.26. Directors went from 0.66 to 0.72.</p>
<div id="model-stats"></div>

<h2>Step 4 — Replacement level (the "positional" adjustment)</h2>
<p>Replacement level is the <strong>20th-percentile</strong> effect among regulars (5+ modeled films), computed separately for actors and for directors. Each role is measured against its own pool, the way WAR measures a shortstop against shortstops.</p>

<h2>Step 5 — RAR and GAR</h2>
<span class="formula">credit_film = weight × (effect + unexplained_film − replacement)
RAR = Σ_films credit_film                              [FilmScore points]
GAR = Σ_films gross × (1 − e^−credit_film)              [today's US$, credit in log-gross]</span>
<p><code>unexplained_film</code> is whatever part of the film's result the model couldn't attribute to anyone's usual level. Each person takes their weight's share of it. A strong film counts for more than a weak one with the same people, the same way WAR credits the season a player actually had rather than his talent.</p>
<p>RAR is measured in FilmScore points. An RAR of +2.0 on a film means it rated about two points higher (out of 100) than it would have with a replacement-level person in that slot. GAR is measured in dollars: how much less the film would have grossed with that stand-in. Both are counting stats, so they grow with a career, as WAR does. The per-film versions are rate stats. RAA and GAA (shown on person pages) are the same sums measured against average rather than replacement.</p>

<h2>Uncertainty</h2>
<p>Every career RAR and GAR comes with a ± figure. It's the standard deviation over 30 bootstrap refits, each one resampling titles with replacement. A ±12 next to an RAR of 40 means the ranking is solid. A ±30 means treat it loosely.</p>

<h2>Caveats</h2>
<ul>
  <li>Casting isn't random. Good directors attract good actors and good scripts. The joint regression handles some of this, but not all.</li>
  <li>Awards and ratings coverage is thinner for older and non-English films.</li>
  <li>Revenue on TMDb is crowd-sourced. Free OMDb keys allow 1,000 calls a day, so critic coverage fills in over several nightly runs.</li>
  <li>Career credit counts come from TMDb and cover every film and series (guest spots under 3 episodes excluded). The modeled stats only cover titles in the universe.</li>
  <li>A ten-season series counts as one title, the same as a film. That keeps long-running shows from swamping a career, but it undercounts how much of someone's work a series represents.</li>
</ul>
</article>
"""

PAGES = [
    ("index.html", "FilmSavant — film analytics for actors & directors", "home.js", HOME, "home"),
    ("person.html", "FilmSavant — person", "person.js", PERSON, ""),
    ("compare.html", "FilmSavant — compare", "compare.js", COMPARE, "compare"),
    ("methodology.html", "FilmSavant — methodology", "method.js", METHOD, "method"),
]
