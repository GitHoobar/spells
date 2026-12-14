# Local tools

Run these from the skill folder, replacing example paths with absolute project paths if needed. Use a new output directory for each run. The scripts expect trusted local inputs. Review plans and file paths before running. They do not publish files or call media services. Keep audio extracts, contact sheets and scripts with local paths private.

Use Python 3.10+, FFmpeg 6+ and ffprobe on PATH. The sample needs libx264 and AAC. Review uses ebur128 with true-peak support. `uv run` installs the Python dependencies declared at the top of each script. With an existing virtual environment containing NumPy 1.24+ and Pillow 10.1+, substitute `python` for `uv run`. On Linux, DejaVu Sans Bold gives the example consistent display type. No GPU is required for these tools.

## See the complete loop

```sh
uv run scripts/phase.py /tmp/phase-take-01
uv run scripts/review.py /tmp/phase-take-01/phase.mp4 /tmp/phase-review-01 --clips --require-audio --expect-frames 300
```

The ten-second study starts with a separate sound for each colored record. Listen at 3.5–5.5 seconds. The delay tightens until the hits coincide. The symbol at the end comes from the three records. See [phase.py](../scripts/phase.py) for the shared event list, generated score and deterministic frame renderer. It illustrates a technique. Build a distinct treatment for the next brief.

## Edit existing speech to locked picture

Use [conform.py](../scripts/conform.py) with an edit list such as this `plan.json`. Filenames resolve relative to the plan. Replace all example times and text with measurements from the actual recording.

```json
{
  "picture": "picture.mp4",
  "voice": "clean.wav",
  "bed": "music-and-effects.wav",
  "bed_db": -2,
  "duck_db": 4,
  "cuts": [
    {"in": 0.22, "out": 2.21, "at": 0.05, "text": "We almost sent this twice."},
    {"in": 4.30, "out": 5.60, "at": 2.84, "db": -1, "text": "Same order ID."}
  ]
}
```

```sh
uv run scripts/conform.py /path/to/plan.json /path/to/mix-02
uv run scripts/review.py /path/to/mix-02/film.mp4 /path/to/check-02 --reference /path/to/picture.mp4 --require-audio --clips
```

- Use an MP4-compatible, zero-based picture stream with known duration. The first video stream is copied. Existing audio, subtitle tracks and chapters are discarded. Keep the original file.
- Use one recording with the intended dialogue as the first audio stream. Times in seconds start at its first decoded sample. Each interval includes `in` and excludes `out`. `at` is the new start. Cuts must be ordered on the output timeline and fit without overlap. No time stretch. Allow quiet handles for fades up to 6 ms.
- `bed` is optional. Its decoded length must match the picture within 50 ms. It is padded or trimmed within that tolerance. It should contain no old dialogue. Both gain controls are optional. The default bed offset is 0 dB and speech ducking is 4 dB. Use 0 for ducking on an already automated bed.
- For simple captions supply `text` on every cut. For detailed subtitles omit those fields and add a top-level `"srt": "captions.srt"` timed to the finished film. An external SRT takes precedence. Verify external caption content and range manually. Omitting both produces a film without subtitles.
- Output includes the MP4, optional SRT, mono voice, stereo bed and stereo mix as 48 kHz 24-bit WAVs. Gain is reduced together for sample peak headroom. Check encoded loudness separately. The tool holds the audio in memory and is intended for short films.

## Read the review

```sh
uv run scripts/review.py /path/to/film.mp4 /path/to/check-03 --clips
```

[review.py](../scripts/review.py) scans the first video stream using decoded presentation timestamps. It measures a reduced-resolution luma image per frame. Frame indices start at zero. See `frames.csv` for per-frame values and `report.json` for candidate indices, intervals, soundtrack measurements and sampled timestamps.

- Default sheets sample each second plus the last frame. With `--clips`, each numbered sheet samples every half second over an eight-second window. Listen to the matching mono WAV for that window. Audition the actual stereo master as well. Very short partial windows may have fewer samples. If a source has an audio offset, check synchronization in the master.
- Inspect flashes, hard changes, flat frames, pauses in motion and timestamp gaps. Deliberate cuts, solid-color cards, held marks and variable frame rates can trigger flags. Small text defects, color-only changes and gradual drift can escape detection. Inspect full-resolution frames around the event. For frame 17, for example, use `ffmpeg -v error -i film.mp4 -vf "select=between(n\\,14\\,20)" -fps_mode passthrough cut-%02d.png`.
- An error exit indicates a failed operation or explicit check, including an unexpected frame count, a known audio start/end offset beyond tolerance, missing or gated audio when required, or changed compressed video when a reference is specified. Only use `--reference` for a picture lock. Stream hashes exclude timestamps. Inspect timing separately.
- An exit of zero does not clear the visual flags or establish that captions are correct. A clean scan still requires listening and visual judgment. Report which checks were performed.
