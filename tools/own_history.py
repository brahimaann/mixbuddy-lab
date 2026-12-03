"""
history.json for MixBuddy's session_brief: every dated bounce of yours with
the habit metrics and its beat-aware residual (value minus what songs built
like it usually have), oldest first.

  python tools/own_history.py BOUNCE_JSON_DIR EXCERPT_DIR TARGETS_JSON OUT_JSON

Also finds every regime change per habit (ruptures PELT, lab-only
dependency), e.g. a new mic, room, monitor or template, so MixBuddy can
name the dates without needing ruptures itself.
"""
import glob
import json
import os
import sys

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from lab.conditional import bpm_fold  # noqa: E402
from lab.features import rough_bpm  # noqa: E402
from lab.aggregate import song_metrics  # noqa: E402

KEEP = ("mix.band_share_db.", "mix.transient_ratio", "mix.level_range_db", "mix.correlation",
        "mix.side_minus_mid_db.high", "mix.lufs", "mix.crest_db")


def main(bdir, exdir, targets_json, out):
    model = json.load(open(targets_json))["conditional"]["mix"]
    rows = []
    for f in sorted(glob.glob(os.path.join(bdir, "*.json"))):
        r = json.load(open(f))
        if not r.get("date") or r.get("stage") not in ("mix", "master"):
            continue
        m = {k: round(v, 2) for k, v in song_metrics(r).items() if k.startswith(KEEP)}
        wav = os.path.join(exdir, r["id"] + ".wav")
        if os.path.exists(wav):
            x, fs = sf.read(wav, dtype="float32", always_2d=True)
            m["bpm"] = rough_bpm(x.mean(1), fs)
        a = dict(m, bpm_fold=bpm_fold(m.get("bpm")), **{"genre=rap": 1.0, "genre=rnb-trapsoul": 0.0,
                                                          "genre=afro-dancehall": 0.0})
        av = np.array([a.get(k, np.nan) for k in model["anchors"]], float)
        res = {}
        if np.isfinite(av).all():
            for t, e in model["targets"].items():
                if "slopes" in e and t in m:
                    res[t] = round(m[t] - (e["intercept"] + float(np.dot(e["slopes"], av))), 2)
        rows.append({"date": r["date"], "song": r["song"], "stage": r["stage"], "version": r.get("version"),
                     "metrics": m, "residual": res})
    rows.sort(key=lambda r: (r["date"], r["song"], r["version"] or 0))
    json.dump({"source": "own bounces (Desktop\\MRND, FL Projects)", "bounces": rows,
               "change_points": change_points(rows)},
              open(out, "w"), separators=(",", ":"))
    print(len(rows), "bounces ->", out)


HABITS = ("mix.band_share_db.sub_bass", "mix.band_share_db.low_bass", "mix.band_share_db.low_mids",
          "mix.band_share_db.mid_range", "mix.band_share_db.high_mids", "mix.band_share_db.highs",
          "mix.correlation", "mix.side_minus_mid_db.high", "mix.lufs")


def change_points(rows, min_size=10):
    """PELT (Killick et al. 2012) on each habit, in bounce order. Penalty:
    BIC-style 3 * log(n) * variance, so only lasting shifts count."""
    import ruptures as rpt
    out = {}
    for k in HABITS:
        pts = [(r["date"], r["metrics"][k]) for r in rows if k in r["metrics"]]
        if len(pts) < 3 * min_size:
            continue
        v = np.array([p[1] for p in pts], float)
        sigma2 = float(np.var(np.diff(v)) / 2)  # noise level, robust to the shifts themselves
        bk = rpt.Pelt(model="l2", min_size=min_size).fit(v).predict(pen=3 * np.log(len(v)) * sigma2)
        segs, start = [], 0
        for end in bk:
            segs.append((start, end))
            start = end
        cps = []
        for (a0, a1), (b0, b1) in zip(segs[:-1], segs[1:]):
            cps.append({"date": pts[b0][0], "before": round(float(np.median(v[a0:a1])), 2),
                        "after": round(float(np.median(v[b0:b1])), 2), "bounces_after": b1 - b0})
        out[k] = cps
    return out


if __name__ == "__main__":
    main(*sys.argv[1:5])
