# MixBuddy Lab

Builds training data for [MixBuddy](https://github.com/brahimaann/mixbuddyfl)
without making MixBuddy heavier.

The lab measures songs (stems and full mixes) and boils them down to one small
file, `targets.json`: the normal range of each mixing metric across many
songs, split by genre. MixBuddy only reads that file. It gets no new
dependencies, and nothing heavy runs while you mix.

```
datasets / your stems / reference crate
        |  python -m lab extract   (slow, resumable, run overnight)
        v
out/features/<source>/<song>.json   (a few KB per song)
        |  python -m lab build     (seconds)
        v
out/targets.json   ->  copy into MixBuddy
```

The lab loads MixBuddy's own `mcp_server/dsp.py` for loudness, peak and
stereo measurements, so a number here means the same as in MixBuddy.

## Using the result in MixBuddy

Copy `out/targets.json` to `%USERPROFILE%\.mix-buddy\targets.json` (or set
`MIXBUDDY_TARGETS`). MixBuddy's `compare_to_targets` tool then checks a mix,
plus an optional vocal and beat bounce, against it.

`lab/features.py` is copied byte-for-byte into MixBuddy as
`mcp_server/lab_features.py`, so both sides measure the same way. If you
change it here, copy it there too.

## What it measures

For the mix and each stem (vocals, drums, bass, other):

| Metric | What it tells MixBuddy |
|---|---|
| `lufs`, `true_peak_dbfs`, `crest_db`, `level_range_db` | Loudness, peaks, how squashed, how much level moves |
| `band_share_db.<band>` | Tonal balance: each of MixBuddy's 6 bands as a share of the stem's energy |
| `centroid_hz`, `rolloff85_hz` | Brightness |
| `transient_ratio` | Punch vs. sustain (harmonic/percussive split by median filtering) |
| `correlation`, `side_minus_mid_db.{low,mid,high}` | Width, mono bass, reverb/stereo spread |

Between stems (`relations`):

| Metric | Meaning |
|---|---|
| `vocal_over_beat_db` | Vocal minus everything else while the vocal is active (raw power) |
| `vocal_over_beat_kw_db` | Same, K-weighted (BS.1770), the closest thing to a LUFS difference |
| `vocal_over_beat_200_5k_db` | Same, K-weighted, 200 Hz-5 kHz only. Check it with `_kw_db`: in bass-heavy genres the vocal can read under the beat full-band and still win clearly where the words live. If only the full-band number is low, trim the beat's low end; if this one is low, the vocal is actually buried. |
| `vocal_over_beat_by_band_db.<band>` | Same, per band (is the vocal winning at 2-6 kHz?) |
| `vocal_masking_index.<band>` | Share of time the beat is within 3 dB of the vocal in that band |
| `stem_vs_mix_db.<stem>` | Each stem's level against the full mix |
| `low_end_bass_minus_drums_db` | Who owns 40-120 Hz: bass/808 or kick |

`targets.json` stores p10/p25/p50/p75/p90 for each metric, not an average.
Two good mixes in different styles average out to a mediocre one, but both
sit inside the range. Outside p10-p90 means "worth a look", not "wrong".

## Setup (Windows)

```
cd mixbuddy-lab
pip install -r requirements.txt
set MIXBUDDY_REPO=C:\Users\brahi\mix-buddy
```

## Datasets

| Source | `--source` | Layout it expects | Notes |
|---|---|---|---|
| [MUSDB18-HQ](https://zenodo.org/records/3338373) | `musdb` | `train/`, `test/`, one folder per song with `mixture.wav`, `vocals.wav`, `drums.wav`, `bass.wav`, `other.wav` | Start here. 150 songs, ~23 GB. Mostly pop/rock. |
| [MoisesDB](https://github.com/moises-ai/moises-db) | `moises` | `<uuid>/data.json` + stem folders | 240 songs, 12 genres incl. rap. Mix = sum of stems. |
| [MedleyDB](https://medleydb.weebly.com/) | `medley` | `<Song>/<Song>_MIX.wav`, `_STEMS/`, `_METADATA.yaml` | Needs an access request. |
| Your own stems | `stems` | `<root>/[<genre>/]<song>/*.wav` | FL "Split mixer tracks" exports. Files are sorted by name: vox/vocal/adlib/hook -> vocals, kick/snare/hat/perc -> drums, 808/bass -> bass, mix/master -> mix. |
| Reference crate | `crate` | `<root>/<genre>/*.wav` | Songs you like. Mix-level metrics only. This is how rap/R&B gets in. |

Skipped on purpose: DSD100 (already inside MUSDB18), AAM (synthetic MIDI
renders, not real mixes).

**Licences:** MUSDB18-HQ, MoisesDB and MedleyDB are non-commercial. Fine for
personal training data. `targets.json` lists every source and its licence;
look again before using it in anything sold.

## No download: stream MUSDB18-HQ

```
pip install pyarrow
python -m lab musdb-hf
```

This pulls MUSDB18-HQ from its Hugging Face mirror one ~700 MB chunk at a
time, analyzes each complete song, and deletes the audio. Only the feature
files stay. It's safe to stop and restart.

## Reference crate with stems (Demucs)

```
pip install demucs
python -m lab extract --source crate --root D:\crate --demix
```

`--demix` splits each reference song into vocals/drums/bass/other with
Demucs (htdemucs_ft), measures them, then deletes the separated audio. It's
slow on a laptop CPU (about 2 minutes per song on a 4-core cloud box), so run
it overnight or in the cloud. Crate songs are tagged `stage: master`.

`compare` defaults to `--stage mix`, which skips loudness, true peak and
crest: a pre-master mix shouldn't be told to match a finished master's
level. Use `--stage master` for a finished master.

## Your own bounces and vocal takes

`tools/` holds the scripts used to learn from your old work (results are
personal, so they stay out of `targets.json`):

- `tools/own_bounces.py MANIFEST EXCERPT_DIR OUT_DIR` measures bounce
  excerpts and reads song / date / version / mix-vs-master from the file
  name (`SONG.52926.mas.wav`, `SONG.ver2.wav`, ...).
- `tools/own_demix.py WORK_DIR EXCERPT_DIR N` splits your N most-bounced
  songs with Demucs to get vocal-vs-beat numbers.
- `tools/vocal_takes.py LIST OUT.jsonl [ROOT]` profiles raw takes: level,
  peaks, clipping, noise floor, tone (also in MixBuddy's six bands), sibilance
  peak and pitch.

## Beat-aware targets, history, vocal chain

- `python -m lab build` also writes `conditional` into targets.json: linear
  "expected value given the arrangement" models (Ledoit-Wolf Gaussian
  conditioning) for low-mids, presence, width and vocal level. A target is
  kept only if 5-fold CV beats the plain genre median by 5%+.
- `python -m lab library` writes `out/library.json` (one row per song) for
  MixBuddy's `compare_to_song`.
- `tools/own_history.py` writes `history.json` (every dated bounce with its
  beat-aware residuals) for MixBuddy's `session_brief`.
- `tools/vocal_chain.py` lines raw takes up with the Demucs vocal of the same
  song's bounce and writes `vocal_chain.json`: what your chain does per band.

Copy targets.json, library.json, history.json and vocal_chain.json to
`%USERPROFILE%\.mix-buddy\`.

## Research upgrades (2026-12)

- **Shared dynamics**: `features.short_term_crest_db` (100 ms windows) and
  `level_spread_db` (300 ms, voice-active) are the one definition of crest
  and level movement in both the lab and MixBuddy. `estimate_compression`
  fits ratio and gain reduction from a before/after pair.
- **Sections**: `features.sections` splits a whole song into parts (Foote
  novelty on per-bar band features), groups them into hook and verse and
  reports hook-minus-verse loudness (3 s short-term), width above 1 kHz and,
  with stems, vocal margin at 2-6 kHz. `tools/music/sections.py` runs it on
  the music library; `python -m lab sections-merge` adds the results to the
  music features so `build` puts `sections.*` ranges into targets.json.
- **Dynamic masking**: `relations.dynamic_masking` measures masking only
  while the vocal plays and gives dynamic-EQ targets for the beat.
- **Lossless anchors**: `--source lossless` (WAV/FLAC only). Rips (`crate`,
  `music`) no longer contribute true peak to targets.json. Their missing
  >16 kHz barely moves the 6 kHz+ share (median 0.02 dB), so tone stays.
- **Checks**: `lab/schema.py` (Pydantic) validates targets.json and
  vocal_chain.json at build time; `out/manifest.json` holds a SHA-256 per
  feature file, and targets.json carries the dataset hash.
- **History**: `tools/own_history.py` adds `change_points` per habit
  (ruptures PELT).
- **Take pairing**: `tools/take_env.py` (on the PC) + `tools/pair_takes.py`
  match raw takes to bounces by envelope cross-correlation.
- **Ground truth**: `tests/test_synthetic.py` applies known EQ and
  compression with pedalboard and checks the detectors recover them, and
  checks loudness against pyloudnorm.

## Run it

```
python -m lab extract --source musdb --root D:\datasets\musdb18hq
python -m lab extract --source crate --root D:\refs           (genre = subfolder name)
python -m lab extract --source stems --root D:\my-stems --genre rap
python -m lab build
python -m lab compare D:\bounces\my_mix.wav --group genre:rap
```

- Only the middle 90 seconds of each song is analyzed by default
  (`--max-seconds 0` for whole songs). That keeps a laptop run near 10-20 s
  per song: MUSDB18-HQ takes about an hour.
- Stop any time with Ctrl+C. Songs already done are skipped next run.
  `--limit 20` does 20 songs and stops.
- Errors go to `out/features/<source>/_errors.log` and the run continues.

## Test

```
python tests/test_pipeline.py
```

## Not in here (and why)

Differentiable mixing consoles, audio-effect embeddings, MEGAMI-style domain
adaptation, graph pruning and Diff2Mix all need PyTorch and a GPU, and their
output doesn't map to FL plugin moves. Planned next instead: synthetic test
cases (known EQ/compression applied to dry vocals) to check MixBuddy's
detectors are measuring what they claim.
