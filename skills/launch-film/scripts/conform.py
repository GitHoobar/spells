# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=1.24"]
# ///
"""Cut a recorded performance to locked picture and mix it with an optional bed."""

import argparse
import json
import math
import subprocess as sp
from pathlib import Path

import numpy as np

RATE = 48000


def number(value):
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise ValueError(f"Expected a finite number, got {value!r}")
    return value


def samples(seconds):
    return round(number(seconds) * RATE)


def gain(db):
    return 10 ** (number(db) / 20)


def ff(*args, **kwargs):
    return sp.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n", *args],
        check=True,
        **kwargs,
    )


def audio(path, channels):
    data = ff(
        "-i",
        path.resolve(strict=True),
        "-map",
        "0:a:0",
        "-ar",
        str(RATE),
        "-ac",
        str(channels),
        "-f",
        "f32le",
        "-",
        stdout=sp.PIPE,
    ).stdout
    if not data:
        raise ValueError("Empty recording")
    buf = np.frombuffer(data, "<f4").reshape(-1, channels)
    if not np.isfinite(buf).all():
        raise ValueError("Invalid samples")
    return buf


def stamp(idx):
    sec, ms = divmod(round(idx * 1000 / RATE), 1000)
    return f"{sec // 3600:02}:{sec // 60 % 60:02}:{sec % 60:02},{ms:03}"


def assemble(plan, voice, n):
    edits = plan["cuts"]
    if not edits:
        raise ValueError("No cuts")
    dry = np.zeros(n, dtype=np.float32)
    end = 0
    subs = []
    for i, cut in enumerate(edits, 1):
        a, b, pos = [samples(cut[k]) for k in ("in", "out", "at")]
        if not (0 <= a < b <= len(voice)):
            raise ValueError(f"Cut {i} outside recording")
        if pos < end or pos + b - a > n:
            raise ValueError(f"Cut {i} overlaps, is out of order, or exceeds picture")
        end = pos + b - a
        z = voice[a:b].copy() * gain(cut.get("db", 0))
        ramp = min(samples(0.006), len(z) // 2)
        if ramp < 2:
            raise ValueError(f"Cut {i} too short")
        fade = np.sin(np.linspace(0, np.pi / 2, ramp)) ** 2
        z[:ramp] *= fade
        z[-ramp:] *= fade[::-1]
        dry[pos:end] = z
        text = cut.get("text", "").strip()
        if text:
            subs.append(f"{i}\n{stamp(pos)} --> {stamp(end)}\n{text}\n")
    if subs and len(subs) != len(edits):
        raise ValueError("Caption every cut or supply an external SRT")
    return dry, subs


def duck(dry, db):
    # Ten-millisecond windows. Short lookahead, then a longer release.
    width = RATE // 100
    blocks = np.pad(dry, (0, (-len(dry)) % width)).reshape(-1, width)
    key = np.clip((np.sqrt(np.mean(blocks**2, axis=1)) - 0.004) / 0.032, 0, 1)
    key = np.lib.stride_tricks.sliding_window_view(np.pad(key, (10, 5)), 16).max(axis=1)
    for i in range(1, len(key)):
        key[i] = max(key[i], 0.957 * key[i - 1])
    env = np.interp(np.arange(len(dry)), np.arange(len(key)) * width, key)
    return (1 - (1 - gain(-abs(number(db)))) * env).astype(np.float32)


def main(path, out):
    plan = json.loads(path.read_text(encoding="utf-8"))

    def src(k):
        return (path.parent / plan[k]).resolve(strict=True)

    video = src("picture")
    meta = json.loads(
        sp.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=duration,start_time",
                "-of",
                "json",
                video,
            ]
        )
    )["streams"][0]
    if abs(float(meta.get("start_time", 0))) > 0.001 or "duration" not in meta:
        raise ValueError("Provide zero-based picture with a known stream duration")
    n = samples(float(meta["duration"]))
    dry, subs = assemble(plan, audio(src("voice"), 1)[:, 0], n)
    bed = np.zeros((n, 2), dtype=np.float32)
    if "bed" in plan:
        sound = audio(src("bed"), 2)
        if abs(len(sound) - n) > RATE * 0.05:
            raise ValueError("Provide a bed covering the picture to within 50 ms")
        size = min(n, len(sound))
        bed[:size] = sound[:size] * gain(plan.get("bed_db", 0))
        bed *= duck(dry, plan.get("duck_db", 4))[:, None]
    mix = bed + dry[:, None]
    if not np.isfinite(mix).all() or np.max(abs(dry)) < 1e-5:
        raise ValueError("Check source audio, levels and cut times")
    scale = min(1.0, gain(-2) / max(float(np.max(abs(z))) for z in (mix, dry, bed)))
    out.mkdir(parents=True, exist_ok=False)
    for name, data in (("voice", dry[:, None]), ("bed", bed), ("mix", mix)):
        ff(
            "-f",
            "f32le",
            "-ar",
            str(RATE),
            "-ac",
            str(data.shape[1]),
            "-i",
            "-",
            "-c:a",
            "pcm_s24le",
            out / (name + ".wav"),
            input=(scale * data).astype("<f4").tobytes(),
        )
    cmd = ["-i", video, "-i", out / "mix.wav"]
    flags = []
    if subs or "srt" in plan:
        srt = out / "captions.srt"
        srt.write_text(
            src("srt").read_text(encoding="utf-8-sig")
            if "srt" in plan
            else "\n".join(subs),
            encoding="utf-8",
        )
        cmd.extend(["-i", srt])
        flags = ["-map", "2:s:0", "-c:s", "mov_text", "-disposition:s:0", "0"]
    ff(
        *cmd,
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        *flags,
        "-map_metadata",
        "-1",
        "-map_chapters",
        "-1",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "256k",
        "-movflags",
        "+faststart",
        out / "film.mp4",
    )
    print(
        f"Rendered {len(plan['cuts'])} cuts. Common gain {20 * math.log10(scale):.2f} dB. "
        "Check the encoded mix and caption timing."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    main(args.plan, args.out)
