"""Wikidata: award wins (P166) and nominations (P1411) for people and films.

No key needed. Joined on TMDb ids: P4985 (person) and P4947 (film).
Data is CC0. Coverage is good for major ceremonies, patchier for small ones.
"""
from common import CONFIG, cached_get

ENDPOINT = "https://query.wikidata.org/sparql"

PEOPLE_Q = """
SELECT ?tmdb ?kind ?awardLabel ?workTmdb ?workTv ?workLabel ?time WHERE {
  VALUES ?tmdb { %s }
  ?p wdt:P4985 ?tmdb .
  { ?p p:P166 ?st . ?st ps:P166 ?award . BIND("win" AS ?kind) }
  UNION
  { ?p p:P1411 ?st . ?st ps:P1411 ?award . BIND("nom" AS ?kind) }
  OPTIONAL { ?st pq:P1686 ?work . OPTIONAL { ?work wdt:P4947 ?workTmdb } OPTIONAL { ?work wdt:P4983 ?workTv } }
  OPTIONAL { ?st pq:P585 ?time }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}"""

# %%PROP%% is P4947 (TMDb movie id) or P4983 (TMDb TV series id)
FILMS_Q = """
SELECT ?tmdb ?kind ?awardLabel WHERE {
  VALUES ?tmdb { %s }
  ?f wdt:%%PROP%% ?tmdb .
  { ?f p:P166 ?st . ?st ps:P166 ?award . BIND("win" AS ?kind) }
  UNION
  { ?f p:P1411 ?st . ?st ps:P1411 ?award . BIND("nom" AS ?kind) }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}"""


def _major(label):
    return any(k.lower() in (label or "").lower() for k in CONFIG["awards_keywords"])


def _run(query, ids, batch=150):
    rows = []
    ids = [str(i) for i in ids]
    for i in range(0, len(ids), batch):
        values = " ".join(f'"{x}"' for x in ids[i:i + batch])
        d = cached_get(ENDPOINT, {"query": query % values, "format": "json"},
                       ttl_days=14, namespace="wikidata", min_interval=0.5,
                       headers={"Accept": "application/sparql-results+json"})
        for b in (d or {}).get("results", {}).get("bindings", []):
            rows.append({k: v["value"] for k, v in b.items()})
    return rows


def person_awards(person_ids):
    out = {}
    for r in _run(PEOPLE_Q, person_ids):
        if not _major(r.get("awardLabel")):
            continue
        out.setdefault(r["tmdb"], []).append({
            "award": r["awardLabel"],
            "won": r["kind"] == "win",
            "film_uid": (f"movie:{r['workTmdb']}" if r.get("workTmdb", "").isdigit()
                         else f"tv:{r['workTv']}" if r.get("workTv", "").isdigit() else None),
            "film": r.get("workLabel"),
            "year": int(r["time"][:4]) if r.get("time") else None,
        })
    # de-duplicate (Wikidata sometimes holds the same statement twice)
    for k, v in out.items():
        seen, uniq = set(), []
        for a in v:
            key = (a["award"], a["won"], a["film_uid"], a["year"])
            if key not in seen:
                seen.add(key)
                uniq.append(a)
        out[k] = uniq
    return out


def title_awards(uids):
    """{uid: {"wins", "noms"}} for films ("movie:ID") and series ("tv:ID")."""
    out = {}
    rows = []
    for kind, prop in (("movie", "P4947"), ("tv", "P4983")):
        ids = [u.split(":")[1] for u in uids if u.startswith(kind + ":")]
        if ids:
            rows += [{**r, "uid": f"{kind}:{r['tmdb']}"} for r in _run(FILMS_Q.replace("%%PROP%%", prop), ids)]
    for r in rows:
        if not _major(r.get("awardLabel")):
            continue
        o = out.setdefault(r["uid"], {"wins": 0, "noms": 0})
        if r["kind"] == "win":
            o["wins"] += 1
        o["noms"] += 1  # a win counts as a nomination too
    return out
