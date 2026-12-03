"""Check one mix (or a folder of stems) against targets.json."""
from __future__ import annotations

import os

import numpy as np

from .aggregate import PCTS, song_metrics
from .datasets import AUDIO_EXT, Song, classify
from .extract import analyze_song


def percentile_of(value, t):
    """Rough percentile of value inside a target's p10..p90 points."""
    xs = [t[f"p{q}"] for q in PCTS]
    if value <= xs[0]:
        return 10.0 if value == xs[0] else 5.0
    if value >= xs[-1]:
        return 90.0 if value == xs[-1] else 95.0
    return float(np.interp(value, xs, PCTS))


def tolerance(key, t):
    """Smallest difference worth mentioning, so tight ranges don't nag."""
    if key.endswith("_hz"):
        return 0.05 * abs(t["p50"])
    if "db" in key or "lufs" in key:
        return 0.5
    return 0.02


LEVEL_SUFFIXES = (".lufs", ".true_peak_dbfs", ".crest_db")


def check(metrics, targets, group="all", stage="mix"):
    """stage="mix" skips absolute level/peak metrics: a pre-master mix is
    meant to be quieter and peakier than a finished master."""
    g = targets["groups"].get(group) or targets["groups"]["all"]
    rows = []
    for k, v in metrics.items():
        if stage == "mix" and k.endswith(LEVEL_SUFFIXES):
            continue
        t = g["metrics"].get(k)
        if not t:
            continue
        pct = percentile_of(v, t)
        tol = tolerance(k, t)
        if v < t["p10"] - tol:
            dist = (t["p10"] - v) / max(t["p50"] - t["p10"], tol)
        elif v > t["p90"] + tol:
            dist = (v - t["p90"]) / max(t["p90"] - t["p50"], tol)
        else:
            dist = 0.0
        rows.append({"metric": k, "value": round(v, 2), "percentile": round(pct),
                     "p10": t["p10"], "p50": t["p50"], "p90": t["p90"],
                     "outside": dist > 0, "how_far": round(dist, 2)})
    rows.sort(key=lambda r: -r["how_far"])
    return rows


def song_from_path(path):
    if os.path.isfile(path):
        return Song("input", "input", mix=path)
    mix, stems = None, {}
    for n in sorted(os.listdir(path)):
        if n.lower().endswith(AUDIO_EXT):
            grp = classify(os.path.splitext(n)[0])
            if grp == "mix" and mix is None:
                mix = os.path.join(path, n)
            elif grp != "mix":
                stems.setdefault(grp, []).append(os.path.join(path, n))
    return Song("input", "input", mix=mix, stems=stems)


def compare_path(path, targets, group="all", max_seconds=90, stage="mix"):
    res = analyze_song(song_from_path(path), max_seconds)
    rows = check(song_metrics(res), targets, group, stage)
    out = [f"Compared with {group} "
           f"({targets['groups'].get(group, targets['groups']['all'])['n_songs']} songs):"]
    flagged = [r for r in rows if r["outside"]]
    for r in flagged:
        side = "below" if r["value"] < r["p10"] else "above"
        out.append(f"  OUT  {r['metric']}: {r['value']} ({side} normal range "
                   f"{r['p10']}..{r['p90']}, typical {r['p50']})")
    out.append(f"  {len(rows) - len(flagged)} of {len(rows)} metrics inside the normal range.")
    return out
