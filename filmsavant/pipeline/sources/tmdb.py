"""TMDb: film + TV universe, credits, budget & worldwide gross, person filmographies.

Needs TMDB_API_KEY (free: https://www.themoviedb.org/settings/api). Accepts either
the v3 key or the v4 "API Read Access Token".

Every title gets a uid, "movie:<id>" or "tv:<id>", because TMDb movie and TV ids
overlap.
"""
import time

from common import CONFIG, cached_get, env

BASE = "https://api.themoviedb.org/3"


def _auth():
    key = env("TMDB_API_KEY")
    if not key:
        raise SystemExit("TMDB_API_KEY is not set")
    if len(key) > 40:  # v4 bearer token
        return {}, {"Authorization": f"Bearer {key}"}
    return {"api_key": key}, None


def get(path, ttl_days=30, **params):
    p, h = _auth()
    p.update(params)
    return cached_get(BASE + path, p, ttl_days=ttl_days, namespace="tmdb",
                      headers=h, min_interval=0.03)


def _discover(kind, per_year, year_param):
    u = CONFIG["universe"]
    last = u["last_year"] or (time.gmtime().tm_year - 1)
    uids = []
    for year in range(u["first_year"], last + 1):
        for page in range(1, (per_year + 19) // 20 + 1):
            d = get(f"/discover/{kind}", ttl_days=60 if year < last else 7,
                    sort_by="vote_count.desc", include_adult="false", page=page,
                    **{year_param: year, "vote_count.gte": u["min_vote_count"]})
            if not d or not d.get("results"):
                break
            uids += [f"{kind}:{r['id']}" for r in d["results"]]
    return uids


def discover_universe():
    u = CONFIG["universe"]
    uids = _discover("movie", u["films_per_year"], "primary_release_year")
    if u.get("tv_per_year"):
        uids += _discover("tv", u["tv_per_year"], "first_air_date_year")
    return list(dict.fromkeys(uids))


def title(uid):
    kind, tid = uid.split(":")
    return movie(int(tid)) if kind == "movie" else tv(int(tid))


def _cast(cast, max_billing):
    cast = sorted(cast, key=lambda c: c.get("order", 99))
    return [{"pid": str(c["id"]), "name": c["name"], "role": "actor", "order": i,
             "character": c.get("character") or ", ".join(r.get("character", "") for r in c.get("roles", [])[:1]),
             "episodes": c.get("total_episode_count"),
             "photo": c.get("profile_path")} for i, c in enumerate(cast[:max_billing])]


def movie(tmdb_id):
    d = get(f"/movie/{tmdb_id}", append_to_response="credits,external_ids")
    if not d or not d.get("release_date"):
        return None
    credits = [{"pid": str(c["id"]), "name": c["name"], "role": "director", "order": 0,
                "photo": c.get("profile_path")}
               for c in d["credits"].get("crew", []) if c.get("job") == "Director"]
    credits += _cast(d["credits"].get("cast", []), CONFIG["credits"]["max_billing"])
    return {
        "uid": f"movie:{d['id']}", "kind": "movie", "tmdb_id": d["id"],
        "imdb_id": d.get("imdb_id") or d.get("external_ids", {}).get("imdb_id"),
        "title": d["title"], "year": int(d["release_date"][:4]),
        "genres": [g["name"] for g in d.get("genres", [])],
        "budget": d.get("budget") or None,
        "gross": d.get("revenue") or None,      # worldwide
        "poster": d.get("poster_path"),
        "ratings": {"tmdb": d.get("vote_average"), "tmdb_votes": d.get("vote_count")},
        "credits": credits,
    }


def tv(tmdb_id):
    """A series is one title. Directors are those who directed a real share of
    its episodes, weighted by episode count. Cast = top-billed regulars."""
    d = get(f"/tv/{tmdb_id}", append_to_response="aggregate_credits,external_ids")
    if not d or not d.get("first_air_date"):
        return None
    ac = d.get("aggregate_credits", {})
    total_eps = d.get("number_of_episodes") or 1
    dirs = []
    for c in ac.get("crew", []):
        eps = sum(j.get("episode_count", 0) for j in c.get("jobs", []) if j.get("job") == "Director")
        if eps:
            dirs.append((c, eps))
    dirs.sort(key=lambda x: -x[1])
    min_share = CONFIG["credits"].get("tv_min_director_share", 0.1)
    dirs = [x for x in dirs if x[1] / total_eps >= min_share][:4]
    tot = sum(e for _, e in dirs) or 1
    credits = [{"pid": str(c["id"]), "name": c["name"], "role": "director", "order": 0,
                "share": e / tot, "episodes": e, "photo": c.get("profile_path")} for c, e in dirs]
    # regulars only: drop people in under 20% of episodes
    regulars = [c for c in ac.get("cast", []) if (c.get("total_episode_count") or 0) >= 0.2 * total_eps]
    credits += _cast(regulars, CONFIG["credits"]["max_billing"])
    last_year = (d.get("last_air_date") or d["first_air_date"])[:4]
    return {
        "uid": f"tv:{d['id']}", "kind": "tv", "tmdb_id": d["id"],
        "imdb_id": d.get("external_ids", {}).get("imdb_id"),
        "title": d["name"], "year": int(d["first_air_date"][:4]),
        "end_year": int(last_year) if last_year.isdigit() else None,
        "seasons": d.get("number_of_seasons"), "episodes": d.get("number_of_episodes"),
        "genres": [g["name"] for g in d.get("genres", [])],
        "budget": None, "gross": None,            # no box office for TV
        "poster": d.get("poster_path"),
        "ratings": {"tmdb": d.get("vote_average"), "tmdb_votes": d.get("vote_count")},
        "credits": credits,
    }


def search_person(name):
    d = get("/search/person", ttl_days=90, query=name)
    res = (d or {}).get("results") or []
    return res[0] if res else None


def person(pid):
    return get(f"/person/{pid}", ttl_days=30, append_to_response="combined_credits")


def person_title_uids(pid, min_votes):
    cc = (person(pid) or {}).get("combined_credits", {})
    uids = []
    for c in cc.get("cast", []):
        if (c.get("vote_count") or 0) < min_votes:
            continue
        if c.get("media_type") == "tv" and (c.get("episode_count") or 0) < 3:
            continue  # skip guest spots, talk shows
        uids.append(f"{c['media_type']}:{c['id']}")
    uids += [f"{c['media_type']}:{c['id']}" for c in cc.get("crew", [])
             if c.get("job") == "Director" and (c.get("vote_count") or 0) >= min_votes]
    return uids


def career_credit_counts(pid):
    """Career credits across ALL films and series, not just the modeled universe."""
    p = person(pid) or {}
    cc = p.get("combined_credits", {})
    cast = {(c["media_type"], c["id"]) for c in cc.get("cast", [])
            if c.get("media_type") == "movie" or (c.get("episode_count") or 0) >= 3}
    dirs = {(c["media_type"], c["id"]) for c in cc.get("crew", []) if c.get("job") == "Director"}
    return {"actor": len(cast), "director": len(dirs),
            "imdb_id": p.get("imdb_id"), "photo": p.get("profile_path"),
            "birthday": p.get("birthday")}
