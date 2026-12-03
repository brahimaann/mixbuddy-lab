"""
Walk a dataset and write one small JSON of features per song.

Resumable: songs that already have a JSON are skipped, so you can stop with
Ctrl+C and pick up later (or run it overnight a chunk at a time).
"""
from __future__ import annotations

import gc
import shutil
import json
import os
import time
import traceback

import numpy as np
import soundfile as sf

from . import features
from .datasets import READERS


def _load_sum(paths, max_seconds=None):
    """Load and sum a list of files into one (n, 2) array (mono is centred)."""
    total, fs = None, None
    for p in paths:
        info = sf.info(p)
        start, frames = 0, -1
        if max_seconds and info.duration > max_seconds:
            # Take the middle of the song: verses/hooks, not intros/outros.
            start = int((info.duration - max_seconds) / 2 * info.samplerate)
            frames = int(max_seconds * info.samplerate)
        x, sr = sf.read(p, dtype="float32", start=start, frames=frames,
                        always_2d=True)
        if fs is None:
            fs = sr
        elif sr != fs:
            raise ValueError(f"sample rate mismatch in {p} ({sr} vs {fs})")
        x = x[:, :2] if x.shape[1] >= 2 else np.repeat(x, 2, axis=1)
        if total is None:
            total = x
        else:
            n = min(len(total), len(x))
            total = total[:n] + x[:n]
    return total, fs


def analyze_song(song, max_seconds=None):
    result = {"id": song.id, "source": song.source, "genre": song.genre,
              "stems": {}}
    envs = {}
    mix_sum = None
    fs_song = None
    for group, paths in sorted(song.stems.items()):
        x, fs = _load_sum(paths, max_seconds)
        if x is None:
            continue
        fs_song = fs_song or fs
        summary, env = features.analyze_stem(x, fs, group)
        result["stems"][group] = summary
        envs[group] = env
        if song.mix is None:
            if mix_sum is None:
                mix_sum = x.copy()
            else:
                n = min(len(mix_sum), len(x))
                mix_sum = mix_sum[:n] + x[:n]
        del x
        gc.collect()

    if song.mix:
        mix, fs = _load_sum([song.mix], max_seconds)
        result["mix_is_sum_of_stems"] = False
    else:
        mix, fs = mix_sum, fs_song
        result["mix_is_sum_of_stems"] = True
    if mix is not None:
        summary, env = features.analyze_stem(mix, fs, "mix")
        result["mix"] = summary
        envs["mix"] = env
    result["relations"] = features.between_stems(envs)
    return result


def analyze_demixed(song, max_seconds=None):
    """Demix a full mix (crate song) with Demucs, then measure the stems."""
    from .datasets import Song
    from .demix import demix_to_dir

    tmp, paths = demix_to_dir(song.mix, max_seconds)
    try:
        mix = paths.pop("mix")
        res = analyze_song(Song(song.id, song.source, song.genre, mix,
                                {k: [v] for k, v in paths.items()}), None)
        res["demixed"] = "htdemucs_ft"
        return res
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def run(source, root, out_dir, genre=None, max_seconds=None, limit=None, log=print,
        demix=False):
    reader = READERS[source]
    dest = os.path.join(out_dir, source)
    os.makedirs(dest, exist_ok=True)
    done = skipped = failed = 0
    for song in reader(root, genre):
        if limit and done >= limit:
            break
        path = os.path.join(dest, f"{song.id}.json")
        if os.path.exists(path):
            skipped += 1
            continue
        t0 = time.time()
        try:
            if demix and not song.stems and song.mix:
                res = analyze_demixed(song, max_seconds)
            else:
                res = analyze_song(song, max_seconds)
            res["stage"] = "master" if source in ("crate", "lossless") else "mix"
        except Exception as exc:  # keep going; one bad file shouldn't stop a night run
            failed += 1
            log(f"  FAILED {song.id}: {exc}")
            with open(os.path.join(dest, "_errors.log"), "a", encoding="utf-8") as fh:
                fh.write(f"{song.id}\n{traceback.format_exc()}\n")
            continue
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1)
        os.replace(tmp, path)
        done += 1
        log(f"  [{done}] {song.id} ({song.genre}) {time.time() - t0:.1f}s")
    log(f"{source}: {done} analyzed, {skipped} already done, {failed} failed")
    return done, skipped, failed
