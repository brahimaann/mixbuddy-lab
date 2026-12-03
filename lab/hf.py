"""
Stream MUSDB18-HQ from its Hugging Face mirror (danjacobellis/musdb18HQ):
download one ~700 MB chunk, analyze every song that is complete, delete the
audio, move on. Disk never holds more than a chunk or two, and nothing but
the feature JSONs is kept.

Needs: pip install pyarrow
"""
from __future__ import annotations

import json
import os
import shutil
import urllib.request

from . import extract
from .datasets import Song, _slug

REPO = "danjacobellis/musdb18HQ"
API = f"https://huggingface.co/api/datasets/{REPO}/tree/main/data"
FILE = f"https://huggingface.co/datasets/{REPO}/resolve/main/"
STEMS = ("vocals", "drums", "bass", "other")


def _shards():
    with urllib.request.urlopen(API) as r:
        return sorted(x["path"] for x in json.load(r) if x["path"].endswith(".parquet"))


def run(out_dir, work_dir, max_seconds=90, log=print):
    import pyarrow.parquet as pq

    dest = os.path.join(out_dir, "musdb")
    os.makedirs(dest, exist_ok=True)
    stage = os.path.join(work_dir, "stage")
    os.makedirs(stage, exist_ok=True)
    done_file = os.path.join(dest, "_shards_done.txt")
    done_shards = set(open(done_file).read().split()) if os.path.exists(done_file) else set()
    n_done = 0

    for shard in _shards():
        if shard in done_shards:
            continue
        local = os.path.join(work_dir, "shard.parquet")
        log(f"downloading {shard}")
        urllib.request.urlretrieve(FILE + shard, local)
        pf = pq.ParquetFile(local)
        for rg in range(pf.num_row_groups):
            for row in pf.read_row_group(rg).to_pylist():
                parts = row["path"].split("/")  # musdb18hq/<split>/<song>/<stem>.wav
                if os.path.exists(os.path.join(dest, f"{_slug(parts[-2])}.json")):
                    continue  # already analyzed on an earlier run
                song_dir = os.path.join(stage, parts[-2])
                os.makedirs(song_dir, exist_ok=True)
                with open(os.path.join(song_dir, parts[-1]), "wb") as fh:
                    fh.write(row["audio"]["bytes"])
        os.remove(local)

        for name in sorted(os.listdir(stage)):
            d = os.path.join(stage, name)
            files = set(os.listdir(d))
            if not {"mixture.wav", *(f"{s}.wav" for s in STEMS)} <= files:
                continue  # rest of this song is in the next chunk
            song = Song(_slug(name), "musdb", "pop-rock", os.path.join(d, "mixture.wav"),
                        {s: [os.path.join(d, f"{s}.wav")] for s in STEMS})
            path = os.path.join(dest, f"{song.id}.json")
            if not os.path.exists(path):
                try:
                    res = extract.analyze_song(song, max_seconds)
                    with open(path + ".tmp", "w", encoding="utf-8") as fh:
                        json.dump(res, fh, indent=1)
                    os.replace(path + ".tmp", path)
                    n_done += 1
                    log(f"  [{n_done}] {song.id}")
                except Exception as exc:  # noqa: BLE001
                    log(f"  FAILED {song.id}: {exc}")
            shutil.rmtree(d)
        with open(done_file, "a") as fh:
            fh.write(shard + "\n")
    log(f"musdb (Hugging Face): {n_done} songs analyzed")
