# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=1.24", "pillow>=10.1"]
# ///
"""Phase. A fictional audio sync tool. A ten-second study of one visual rule."""

import argparse
import subprocess as sp
import wave
from functools import lru_cache
from math import cos, exp, pi, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FPS, RATE, LENGTH = 30, 48000, 10
INK = "#131318"
PAPER = "#fff6de"
COLORS = ("#ff573e", "#82b5ff", "#f6df4a")
OFFSETS = (0, 0.12, 0.29)


def ease(t, a, b):
    u = min(1, max(0, (t - a) / (b - a)))
    return u * u * u * (10 + u * (6 * u - 15))


def beats(i):
    # Both the oscillator envelopes and the motion impulses read this score.
    return [k * 0.5 + OFFSETS[i] * (1 - ease(k, 7, 11)) for k in range(17)]


@lru_cache
def font(size):
    for name, idx in [
        ("/System/Library/Fonts/HelveticaNeue.ttc", 1),
        ("DejaVuSans-Bold.ttf", 0),
        ("arialbd.ttf", 0),
    ]:
        try:
            return ImageFont.truetype(name, size, index=idx)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def render(t):
    # Design in a 2x space. Only the finished frame is downsampled.
    frame = Image.new("RGB", (2560, 1440), INK)
    draw = ImageDraw.Draw(frame)

    def disc(x, y, r, fill, stroke=None, w=1):
        draw.ellipse((x - r, y - r, x + r, y + r), fill, stroke, w)

    def label(x, y, text, sz, color, anchor="mm", maxw=2400):
        while draw.textlength(text, font=font(sz)) > maxw:
            sz -= 2
        draw.text((x, y), text, font=font(sz), fill=color, anchor=anchor)

    def record(i, x, y, r):
        c = COLORS[i]
        a = pi * np.interp(t, beats(i), range(17)) - pi / 2
        dt = t - max((b for b in beats(i) if b <= t), default=-5)
        kick = exp(-dt * 12)
        r *= 1 + 0.045 * kick
        disc(x, y, r, INK, c, 6)
        for j in range(1, 27):
            rr = r * (1 - j * 0.021)
            draw.arc(
                (x - rr, y - rr, x + rr, y + rr),
                a * 180 / pi + j * 2,
                a * 180 / pi + 305 + j * 2,
                c if j % 6 == 0 else "#414046",
                width=max(2, int(r * 0.006)),
            )
        for j in range(60):
            z = j * pi / 30
            length = 0.921 if j % 5 == 0 else 0.973
            draw.line(
                (
                    x + r * length * cos(z),
                    y + r * length * sin(z),
                    x + r * cos(z),
                    y + r * sin(z),
                ),
                c,
                4,
            )
        disc(x, y, 0.394 * r, c)
        disc(x, y, 0.311 * r, None, INK, 3)
        disc(x, y, 0.065 * r, INK)
        disc(x, y, 0.028 * r, PAPER)
        draw.line(
            (
                x + 0.4 * r * cos(a),
                y + 0.4 * r * sin(a),
                x + 0.92 * r * cos(a),
                y + 0.92 * r * sin(a),
            ),
            c,
            11,
        )
        disc(
            x + 0.77 * r * cos(a),
            y + 0.77 * r * sin(a),
            r * (0.057 + 0.023 * kick),
            PAPER,
        )
        label(x, y + 0.193 * r, f"{i + 1:02}", max(18, int(r * 0.098)), INK)

    if t < 2:
        i = 0 if t < 0.62 else 1 if t < 1.29 else 2
        local = t - (0, 0.62, 1.29)[i]
        c = COLORS[i]
        draw.rectangle((0, 0, 2560, 1440), c)
        x = 2130 + 165 * local
        record(i, x, 730, 857 - 65 * local)
        label(144, 169, f"TAKE    /    0{i + 1}", 56, INK, "lm")
        label(117, 701, ("Kick.", "Keys.", "Tick.")[i], 350, INK, "lm", 1040)
        for j in range(91):
            h = 10 + 125 * abs(sin(j * 1.7) ** 5) * (
                0.2 + 0.8 * cos(j * 0.08 - local * 6) ** 4
            )
            draw.line((140 + 10 * j, 1170 - h, 140 + 10 * j, 1170 + h), INK, 6)
    elif t < 6.5:
        label(1280, 197, "Three takes." if t < 5.5 else "One beat.", 161, PAPER)
        for i in range(3):
            x = 1280 + (i - 1) * 808
            record(i, x, 760, 350 + 25 * (1 - ease(t, 2, 2.55)))
            # Read the remaining timing error in the same units as the soundtrack.
            delay = round(OFFSETS[i] * 1000 * (1 - ease(t, 3.5, 5.5)))
            label(x, 1260, ("SYNC" if t >= 5.5 else f"+{delay:03} ms"), 61, COLORS[i])
    elif t < 8:
        u = ease(t, 6.50, 7.56)
        for i in range(3):
            r = 326 + (644 - i * 162 - 326) * u
            x = 1280 + (i - 1) * 808 * (1 - u)
            c = COLORS[i]
            disc(x, 720, r, c)
            disc(x, 720, r - 129, INK)
            a = (t - 6.5) * 2 * pi - pi / 2
            disc(x + (r - 64) * cos(a), 720 + (r - 64) * sin(a), 38, INK)
        disc(1280, 720, 48 + 39 * exp(-14 * (t % 0.5)), PAPER)
    else:
        draw.rectangle((0, 0, 2560, 1440), PAPER)
        u = ease(t, 8, 8.44)
        for i, c in enumerate(COLORS):
            x = 540
            r = 280 - 72 * i + (1 - u) * 46
            disc(x, 685, r, INK)
            disc(x, 685, r - 7, c)
            disc(x, 685, r - 63, PAPER)
        disc(540, 685, 54, INK)
        label(910, 648, "Phase", 462, INK, "lm", 1400)
        label(926, 980, "Sync multitrack audio.", 91, INK, "lm", 1400)
    return frame.resize((1280, 720), Image.Resampling.LANCZOS)


def music(path):
    rng = np.random.default_rng(73)
    y = np.zeros((RATE * LENGTH, 2))

    def hit(at, signal, pan=0):
        start = round(at * RATE)
        y[start : start + len(signal)] += signal[:, None] * np.sqrt([1 - pan, 1 + pan])

    for i in range(3):
        for k, at in enumerate(beats(i)):
            if at < (0, 0.62, 1.29)[i]:
                continue
            x = np.arange(int(0.45 * RATE)) / RATE
            if i == 0:
                v = (
                    0.43
                    * np.sin(2 * pi * (56 * x + 2.2 * (1 - np.exp(-x * 61))))
                    * np.exp(-x * 13)
                )
            elif i == 1:
                f = [329.63, 493.88, 440.0, 369.99][k % 4]
                v = (
                    0.16
                    * (
                        np.sin(
                            2 * pi * f * x
                            + 1.4 * np.sin(4 * pi * f * x) * np.exp(-x * 22)
                        )
                        + 0.28 * np.sin(2 * pi * 1.498 * f * x)
                    )
                    * np.exp(-x * 8)
                )
            else:
                v = 0.083 * np.diff(rng.normal(size=len(x) + 1)) * np.exp(-x * 76)
            v *= np.minimum(1, (x[-1] - x) * 100)
            if i == 0 and k >= 4:
                f = [73.42, 98.0, 110.0, 123.47][(k // 2) % 4]
                v += 0.145 * np.sin(2 * pi * f * x) * np.sin(pi * x / 0.45) ** 2
            if i == 2 and k % 2:
                v += (
                    0.20
                    * np.sin(2 * pi * (176 * x + 1 - np.exp(-x * 102)))
                    * np.exp(-x * 26)
                )
                v += 0.057 * rng.normal(size=len(x)) * np.exp(-x * 23)
            hit(at, v * np.minimum(1, x * 2600), [0, -0.38, 0.38][i])
    for j, f in enumerate([146.83, 220.0, 293.66, 369.99, 493.88, 659.25]):
        x = np.arange(int(1.78 * RATE)) / RATE
        v = 0.105 * np.sin(2 * pi * f * x) * np.exp(-x * 2.7) * np.minimum(1, x * 360)
        hit(8 + j * 0.024, v, (j - 2.5) * 0.21)
    y = np.tanh(y * 1.67) * 0.80
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes((y * 32767).astype("<i2").tobytes())


def main(out):
    out.mkdir(parents=True, exist_ok=False)
    music(out / "score.wav")
    with sp.Popen(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-n",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "1280x720",
            "-r",
            str(FPS),
            "-i",
            "-",
            "-i",
            out / "score.wav",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "16",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-movflags",
            "+faststart",
            out / "phase.mp4",
        ],
        stdin=sp.PIPE,
    ) as proc:
        for n in range(FPS * LENGTH):
            proc.stdin.write(render(n / FPS).tobytes())
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("Encode failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    main(parser.parse_args().out)
