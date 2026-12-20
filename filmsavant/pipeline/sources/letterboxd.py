"""Letterboxd average member rating (0.5-5 stars).

Letterboxd's API is private: you must apply for access at
https://letterboxd.com/api-beta/ and agree to their terms. Their terms of use
prohibit scraping the website, so this adapter does NOTHING unless you have
been granted API credentials and set LETTERBOXD_CLIENT_ID and
LETTERBOXD_CLIENT_SECRET.

When access is granted, check the two endpoint paths below against the
documentation Letterboxd sends you (film lookup by TMDb id, and film
statistics) - they are marked TODO because the docs are not public.
"""
from common import cached_get, env, session

API = "https://api.letterboxd.com/api/v0"


def _token():
    cid, secret = env("LETTERBOXD_CLIENT_ID"), env("LETTERBOXD_CLIENT_SECRET")
    if not (cid and secret):
        return None
    r = session().post(f"{API}/auth/token", data={
        "grant_type": "client_credentials", "client_id": cid, "client_secret": secret})
    r.raise_for_status()
    return r.json()["access_token"]


def ratings(tmdb_ids):
    token = _token()
    if not token:
        print("  Letterboxd: no API credentials - skipped")
        return {}
    h = {"Authorization": f"Bearer {token}"}
    out = {}
    for tid in tmdb_ids:
        # TODO confirm: film lookup by external TMDb id
        films = cached_get(f"{API}/films", {"filmId": f"tmdb:{tid}"}, ttl_days=30,
                           namespace="letterboxd", headers=h, min_interval=0.2)
        items = (films or {}).get("items") or []
        if not items:
            continue
        # TODO confirm: statistics endpoint and field name
        stats = cached_get(f"{API}/film/{items[0]['id']}/statistics", None, ttl_days=14,
                           namespace="letterboxd", headers=h, min_interval=0.2)
        if stats and stats.get("rating"):
            out[tid] = float(stats["rating"])
    return out
