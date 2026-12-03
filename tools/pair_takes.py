"""
Pair raw vocal takes with bounces by content, when folder names don't match.

  1. On the PC (numpy only):  python tools/take_env.py takes.txt ROOT OUT_DIR
     -> 20 Hz 1-4 kHz envelopes per take, packed into take_env.npz
  2. Here:  python tools/pair_takes.py TAKES_JSONL TAKE_ENV_NPZ BOUNCE_JSON_DIR EXCERPT_DIR OUT.json

Each take's onset envelope is cross-correlated with each bounce excerpt's
(normalised by overlap); a folder is assigned to the song most of its takes
point to. Bounces that are top match for many unrelated folders ("hubs":
busy vocal-heavy mixes) are dropped first.

Measured 2026-12-03 on 644 takes / 389 bounces: of the 12 folders whose
song is known from the name, 6 were assigned (all 6 correct, none wrong);
the Keep Going family stays unassigned because its versions share takes.
The 5 folders with no name match (corleone, fuck it, had to do it, powerr,
Templates) got no confident match: their songs most likely were never
bounced under any name. So the take pool (19 folders), not the matching,
caps the vocal-chain dataset at about 10-12 songs.
"""
import collections
import glob
import json
import os
import re
import sys

import numpy as np
import soundfile as sf
from scipy.signal import correlate

sys.path.insert(0, os.path.dirname(__file__))
from take_env import envelope  # noqa: E402  (same envelope on both sides)


def onset(e):
    d = np.maximum(np.diff(e), 0)
    d = d - d.mean()
    return d / (d.std() + 1e-9)


def best_score(o, b, min_overlap=200):
    c = correlate(o, b, mode="full", method="fft")
    lags = np.arange(-len(b) + 1, len(o))
    ov = np.minimum(len(o), lags + len(b)) - np.maximum(0, lags)
    ok = ov >= min_overlap
    return float((c[ok] / ov[ok]).max()) if ok.any() else np.nan


def main(takes_jsonl, npz, bounce_dir, excerpt_dir, out, min_votes=3):
    T = [json.loads(l) for l in open(takes_jsonl) if l.strip()]
    Z = np.load(npz)
    B = {}
    for f in glob.glob(os.path.join(bounce_dir, "*.json")):
        d = json.load(open(f))
        p = os.path.join(excerpt_dir, f"{d['id']}.wav")
        if os.path.exists(p):
            x, sr = sf.read(p, dtype="float32", always_2d=True)
            e = envelope(x.mean(axis=1), sr)
            if e is not None:
                B[d["id"]] = (d["song_key"], onset(e))
    tops = collections.defaultdict(list)
    for i, t in enumerate(T):
        e = Z[f"t{i}"]
        if len(e) < 200 or "adlib" in t["src"].lower():
            continue
        o = onset(e)
        sc = sorted(((best_score(o, b), k) for k, b in B.values()), reverse=True)
        tops[t["src"].split("/")[1]].append(sc[0][1])
    folders_per_song = collections.defaultdict(set)
    for f, ks in tops.items():
        for k in ks:
            folders_per_song[k].add(f)
    hubs = {k for k, fs in folders_per_song.items() if len(fs) >= 4}
    res = {}
    for f, ks in tops.items():
        c = collections.Counter(k for k in ks if k not in hubs).most_common(2)
        if c and c[0][1] >= min_votes and (len(c) == 1 or c[0][1] >= 1.5 * c[1][1]):
            res[f] = {"song_key": c[0][0], "votes": c[0][1], "takes": len(ks)}
        else:
            res[f] = {"song_key": None, "takes": len(ks), "candidates": c}
    json.dump({"hubs": sorted(hubs), "folders": res}, open(out, "w"), indent=1)
    return res


if __name__ == "__main__":
    for f, r in main(*sys.argv[1:6]).items():
        print(f, r)
