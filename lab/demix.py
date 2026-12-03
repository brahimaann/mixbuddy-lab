"""
Split a full mix into vocals / drums / bass / other with Demucs (htdemucs_ft),
so reference songs give vocal-vs-beat targets too.

Heavy (PyTorch): run it in the cloud or overnight. pip install demucs
Only the measurements are kept; the separated audio goes to a temp folder
and is deleted right after the song is measured.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

_MODEL = None


def _model(repo=None, name="htdemucs_ft"):
    global _MODEL
    if _MODEL is None:
        from demucs.pretrained import get_model
        repo = repo or os.environ.get("DEMUCS_REPO")
        _MODEL = get_model(name, repo=Path(repo) if repo else None)
        _MODEL.eval()
    return _MODEL


def demix_to_dir(mix_path, max_seconds=None, repo=None):
    """Return (temp_dir, {stem: path}) for the middle max_seconds of mix_path."""
    import torch
    from demucs.apply import apply_model

    model = _model(repo)
    info = sf.info(mix_path)
    start, frames = 0, -1
    if max_seconds and info.duration > max_seconds:
        start = int((info.duration - max_seconds) / 2 * info.samplerate)
        frames = int(max_seconds * info.samplerate)
    x, fs = sf.read(mix_path, dtype="float32", start=start, frames=frames, always_2d=True)
    x = x[:, :2] if x.shape[1] >= 2 else np.repeat(x, 2, axis=1)
    if fs != model.samplerate:
        g = np.gcd(fs, model.samplerate)
        x = resample_poly(x, model.samplerate // g, fs // g, axis=0).astype(np.float32)
        fs = model.samplerate
    wav = torch.from_numpy(x.T.copy())
    ref = wav.mean(0)
    mean, std = ref.mean(), ref.std() + 1e-8
    with torch.no_grad():
        out = apply_model(model, ((wav - mean) / std)[None], split=True,
                          overlap=0.25, progress=False)[0]
    out = out * std + mean
    tmp = tempfile.mkdtemp(prefix="demix_")
    paths = {}
    for name, src in zip(model.sources, out):
        p = os.path.join(tmp, f"{name}.wav")
        sf.write(p, src.numpy().T, fs)
        paths[name] = p
    mixp = os.path.join(tmp, "mixture.wav")
    sf.write(mixp, x, fs)
    paths["mix"] = mixp
    return tmp, paths
