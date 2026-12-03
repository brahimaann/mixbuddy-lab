"""Hook-vs-verse numbers for every song in the music catalog (whole songs).

  python tools/music/sections.py MUSIC_ROOT CATALOG.json OUT.jsonl [workers]

Resumable: songs already in OUT.jsonl are skipped. Writes one row per song:
idx, genre, style, confident, hook_minus_verse {lufs_st_db, width_hi_db},
crest_st_db, level_spread_db.
"""
import json
import os
import sys
from multiprocessing import Pool

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from lab import features as F  # noqa: E402


def one(args):
    root, row = args
    try:
        path = os.path.join(root, row["path"])
        if not os.path.exists(path):  # staged copies are named by catalog index
            path = os.path.join(root, "_mixbuddy", "s", f"{row['idx']:04d}.mp3")
        x, fs = sf.read(path, dtype="float32", always_2d=True)
        x = x[:, :2] if x.shape[1] >= 2 else np.repeat(x, 2, axis=1)
        mono = x.mean(axis=1)
        _, env = F.analyze_stem(x, fs, "mix")
        sec = F.sections(env, F.rough_bpm(mono, fs))
        return {"idx": row["idx"], "genre": row.get("genre"), "style": row.get("style"),
                "duration_s": round(len(x) / fs, 1), "confident": sec.get("confident", False),
                "n_sections": len(sec.get("sections", [])),
                "hook_minus_verse": sec.get("hook_minus_verse"),
                "crest_st_db": round(F.short_term_crest_db(mono, fs), 2),
                "level_spread_db": round(F.level_spread_db(mono, fs), 2)}
    except Exception as exc:
        return {"idx": row["idx"], "error": repr(exc)[:200]}


def main(root, catalog, out, workers=4):
    rows = json.load(open(catalog, encoding="utf-8"))
    done = set()
    if os.path.exists(out):
        done = {json.loads(l)["idx"] for l in open(out, encoding="utf-8") if l.strip()}
    todo = [(root, r) for r in rows if r["idx"] not in done]
    with Pool(workers) as pool, open(out, "a", encoding="utf-8") as fh:
        for i, res in enumerate(pool.imap_unordered(one, todo), 1):
            fh.write(json.dumps(res) + "\n")
            fh.flush()
            if i % 50 == 0:
                print(i, "of", len(todo), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 4)
