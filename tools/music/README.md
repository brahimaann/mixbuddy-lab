# Music library -> crates + targets

1. `measure.py` measures each song (middle 90 s, MixBuddy features + rough BPM).
2. `artists.py` maps each primary artist to genre/style (hand-written; playlist
   fallback for unknown artists). `catalog.py` adds an audio-measured vibe
   (Hype / Groove / Chill or Smooth, plus Dark) relative to the song's genre,
   and writes catalog.json / crates.json.
3. `serato_crates.py` writes the MixBuddy%%... Serato crates on the PC.
4. Feature files go to `out/features/music/` with `genre` (target group),
   `style` and `stage: master`, so `python -m lab build` adds `style:` groups.

Songs are lossy MP3s: ignore true peak and >16 kHz.
