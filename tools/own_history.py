"""
history.json for MixBuddy's session_brief: every dated bounce of yours with
the habit metrics and its beat-aware residual (value minus what songs built
like it usually have), oldest first.

  python tools/own_history.py BOUNCE_JSON_DIR EXCERPT_DIR TARGETS_JSON OUT_JSON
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
    json.dump({"source": "own bounces (Desktop\\MRND, FL Projects)", "bounces": rows},
              open(out, "w"), separators=(",", ":"))
    print(len(rows), "bounces ->", out)


if __name__ == "__main__":
    main(*sys.argv[1:5])
