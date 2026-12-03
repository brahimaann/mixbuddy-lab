"""
Feature extraction for one song (a mix plus optional stems).

Every stem is reduced to a small "band envelope" (1/3-octave band energies
over time) as soon as it is loaded, and the raw audio is freed. All
between-stem features (vocal-to-beat level, masking) are computed from those
envelopes, so memory stays low on a small laptop.

Loudness and peak numbers come from MixBuddy's own dsp.py, so a number in
targets.json means exactly what the same number means inside MixBuddy.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import freqz, stft

try:  # inside MixBuddy Lab
    from .dsp_bridge import dsp
except ImportError:  # vendored into MixBuddy as mcp_server/lab_features.py
    import dsp

HOP_S = 0.1          # envelope frame hop (100 ms)
WIN = 4096           # STFT window at 44.1/48 kHz (~90 ms)
SILENCE_DB = -60.0   # frame counts as active above this (dBFS, mono RMS)

# 1/3-octave centres 31.5 Hz .. 16 kHz (28 bands)
THIRD_OCT = [31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500,
             630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300,
             8000, 10000, 12500, 16000]

# MixBuddy's six bands, so results line up with multiband_energy()
MB_BANDS = {
    "sub_bass": (20, 60), "low_bass": (60, 200), "low_mids": (200, 500),
    "mid_range": (500, 2000), "high_mids": (2000, 6000), "highs": (6000, 20000),
}


def _db(x, floor=1e-12):
    return 10.0 * np.log10(np.maximum(x, floor))


def _band_edges(centres):
    k = 2 ** (1 / 6)
    return [(c / k, c * k) for c in centres]


def _k_band_gains(fs):
    """BS.1770 K-weighting power gain at each 1/3-octave centre."""
    b1, a1, b2, a2 = dsp._k_weighting_coeffs(fs)
    f = np.array(THIRD_OCT)
    _, h1 = freqz(b1, a1, worN=f, fs=fs)
    _, h2 = freqz(b2, a2, worN=f, fs=fs)
    return (np.abs(h1 * h2) ** 2).astype(np.float32)[:, None]


class StemEnvelope:
    """Compact per-stem representation: power per band per frame."""

    def __init__(self, mid_bands, side_bands, frame_rms_db, fs):
        self.mid = mid_bands      # (n_bands, n_frames) power, mid channel
        self.side = side_bands    # same, side channel (zeros for mono)
        self.frame_rms_db = frame_rms_db
        self.fs = fs

    @property
    def active(self):
        return self.frame_rms_db > SILENCE_DB


def _bands_from_stft(x, fs):
    hop = max(1, int(HOP_S * fs))
    f, _, Z = stft(x, fs=fs, nperseg=WIN, noverlap=WIN - hop, boundary=None,
                   padded=False)
    P = (np.abs(Z) ** 2).astype(np.float32)
    out = np.zeros((len(THIRD_OCT), P.shape[1]), dtype=np.float32)
    for i, (lo, hi) in enumerate(_band_edges(THIRD_OCT)):
        m = (f >= lo) & (f < hi)
        if np.any(m):
            out[i] = P[m].sum(axis=0)
    return out, f, P


def _transient_ratio(P):
    """HPSS by median filtering (Fitzgerald 2010): share of percussive energy."""
    if P.shape[1] < 9:
        return None
    # Subsample frequency bins to keep this cheap on a laptop.
    Ps = P[::4]
    H = median_filter(Ps, size=(1, 17))
    Pm = median_filter(Ps, size=(17, 1))
    perc = Pm ** 2 / (H ** 2 + Pm ** 2 + 1e-20)
    return float((perc * Ps).sum() / (Ps.sum() + 1e-20))


def analyze_stem(samples: np.ndarray, fs: int, name: str):
    """Return (summary dict, StemEnvelope) for one stem or mix."""
    x = samples.astype(np.float32)
    if x.ndim == 1:
        left = right = x
    else:
        left, right = x[:, 0], x[:, 1] if x.shape[1] > 1 else x[:, 0]
    mid = 0.5 * (left + right)
    side = 0.5 * (left - right)

    mid_b, f, P = _bands_from_stft(mid, fs)
    stereo = x.ndim > 1 and x.shape[1] > 1
    side_b = _bands_from_stft(side, fs)[0] if stereo else np.zeros_like(mid_b)

    hop = max(1, int(HOP_S * fs))
    n = len(mid) // hop
    frames = mid[: n * hop].reshape(n, hop)
    frame_rms_db = _db(np.mean(frames ** 2, axis=1))
    env = StemEnvelope(mid_b, side_b, frame_rms_db, fs)
    act = env.active
    active_ratio = float(act.mean()) if len(act) else 0.0

    out = {"name": name, "active_ratio": round(active_ratio, 3)}
    if active_ratio < 0.02:
        out["silent"] = True
        return out, env

    # Loudness & dynamics via MixBuddy dsp (same maths as the live tools)
    lufs = dsp.integrated_loudness_lufs(x, fs)
    peak = float(np.max(np.abs(x)))
    rms = float(np.sqrt(np.mean(mid[: n * hop][np.repeat(act, hop)] ** 2) + 1e-20))
    out["lufs"] = round(lufs, 2) if np.isfinite(lufs) else None
    out["true_peak_dbfs"] = round(dsp.true_peak_dbfs(x, fs), 2)
    out["crest_db"] = round(20 * np.log10((peak + 1e-12) / rms), 2)
    # Short-term loudness spread (rough LRA stand-in): p95 - p10 of active frames
    a = frame_rms_db[act]
    out["level_range_db"] = round(float(np.percentile(a, 95) - np.percentile(a, 10)), 2)

    # Tonal balance: MixBuddy band energies relative to the stem's total (dB)
    nf = min(P.shape[1], len(act))  # STFT and RMS frame counts can differ by one
    Pm, fa = P[:, :nf], act[:nf]
    if not fa.any():
        fa = np.ones(nf, dtype=bool)
    tot = Pm[:, fa].sum()
    tilt = {}
    for bname, (lo, hi) in MB_BANDS.items():
        m = (f >= lo) & (f < hi)
        tilt[bname] = round(float(_db(Pm[m][:, fa].sum() / (tot + 1e-20))), 2)
    out["band_share_db"] = tilt

    spec = Pm[:, fa].mean(axis=1)
    cs = np.cumsum(spec)
    out["centroid_hz"] = round(float((f * spec).sum() / (spec.sum() + 1e-20)), 1)
    out["rolloff85_hz"] = round(float(f[np.searchsorted(cs, 0.85 * cs[-1])]), 1)

    tr = _transient_ratio(Pm)
    out["transient_ratio"] = round(tr, 3) if tr is not None else None

    # Stereo: overall correlation (dsp) + side/mid ratio per region
    if stereo:
        out["correlation"] = round(dsp.analyze_stereo_metrics(
            dsp.AudioData(samples=x, sample_rate=fs))["overall_correlation"], 3)
        sm = {}
        for region, (lo, hi) in {"low": (20, 150), "mid": (150, 2000),
                                 "high": (2000, 20000)}.items():
            idx = [i for i, c in enumerate(THIRD_OCT) if lo <= c < hi]
            s = side_b[idx].sum()
            m_ = mid_b[idx].sum()
            sm[region] = round(max(-60.0, float(_db(s / (m_ + 1e-20)))), 2)
        out["side_minus_mid_db"] = sm
    return out, env


def between_stems(envs: dict) -> dict:
    """Song-level relations computed from stem envelopes."""
    out = {}
    stems = {k: v for k, v in envs.items() if k != "mix"}
    if not stems:
        return out
    n = min(e.mid.shape[1] for e in envs.values())

    def total(e):
        return (e.mid[:, :n] + e.side[:, :n])

    vocal = stems.get("vocals")
    if vocal is not None:
        others = [total(e) for k, e in stems.items() if k != "vocals"]
        if others:
            acc = np.sum(others, axis=0)
            voc = total(vocal)
            # Active-vocal gate: frames within 30 dB of the vocal's loud frames
            # (so demix bleed and instrumental sections don't count).
            rms = vocal.frame_rms_db[:n]
            if len(rms) < n:
                rms = np.pad(rms, (0, n - len(rms)), constant_values=-120.0)
            gate = max(SILENCE_DB, float(np.percentile(rms, 99)) - 30.0)
            act = (rms > gate) & (voc.sum(axis=0) > 0)
            if act.sum() > 10:
                v = voc[:, act]
                a = acc[:, act]
                # Vocal-over-beat while the vocal is active, three ways:
                #  _db      raw power, full band
                #  _kw_db   K-weighted (BS.1770), full band: closest to "LUFS"
                #  _200_5k  K-weighted, 200 Hz-5 kHz only. Bass-heavy beats
                #           read "vocal under the beat" full-band even when the
                #           vocal clearly wins where words live; check both.
                out["vocal_over_beat_db"] = round(float(np.median(
                    _db(v.sum(axis=0)) - _db(a.sum(axis=0)))), 2)
                kg = _k_band_gains(vocal.fs)
                vk, ak = v * kg, a * kg
                out["vocal_over_beat_kw_db"] = round(float(
                    _db(vk.sum()) - _db(ak.sum())), 2)
                mid = [i for i, c in enumerate(THIRD_OCT) if 200 <= c <= 5000]
                out["vocal_over_beat_200_5k_db"] = round(float(
                    _db(vk[mid].sum()) - _db(ak[mid].sum())), 2)
                per_band = {}
                mask_idx = {}
                for bname, (lo, hi) in MB_BANDS.items():
                    idx = [i for i, c in enumerate(THIRD_OCT) if lo <= c < hi]
                    vb = v[idx].sum(axis=0)
                    ab = a[idx].sum(axis=0)
                    per_band[bname] = round(float(np.median(_db(vb) - _db(ab))), 2)
                    # Masking index: share of frames where the beat is within
                    # 3 dB of, or above, the vocal in this band.
                    mask_idx[bname] = round(float(np.mean(_db(ab) > _db(vb) - 3)), 3)
                out["vocal_over_beat_by_band_db"] = per_band
                out["vocal_masking_index"] = mask_idx

    # Each stem's loudness relative to the full mix
    if "mix" in envs:
        mix_e = total(envs["mix"]).sum(axis=0)
        rel = {}
        for k, e in stems.items():
            s = total(e).sum(axis=0)
            act = s > 0
            if act.sum() > 10:
                rel[k] = round(float(np.median(_db(s[act]) - _db(mix_e[act]))), 2)
        out["stem_vs_mix_db"] = rel

    # Kick/bass low-end ownership (40-120 Hz): bass minus drums
    if "bass" in stems and "drums" in stems:
        idx = [i for i, c in enumerate(THIRD_OCT) if 40 <= c <= 120]
        b = total(stems["bass"])[idx].sum()
        d = total(stems["drums"])[idx].sum()
        out["low_end_bass_minus_drums_db"] = round(float(_db(b) - _db(d)), 2)
    return out


def rough_bpm(mono: np.ndarray, fs: int) -> float:
    """Tempo guess from spectral-flux autocorrelation, 70-180 BPM, middle 60 s.
    Rough: half/double-time mix-ups are common, so use it to find songs that
    move alike, not as a tempo readout."""
    n = int(60 * fs)
    if len(mono) > n:
        s = (len(mono) - n) // 2
        mono = mono[s:s + n]
    _, _, Z = stft(mono, fs, nperseg=2048, noverlap=1536)
    S = np.log1p(np.abs(Z))
    flux = np.maximum(np.diff(S, axis=1), 0).sum(0)
    flux = flux - flux.mean()
    ac = np.correlate(flux, flux, "full")[len(flux) - 1:]
    lags = np.arange(len(ac)) * 512 / fs
    ok = (lags > 60 / 180) & (lags < 60 / 70)
    if not ok.any():
        return 0.0
    return round(60 / lags[ok][np.argmax(ac[ok])], 1)
