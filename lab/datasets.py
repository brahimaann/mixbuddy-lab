"""
Dataset readers. Each yields Song objects: an id, a genre tag, an optional
full-mix file and stem files grouped as vocals / drums / bass / other.

Supported layouts:
  musdb     MUSDB18-HQ:  <root>/{train,test}/<song>/{mixture,vocals,drums,bass,other}.wav
  moises    MoisesDB:    <root>/<uuid>/data.json + <root>/<uuid>/<stem>/<id>.wav
  medley    MedleyDB:    <root>/<Song>/<Song>_MIX.wav, <Song>_STEMS/, <Song>_METADATA.yaml
  stems     Your own:    <root>/[<genre>/]<song>/*.wav  (FL "Split mixer tracks" exports work)
  crate     References:  <root>/[<genre>/]*.wav  (full mixes only, mix-level targets)
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field

AUDIO_EXT = (".wav", ".flac", ".aif", ".aiff", ".mp3")
GROUPS = ("vocals", "drums", "bass", "other")


@dataclass
class Song:
    id: str
    source: str
    genre: str = "unknown"
    mix: str | None = None
    stems: dict = field(default_factory=dict)  # group -> [paths]


def _audio(folder):
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return []
    return [os.path.join(folder, n) for n in names if n.lower().endswith(AUDIO_EXT)]


def _slug(s):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", s).strip("_")[:80]


# ---------------------------------------------------------------- name rules
_RULES = [
    ("mix", r"(^|[^a-z])(mix|mixture|master|bounce|full)([^a-z]|$)"),
    ("bass", r"808|bass|sub(?!mix)"),
    ("vocals", r"vox|vocal|voc|adlib|ad-lib|hook|verse|bgv|harmon|double|dbl|(^|[^a-z])rap([^a-z]|$)|sing"),
    ("drums", r"kick|snare|clap|hat|hihat|hh|drum|perc|cymbal|crash|ride|tom|rim|shaker|snap"),
]

_MEDLEY_INSTR = [
    ("vocals", r"singer|vocal|rapper|choir|voice|speaker"),
    ("bass", r"bass"),
    ("drums", r"drum|kick|snare|cymbal|hi-hat|percussion|tabla|timpani|toms|bongo|conga|shaker|tambourine|beat"),
]


def classify(name: str, rules=_RULES) -> str:
    n = name.lower()
    for group, pat in rules:
        if re.search(pat, n):
            return group
    return "other"


# ---------------------------------------------------------------- readers
def read_musdb(root, genre=None):
    splits = [s for s in ("train", "test") if os.path.isdir(os.path.join(root, s))]
    for base in [os.path.join(root, s) for s in splits] or [root]:
        for song in sorted(os.listdir(base)):
            d = os.path.join(base, song)
            mix = os.path.join(d, "mixture.wav")
            if not os.path.isfile(mix):
                continue
            stems = {g: [os.path.join(d, f"{g}.wav")] for g in GROUPS
                     if os.path.isfile(os.path.join(d, f"{g}.wav"))}
            yield Song(_slug(song), "musdb", genre or "pop-rock", mix, stems)


_MOISES_MAP = {"vocals": "vocals", "bass": "bass", "drums": "drums",
               "percussion": "drums"}


def read_moises(root, genre=None):
    for uid in sorted(os.listdir(root)):
        d = os.path.join(root, uid)
        meta_path = os.path.join(d, "data.json")
        if not os.path.isfile(meta_path):
            continue
        with open(meta_path, encoding="utf-8") as fh:
            meta = json.load(fh)
        stems = {}
        for stem_dir in sorted(os.listdir(d)):
            sd = os.path.join(d, stem_dir)
            if os.path.isdir(sd):
                g = _MOISES_MAP.get(stem_dir.lower(), "other")
                stems.setdefault(g, []).extend(_audio(sd))
        name = f"{meta.get('artist', '')} - {meta.get('song', uid)}"
        yield Song(_slug(name), "moises", genre or meta.get("genre", "unknown"),
                   None, stems)


def _medley_meta(path):
    """Tiny parser for the few MedleyDB YAML fields we need (no PyYAML)."""
    genre, stems, cur = "unknown", {}, None
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            m = re.match(r"^genre:\s*(.+)$", line)
            if m:
                genre = m.group(1).strip().strip("'\"")
            m = re.match(r"^\s{2}(S\d+):\s*$", line)
            if m:
                cur = {}
                stems[m.group(1)] = cur
            m = re.match(r"^\s{4}(filename|instrument):\s*(.+)$", line)
            if m and cur is not None:
                cur[m.group(1)] = m.group(2).strip().strip("'\"")
    return genre, stems


def read_medley(root, genre=None):
    base = os.path.join(root, "Audio") if os.path.isdir(os.path.join(root, "Audio")) else root
    for song in sorted(os.listdir(base)):
        d = os.path.join(base, song)
        meta = os.path.join(d, f"{song}_METADATA.yaml")
        mix = os.path.join(d, f"{song}_MIX.wav")
        stem_dir = os.path.join(d, f"{song}_STEMS")
        if not (os.path.isfile(meta) and os.path.isdir(stem_dir)):
            continue
        g_name, stem_meta = _medley_meta(meta)
        stems = {}
        for info in stem_meta.values():
            p = os.path.join(stem_dir, info.get("filename", ""))
            if os.path.isfile(p):
                g = classify(info.get("instrument", ""), _MEDLEY_INSTR)
                stems.setdefault(g, []).append(p)
        yield Song(_slug(song), "medley", genre or g_name,
                   mix if os.path.isfile(mix) else None, stems)


def _song_dirs(root):
    """Yield (song_dir, genre) for <root>/<song>/ or <root>/<genre>/<song>/."""
    for name in sorted(os.listdir(root)):
        d = os.path.join(root, name)
        if not os.path.isdir(d):
            continue
        if _audio(d):
            yield d, None
        else:
            for sub in sorted(os.listdir(d)):
                sd = os.path.join(d, sub)
                if os.path.isdir(sd) and _audio(sd):
                    yield sd, name


def read_stems(root, genre=None):
    for d, g in _song_dirs(root):
        mix, stems = None, {}
        for p in _audio(d):
            grp = classify(os.path.splitext(os.path.basename(p))[0])
            if grp == "mix" and mix is None:
                mix = p
            elif grp != "mix":
                stems.setdefault(grp, []).append(p)
        yield Song(_slug(os.path.basename(d)), "stems", genre or g or "unknown",
                   mix, stems)


def read_crate(root, genre=None):
    for dirpath, _dirs, _files in os.walk(root):
        rel = os.path.relpath(dirpath, root)
        g = genre or (rel.split(os.sep)[0] if rel != "." else "unknown")
        for p in _audio(dirpath):
            name = os.path.splitext(os.path.basename(p))[0]
            yield Song(_slug(name), "crate", g, p, {})


def read_lossless(root, genre=None):
    """15-20 WAV/FLAC references (CD rips, Bandcamp/Qobuz downloads, your own
    masters): the only source trusted for true peak and 6 kHz+ (YouTube and
    mp3 rips lose everything above ~16 kHz and smear peaks)."""
    for s in read_crate(root, genre):
        if os.path.splitext(s.mix)[1].lower() in (".wav", ".flac", ".aif", ".aiff"):
            yield Song(s.id, "lossless", s.genre, s.mix, {})


READERS = {"musdb": read_musdb, "moises": read_moises, "medley": read_medley,
           "stems": read_stems, "crate": read_crate, "lossless": read_lossless}
