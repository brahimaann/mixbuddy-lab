"""
What your vocal chain actually does: raw lead takes (FL Audio folders) vs the
vocal Demucs pulled out of the finished bounce of the same song.

  python tools/vocal_chain.py TAKES_JSONL DEMIX_DIR TARGETS_JSON OUT_JSON

Per song: median raw-take band shares (MixBuddy's six bands) and crest,
the finished vocal's, the change ("your chain"), and what a finished rap
vocal needs ("the gap"). Caveat: the demixed vocal includes ad-libs, doubles
and reverb, and the separator itself loses a little top end.
"""
import glob
import json
import os
import re
import sys

import numpy as np

BANDS = ("sub_bass", "low_bass", "low_mids", "mid_range", "high_mids", "highs")
ALIAS = {"kg3": "keepgoing3", "kgaddon": "keepgoing3", "aintgot": "aintgotnoneleft", "checks": "checkscream"}


def key(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def main(takes_jsonl, demix_dir, targets_json, out):
    T = [json.loads(l) for l in open(takes_jsonl) if l.strip()]
    D = {}
    for f in glob.glob(os.path.join(demix_dir, "*.json")):
        d = json.load(open(f))
        if "vocals" in d.get("stems", {}):
            D[d["song_key"]] = d
    tg = json.load(open(targets_json))["groups"]["genre:rap"]["metrics"]
    fin_rap = {b: tg[f"stems.vocals.band_share_db.{b}"]["p50"] for b in BANDS
               if f"stems.vocals.band_share_db.{b}" in tg}
    songs = {}
    for t in T:
        if "mb_band_share_db" not in t or "adlib" in t["src"].lower() or t.get("active_ratio", 1) < 0.2:
            continue
        p = key(t["src"].split("/")[1])
        p = ALIAS.get(p, p)
        if p in D:
            songs.setdefault(p, []).append(t)
    rows = []
    for k, ts in songs.items():
        v = D[k]["stems"]["vocals"]
        raw = {b: float(np.median([t["mb_band_share_db"][b] for t in ts])) for b in BANDS}
        fin = {b: v["band_share_db"][b] for b in BANDS}
        rows.append({"song": D[k]["song"], "takes": len(ts),
                     "raw": {b: round(raw[b], 1) for b in BANDS}, "finished": {b: round(fin[b], 1) for b in BANDS},
                     "chain_db": {b: round(fin[b] - raw[b], 1) for b in BANDS},
                     "gap_to_rap_db": {b: round(fin_rap[b] - fin[b], 1) for b in BANDS if b in fin_rap},
                     "raw_crest_db": round(float(np.median([t["crest_db"] for t in ts if "crest_db" in t])), 1),
                     "finished_crest_db": round(v.get("crest_db", np.nan), 1)})
    summ = {}
    if rows:
        for b in BANDS:
            ch = [r["chain_db"][b] for r in rows]
            summ[b] = {"chain_median_db": round(float(np.median(ch)), 1),
                       "chain_range_db": [round(float(min(ch)), 1), round(float(max(ch)), 1)],
                       "raw_median_db": round(float(np.median([r["raw"][b] for r in rows])), 1),
                       "finished_median_db": round(float(np.median([r["finished"][b] for r in rows])), 1),
                       "finished_rap_vocal_db": fin_rap.get(b)}
        # No crest here: the old take profiler and the lab measured crest
        # differently. Both now use features.short_term_crest_db; compare
        # crest once takes are re-profiled with it.
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    from lab.schema import validate_vocal_chain
    doc = {"songs": rows, "summary": summ, "n_songs": len(rows), "n_takes": sum(r["takes"] for r in rows)}
    validate_vocal_chain(doc)
    json.dump(doc, open(out, "w"), indent=1)
    print(len(rows), "songs,", sum(r["takes"] for r in rows), "takes ->", out)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:5])
