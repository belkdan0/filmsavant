"""Fetch everything and write data/.  Usage:  python pipeline/build.py

Env: TMDB_API_KEY (required), OMDB_API_KEY (recommended),
     LETTERBOXD_CLIENT_ID / LETTERBOXD_CLIENT_SECRET (optional, needs approval).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from assemble import assemble  # noqa: E402
from common import CONFIG, env  # noqa: E402
from sources import imdb, letterboxd, omdb, tmdb, wikidata  # noqa: E402


def optional(name, fn, *args):
    """Run an optional source; a failure becomes a warning, not a failed build."""
    try:
        return fn(*args)
    except Exception as e:  # noqa: BLE001
        print(f"::warning::{name} failed and was skipped this run: {e}")
        return {}


def main():
    if not env("TMDB_API_KEY"):
        print("TMDB_API_KEY missing - building demo data instead")
        import demo
        return demo.main()

    seeds = json.loads((Path(__file__).parent / "seeds.json").read_text())["people"]
    seed_pids = set()
    for s in seeds:
        if str(s).isdigit():
            seed_pids.add(str(s))
        else:
            hit = tmdb.search_person(s)
            if hit:
                seed_pids.add(str(hit["id"]))
            else:
                print(f"  seed not found: {s}")

    print("1/6 TMDb universe (films + TV series)")
    uids = tmdb.discover_universe()
    for pid in seed_pids:
        uids += tmdb.person_title_uids(pid, CONFIG["universe"]["min_vote_count"] // 3)
    uids = list(dict.fromkeys(uids))
    films = [f for f in (tmdb.title(u) for u in uids) if f]
    print(f"  {sum(f['kind'] == 'movie' for f in films)} films, {sum(f['kind'] == 'tv' for f in films)} series")

    print("2/6 IMDb ratings")
    ir = optional("IMDb datasets", imdb.ratings, [f["imdb_id"] for f in films])
    print("3/6 OMDb (Rotten Tomatoes, Metacritic)")
    om = optional("OMDb", omdb.ratings, [f["imdb_id"] for f in sorted(films, key=lambda f: -(f["ratings"]["tmdb_votes"] or 0))])
    print("4/6 Letterboxd")
    lb = optional("Letterboxd", letterboxd.ratings, [f["tmdb_id"] for f in films if f["kind"] == "movie"])  # Letterboxd is film-only
    for f in films:
        f["ratings"].update(ir.get(f["imdb_id"], {}))
        o = om.get(f["imdb_id"], {})
        f["ratings"].update({k: v for k, v in o.items() if k in ("rt", "mc")})
        if o.get("gross_domestic"):
            f["gross_domestic"] = o["gross_domestic"]
        if f["kind"] == "movie" and f["tmdb_id"] in lb:
            f["ratings"]["lb"] = lb[f["tmdb_id"]]

    print("5/6 Wikidata awards")
    fa = optional("Wikidata title awards", wikidata.title_awards, [f["uid"] for f in films])
    for f in films:
        a = fa.get(f["uid"], {})
        f["film_noms"], f["film_wins"] = a.get("noms", 0), a.get("wins", 0)

    # people who will be listed
    counts = {}
    for f in films:
        for c in f["credits"]:
            counts.setdefault((c["pid"], c["role"]), 0)
            counts[(c["pid"], c["role"])] += 1
    listed = {pid for (pid, _), n in counts.items() if n >= CONFIG["output"]["min_films_listed"]} | seed_pids
    pa = optional("Wikidata person awards", wikidata.person_awards, sorted(listed))

    print(f"6/6 career credit counts for {len(listed)} people + model")
    meta = {pid: tmdb.career_credit_counts(pid) for pid in listed}

    assemble(films, pa, meta, seed_pids, {
        "demo": False,
        "sources": {
            "tmdb": True, "imdb": bool(ir), "omdb": bool(om),
            "letterboxd": bool(lb), "wikidata": True,
        },
    })


if __name__ == "__main__":
    main()
