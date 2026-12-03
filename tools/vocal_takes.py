"""
Profile raw vocal takes (FL "Audio" folder recordings): level, peaks,
clipping, noise floor, tone, sibilance and pitch. numpy + soundfile only.

  python tools/vocal_takes.py LIST.txt OUT.jsonl [ROOT]

LIST.txt has one path per line (relative to ROOT if given). Resumable: paths
already in OUT.jsonl are skipped.
"""
import json
import os
import sys

import numpy as np
import soundfile as sf

BANDS = {"rumble_20_80": (20, 80), "body_80_200": (80, 200), "mud_200_500": (200, 500),
         "box_500_1k": (500, 1000), "nasal_1k_2k": (1000, 2000),
         "presence_2k_5k": (2000, 5000), "sib_5k_10k": (5000, 10000),
         "air_10k_16k": (10000, 16000)}
# MixBuddy's six bands, so takes line up with stems.vocals.band_share_db
MB_BANDS = {"sub_bass": (20, 60), "low_bass": (60, 200), "low_mids": (200, 500),
            "mid_range": (500, 2000), "high_mids": (2000, 6000), "highs": (6000, 20000)}


def _db(x):
    return 10 * np.log10(np.maximum(x, 1e-20))


def _shares(S, fq, bands, lo_hi):
    tot = S[(fq >= lo_hi[0]) & (fq < lo_hi[1])].sum()
    return {k: round(float(_db(S[(fq >= lo) & (fq < hi)].sum() / tot)), 1)
            for k, (lo, hi) in bands.items()}


def analyze(path):
    info = sf.info(path)
    x, sr = sf.read(path, dtype="float32", always_2d=True)
    r = dict(sr=sr, ch=x.shape[1], subtype=info.subtype, duration=round(len(x) / sr, 2))
    a = np.abs(x)
    pk = float(a.max())
    r["peak_dbfs"] = round(20 * np.log10(pk + 1e-12), 2)
    r["clipped_samples"] = int((a >= 0.9999).sum())
    if x.shape[1] > 1:
        r["stereo_identical"] = bool(np.allclose(x[::97, 0], x[::97, 1], atol=1e-4))
    m = x.mean(axis=1)
    del x, a
    hop = int(0.025 * sr)
    win = 2 * hop
    nf = (len(m) - win) // hop
    if nf < 20:
        r["error"] = "too short"
        return r
    idx = np.arange(win)[None, :] + hop * np.arange(nf)[:, None]
    fr = m[idx] * np.hanning(win)[None, :].astype(np.float32)
    rms = _db((fr ** 2).mean(axis=1) * 2.67)
    top = np.percentile(rms, 99)
    act = rms > top - 30
    r["active_ratio"] = round(float(act.mean()), 3)
    r["level_active_dbfs_p50"] = round(float(np.percentile(rms[act], 50)), 1)
    r["level_active_dbfs_p95"] = round(float(np.percentile(rms[act], 95)), 1)
    r["level_range_db"] = round(float(np.percentile(rms[act], 95) - np.percentile(rms[act], 10)), 1)
    r["noise_floor_dbfs"] = round(float(np.percentile(rms, 5)), 1)
    r["snr_db"] = round(r["level_active_dbfs_p50"] - r["noise_floor_dbfs"], 1)

    sel = np.where(act)[0]
    if len(sel) > 1500:
        sel = sel[np.linspace(0, len(sel) - 1, 1500).astype(int)]
    P = np.abs(np.fft.rfft(fr[sel], axis=1)) ** 2
    S = P.mean(axis=0)
    fq = np.fft.rfftfreq(win, 1 / sr)
    r["band_share_db"] = _shares(S, fq, BANDS, (20, 16000))
    r["mb_band_share_db"] = _shares(S, fq, MB_BANDS, (20, 20000))
    r["centroid_hz"] = int(np.median((fq[None, :] * P).sum(1) / (P.sum(1) + 1e-20)))
    band = (fq >= 4000) & (fq < 11000)
    r["sibilance_peak_hz"] = int(fq[band][np.argmax(np.convolve(S[band], np.ones(5) / 5, "same"))])

    # f0 by autocorrelation on the loud frames
    loud = np.where(rms > top - 18)[0]
    if len(loud) > 600:
        loud = loud[np.linspace(0, len(loud) - 1, 600).astype(int)]
    F = np.fft.rfft(fr[loud], n=2 * win, axis=1)
    ac = np.fft.irfft(np.abs(F) ** 2, axis=1)[:, :win]
    ac = ac / (ac[:, :1] + 1e-20)
    lo, hi = int(sr / 600), int(sr / 70)
    seg = ac[:, lo:hi]
    voiced = seg.max(1) > 0.5
    r["voiced_ratio"] = round(float(voiced.mean()), 3) if len(voiced) else 0.0
    if voiced.sum() >= 10:
        f0 = sr / (seg.argmax(1)[voiced] + lo)
        r["f0_hz"] = {str(p): int(np.percentile(f0, p)) for p in (10, 50, 90)}
    return r


def main(listfile, out, root=""):
    done = set()
    if os.path.exists(out):
        with open(out, encoding="utf-8") as fh:
            done = {json.loads(line)["src"] for line in fh if line.strip()}
    with open(listfile, encoding="utf-8") as fh:
        srcs = [s for s in fh.read().splitlines() if s and s not in done]
    with open(out, "a", encoding="utf-8") as fh:
        for src in srcs:
            rec = {"src": src}
            try:
                rec.update(analyze(os.path.join(root, src)))
            except Exception as exc:  # one bad file shouldn't stop the run
                rec["error"] = repr(exc)[:200]
            fh.write(json.dumps(rec) + "\n")
            fh.flush()
    print(f"{len(srcs)} takes profiled -> {out}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
