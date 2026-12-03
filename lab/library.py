"""
library.json: one compact row per measured song, so MixBuddy can compare a
mix against any one of them by name and find the closest songs.

  python -m lab library   (writes out/library.json)
"""
from __future__ import annotations

import glob
import json
import os

from .aggregate import song_metrics

KEEP = ("mix.", "relations.vocal_over_beat", "relations.vocal_masking_index", "relations.low_end",
        "stems.vocals.band_share_db", "stems.vocals.crest_db")


def build_library(features_dir, out_path):
    rows = []
    for f in sorted(glob.glob(os.path.join(features_dir, "*", "*.json"))):
        with open(f, encoding="utf-8") as fh:
            res = json.load(fh)
        m = {k: round(v, 3) for k, v in song_metrics(res).items() if k.startswith(KEEP)}
        if res.get("bpm"):
            m["bpm"] = float(res["bpm"])
        rows.append({k: v for k, v in {
            "id": res.get("id"), "title": res.get("title") or res.get("id"), "artists": res.get("artists", ""),
            "genre": res.get("genre", "unknown"), "style": res.get("style", ""), "vibe": res.get("vibe", ""),
            "source": res.get("source", ""), "stage": res.get("stage", ""), "metrics": m}.items() if v != ""})
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump({"songs": rows}, fh, separators=(",", ":"), ensure_ascii=False)
    return len(rows)
