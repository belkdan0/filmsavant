"""Synthetic demo data so the site works before any API keys are added.

Every person, film and series here is FICTIONAL. The site shows a "demo data" banner
whenever meta.json has "demo": true. Each fake person has a hidden true talent,
so you can check that RAR/GAR recover it (see pipeline/check_demo.py).
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from assemble import assemble  # noqa: E402
from common import CACHE  # noqa: E402

FIRST = ["Mara", "Jonah", "Ines", "Theo", "Priya", "Callum", "Noor", "Felix", "Ada",
         "Rafael", "Juno", "Silas", "Odette", "Kofi", "Lena", "Mateo", "Wren", "Idris",
         "Saoirse", "Elio", "Beatrix", "Dashiell", "Yara", "Caspian", "Halle", "Ronan",
         "Ottilie", "Lucan", "Marisol", "Bastian"]
LAST = ["Vantrell", "Quillon", "Ashgrove", "Delacorte", "Brennick", "Halloway", "Marchetti",
        "Okafor-Lane", "Castellane", "Wexley", "Thornbury", "Ravensloe", "Kincaid-Moor",
        "Sorrento", "Albescu", "Penhallow", "Ferrante", "Ostrava", "Lindqvist-Hale",
        "Mercier-Bly", "Abernathe", "Duvall-Ross", "Nakashima-Grey", "Esterhaus", "Pellegrine"]
GENRES = ["Drama", "Comedy", "Action", "Thriller", "Horror", "Science Fiction",
          "Romance", "Animation", "Crime", "Adventure"]
GENRE_SCORE = {"Drama": 4, "Animation": 3, "Crime": 2, "Science Fiction": 1, "Adventure": 0,
               "Romance": -1, "Thriller": -1, "Comedy": -2, "Action": -3, "Horror": -6}
GENRE_GROSS = {"Animation": 0.6, "Adventure": 0.5, "Action": 0.45, "Science Fiction": 0.3,
               "Comedy": 0.0, "Horror": 0.1, "Thriller": -0.1, "Crime": -0.2, "Romance": -0.3,
               "Drama": -0.5}
WORDS = ["Night", "Harbor", "Glass", "Ember", "Last", "Silent", "Paper", "Iron", "Winter",
         "Orchard", "Signal", "Hollow", "Crown", "Velvet", "Static", "Northern", "Salt",
         "Lantern", "Echo", "Wild", "Golden", "Second", "Quiet", "Distant", "Burning"]
NOUNS = ["Line", "Kingdom", "Season", "Witness", "Garden", "Protocol", "Shore", "Debt",
         "Hours", "Atlas", "Departure", "Inheritance", "Frontier", "Machine", "Sisters",
         "Republic", "Weather", "Choir", "Arcade", "Crossing"]
AWARDS_A = ["Academy Award for Best Actor", "Golden Globe Award for Best Actor – Motion Picture Drama",
            "BAFTA Award for Best Actor in a Leading Role", "Screen Actors Guild Award for Outstanding Performance by a Male Actor",
            "Academy Award for Best Supporting Actress", "Critics' Choice Movie Award for Best Actress"]
AWARDS_D = ["Academy Award for Best Director", "Directors Guild of America Award for Outstanding Directing",
            "BAFTA Award for Best Direction", "Golden Globe Award for Best Director", "Palme d'Or"]


N_FILMS = 1700
N_TV = 350
TV_A = ["Primetime Emmy Award for Outstanding Lead Actor in a Drama Series",
        "Primetime Emmy Award for Outstanding Supporting Actress in a Comedy Series",
        "Golden Globe Award for Best Actress – Television Series Drama",
        "Screen Actors Guild Award for Outstanding Performance by an Ensemble in a Drama Series"]
TV_D = ["Primetime Emmy Award for Outstanding Directing for a Drama Series",
        "Directors Guild of America Award for Outstanding Directing – Comedy Series"]


def main(seed=7):
    rng = random.Random(seed)
    used = set()

    def name():
        for tries in range(10000):
            mid = f" {rng.choice('ABCDEFGHJKLMNPRSTVW')}." if tries > 50 else ""
            n = f"{rng.choice(FIRST)}{mid} {rng.choice(LAST)}"
            if n not in used:
                used.add(n)
                return n
        raise RuntimeError("name pool exhausted")

    actors = [{"pid": str(100000 + i), "name": name(), "talent": rng.gauss(0, 9),
               "draw": rng.gauss(0, 0.6), "start": rng.randint(1990, 2018)} for i in range(900)]
    directors = [{"pid": str(200000 + i), "name": name(), "talent": rng.gauss(0, 10),
                  "draw": rng.gauss(0, 0.5), "start": rng.randint(1990, 2016)} for i in range(320)]
    # a few actor-directors
    for d in directors[:6]:
        a = rng.choice(actors)
        d["pid"], d["name"] = a["pid"], a["name"]

    films, titles = [], set()
    for i in range(N_FILMS):
        year = rng.randint(1990, 2025)
        genre = rng.choice(GENRES)
        base = f"{'The ' if rng.random() < .4 else ''}{rng.choice(WORDS)} {rng.choice(NOUNS)}"
        t, n = base, 1
        while t in titles:  # sequels for repeated titles
            n += 1
            t = f"{base} {['', '', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII'][n] if n < 9 else n}"
        titles.add(t)
        dpool = [d for d in directors if d["start"] <= year] or directors
        apool = [a for a in actors if a["start"] <= year <= a["start"] + 30] or actors
        # better talent gets more work
        d = max(rng.sample(dpool, 3), key=lambda x: x["talent"] + rng.gauss(0, 15))
        cast = sorted(rng.sample(apool, 8), key=lambda a: -(a["draw"] + rng.gauss(0, .8)))
        credits = [{"pid": d["pid"], "name": d["name"], "role": "director", "order": 0}]
        credits += [{"pid": a["pid"], "name": a["name"], "role": "actor", "order": j,
                     "character": f"Role {j + 1}"} for j, a in enumerate(cast)]
        w = [1 / (j + 1) for j in range(8)]
        ws = sum(w)
        talent = 0.35 * d["talent"] + sum(0.45 * w[j] / ws * a["talent"] for j, a in enumerate(cast))
        draw = 0.35 * d["draw"] + sum(0.45 * w[j] / ws * a["draw"] for j, a in enumerate(cast))
        quality = 62 + GENRE_SCORE[genre] + talent + rng.gauss(0, 6)
        budget = round(10 ** rng.uniform(6.3, 8.4), -5) if rng.random() < .85 else None
        log_g = (17.2 + GENRE_GROSS[genre] + 0.75 * ((__import__("math").log(budget) - 16.8) if budget else 0)
                 + 1.6 * draw + 0.02 * (quality - 62) + rng.gauss(0, .7))
        gross = round(__import__("math").exp(log_g), -3) if rng.random() < .9 else None
        crit = max(5, min(99, quality + rng.gauss(0, 9) + 4))
        aud = max(20, min(95, quality * .7 + 20 + rng.gauss(0, 4)))
        r = {"imdb": round(aud / 10, 1), "imdb_votes": rng.randint(5000, 900000),
             "tmdb": round(aud / 10 + rng.gauss(0, .2), 1), "tmdb_votes": rng.randint(200, 20000),
             "lb": round(min(5, max(.5, aud / 20 + rng.gauss(-.3, .2))), 2)}
        if rng.random() < .85:
            r["rt"] = round(max(0, min(100, crit * 1.1 - 8 + rng.gauss(0, 8))))
            r["mc"] = round(crit)
        noms = wins = 0
        if quality > 74:
            noms = rng.randint(1, int((quality - 70) // 2) + 1)
            wins = sum(rng.random() < .3 for _ in range(noms))
        films.append({"uid": f"movie:{900000 + i}", "kind": "movie",
                      "tmdb_id": 900000 + i, "imdb_id": f"tt9{i:06d}", "title": t, "year": year,
                      "genres": [genre], "budget": budget, "gross": gross, "poster": None,
                      "ratings": r, "credits": credits, "film_noms": noms, "film_wins": wins,
                      "_talent": {d["pid"]: d["talent"], **{a["pid"]: a["talent"] for a in cast}}})

    # ---- fictional TV series: no box office, regular cast, rotating directors
    import math
    SHOW = ["Precinct", "House", "Hospital", "Dynasty", "Station", "Academy", "Files", "Agency",
            "County", "Bureau", "Company", "Island", "Hotel", "Unit", "Family"]
    for i in range(N_TV):
        year = rng.randint(1995, 2024)
        seasons = max(1, int(rng.expovariate(1 / 3)) + 1)
        genre = rng.choice(["Drama", "Comedy", "Crime", "Science Fiction", "Thriller", "Animation"])
        base = f"{rng.choice(WORDS)} {rng.choice(SHOW)}"
        t, n = base, 1
        while t in titles:
            n += 1
            t = f"{base} ({n})"
        titles.add(t)
        apool = [a for a in actors if a["start"] <= year <= a["start"] + 30] or actors
        cast = sorted(rng.sample(apool, 6), key=lambda a: -(a["draw"] + rng.gauss(0, .8)))
        ds = rng.sample(directors, rng.randint(2, 3))
        eps = [rng.randint(3, 20) for _ in ds]
        credits = [{"pid": d["pid"], "name": d["name"], "role": "director", "order": 0,
                    "share": e / sum(eps), "episodes": e} for d, e in zip(ds, eps)]
        credits += [{"pid": a["pid"], "name": a["name"], "role": "actor", "order": j,
                     "character": f"Regular {j + 1}", "episodes": seasons * 10} for j, a in enumerate(cast)]
        w = [1 / (j + 1) for j in range(6)]
        talent = sum(0.35 * c["share"] * d["talent"] for c, d in zip(credits, ds)) + \
            sum(0.45 * w[j] / sum(w) * a["talent"] for j, a in enumerate(cast))
        quality = 68 + GENRE_SCORE[genre] / 2 + talent + 0.8 * math.log(seasons) + rng.gauss(0, 6)
        aud = max(25, min(96, quality * .7 + 24 + rng.gauss(0, 4)))
        r = {"imdb": round(aud / 10, 1), "imdb_votes": rng.randint(2000, 400000),
             "tmdb": round(aud / 10 + rng.gauss(0, .2), 1), "tmdb_votes": rng.randint(100, 8000)}
        if rng.random() < .6:
            r["rt"] = round(max(0, min(100, quality * 1.1 - 6 + rng.gauss(0, 9))))
        noms = rng.randint(1, 6) if quality > 76 else 0
        films.append({"uid": f"tv:{800000 + i}", "kind": "tv", "tmdb_id": 800000 + i,
                      "imdb_id": f"tt8{i:06d}", "title": t, "year": year,
                      "end_year": min(2026, year + seasons - 1), "seasons": seasons, "episodes": seasons * 10,
                      "genres": [genre], "budget": None, "gross": None, "poster": None,
                      "ratings": r, "credits": credits, "film_noms": noms,
                      "film_wins": sum(rng.random() < .3 for _ in range(noms)),
                      "_talent": {**{d["pid"]: d["talent"] for d in ds}, **{a["pid"]: a["talent"] for a in cast}}})

    # person awards: credited people on nominated titles, better ones more often
    pa = {}
    for f in films:
        if not f["film_noms"]:
            continue
        for c in f["credits"][:4]:
            tal = f["_talent"][c["pid"]]
            if rng.random() < 0.18 + tal / 60:
                won = rng.random() < 0.3
                if f["kind"] == "tv":
                    pool = TV_D if c["role"] == "director" else TV_A
                else:
                    pool = AWARDS_D if c["role"] == "director" else AWARDS_A
                pa.setdefault(c["pid"], []).append({"award": rng.choice(pool), "won": won,
                                                    "film_uid": f["uid"], "film": f["title"],
                                                    "year": f["year"] + 1})
    truth = {a["pid"]: a["talent"] for a in actors}
    truth.update({"d" + d["pid"]: d["talent"] for d in directors})
    (CACHE).mkdir(exist_ok=True)
    (CACHE / "demo_truth.json").write_text(json.dumps(truth))
    for f in films:
        f.pop("_talent")
    meta = {}
    for f in films:
        for c in f["credits"]:
            m = meta.setdefault(c["pid"], {"actor": 0, "director": 0})
            m[c["role"]] += 1
    for m in meta.values():
        for k in ("actor", "director"):
            m[k] = int(m[k] * rng.uniform(1.0, 1.6))  # career > modeled universe
    assemble(films, pa, meta, set(), {
        "demo": True,
        "sources": {"tmdb": False, "imdb": False, "omdb": False, "letterboxd": False, "wikidata": False},
    })


if __name__ == "__main__":
    main()
