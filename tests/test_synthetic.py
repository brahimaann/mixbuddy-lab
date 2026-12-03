"""
Ground-truth tests: apply known EQ and compression to a dry vocal with
Spotify's pedalboard, then check the lab's detectors recover the change.
Also cross-checks loudness against pyloudnorm (BS.1770).

  pip install pedalboard pyloudnorm
  python tests/test_synthetic.py

Lab-only (MixBuddy itself never needs pedalboard or pyloudnorm).
"""
import os
import sys

import numpy as np
from scipy.signal import butter, sosfilt, welch

os.environ.setdefault("MIXBUDDY_REPO", os.path.join(os.path.dirname(__file__), "..", "..", "mixbuddyfl"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from lab import features as F  # noqa: E402
from lab.dsp_bridge import dsp  # noqa: E402

import pedalboard as pb  # noqa: E402
import pyloudnorm as pyln  # noqa: E402

SR = 44100
rng = np.random.default_rng(3)
passed = failed = 0


def ok(name, cond, info=""):
    global passed, failed
    passed += bool(cond)
    failed += not cond
    print(f"  {'PASS' if cond else 'FAIL'}  {name}" + ("" if cond else f"  {info}"))


def bp(x, lo, hi):
    return sosfilt(butter(2, [lo, hi], btype="band", fs=SR, output="sos"), x)


def dry_vocal(seconds=30):
    """Phrases with a voice-like spectrum (pitch harmonics + formants) and a
    natural 15 dB level swing between lines."""
    n = int(seconds * SR)
    x = np.zeros(n)
    t = 0
    while t < n:
        L = int(SR * rng.uniform(1.0, 2.5))
        tt = np.arange(L) / SR
        f0 = 125 * (1 + 0.05 * np.sin(2 * np.pi * 3 * tt))
        ph = np.cumsum(2 * np.pi * f0 / SR)
        harm = sum(np.sin(k * ph) / k for k in range(1, 30))
        ph_ = bp(harm, 200, 1200) + 0.4 * bp(harm, 2000, 4000) + 0.05 * bp(rng.standard_normal(L), 4500, 9000)
        env = np.minimum(1, np.minimum(np.arange(L), L - np.arange(L)) / (0.03 * SR))
        e = min(L, n - t)
        x[t:t + e] = (ph_ * env * 10 ** (rng.uniform(-15, 0) / 20))[:e]
        t += L + int(SR * rng.uniform(0.2, 0.6))
    return (0.3 * x / np.abs(x).max()).astype(np.float32)


def shares(x):
    s, _ = F.analyze_stem(np.stack([x, x], 1), SR, "v")
    return s["band_share_db"]


def expected_share_delta(dry, wet, band):
    """Truth from the actual spectra (Welch), not from the detector."""
    f, Pd = welch(dry, SR, nperseg=8192)
    _, Pw = welch(wet, SR, nperseg=8192)
    lo, hi = F.MB_BANDS[band]
    m = (f >= lo) & (f < hi)
    a = (f >= 20) & (f < 20000)
    return 10 * np.log10(Pw[m].sum() / Pw[a].sum()) - 10 * np.log10(Pd[m].sum() / Pd[a].sum())


v = dry_vocal()
base = shares(v)

print("EQ: known curves are recovered")
for name, plug, band in (
        ("+3 dB bell at 3.5 kHz", pb.PeakFilter(cutoff_frequency_hz=3500, gain_db=3, q=1.0), "high_mids"),
        ("-4 dB shelf at 120 Hz", pb.LowShelfFilter(cutoff_frequency_hz=120, gain_db=-4, q=0.707), "low_bass"),
        ("+3 dB shelf from 3 kHz", pb.HighShelfFilter(cutoff_frequency_hz=3000, gain_db=3, q=0.707), "high_mids")):
    w = pb.Pedalboard([plug])(v, SR)
    got = shares(w)[band] - base[band]
    want = expected_share_delta(v, w, band)
    ok(f"{name}: {band} share moves {got:+.2f} dB (truth {want:+.2f})", abs(got - want) < 0.3 and abs(want) > 0.5)

print("compression: ratio and gain reduction are recovered")
for ratio, thr in ((3, -24.0), (6, -26.0)):
    comp = pb.Pedalboard([pb.Compressor(threshold_db=thr, ratio=ratio, attack_ms=5, release_ms=60)])
    w = comp(v, SR)
    est = F.estimate_compression(v, w, SR)
    ok(f"{ratio}:1 estimated as {est['ratio']}:1 (within 30%)", abs(est["ratio"] - ratio) / ratio < 0.3, est)
    ok(f"{ratio}:1 gain reduction measured ({est['gain_reduction_db']} dB typical)", est["gain_reduction_db"] > 1, est)
    ok(f"{ratio}:1 lowers level spread (riding effect)",
       F.level_spread_db(w, SR) < F.level_spread_db(v, SR) - 3)
gain = pb.Pedalboard([pb.Gain(gain_db=6)])(v, SR)
est = F.estimate_compression(v, gain, SR)
ok(f"plain +6 dB gain reads as no compression (ratio {est.get('ratio')}, makeup {est['makeup_db']})",
   est.get("ratio", 1) < 1.3 and abs(est["makeup_db"] - 6) < 0.5, est)

print("loudness agrees with pyloudnorm (BS.1770)")
meter = pyln.Meter(SR)
for name, x in (("vocal", np.stack([v, v], 1)),
                ("pink-ish noise", np.stack([bp(rng.standard_normal(SR * 20), 40, 12000)] * 2, 1) * 0.1)):
    a = dsp.integrated_loudness_lufs(x, SR)
    b = meter.integrated_loudness(x)
    ok(f"{name}: integrated {a:.2f} vs pyloudnorm {b:.2f}", abs(a - b) < 0.3)
music = np.stack([bp(rng.standard_normal(SR * 30), 40, 12000)] * 2, 1).astype(np.float32)
music[SR * 10:SR * 20] *= 2.5
_, env = F.analyze_stem(music, SR, "mix")
st = F._st_loudness(env)
blocks = [meter.integrated_loudness(music[i:i + 3 * SR]) for i in range(0, len(music) - 3 * SR, SR)]
ok(f"3 s short-term loudness median {np.median(st):.2f} vs pyloudnorm {np.median(blocks):.2f}",
   abs(np.median(st) - np.median(blocks)) < 0.7)

print(f"\nSYNTHETIC: {passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
