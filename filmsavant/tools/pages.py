"""Writes the HTML pages from one shared shell (run after editing the shell)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

HEAD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="Film analytics for actors and directors: credits, awards, box office, ratings, and RAR/GAR.">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%2314161c'/%3E%3Cpath d='M7 8h4v16H7zm7 0h4v16h-4zm7 0h4v16h-4z' fill='%23c8102e'/%3E%3C/svg%3E">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=Inter:wght@400;500;600;700&display=swap">
<link rel="stylesheet" href="assets/style.css">
<script src="assets/vendor/chart.umd.js" defer></script>
</head>
<body>
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="index.html"><span class="brand-mark" aria-hidden="true"></span>FilmSavant</a>
    <nav aria-label="Main">
      <a href="index.html"{cur_home}>Leaderboards</a>
      <a href="compare.html"{cur_compare}>Compare</a>
      <a href="methodology.html"{cur_method}>Methodology</a>
    </nav>
    <div class="header-search"><input type="search" placeholder="Search actors &amp; directors" aria-label="Search actors and directors" data-global-search></div>
    <button class="theme-btn" type="button" data-theme-toggle>Dark mode</button>
  </div>
</header>
<div class="demo-banner" data-demo-banner hidden><div class="wrap"><strong>Demo data.</strong> Every person and film shown is fictional. Add your API keys (see README) and the next build loads real data.</div></div>
<main class="wrap">
"""

FOOT = """</main>
<footer class="site-footer">
  <div class="wrap">
    <p data-updated></p>
    <p>This product uses the TMDB API but is not endorsed or certified by TMDB. Information courtesy of IMDb (https://www.imdb.com), used under its non-commercial dataset terms. Critic scores via OMDb. Awards via Wikidata (CC0). Letterboxd data only where the Letterboxd API has granted access.</p>
    <p>FilmSavant is an independent project and is not affiliated with MLB, Baseball Savant, IMDb, Rotten Tomatoes, Metacritic, Letterboxd or TMDB.</p>
  </div>
</footer>
<script type="module" src="assets/{script}"></script>
</body>
</html>
"""

def page(name, title, script, body, cur):
    marks = {k: (' aria-current="page"' if k == cur else "") for k in ("home", "compare", "method")}
    html = HEAD.format(title=title, cur_home=marks["home"], cur_compare=marks["compare"],
                       cur_method=marks["method"]) + body + FOOT.format(script=script)
    (ROOT / name).write_text(html)

if __name__ == "__main__":
    import bodies
    for args in bodies.PAGES:
        page(*args)
    print("pages written")
