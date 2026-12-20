"""Shared helpers: config, cached HTTP, inflation adjustment."""
import hashlib
import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache"
DATA_OUT = ROOT / "data"

CONFIG = json.loads((Path(__file__).parent / "config.json").read_text())


def env(name, default=None):
    v = os.environ.get(name, default)
    return v if v else default


# ---------------------------------------------------------------- HTTP cache
_session = None


def session():
    global _session
    if _session is None:
        import requests
        _session = requests.Session()
        _session.headers["User-Agent"] = CONFIG["user_agent"]
    return _session


def cached_get(url, params=None, ttl_days=30, namespace="http", headers=None,
               min_interval=0.0, retries=4):
    """GET JSON with an on-disk cache (reused across GitHub Actions runs)."""
    key_src = url + json.dumps(params or {}, sort_keys=True)
    # never let API keys into the cache key file name
    key = hashlib.sha1(key_src.encode()).hexdigest()
    path = CACHE / namespace / key[:2] / f"{key}.json"
    if path.exists() and (time.time() - path.stat().st_mtime) < ttl_days * 86400:
        return json.loads(path.read_text())
    last_err = None
    for attempt in range(retries):
        if min_interval:
            time.sleep(min_interval)
        try:
            r = session().get(url, params=params, headers=headers, timeout=60)
            if r.status_code == 429:
                time.sleep(2 ** attempt * 2)
                continue
            if r.status_code == 404:
                data = None
                break
            if r.status_code in (401, 403):
                # bad/unactivated key or daily limit - retrying won't help
                raise PermissionError(f"{r.status_code} from {url.split('?')[0]}: {r.text[:200]}")
            r.raise_for_status()
            data = r.json()
            break
        except PermissionError:
            raise
        except Exception as e:  # network hiccup
            last_err = e
            time.sleep(2 ** attempt)
    else:
        raise RuntimeError(f"GET failed for {url}: {last_err}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))
    return data


# ---------------------------------------------------------------- inflation
# US CPI-U annual averages (BLS, 1982-84=100). Years past the table are
# extrapolated at 2.5%/yr - update this table each January.
CPI = {
    1970: 38.8, 1971: 40.5, 1972: 41.8, 1973: 44.4, 1974: 49.3, 1975: 53.8,
    1976: 56.9, 1977: 60.6, 1978: 65.2, 1979: 72.6, 1980: 82.4, 1981: 90.9,
    1982: 96.5, 1983: 99.6, 1984: 103.9, 1985: 107.6, 1986: 109.6, 1987: 113.6,
    1988: 118.3, 1989: 124.0, 1990: 130.7, 1991: 136.2, 1992: 140.3,
    1993: 144.5, 1994: 148.2, 1995: 152.4, 1996: 156.9, 1997: 160.5,
    1998: 163.0, 1999: 166.6, 2000: 172.2, 2001: 177.1, 2002: 179.9,
    2003: 184.0, 2004: 188.9, 2005: 195.3, 2006: 201.6, 2007: 207.3,
    2008: 215.3, 2009: 214.5, 2010: 218.1, 2011: 224.9, 2012: 229.6,
    2013: 233.0, 2014: 236.7, 2015: 237.0, 2016: 240.0, 2017: 245.1,
    2018: 251.1, 2019: 255.7, 2020: 258.8, 2021: 271.0, 2022: 292.7,
    2023: 304.7, 2024: 313.7,
}


def cpi(year):
    if year in CPI:
        return CPI[year]
    lo, hi = min(CPI), max(CPI)
    if year < lo:
        return CPI[lo]
    return CPI[hi] * (1.025 ** (year - hi))


def to_current_dollars(amount, year, target_year=None):
    if not amount or not year:
        return None
    target_year = target_year or time.gmtime().tm_year
    return amount * cpi(target_year) / cpi(year)


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, separators=(",", ":"), allow_nan=False))
