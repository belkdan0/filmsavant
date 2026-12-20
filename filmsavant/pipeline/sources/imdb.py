"""IMDb user ratings from IMDb's official bulk datasets.

https://developer.imdb.com/non-commercial-datasets/ - free for personal and
non-commercial use only. A commercial site needs an IMDb data licence.
"""
import gzip
import io
import time

from common import CACHE, session

URL = "https://datasets.imdbws.com/title.ratings.tsv.gz"


def ratings(wanted_ids):
    wanted = {i for i in wanted_ids if i}
    path = CACHE / "imdb" / "title.ratings.tsv.gz"
    if not path.exists() or time.time() - path.stat().st_mtime > 6 * 86400:
        path.parent.mkdir(parents=True, exist_ok=True)
        r = session().get(URL, timeout=300)
        r.raise_for_status()
        path.write_bytes(r.content)
    out = {}
    with gzip.open(path, "rt", encoding="utf-8") as f:
        next(f)
        for line in f:
            tconst, avg, votes = line.rstrip("\n").split("\t")
            if tconst in wanted:
                out[tconst] = {"imdb": float(avg), "imdb_votes": int(votes)}
    return out
