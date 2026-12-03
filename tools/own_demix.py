"""
Demucs the latest master (else latest mix) of your N most-bounced songs, so
your own vocal-vs-beat numbers can be compared with the crate's.

  python tools/own_demix.py WORK_DIR EXCERPT_DIR N

WORK_DIR/own/mix holds own_bounces.py output; results go to WORK_DIR/own/demix.
Needs demucs (and DEMUCS_REPO if the weights are local).
"""
import collections
import glob
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from lab.datasets import Song  # noqa: E402
from lab.extract import analyze_demixed  # noqa: E402


def main(work, exdir, n):
    rows = [json.load(open(f)) for f in glob.glob(os.path.join(work, "own", "mix", "*.json"))]
    songs = collections.defaultdict(list)
    for r in rows:
        if r["stage"] in ("mix", "master"):
            songs[r["song_key"]].append(r)
    os.makedirs(os.path.join(work, "own", "demix"), exist_ok=True)
    for key in sorted(songs, key=lambda k: -len(songs[k]))[:n]:
        best = max(songs[key], key=lambda r: (r["stage"] == "master", r["date"] or "", r["version"] or 0))
        out = os.path.join(work, "own", "demix", f"{best['id']}.json")
        if os.path.exists(out):
            continue
        t0 = time.time()
        try:
            res = analyze_demixed(Song(best["id"], "own", "own",
                                       os.path.join(exdir, best["id"] + ".wav"), {}), None)
        except Exception as exc:  # keep going
            print("FAILED", key, exc, flush=True)
            continue
        res.update({k: best[k] for k in ("src", "song", "song_key", "stage", "version", "date")})
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1)
        print(key, best["stage"], f"{time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]))
