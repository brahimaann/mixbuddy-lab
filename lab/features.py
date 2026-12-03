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
    cst = short_term_crest_db(mid, fs)
    if cst is not None:
        out["crest_st_db"] = round(cst, 2)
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
                dm = dynamic_masking(voc, acc, act, vocal.fs)
                if dm:
                    out["dynamic_masking"] = dm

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



# ---------------------------------------------------------------------------
# Shared dynamics measures (one definition for MixBuddy and MixBuddy Lab)

def _frames_db(mono, fs, win_s):
    hop = max(1, int(win_s * fs))
    n = len(mono) // hop
    if n < 3:
        return None, None, None
    fr = np.asarray(mono[: n * hop], dtype=np.float32).reshape(n, hop)
    ms = np.mean(fr.astype(np.float64) ** 2, axis=1)
    pk = np.max(np.abs(fr), axis=1).astype(np.float64)
    return _db(ms), pk, ms


def _vad(level_db, floor_db=SILENCE_DB, below_top_db=30.0):
    """Frames that hold the signal: above the silence floor and within
    30 dB of the loud frames (99th percentile)."""
    top = float(np.percentile(level_db, 99))
    return level_db > max(floor_db, top - below_top_db)


def short_term_crest_db(mono, fs, win_s=0.1):
    """Median peak-to-RMS (dB) over 100 ms windows of the active signal.

    One definition used everywhere (take checker, bus check, lab). Unlike a
    whole-file crest it doesn't depend on how long the silences are or on
    one stray peak, so a take and a finished vocal can be compared.
    Typical: raw vocal 12-16 dB, compressed vocal 8-11, limited master 5-8.
    """
    lv, pk, ms = _frames_db(mono, fs, win_s)
    if lv is None:
        return None
    act = _vad(lv)
    if act.sum() < 3:
        return None
    return float(np.median(20 * np.log10((pk[act] + 1e-12) / np.sqrt(ms[act] + 1e-20))))


def level_spread_db(mono, fs, win_s=0.3):
    """How much the active level moves: p90 - p10 of 300 ms RMS frames,
    voice-active frames only. High = needs riding/clip gain before the
    compressor (more ratio would just pump)."""
    lv, _, _ = _frames_db(mono, fs, win_s)
    if lv is None:
        return None
    a = lv[_vad(lv)]
    if len(a) < 5:
        return None
    return float(np.percentile(a, 90) - np.percentile(a, 10))


# ---------------------------------------------------------------------------
# Time-aligned (dynamic) masking: only while the vocal plays

def dynamic_masking(voc, beat, act, fs, max_targets=2):
    """voc, beat: (bands, frames) power; act: vocal-active frames.

    Returns how much of the beat's level in each masking band happens while
    the vocal plays vs. between phrases, and up to two dynamic-EQ targets for
    the beat bus keyed from the vocal (centre, Q, max depth 3 dB). A static
    cut would also thin the beat between phrases; a keyed dip doesn't.
    """
    if act.sum() < 10 or (~act).sum() < 10:
        return None
    rows = []
    for i, c in enumerate(THIRD_OCT):
        if not 250 <= c <= 5000:
            continue
        v = _db(voc[i, act])
        b = _db(beat[i, act])
        over = b - (v - 3)          # >0: beat within 3 dB of / above the vocal
        share = float(np.mean(over > 0))
        excess = float(np.median(np.clip(over[over > 0], 0, None))) if share > 0 else 0.0
        between = float(np.median(_db(beat[i, ~act])))
        during = float(np.median(b))
        rows.append({"hz": c, "masked_share": round(share, 3), "excess_db": round(excess, 2),
                     "beat_during_vs_between_db": round(during - between, 2)})
    if not rows:
        return None
    # Weight by how much the vocal relies on the band (speech intelligibility
    # lives 1-4 kHz) so a masked 300 Hz band doesn't outrank 2.5 kHz.
    weight = {c: (1.0 if 1000 <= c <= 4000 else 0.6) for c in THIRD_OCT}
    ranked = sorted(rows, key=lambda r: -r["masked_share"] * weight[r["hz"]])
    targets, used = [], []
    for r in ranked:
        if r["masked_share"] < 0.35 or len(targets) >= max_targets:
            break
        if any(abs(np.log2(r["hz"] / u)) < 0.67 for u in used):
            continue
        used.append(r["hz"])
        # neighbours that are also masked widen the band (lower Q)
        nb = [q for q in rows if abs(np.log2(q["hz"] / r["hz"])) <= 0.34 and q["masked_share"] >= 0.35]
        q = 2.0 if len(nb) <= 1 else (1.4 if len(nb) == 2 else 1.0)
        targets.append({"freq_hz": r["hz"], "q": q,
                        "max_cut_db": round(float(np.clip(r["excess_db"], 1.0, 3.0)), 1),
                        "masked_share": r["masked_share"],
                        "attack_ms": 15, "release_ms": 150})
    return {"bands": rows, "dynamic_eq_targets": targets}


# ---------------------------------------------------------------------------
# Sections: split a song into parts, then compare hooks with verses

def _st_loudness(env, win_s=3.0):
    """3 s short-term loudness (LUFS) per 100 ms frame from the K-weighted
    band envelope. ST_CAL puts it on the BS.1770 scale (checked against
    pyloudnorm in tests: within ~0.5 LU on music)."""
    kg = _k_band_gains(env.fs)
    p = ((env.mid + env.side) * kg).sum(axis=0)
    k = np.ones(max(1, int(round(win_s / HOP_S))))
    ms = np.convolve(p, k / len(k), mode="same")
    return -0.691 + _db(ms) + ST_CAL


ST_CAL = 4.3


def _novelty(feat, half):
    """Foote checkerboard novelty on a cosine self-similarity matrix."""
    X = feat / (np.linalg.norm(feat, axis=0, keepdims=True) + 1e-9)
    S = X.T @ X
    n = S.shape[0]
    g = np.outer(np.hanning(2 * half), np.hanning(2 * half))
    sgn = np.ones((2 * half, 2 * half))
    sgn[:half, half:] = -1
    sgn[half:, :half] = -1
    K = g * sgn
    nov = np.zeros(n)
    Sp = np.pad(S, half, mode="edge")
    for i in range(n):
        nov[i] = np.sum(Sp[i:i + 2 * half, i:i + 2 * half] * K)
    return np.maximum(nov, 0)


def sections(env, bpm=None, vocal=None, beat=None, vocal_act=None, min_len_s=12.0):
    """Find song parts and compare the hook with the verse.

    env: the mix StemEnvelope (whole song, not a 90 s excerpt).
    vocal, beat: optional (bands, frames) power for 2-6 kHz vocal margin.
    Segmentation: band-energy features averaged per bar (4 beats at the
    rough tempo, else 2 s), Foote novelty with an 8-bar kernel, peaks at
    least min_len_s apart. Parts are grouped by similarity; the hook is the
    loudest part that repeats, the verse the longest other repeated part.
    """
    nf = env.mid.shape[1]
    if nf * HOP_S < 45:
        return {"error": "Need at least 45 s of song to find sections."}
    beat_s = 60.0 / bpm if bpm and 60 <= bpm <= 200 else 0.5
    while beat_s < 0.4:
        beat_s *= 2
    bar = max(1, int(round(4 * beat_s / HOP_S)))
    nb = nf // bar
    F = _db(env.mid[:, : nb * bar]).reshape(len(THIRD_OCT), nb, bar).mean(axis=2)
    F = F - F.mean(axis=1, keepdims=True)
    st = _st_loudness(env)[:nf]
    side_hi = [i for i, c in enumerate(THIRD_OCT) if c >= 1000]
    width = _db(env.side[side_hi].sum(axis=0)) - _db(env.mid[side_hi].sum(axis=0))
    F = np.vstack([F, 3 * (st[: nb * bar].reshape(nb, bar).mean(axis=1) - st.mean())[None, :]])
    half = 4 if nb >= 24 else 2
    nov = _novelty(F, half)
    min_bars = max(2, int(round(min_len_s / (bar * HOP_S))))
    cand = [i for i in range(1, nb - 1) if nov[i] >= nov[i - 1] and nov[i] >= nov[i + 1]
            and nov[i] > np.percentile(nov, 60)]
    bounds = [0]
    for i in sorted(cand, key=lambda i: -nov[i]):
        if all(abs(i - b) >= min_bars for b in bounds + [nb]):
            bounds.append(i)
    bounds = sorted(bounds) + [nb]
    segs = []
    for a, b in zip(bounds[:-1], bounds[1:]):
        f0, f1 = a * bar, b * bar
        segs.append({"start_s": round(f0 * HOP_S, 1), "end_s": round(f1 * HOP_S, 1),
                     "_vec": F[:, a:b].mean(axis=1),
                     "lufs_st": round(float(np.median(st[f0:f1])), 2),
                     "width_hi_db": round(float(np.median(width[f0:f1])), 2)})
        if vocal is not None and beat is not None and vocal_act is not None:
            hm = [i for i, c in enumerate(THIRD_OCT) if 2000 <= c <= 6000]
            sel = np.zeros(nf, dtype=bool)
            sel[f0:f1] = True
            sel &= vocal_act[:nf]
            if sel.sum() >= 10:
                segs[-1]["vocal_over_beat_2_6k_db"] = round(float(
                    _db(vocal[hm][:, sel].sum()) - _db(beat[hm][:, sel].sum())), 2)
    # Intro/outro: a short, quieter first or last part is left out.
    body = list(range(len(segs)))
    medl = np.median([s["lufs_st"] for s in segs])
    for end in (0, -1):
        if len(body) > 3:
            s0 = segs[body[end]]
            if s0["end_s"] - s0["start_s"] < 25 and s0["lufs_st"] < medl - 1:
                body.pop(end if end == 0 else len(body) - 1)
    # Breakdowns (much quieter than the rest) are neither hook nor verse.
    body = [i for i in body if segs[i]["lufs_st"] >= medl - 4]
    for s in segs:
        s["part"] = "other"
    if len(body) < 3:
        return {"sections": [{k: v for k, v in s.items() if k != "_vec"} for s in segs],
                "confident": False, "note": "Too few parts to compare."}
    # Two groups by k-means on standardised part features (tone shape,
    # loudness, width): the louder group is the hook, the other the verse.
    V = np.array([segs[i]["_vec"] for i in body])
    V = (V - V.mean(0)) / (V.std(0) + 1e-6)
    lo = np.array([segs[i]["lufs_st"] for i in body])
    c0, c1 = V[int(np.argmax(lo))], V[int(np.argmin(lo))]
    for _ in range(20):
        lab = np.array([0 if np.sum((v - c0) ** 2) <= np.sum((v - c1) ** 2) else 1 for v in V])
        if lab.min() == lab.max():
            break
        c0, c1 = V[lab == 0].mean(0), V[lab == 1].mean(0)
    for i, l in zip(body, lab):
        segs[i]["part"] = "hook" if l == 0 else "verse"
    for s in segs:
        s.pop("_vec")
    H = [s for s in segs if s["part"] == "hook"]
    V_ = [s for s in segs if s["part"] == "verse"]
    def span(seq):
        return sum(s["end_s"] - s["start_s"] for s in seq)
    tot = span(H) + span(V_)
    out = {"sections": segs, "bar_s": round(bar * HOP_S, 2),
           "confident": bool(len(H) >= 2 and len(V_) >= 2 and tot
                             and min(span(H), span(V_)) >= 0.2 * tot)}
    if not H or not V_:
        out["note"] = "Song doesn't split into clearly different parts."
        return out
    if np.median([s["lufs_st"] for s in H]) < np.median([s["lufs_st"] for s in V_]):
        H, V_ = V_, H
        for s in segs:
            if s["part"] in ("hook", "verse"):
                s["part"] = "verse" if s["part"] == "hook" else "hook"
    V = V_

    def med(seq, key):
        vals = [s[key] for s in seq if key in s]
        return float(np.median(vals)) if vals else None
    out["hook_minus_verse"] = {
        "lufs_st_db": round(med(H, "lufs_st") - med(V, "lufs_st"), 2),
        "width_hi_db": round(med(H, "width_hi_db") - med(V, "width_hi_db"), 2)}
    vh, vv = med(H, "vocal_over_beat_2_6k_db"), med(V, "vocal_over_beat_2_6k_db")
    if vh is not None and vv is not None:
        out["hook_minus_verse"]["vocal_over_beat_2_6k_db"] = round(vh - vv, 2)
    return out


def estimate_compression(raw, processed, fs, frame_s=0.02):
    """Compare the same signal before and after a compressor (time-aligned,
    e.g. a raw take and the same take printed through the chain) and fit a
    hard-knee static curve: ratio, where it starts acting, gain reduction.

    Frames: 20 ms peak levels (closest to what a compressor's detector
    sees; RMS frames under-read the ratio). Make-up gain is read from the
    quietest active frames, then a grid search over the knee fits
    out = T + (in - T) / R above it by least squares. Checked against
    pedalboard's compressor at 3:1 and 6:1 (tests/test_synthetic.py).
    """
    def peaks(x):
        hop = max(1, int(frame_s * fs))
        n = len(x) // hop
        return 20 * np.log10(np.abs(np.asarray(x)[: n * hop]).reshape(n, hop).max(axis=1) + 1e-9)
    if len(raw) < fs or len(processed) < fs:
        return None
    a, b = peaks(raw), peaks(processed)
    n = min(len(a), len(b))
    a, b = a[:n], b[:n]
    act = _vad(a, below_top_db=40.0)
    x, y = a[act], b[act]
    if len(x) < 30:
        return None
    lo = x < np.percentile(x, 20)
    makeup = float(np.median(y[lo] - x[lo]))
    y = y - makeup
    best = None
    for T in np.percentile(x, np.arange(20, 91, 2)):
        above = x > T
        if above.sum() < 10:
            continue
        dx, dy = x[above] - T, y[above] - T
        slope = float(np.sum(dx * dy) / (np.sum(dx * dx) + 1e-12))
        if slope <= 0.02:
            continue
        err = np.sum((dy - slope * dx) ** 2) + np.sum((y[~above] - x[~above]) ** 2)
        if best is None or err < best[0]:
            best = (err, float(T), slope)
    if best is None:
        return {"ratio": 1.0, "gain_reduction_db": 0.0, "makeup_db": round(makeup, 1)}
    _, T, slope = best
    gr = x[x > T] - y[x > T]
    return {"knee_peak_dbfs": round(T, 1), "ratio": round(1 / slope, 2),
            "gain_reduction_db": round(float(np.median(gr)), 1),
            "gain_reduction_p90_db": round(float(np.percentile(gr, 90)), 1),
            "makeup_db": round(makeup, 1)}
