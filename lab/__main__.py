"""
MixBuddy Lab command line.

  python -m lab extract --source musdb --root D:\\musdb18hq
  python -m lab extract --source crate --root D:\\refs --genre rap
  python -m lab build                    (writes out\\targets.json)
  python -m lab compare my_mix.wav       (check a mix against targets)
"""
from __future__ import annotations

import argparse
import json
import os
import sys


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m lab")
    ap.add_argument("--mixbuddy", help="path to your MixBuddy repo (else MIXBUDDY_REPO)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    e = sub.add_parser("extract", help="analyze songs into feature files")
    e.add_argument("--source", required=True,
                   choices=["musdb", "moises", "medley", "stems", "crate", "lossless"])
    e.add_argument("--root", required=True, help="dataset folder")
    e.add_argument("--genre", help="force a genre tag for every song")
    e.add_argument("--max-seconds", type=float, default=90,
                   help="analyze only the middle N seconds (0 = whole song); default 90")
    e.add_argument("--limit", type=int, help="stop after N new songs")
    e.add_argument("--features", default=os.path.join("out", "features"))
    e.add_argument("--demix", action="store_true",
                   help="split full mixes into stems with Demucs first (pip install demucs; slow)")

    h = sub.add_parser("musdb-hf", help="stream MUSDB18-HQ from Hugging Face, keep only features")
    h.add_argument("--features", default=os.path.join("out", "features"))
    h.add_argument("--work", default=os.path.join("out", "hf_work"), help="temp folder for one chunk")
    h.add_argument("--max-seconds", type=float, default=90)

    b = sub.add_parser("build", help="aggregate feature files into targets.json")
    b.add_argument("--features", default=os.path.join("out", "features"))
    b.add_argument("--out", default=os.path.join("out", "targets.json"))
    b.add_argument("--min-n", type=int, default=5,
                   help="skip a metric in a group with fewer songs than this")

    sm = sub.add_parser("sections-merge", help="add whole-song hook/verse rows (tools/music/sections.py) to music features")
    sm.add_argument("jsonl")
    sm.add_argument("--features", default=os.path.join("out", "features"))

    lb = sub.add_parser("library", help="one row per song, for MixBuddy's compare_to_song")
    lb.add_argument("--features", default=os.path.join("out", "features"))
    lb.add_argument("--out", default=os.path.join("out", "library.json"))

    c = sub.add_parser("compare", help="compare one mix (and optional stems folder) to targets")
    c.add_argument("path", help="a mix file, or a folder of stems")
    c.add_argument("--targets", default=os.path.join("out", "targets.json"))
    c.add_argument("--group", default="all", help='e.g. "genre:rap" (default all)')
    c.add_argument("--stage", choices=["mix", "master"], default="mix",
                   help="mix (default) skips loudness/peak/crest; master checks them")

    args = ap.parse_args(argv)
    if args.mixbuddy:
        os.environ["MIXBUDDY_REPO"] = args.mixbuddy

    if args.cmd == "extract":
        from .extract import run
        run(args.source, args.root, args.features, args.genre,
            args.max_seconds or None, args.limit, demix=args.demix)
    elif args.cmd == "musdb-hf":
        from .hf import run as hf_run
        hf_run(args.features, args.work, args.max_seconds or None)
    elif args.cmd == "sections-merge":
        import glob as _g
        rows = {}
        with open(args.jsonl, encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                if r.get("hook_minus_verse") is not None or "crest_st_db" in r:
                    rows[r["idx"]] = r
        n = 0
        for f in _g.glob(os.path.join(args.features, "music", "music_*.json")):
            idx = int(os.path.basename(f)[6:10])
            r = rows.get(idx)
            if not r:
                continue
            with open(f, encoding="utf-8") as fh:
                d = json.load(fh)
            d["song_level"] = {k: r[k] for k in ("crest_st_db", "level_spread_db") if k in r}
            if r.get("confident") and r.get("hook_minus_verse"):
                d["sections"] = {"hook_minus_verse": r["hook_minus_verse"]}
            else:
                d.pop("sections", None)
            with open(f, "w", encoding="utf-8") as fh:
                json.dump(d, fh, indent=1)
            n += 1
        print(f"sections merged into {n} music feature files")
    elif args.cmd == "library":
        from .library import build_library
        print(f"library.json: {build_library(args.features, args.out)} songs -> {args.out}")
    elif args.cmd == "build":
        from .aggregate import build
        t = build(args.features, args.out, args.min_n)
        n = sum(s["n_songs"] for s in t["sources"].values())
        print(f"targets.json: {n} songs, groups: {', '.join(t['groups'])}")
        print(f"size: {os.path.getsize(args.out) / 1024:.1f} KB -> {args.out}")
    elif args.cmd == "compare":
        from .compare import compare_path
        with open(args.targets, encoding="utf-8") as fh:
            targets = json.load(fh)
        for line in compare_path(args.path, targets, args.group, stage=args.stage):
            print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
