"""End-to-end check on synthetic stems. Run: python tests/test_pipeline.py"""
import json
import os
import sys
import tempfile

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from lab.aggregate import build  # noqa: E402
from lab.compare import check, song_from_path  # noqa: E402
from lab.aggregate import song_metrics  # noqa: E402
from lab.extract import analyze_song, run  # noqa: E402

FS = 44100


def make_song(d, vocal_gain):
    os.makedirs(d, exist_ok=True)
    rng = np.random.default_rng(1)
    t = np.arange(FS * 12) / FS
    gate = (np.sin(2 * np.pi * 0.4 * t) > 0).astype(np.float32)
    voc = vocal_gain * gate * np.sin(2 * np.pi * 300 * t) * (1 + 0.5 * np.sin(2 * np.pi * 2400 * t))
    kick = np.zeros_like(t)
    kick[:: FS // 2] = 1.0
    kick = np.convolve(kick, np.exp(-np.arange(2000) / 300) * np.sin(2 * np.pi * 60 * np.arange(2000) / FS))[: len(t)]
    bass = 0.2 * np.sin(2 * np.pi * 55 * t)
    other = 0.02 * rng.standard_normal((len(t), 2))
    stems = {"vocals": np.stack([voc, voc], 1), "drums": np.stack([kick, kick], 1),
             "bass": np.stack([bass, bass], 1), "other": other}
    for k, v in stems.items():
        sf.write(os.path.join(d, f"{k}.wav"), v.astype(np.float32), FS)
    sf.write(os.path.join(d, "mixture.wav"), sum(stems.values()).astype(np.float32), FS)


def main():
    tmp = tempfile.mkdtemp()
    for i in range(6):
        make_song(os.path.join(tmp, "musdb", "train", f"song{i}"), 0.1 + 0.02 * i)
    feats = os.path.join(tmp, "features")
    done, skipped, failed = run("musdb", os.path.join(tmp, "musdb"), feats, log=lambda *_: None)
    assert (done, failed) == (6, 0), (done, failed)
    # Resume: a second run skips everything
    assert run("musdb", os.path.join(tmp, "musdb"), feats, log=lambda *_: None)[1] == 6

    res = json.load(open(os.path.join(feats, "musdb", "song0.json")))
    rel = res["relations"]
    assert "vocal_over_beat_db" in rel and "vocal_masking_index" in rel
    assert rel["low_end_bass_minus_drums_db"] > 0, rel  # steady bass owns 40-120 Hz
    # Louder vocal -> higher vocal_over_beat
    res5 = json.load(open(os.path.join(feats, "musdb", "song5.json")))
    assert res5["relations"]["vocal_over_beat_db"] > rel["vocal_over_beat_db"]

    targets = build(feats, os.path.join(tmp, "targets.json"))
    m = targets["groups"]["all"]["metrics"]["relations.vocal_over_beat_db"]
    assert m["p10"] <= m["p50"] <= m["p90"] and m["n"] == 6

    # A song with a buried vocal gets flagged
    make_song(os.path.join(tmp, "quiet"), 0.01)
    rows = check(song_metrics(analyze_song(song_from_path(os.path.join(tmp, "quiet")), 90)), targets)
    flagged = {r["metric"] for r in rows if r["outside"]}
    assert "relations.vocal_over_beat_db" in flagged, flagged
    print("OK: pipeline, resume, aggregation and compare all pass")


if __name__ == "__main__":
    main()
