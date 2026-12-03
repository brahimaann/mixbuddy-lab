"""
Measure your own bounces (mix level) from excerpt WAVs + a crop manifest.

  python tools/own_bounces.py MANIFEST.jsonl EXCERPT_DIR OUT_DIR

Each manifest line: {"src": "MRND/SONG.52926.mas.wav", "out": "<hash>.wav",
"peak_dbfs":..., "clipped_samples":..., "copy_gain_db":...}
Writes OUT_DIR/<hash>.json with song / date / version / stage parsed from
the file name plus the same mix metrics the lab uses everywhere else.
"""
import json
import os
import re
import sys

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from lab import features  # noqa: E402


def parse_name(src):
    base = os.path.splitext(os.path.basename(src))[0]
    folder = src.split("/")[0]
    low = base.lower()
    stage = "master" if re.search(r"(^|[^a-z])(mas|mas\d|mastest|testmas|master|ms|fin mas)([^a-z]|$)", low) else \
        "demo" if "demo" in low else "vox" if re.search(r"vox|acapella|radlibs", low) else "mix"
    date = None
    m = re.search(r"(?<!\d)(\d{1,2})\.(\d{1,2})\.(\d{2})(?!\d)", base)  # 10.20.26
    if m:
        date = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    else:
        for tok in re.findall(r"(?<!\d)(\d{4,6})(?!\d)", base):
            yy = int(tok[-2:]); md = tok[:-2]
            if yy not in (24, 25, 26):
                continue
            opts = []
            if len(md) == 2:
                opts = [(int(md[0]), int(md[1]))]
            elif len(md) == 3:
                a = (int(md[0]), int(md[1:]))   # M DD
                b = (int(md[:2]), int(md[2]))   # MM D
                opts = [o for o in (a, b) if 1 <= o[0] <= 12 and 1 <= o[1] <= 31]
                if len(opts) == 2:  # ambiguous: recent FL project folders are Nov/Dec
                    opts = [b] if folder == "Projects" else [a]
            elif len(md) == 4:
                opts = [(int(md[:2]), int(md[2:]))]
            opts = [o for o in opts if 1 <= o[0] <= 12 and 1 <= o[1] <= 31]
            if opts:
                date = (opts[0][0], opts[0][1], yy)
                break
    song = re.split(r"\.(?=\d)|\.(?=ver|mas|mix|demo|fin|test|vox|o\b)", base, flags=re.I)[0]
    song = re.sub(r"\s*\d{4,6}$", "", song).strip(" .")
    ver = None
    m = re.search(r"(ver|mix|mas)\s*([\d.]+)", low)
    if m:
        try:
            ver = float(m.group(2).strip("."))
        except ValueError:
            ver = None
    return {"song": song, "song_key": re.sub(r"[^a-z0-9]", "", song.lower()),
            "stage": stage, "version": ver,
            "date": f"20{date[2]:02d}-{date[0]:02d}-{date[1]:02d}" if date else None}


def main(manifest, exdir, outdir):
    os.makedirs(outdir, exist_ok=True)
    n = 0
    for line in open(manifest, encoding="utf-8"):
        r = json.loads(line)
        if "out" not in r:
            continue
        p = os.path.join(exdir, r["out"])
        dest = os.path.join(outdir, r["out"].replace(".wav", ".json"))
        if not os.path.exists(p) or os.path.exists(dest):
            continue
        x, fs = sf.read(p, dtype="float32", always_2d=True)
        if r.get("copy_gain_db"):
            x = x * 10 ** (r["copy_gain_db"] / 20)
        x = x[:, :2] if x.shape[1] >= 2 else np.repeat(x, 2, axis=1)
        if len(x) < fs * 5:
            continue
        summary, _ = features.analyze_stem(x, fs, "mix")
        res = {"id": r["out"][:-4], "source": "own", "src": r["src"], **parse_name(r["src"]),
               "file": {k: r.get(k) for k in ("duration", "bits", "float", "sr", "peak_dbfs", "clipped_samples")},
               "mix": summary}
        json.dump(res, open(dest, "w"), indent=1)
        n += 1
    print(f"{n} bounces measured")


if __name__ == "__main__":
    main(*sys.argv[1:4])
