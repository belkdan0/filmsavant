"""OMDb: Rotten Tomatoes Tomatometer (critics) and Metacritic, keyed by IMDb id.

Needs OMDB_API_KEY (https://www.omdbapi.com/apikey.aspx). Rotten Tomatoes'
*audience* score is not available from any public API, so it is not used.
"""
from common import CACHE, CONFIG, cached_get, env

BASE = "https://www.omdbapi.com/"


def _parse(d):
    out = {}
    for r in (d or {}).get("Ratings", []):
        v = r.get("Value", "")
        try:
            if r["Source"] == "Rotten Tomatoes":
                out["rt"] = float(v.rstrip("%"))
            elif r["Source"] == "Metacritic":
                out["mc"] = float(v.split("/")[0])
        except ValueError:
            pass
    bo = (d or {}).get("BoxOffice", "")
    if bo and bo != "N/A":
        try:
            out["gross_domestic"] = int(bo.replace("$", "").replace(",", ""))
        except ValueError:
            pass
    return out


def ratings(imdb_ids):
    key = env("OMDB_API_KEY")
    if not key:
        print("  OMDb: no OMDB_API_KEY - critic scores skipped")
        return {}
    budget = CONFIG["omdb"]["max_calls_per_run"]
    out, calls = {}, 0
    import hashlib, json
    for iid in imdb_ids:
        if not iid:
            continue
        params = {"i": iid, "apikey": key}
        # check the cache without spending a call
        k = hashlib.sha1((BASE + json.dumps(params, sort_keys=True)).encode()).hexdigest()
        cached = (CACHE / "omdb" / k[:2] / f"{k}.json").exists()
        if not cached:
            if calls >= budget:
                continue
            calls += 1
        try:
            d = cached_get(BASE, params, ttl_days=120, namespace="omdb")
        except PermissionError as e:
            print(f"::warning::OMDb refused the key, so critic scores are skipped this run "
                  f"(kept {len(out)} already fetched). OMDb said: {e}")
            print("  Fix: check the OMDB_API_KEY secret, and click the activation link in OMDb's email.")
            break
        if d and d.get("Response") == "True":
            out[iid] = _parse(d)
    print(f"  OMDb: {calls} new calls, {len(out)} films with data")
    return out
