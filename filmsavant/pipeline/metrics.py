"""RAR / GAR - "WAR for film".

Baseball WAR = (runs above average + replacement adjustment) / runs-per-win,
where the replacement adjustment credits a player for the playing time he
absorbs at a level above freely-available (replacement) talent, and runs are
measured against park- and era-adjusted context.

FilmSavant mirrors each piece:

  context adjustment  -> a baseline model predicts each film's rating (or log
                         inflation-adjusted gross) from era, genre and, for
                         gross, budget. Residual = performance vs. context.
  playing time        -> each credit carries a weight: director(s) share D,
                         top-billed cast share C, split by billing as
                         1/rank^alpha. D, C and alpha are chosen by
                         cross-validation (see tune()).
  above average       -> a ridge regression (like basketball RAPM) splits every
                         film's residual among its credited people at once.
                         Upgrades for accuracy:
                           * prior-informed: unknowns shrink toward a prior
                             built from casting-market signals (billing,
                             volume, individual award nominations), not to 0
                           * separate, cross-validated shrinkage for actors
                             and directors
                           * films weighted by rating reliability (votes)
  replacement level   -> the Pth percentile (default 20th) effect among
                         regulars (>= N films) in the same role.
  RAR                 -> sum over films of weight x (effect + unexplained film
                         residual - replacement): credit for what actually
                         happened on each film, as WAR does.
  GAR                 -> same in log-gross space, converted per film into
                         dollars: gross x (1 - exp(-credit)).
  uncertainty         -> bootstrap over films gives a +/- for every RAR/GAR.
"""
import math

import numpy as np
from scipy.sparse import csr_matrix, diags
from scipy.sparse.linalg import lsqr

from common import CONFIG

ROLES = ("actor", "director")


# --------------------------------------------------------------- weights
def credit_weights(credits, scheme=None):
    s = scheme or {"director_share": CONFIG["credits"]["director_share"],
                   "cast_share": CONFIG["credits"]["cast_share"], "alpha": 1.0}
    dirs = [c for c in credits if c["role"] == "director"]
    cast = sorted([c for c in credits if c["role"] == "actor"], key=lambda c: c["order"])
    # TV: directors split by episodes directed; film co-directors split evenly
    if dirs and all(c.get("share") for c in dirs):
        out = [(c, s["director_share"] * c["share"]) for c in dirs]
    else:
        out = [(c, s["director_share"] / len(dirs)) for c in dirs]
    raw = [1.0 / (i + 1) ** s["alpha"] for i in range(len(cast))]
    tot = sum(raw) or 1
    out += [(c, s["cast_share"] * r / tot) for c, r in zip(cast, raw)]
    return out


# --------------------------------------------------------------- baseline
def _baseline(films, y, use_budget, row_w):
    """Context model: era (5-yr bucket) + primary genre + film/TV (+ log budget).

    TV is rated differently (IMDb series averages run higher), so the film/TV
    indicator keeps a series from looking "above expectation" just for being TV."""
    buckets = sorted({f["year"] // 5 * 5 for f in films})
    genres = sorted({(f["genres"] or ["Unknown"])[0] for f in films})
    cols = ["const"] + [f"y{b}" for b in buckets[1:]] + [f"g{g}" for g in genres[1:]]
    has_tv = any(f.get("kind") == "tv" for f in films) and any(f.get("kind") != "tv" for f in films)
    if has_tv:
        cols += ["tv"]
    if use_budget:
        cols += ["logbudget", "nobudget"]
    idx = {c: i for i, c in enumerate(cols)}
    X = np.zeros((len(films), len(cols)))
    lbs = [math.log(f["budget_adj"]) for f in films if f.get("budget_adj")]
    mean_lb = float(np.mean(lbs)) if lbs else 0.0
    for i, f in enumerate(films):
        X[i, 0] = 1
        b = f"y{f['year'] // 5 * 5}"
        if b in idx:
            X[i, idx[b]] = 1
        g = f"g{(f['genres'] or ['Unknown'])[0]}"
        if g in idx:
            X[i, idx[g]] = 1
        if has_tv and f.get("kind") == "tv":
            X[i, idx["tv"]] = 1
        if use_budget:
            if f.get("budget_adj"):
                X[i, idx["logbudget"]] = math.log(f["budget_adj"]) - mean_lb
            else:
                X[i, idx["nobudget"]] = 1
    Xw = X * row_w[:, None]
    A = Xw.T @ X + np.eye(len(cols))
    A[0, 0] -= 1  # don't shrink the intercept
    return X @ np.linalg.solve(A, Xw.T @ y)


# --------------------------------------------------------------- design
class Design:
    """Sparse film x (person, role) weight matrix for one weighting scheme."""

    def __init__(self, films, scheme):
        self.keys, self.col = [], {}
        rows, cols, vals = [], [], []
        for i, f in enumerate(films):
            for c, w in credit_weights(f["credits"], scheme):
                k = (c["pid"], c["role"])
                if k not in self.col:
                    self.col[k] = len(self.keys)
                    self.keys.append(k)
                rows.append(i)
                cols.append(self.col[k])
                vals.append(w)
        self.W = csr_matrix((vals, (rows, cols)), shape=(len(films), len(self.keys)))
        self.n = np.asarray((self.W > 0).sum(axis=0)).ravel()
        self.sumsq = np.asarray(self.W.multiply(self.W).sum(axis=0)).ravel()
        self.is_dir = np.array([k[1] == "director" for k in self.keys])
        # scale of a typical credit per role, so shrinkage settings are in "films"
        self.unit = {}
        for role, mask in (("actor", ~self.is_dir), ("director", self.is_dir)):
            v = (self.sumsq / np.maximum(self.n, 1))[mask]
            self.unit[role] = float(np.median(v)) if len(v) else 1.0


def _solve(D, r, row_w, half, prior=None, rows=None):
    """Weighted ridge: min sum_f w_f (r_f - W_f beta)^2 + sum_j lam_j (beta_j - mu_j)^2.

    half = {"actor": k, "director": k}: lam_j = k * typical credit^2, i.e. a
    person with k typical films keeps about half of their raw signal.
    """
    W = D.W if rows is None else D.W[rows]
    r = r if rows is None else r[rows]
    sw = np.sqrt(row_w if rows is None else row_w[rows])
    lam = np.where(D.is_dir, half["director"] * D.unit["director"], half["actor"] * D.unit["actor"])
    mu = np.zeros(len(D.keys)) if prior is None else prior
    lam0 = float(np.median(lam))
    scale = np.sqrt(lam0 / lam)               # beta - mu = scale * gamma
    A = diags(sw) @ W @ diags(scale)
    target = sw * (r - W @ mu)
    gamma = lsqr(A, target, damp=math.sqrt(lam0), atol=1e-8, btol=1e-8, iter_lim=3000)[0]
    return mu + scale * gamma


def _prior(D, beta, features):
    """Prior means from casting-market signals, fit separately per role."""
    if features is None:
        return None
    mu = np.zeros(len(D.keys))
    for role, mask in (("actor", ~D.is_dir), ("director", D.is_dir)):
        idx = np.where(mask)[0]
        if len(idx) < 30:
            continue
        X = np.array([features(D.keys[j]) for j in idx])
        X = np.column_stack([np.ones(len(idx)), X])
        wts = np.minimum(D.n[idx], 20).astype(float)   # trust prolific people's estimates more
        Xw = X * wts[:, None]
        coef = np.linalg.solve(Xw.T @ X + 1e-3 * np.eye(X.shape[1]), Xw.T @ beta[idx])
        mu[idx] = X @ coef
    return mu


def fit(D, r, row_w, half, features, rows=None):
    beta = _solve(D, r, row_w, half, rows=rows)
    if features is None:
        return beta
    mu = _prior(D, beta, features)
    return _solve(D, r, row_w, half, prior=mu, rows=rows)


# --------------------------------------------------------------- tuning
def _cv_score(films, r, row_w, scheme, half, features, folds):
    D = Design(films, scheme)
    sse = sst = 0.0
    for k in range(folds.max() + 1):
        train, test = np.where(folds != k)[0], np.where(folds == k)[0]
        beta = fit(D, r, row_w, half, features, rows=train)
        pred = D.W[test] @ beta
        sse += float(np.sum(row_w[test] * (r[test] - pred) ** 2))
        sst += float(np.sum(row_w[test] * (r[test] - np.average(r[test], weights=row_w[test])) ** 2))
    return 1 - sse / sst


def tune(films, r, row_w, features, log):
    """Coordinate search on held-out films: weighting scheme, then shrinkage."""
    t = CONFIG["model"].get("tuning", {})
    rng = np.random.default_rng(0)
    folds = rng.integers(0, t.get("folds", 5), len(films))
    scheme = {"director_share": CONFIG["credits"]["director_share"],
              "cast_share": CONFIG["credits"]["cast_share"], "alpha": 1.0}
    k0 = CONFIG["model"]["ridge_half_credits"]
    half = {"actor": k0, "director": k0}
    if not t.get("enabled", True):
        return scheme, half, None
    best = _cv_score(films, r, row_w, scheme, half, features, folds)
    log.append({"step": "start", "r2": round(best, 4)})
    for _ in range(2):  # two passes of coordinate search
        for key, grid in (("alpha", [0.0, 0.5, 1.0, 1.5, 2.0]),
                          ("director_share", [0.2, 0.3, 0.35, 0.45, 0.55])):
            for v in grid:
                cand = {**scheme, key: v}
                if key == "director_share":
                    cand["cast_share"] = round(0.8 - v, 3)
                s = _cv_score(films, r, row_w, cand, half, features, folds)
                if s > best + 1e-5:
                    best, scheme = s, cand
        for role in ROLES:
            for v in [1, 2, 4, 8, 16, 32, 64]:
                cand = {**half, role: v}
                s = _cv_score(films, r, row_w, scheme, cand, features, folds)
                if s > best + 1e-5:
                    best, half = s, cand
    log.append({"step": "tuned", "r2": round(best, 4), "scheme": scheme, "half": half})
    return scheme, half, best


# --------------------------------------------------------------- main
def _replacement(D, beta):
    m = CONFIG["model"]
    out = {}
    for role in ROLES:
        mask = np.array([k[1] == role for k in D.keys]) & (D.n >= m["replacement_min_films"])
        out[role] = float(np.percentile(beta[mask], m["replacement_percentile"])) if mask.any() else 0.0
    return out


def _features_fn(films, scheme, person_noms):
    """Casting-market signals per (person, role): known before judging any one film."""
    bill, cnt = {}, {}
    for f in films:
        for c in f["credits"]:
            k = (c["pid"], c["role"])
            cnt[k] = cnt.get(k, 0) + 1
            if c["role"] == "actor":
                bill.setdefault(k, []).append(c["order"] + 1)
    noms = person_noms or {}

    def feats(k):
        n = cnt.get(k, 1)
        b = bill.get(k)
        lead_share = sum(1 for x in b if x <= 2) / len(b) if b else 0.0
        return [math.log1p(n), lead_share, noms.get(k, 0) / n]
    return feats


def _target(films, name):
    rel = CONFIG["model"].get("reliability_votes", 20000)
    if name == "ratings":
        fs = [f for f in films if f.get("score") is not None]
        y = np.array([f["score"] for f in fs])
        votes = np.array([f["ratings"].get("imdb_votes") or (f["ratings"].get("tmdb_votes") or 0) * 20
                          for f in fs], dtype=float)
        # a film rated by 500 people is a noisier measurement than one rated by 500,000
        w = np.clip(np.sqrt(votes / rel), 0.25, 1.0)
        return fs, y, w
    fs = [f for f in films if f.get("gross_adj")]
    return fs, np.log(np.array([f["gross_adj"] for f in fs])), np.ones(len(fs))


def compute(films, person_noms=None):
    """Annotates every film credit with RAR/GAR contributions. Returns model info.

    person_noms: {(pid, role): individual major nominations} - optional prior signal.
    """
    m = CONFIG["model"]
    info, tuned_scheme = {}, None
    results = {}
    for name in ("ratings", "gross"):
        fs, y, w = _target(films, name)
        use_budget = name == "gross" and m["control_for_budget_in_gar"]
        base = _baseline(fs, y, use_budget, w)
        resid = y - base
        for f, e in zip(fs, base):
            if name == "ratings":
                f["expected_score"] = round(float(e), 2)
            else:
                f["expected_gross_adj"] = round(float(math.exp(e)))
        log = []
        if tuned_scheme is None:
            feats0 = _features_fn(fs, None, person_noms) if m.get("prior", True) else None
            scheme, half, r2 = tune(fs, resid, w, feats0, log)
            tuned_scheme = scheme
        else:  # keep one credit-weighting scheme for both metrics
            scheme = tuned_scheme
            feats0 = _features_fn(fs, None, person_noms) if m.get("prior", True) else None
            _, half, r2 = tune_half_only(fs, resid, w, scheme, feats0, log)
        feats = _features_fn(fs, scheme, person_noms) if m.get("prior", True) else None
        D = Design(fs, scheme)
        beta = fit(D, resid, w, half, feats)
        rep = _replacement(D, beta)
        unexpl = resid - D.W @ beta

        # bootstrap over films -> uncertainty of each person's career total
        B = m.get("bootstrap", 30)
        rng = np.random.default_rng(1)
        boots = []
        for _ in range(B):
            rows = rng.integers(0, len(fs), len(fs))
            bb = fit(D, resid, w, half, feats, rows=rows)
            boots.append((bb, _replacement(D, bb)))
        results[name] = (fs, D, beta, rep, unexpl, boots, scheme)
        info[name] = {"films": len(fs), "replacement": rep, "scheme": scheme,
                      "shrinkage_half_films": half,
                      "holdout_r2": None if r2 is None else round(r2, 4), "tuning_log": log}
        if name == "ratings":
            info[name]["mean_score"] = round(float(y.mean()), 2)

    fs, D, beta, rep, unexpl, _, scheme = results["ratings"]
    for f, u in zip(fs, unexpl):
        f["_u_r"] = float(u)
    fs_g, Dg, beta_g, rep_g, unexpl_g, _, _ = results["gross"]
    for f, u in zip(fs_g, unexpl_g):
        f["_u_g"] = float(u)

    effects = {"ratings": {}, "gross": {}}
    for name, (fsx, Dx, bx, _, _, _, _) in results.items():
        for k, j in Dx.col.items():
            effects[name][k] = (float(bx[j]), int(Dx.n[j]))

    for f in films:
        for c, wgt in credit_weights(f["credits"], scheme):
            k = (c["pid"], c["role"])
            c["weight"] = round(wgt, 4)
            if "_u_r" in f and k in D.col:
                b = beta[D.col[k]] + f["_u_r"]
                c["raa"] = round(wgt * b, 3)
                c["rar"] = round(wgt * (b - rep[c["role"]]), 3)
            if "_u_g" in f and k in Dg.col:
                b = beta_g[Dg.col[k]] + f["_u_g"]
                c["gar"] = round(f["gross_adj"] * (1 - math.exp(-wgt * (b - rep_g[c["role"]]))))
                c["gaa"] = round(f["gross_adj"] * (1 - math.exp(-wgt * b)))

    # bootstrap SD of career RAR / GAR per (person, role)
    info["uncertainty"] = {}
    for name, (fsx, Dx, bx, repx, ux, boots, _) in results.items():
        Wc = Dx.W.tocsc()
        for j, k in enumerate(Dx.keys):
            lo, hi = Wc.indptr[j], Wc.indptr[j + 1]
            rows, wts = Wc.indices[lo:hi], Wc.data[lo:hi]
            if name == "ratings":
                draws = [float(np.sum(wts * (bb[j] + ux[rows] - rp[k[1]]))) for bb, rp in boots]
            else:
                g = np.array([fsx[i]["gross_adj"] for i in rows])
                draws = [float(np.sum(g * (1 - np.exp(-wts * (bb[j] + ux[rows] - rp[k[1]])))))
                         for bb, rp in boots]
            info["uncertainty"].setdefault(k, {})[name] = float(np.std(draws)) if draws else None
    for f in films:
        f.pop("_u_r", None)
        f.pop("_u_g", None)
    info["effects"] = effects
    return info


def tune_half_only(films, r, row_w, scheme, features, log):
    t = CONFIG["model"].get("tuning", {})
    k0 = CONFIG["model"]["ridge_half_credits"]
    half = {"actor": k0, "director": k0}
    if not t.get("enabled", True):
        return scheme, half, None
    folds = np.random.default_rng(0).integers(0, t.get("folds", 5), len(films))
    best = _cv_score(films, r, row_w, scheme, half, features, folds)
    for role in ROLES:
        for v in [1, 2, 4, 8, 16, 32, 64]:
            cand = {**half, role: v}
            s = _cv_score(films, r, row_w, scheme, cand, features, folds)
            if s > best + 1e-5:
                best, half = s, cand
    log.append({"step": "tuned", "r2": round(best, 4), "half": half})
    return scheme, half, best
