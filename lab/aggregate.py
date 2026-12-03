"""
Turn per-song feature files into targets.json: percentile ranges per metric,
for everything together and split by genre and by source.

Ranges (p10..p90) instead of averages: two different good mixes average out
to a mediocre one, but both sit inside the range.
"""
from __future__ import annotations

import datetime as _dt
import glob
import json
import os
import re

import numpy as np

from . import __version__

LICENSES = {
    "musdb": "MUSDB18-HQ: non-commercial research/education only.",
    "moises": "MoisesDB: non-commercial research only.",
    "medley": "MedleyDB: CC BY-NC-SA 4.0 (non-commercial).",
    "stems": "Your own stems: yours.",
    "crate": "Reference tracks you own: only aggregate numbers are stored, never audio.",
    "music": "Your own music library: only aggregate numbers are stored, never audio.",
    "lossless": "Your lossless references: only aggregate numbers are stored, never audio.",
}
# YouTube rips and mp3s: encoding adds inter-sample overs, so true peak is
# learned from lossless sources only. Their missing >16 kHz moves the 6 kHz+
# share by a median 0.02 dB (max 0.4, measured on 10 lossless bounces with a
# 16 kHz low-pass), so tone metrics are kept.
LOSSY_SOURCES = ("crate", "music")
LOSSY_UNTRUSTED = (".true_peak_dbfs",)
PCTS = (10, 25, 50, 75, 90)
MIN_N = 5


def _flatten(d, prefix=""):
    for k, v in d.items():
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            yield from _flatten(v, key)
        elif isinstance(v, (int, float)) and not isinstance(v, bool) and v is not None:
            if np.isfinite(v):
                yield key, float(v)


def _genre(g):
    return re.sub(r"[^a-z0-9]+", "-", (g or "unknown").lower()).strip("-") or "unknown"


SKIP_KEYS = ("name", "silent")


def song_metrics(res):
    out = {}
    if "mix" in res:
        out.update(_flatten(res["mix"], "mix"))
    for g, st in res.get("stems", {}).items():
        if not st.get("silent"):
            out.update(_flatten(st, f"stems.{g}"))
    out.update(_flatten(res.get("relations", {}), "relations"))
    out.update(_flatten(res.get("sections", {}), "sections"))
    if res.get("song_level"):
        out.update(_flatten(res["song_level"], "mix"))  # whole-song crest_st / spread win over excerpt
    if res.get("source") in LOSSY_SOURCES:
        out = {k: v for k, v in out.items() if not k.endswith(LOSSY_UNTRUSTED)}
    return out


def _conditional(all_res):
    from .conditional import build as cbuild
    try:
        return cbuild(all_res, song_metrics)
    except Exception as exc:  # never block targets.json on the extra model
        return {"error": repr(exc)[:200]}


def build(features_dir, out_path, min_n=MIN_N):
    files = [f for f in glob.glob(os.path.join(features_dir, "*", "*.json"))]
    groups = {}
    sources = {}
    all_res = []
    for f in files:
        with open(f, encoding="utf-8") as fh:
            res = json.load(fh)
        res["_genre"] = _genre(res.get("genre"))
        all_res.append(res)
        m = song_metrics(res)
        src, gen = res.get("source", "unknown"), _genre(res.get("genre"))
        sources[src] = sources.get(src, 0) + 1
        stage = res.get("stage", "master" if src == "crate" else "mix")
        grps = ["all", f"genre:{gen}", f"source:{src}", f"stage:{stage}"]
        if res.get("style"):
            grps.append(f"style:{gen}/{_genre(res['style'])}")
        for grp in grps:
            bucket = groups.setdefault(grp, {"n_songs": 0, "metrics": {}})
            bucket["n_songs"] += 1
            for k, v in m.items():
                bucket["metrics"].setdefault(k, []).append(v)

    out_groups = {}
    for grp, b in sorted(groups.items()):
        metrics = {}
        for k, vals in sorted(b["metrics"].items()):
            if len(vals) < min_n:
                continue
            p = np.percentile(vals, PCTS)
            metrics[k] = {"n": len(vals), **{f"p{q}": round(float(x), 2)
                                              for q, x in zip(PCTS, p)}}
        if metrics:
            out_groups[grp] = {"n_songs": b["n_songs"], "metrics": metrics}

    targets = {
        "format": "mixbuddy-targets/1",
        "generator": f"mixbuddy-lab {__version__}",
        "generated": _dt.datetime.now().isoformat(timespec="seconds"),
        "sources": {s: {"n_songs": n, "license": LICENSES.get(s, "")}
                    for s, n in sorted(sources.items())},
        "how_to_read": (
            "Each metric gives the spread across songs: p50 is typical, "
            "p10-p90 is the normal range. Outside p10-p90 is worth a look, "
            "not automatically wrong. dB values in band_share_db are a band's "
            "share of that stem's total energy; vocal_over_beat_* is vocal "
            "minus everything else while the vocal is active; "
            "vocal_masking_index is the share of time the beat is within 3 dB "
            "of the vocal in that band. Absolute level metrics (lufs, "
            "true_peak_dbfs, crest_db) only make sense against finished "
            "masters; check a pre-master mix with stage=mix to skip them."),
        "groups": out_groups,
        "conditional": _conditional(all_res),
    }
    targets["manifest"] = _manifest(files, out_path)
    from .schema import validate_targets
    validate_targets(targets)  # NaN, empty ranges or a broken layout fail here, not in FL Studio
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(targets, fh, separators=(",", ":"))
    return targets


def _manifest(files, out_path):
    """SHA-256 of every feature file that went in, so a targets.json can be
    traced to its exact data and a regression to the files that changed."""
    import hashlib
    h = hashlib.sha256()
    rows = {}
    for f in sorted(files):
        with open(f, "rb") as fh:
            d = hashlib.sha256(fh.read()).hexdigest()
        rows[os.path.relpath(f, os.path.dirname(os.path.dirname(f)))] = d
        h.update(d.encode())
    mpath = os.path.join(os.path.dirname(os.path.abspath(out_path)), "manifest.json")
    os.makedirs(os.path.dirname(mpath), exist_ok=True)
    with open(mpath, "w", encoding="utf-8") as fh:
        json.dump({"dataset_sha256": h.hexdigest(), "files": rows}, fh, indent=0)
    return {"dataset_sha256": h.hexdigest(), "n_files": len(rows)}
