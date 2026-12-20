"""Turn normalized films + awards into the static JSON the site reads."""
import shutil
import statistics as st
import time

import metrics
from common import CONFIG, DATA_OUT, to_current_dollars, write_json


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return round(st.mean(xs), 2) if xs else None


def finalize_film(f):
    r = f["ratings"]
    min_votes = CONFIG["model"]["min_tmdb_votes_for_rating"]
    aud = []
    if r.get("imdb") is not None:
        aud.append(r["imdb"] * 10)
    if r.get("tmdb") and (r.get("tmdb_votes") or 0) >= min_votes:
        aud.append(r["tmdb"] * 10)
    if r.get("lb") is not None:
        aud.append(r["lb"] * 20)
    crit = [r[k] for k in ("rt", "mc") if r.get(k) is not None]
    f["audience"] = round(st.mean(aud), 1) if aud else None
    f["critic"] = round(st.mean(crit), 1) if crit else None
    parts = [x for x in (f["audience"], f["critic"]) if x is not None]
    f["score"] = round(st.mean(parts), 1) if parts else None
    f["gross_adj"] = round(to_current_dollars(f.get("gross"), f["year"])) if f.get("gross") else None
    f["budget_adj"] = round(to_current_dollars(f.get("budget"), f["year"])) if f.get("budget") else None
    return f


ACTING_WORDS = ("Actor", "Actress", "Performance", "Supporting", "Cast", "Ensemble")
DIRECTING_WORDS = ("Director", "Directing", "Direction")


def _award_role(a, film_role, roles):
    """Which of a person's roles an award belongs to."""
    label = a["award"]
    if any(w in label for w in DIRECTING_WORDS) and "director" in roles:
        return "director"
    if any(w in label for w in ACTING_WORDS) and "actor" in roles:
        return "actor"
    on_film = film_role.get(a.get("film_uid"))
    if on_film and len(on_film) == 1:
        return next(iter(on_film))
    return max(roles, key=lambda k: len(roles[k]))


def _summary(rows, career_credits, awards):
    g = [r["gross_adj"] for r in rows if r.get("gross_adj")]
    rar = [r["rar"] for r in rows if r.get("rar") is not None]
    gar = [r["gar"] for r in rows if r.get("gar") is not None]
    years = [r["year"] for r in rows]
    return {
        "films": len(rows),
        "career_credits": career_credits,
        "span": [min(years), max(years)] if years else None,
        "wins": sum(1 for a in awards if a["won"]),
        "noms": len(awards),
        "films_nominated": sum(1 for r in rows if r.get("film_noms")),
        "films_won": sum(1 for r in rows if r.get("film_wins")),
        "total_gross_adj": round(sum(g)) if g else None,
        "avg_gross_adj": round(sum(g) / len(g)) if g else None,
        "gross_films": len(g),
        "avg_score": _mean([r.get("score") for r in rows]),
        "avg_critic": _mean([r.get("critic") for r in rows]),
        "avg_audience": _mean([r.get("audience") for r in rows]),
        "avg_imdb": _mean([r.get("imdb") for r in rows]),
        "avg_rt": _mean([r.get("rt") for r in rows]),
        "avg_mc": _mean([r.get("mc") for r in rows]),
        "avg_lb": _mean([r.get("lb") for r in rows]),
        "rar": round(sum(rar), 2) if rar else None,
        "raa": round(sum(r["raa"] for r in rows if r.get("raa") is not None), 2) if rar else None,
        "rar_per_film": round(sum(rar) / len(rar), 3) if rar else None,
        "gar": round(sum(gar)) if gar else None,
        "gaa": round(sum(r["gaa"] for r in rows if r.get("gaa") is not None)) if gar else None,
        "gar_per_film": round(sum(gar) / len(gar)) if gar else None,
    }


def assemble(films, person_awards, person_meta, seed_pids, meta_extra):
    films = [finalize_film(f) for f in films]
    # individual nominations per (person, role) feed the model's prior
    noms = {}
    for pid, awards in person_awards.items():
        for a in awards:
            if any(w in a["award"] for w in DIRECTING_WORDS):
                noms[(pid, "director")] = noms.get((pid, "director"), 0) + 1
            elif any(w in a["award"] for w in ACTING_WORDS):
                noms[(pid, "actor")] = noms.get((pid, "actor"), 0) + 1
    info = metrics.compute(films, noms)
    unc, eff = info["uncertainty"], info["effects"]

    by_person = {}
    for f in films:
        for c in f["credits"]:
            p = by_person.setdefault(c["pid"], {"name": c["name"], "photo": c.get("photo"),
                                                "roles": {}})
            p["roles"].setdefault(c["role"], []).append({
                "uid": f["uid"], "kind": f.get("kind", "movie"), "tmdb_id": f["tmdb_id"],
                "imdb_id": f.get("imdb_id"), "title": f["title"],
                "end_year": f.get("end_year"), "seasons": f.get("seasons"),
                "episodes": c.get("episodes"),
                "year": f["year"], "genres": f["genres"][:2], "poster": f.get("poster"),
                "character": c.get("character"), "billing": c["order"] + 1 if c["role"] == "actor" else None,
                "weight": c.get("weight"),
                "score": f.get("score"), "expected_score": f.get("expected_score"),
                "critic": f.get("critic"), "audience": f.get("audience"),
                "imdb": f["ratings"].get("imdb"), "rt": f["ratings"].get("rt"),
                "mc": f["ratings"].get("mc"), "lb": f["ratings"].get("lb"),
                "tmdb": f["ratings"].get("tmdb"),
                "gross_adj": f.get("gross_adj"), "gross": f.get("gross"),
                "expected_gross_adj": f.get("expected_gross_adj"),
                "budget_adj": f.get("budget_adj"),
                "film_noms": f.get("film_noms", 0), "film_wins": f.get("film_wins", 0),
                "rar": c.get("rar"), "raa": c.get("raa"), "gar": c.get("gar"), "gaa": c.get("gaa"),
            })

    min_films = CONFIG["output"]["min_films_listed"]
    index = []
    if DATA_OUT.exists():
        shutil.rmtree(DATA_OUT / "people", ignore_errors=True)
    for pid, p in by_person.items():
        keep = pid in seed_pids or any(len(v) >= min_films for v in p["roles"].values())
        if not keep:
            continue
        meta = person_meta.get(pid, {})
        awards = sorted(person_awards.get(pid, []), key=lambda a: (a["year"] or 0))
        film_role = {}
        for role, rows in p["roles"].items():
            for r in rows:
                film_role.setdefault(r["uid"], set()).add(role)
        roles = {}
        for role, rows in p["roles"].items():
            rows.sort(key=lambda r: (r["year"], r["title"]))
            # awards credited to this role: those tied to a film this person had this role on;
            # awards with no film attached go to their primary role
            ra = [a for a in awards if _award_role(a, film_role, p["roles"]) == role]
            summ = _summary(rows, meta.get(role), ra)
            summ["movies"] = sum(1 for r in rows if r["kind"] == "movie")
            summ["series"] = sum(1 for r in rows if r["kind"] == "tv")
            # film-only and TV-only views (career totals and RAR split by medium)
            summ["by_kind"] = {}
            for kind in ("movie", "tv"):
                sub = [r for r in rows if r["kind"] == kind]
                if sub:
                    uids = {r["uid"] for r in sub}
                    ks = _summary(sub, None, [a for a in ra if a.get("film_uid") in uids])
                    summ["by_kind"][kind] = {k: v for k, v in ks.items() if k != "career_credits"}
            u = unc.get((pid, role), {})
            summ["rar_sd"] = round(u["ratings"], 2) if u.get("ratings") is not None else None
            summ["gar_sd"] = round(u["gross"]) if u.get("gross") is not None else None
            e = eff["ratings"].get((pid, role))
            summ["effect"] = round(e[0], 3) if e else None
            roles[role] = {"summary": summ, "films": rows}
        doc = {"id": pid, "name": p["name"], "photo": meta.get("photo") or p["photo"],
               "imdb_id": meta.get("imdb_id"), "roles": roles, "awards": awards}
        write_json(DATA_OUT / "people" / f"{pid}.json", doc)
        index.append({"id": pid, "name": p["name"], "photo": doc["photo"],
                      "roles": {r: v["summary"] for r, v in roles.items()}})

    index.sort(key=lambda e: -max((v.get("rar") or -1e9) for v in e["roles"].values()))
    write_json(DATA_OUT / "people.json", index)
    write_json(DATA_OUT / "meta.json", {
        "site_name": CONFIG["site_name"],
        "generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "dollar_year": time.gmtime().tm_year,
        "films": sum(1 for f in films if f.get("kind", "movie") == "movie"),
        "series": sum(1 for f in films if f.get("kind") == "tv"),
        "people": len(index),
        "model": {
            "ratings": info["ratings"], "gross": info["gross"],
            "params": CONFIG["model"],
        },
        **meta_extra,
    })
    print(f"wrote {len(index)} people, {len(films)} films -> {DATA_OUT}")
