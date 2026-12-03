"""
Beat-aware ("conditional") targets.

Plain targets say "rap mixes usually have X". Conditional targets say "rap
mixes *built like yours* (this tempo, this much punch and 808, this beat
brightness) usually have X". Fitted as a multivariate Gaussian with a
Ledoit-Wolf shrunk covariance, which reduces to a linear prediction:

    expected[target] = intercept + slopes . anchors

Anchors are things the arrangement decides (tempo, punch, 808 weight,
width, the beat's own tone). Targets are things the mix engineer moves
(low-mids, presence, highs, vocal level). Never the other way around, so a
dark mix can't argue its way into a dark target.

Each target is kept only if 5-fold cross-validation beats the plain
genre median by at least 5%; its "sd" is the cross-validated error, so
MixBuddy only flags a song that misses by more than that.
"""
from __future__ import annotations

import numpy as np

GENRES = ("rap", "rnb-trapsoul", "afro-dancehall")
BANDS = ("sub_bass", "low_bass", "low_mids", "mid_range", "high_mids", "highs")

MODELS = {
    "mix": {
        "anchors": ["bpm_fold", "mix.transient_ratio", "mix.band_share_db.sub_bass", "mix.level_range_db",
                    "mix.correlation"],
        "targets": ["mix.band_share_db.low_bass", "mix.band_share_db.low_mids", "mix.band_share_db.mid_range",
                    "mix.band_share_db.high_mids", "mix.band_share_db.highs", "mix.side_minus_mid_db.high"],
    },
    "vocal": {
        "anchors": ["beat.band_share_db.sub_bass", "beat.band_share_db.low_bass", "beat.band_share_db.high_mids",
                    "beat.band_share_db.highs"],
        "targets": ["relations.vocal_over_beat_kw_db", "relations.vocal_over_beat_200_5k_db",
                    "relations.vocal_over_beat_by_band_db.high_mids", "stems.vocals.band_share_db.high_mids",
                    "stems.vocals.band_share_db.low_bass", "relations.vocal_masking_index.high_mids"],
    },
}


def bpm_fold(bpm):
    if not bpm:
        return np.nan
    while bpm < 70:
        bpm *= 2
    while bpm >= 140:
        bpm /= 2
    return float(np.log2(bpm))


def beat_shares(res) -> dict:
    """Beat (drums+bass+other) band shares from demixed stems."""
    st, rel = res.get("stems", {}), res.get("relations", {}).get("stem_vs_mix_db", {})
    e = np.zeros(len(BANDS))
    for s in ("drums", "bass", "other"):
        if s not in st or s not in rel or st[s].get("silent"):
            return {}
        sh = st[s].get("band_share_db", {})
        e += np.array([10 ** ((rel[s] + sh.get(b, -120)) / 10) for b in BANDS])
    tot = e.sum()
    return {f"beat.band_share_db.{b}": float(10 * np.log10(e[i] / tot + 1e-12)) for i, b in enumerate(BANDS)}


def ledoit_wolf(X):
    n, p = X.shape
    Xc = X - X.mean(0)
    S = Xc.T @ Xc / n
    mu = np.trace(S) / p
    d2 = np.sum((S - mu * np.eye(p)) ** 2)
    b2 = sum(np.sum((np.outer(x, x) - S) ** 2) for x in Xc) / n ** 2
    k = min(b2, d2) / d2 if d2 > 0 else 1.0
    return k * mu * np.eye(p) + (1 - k) * S, float(k)


def _fit(A, Y):
    """Gaussian conditioning on standardized data -> raw-unit intercept/slopes."""
    X = np.hstack([A, Y])
    m, s = X.mean(0), X.std(0) + 1e-9
    C, k = ledoit_wolf((X - m) / s)
    na = A.shape[1]
    W = C[na:, :na] @ np.linalg.inv(C[:na, :na])          # standardized slopes
    slopes = W * (s[na:, None] / s[None, :na])             # raw units
    icpt = m[na:] - slopes @ m[:na]
    return icpt, slopes, k, float(np.linalg.cond(C[:na, :na]))


def fit_model(rows, anchors, targets, genre_dummies=True, folds=5, seed=0):
    """rows: list of flat metric dicts (with 'genre'). Returns JSON-ready model."""
    an = list(anchors) + ([f"genre={g}" for g in GENRES] if genre_dummies else [])
    data = []
    for r in rows:
        a = [r.get(k, np.nan) for k in anchors] + ([float(r.get("genre") == g) for g in GENRES] if genre_dummies else [])
        y = [r.get(k, np.nan) for k in targets]
        if np.isfinite(a).all() and np.isfinite(y).all():
            data.append((a, y, r.get("genre")))
    if len(data) < 25:
        return None
    A = np.array([d[0] for d in data])
    Y = np.array([d[1] for d in data])
    G = [d[2] for d in data]
    n = len(A)
    rng = np.random.default_rng(seed)
    fold = rng.permutation(n) % folds
    err_c, err_0 = np.zeros_like(Y), np.zeros_like(Y)
    for f in range(folds):
        tr, te = fold != f, fold == f
        i0, sl, _, _ = _fit(A[tr], Y[tr])
        err_c[te] = Y[te] - (i0 + A[te] @ sl.T)
        for j in np.where(te)[0]:  # baseline: genre median from the training part
            same = [i for i in np.where(tr)[0] if G[i] == G[j]] or list(np.where(tr)[0])
            err_0[j] = Y[j] - np.median(Y[same], axis=0)
    rmse_c = np.sqrt((err_c ** 2).mean(0))
    rmse_0 = np.sqrt((err_0 ** 2).mean(0))
    icpt, slopes, shrink, cond = _fit(A, Y)
    out = {"n_songs": n, "anchors": an, "shrinkage": round(shrink, 3), "anchor_condition_number": round(cond, 1),
           "anchor_range": {k: [round(float(np.percentile(A[:, i], 5)), 3), round(float(np.percentile(A[:, i], 95)), 3)]
                            for i, k in enumerate(an) if not k.startswith("genre=")},
           "targets": {}}
    for j, t in enumerate(targets):
        gain = 1 - rmse_c[j] / rmse_0[j]
        entry = {"cv_rmse": round(float(rmse_c[j]), 3), "baseline_rmse": round(float(rmse_0[j]), 3),
                 "improvement": round(float(gain), 3)}
        if gain >= 0.05:
            entry.update(intercept=round(float(icpt[j]), 4), slopes=[round(float(v), 5) for v in slopes[j]],
                         sd=round(float(rmse_c[j]), 3))
        out["targets"][t] = entry
    return out


def build(results: list[dict], flat) -> dict:
    """results: raw feature dicts; flat: function res -> flat metrics."""
    mix_rows, voc_rows = [], []
    for res in results:
        m = flat(res)
        m["genre"] = res.get("_genre")
        m["bpm_fold"] = bpm_fold(res.get("bpm"))
        if res.get("stage", "master") == "master" and res.get("source") != "own":
            mix_rows.append(m)
        if "stems" in res and res.get("source") != "own":
            m2 = dict(m)
            m2.update(beat_shares(res))
            voc_rows.append(m2)
    out = {}
    mm = fit_model(mix_rows, MODELS["mix"]["anchors"], MODELS["mix"]["targets"])
    if mm:
        out["mix"] = mm
    vm = fit_model(voc_rows, MODELS["vocal"]["anchors"], MODELS["vocal"]["targets"], genre_dummies=True)
    if vm:
        out["vocal"] = vm
    return out
