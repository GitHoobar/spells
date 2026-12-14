# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=1.24", "pillow>=10.1"]
# ///
"""Inspect a local export. A clean decode cannot tell you if a joke lands."""

import argparse
import csv
import json
import math
import re
import subprocess as sp
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def ff(*args):
    return ["ffmpeg", "-nostdin", "-v", "error", "-xerror", *map(str, args)]


def fingerprint(path):
    return sp.check_output(
        ff(
            "-i",
            path.resolve(strict=True),
            "-map",
            "0:v:0",
            "-c",
            "copy",
            "-f",
            "hash",
            "-",
        ),
        text=True,
    ).strip()


def probe(path, *args):
    return json.loads(
        sp.check_output(["ffprobe", "-v", "error", *args, "-of", "json", path])
    )


def loudness(path):
    data = sp.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-nostats",
            "-xerror",
            "-i",
            path,
            "-map",
            "0:a:0",
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        check=True,
        stderr=sp.PIPE,
        text=True,
    ).stderr.split("Summary:")[-1]

    def value(label):
        match = re.search(rf"{label}:\s+([-+0-9.inf]+)", data)
        return float(match[1]) if match and math.isfinite(float(match[1])) else None

    return {
        "LUFS": value("I"),
        "true_peak_dBTP": value("Peak"),
        "range_LU": value("LRA"),
    }


def scan(path, out, timestamps, duration, size, clips):
    # Keep only two earlier luminance frames and a single page of stills.
    w, h = size
    pages, used = {}, {}
    samples = []
    font = ImageFont.load_default(size=14)

    def save(page):
        if page in pages:
            sheet = pages.pop(page)
            rows = 1 + (max(index for index in used[page]) // 4)
            sheet.crop((0, 0, sheet.width, rows * (h + 25))).save(
                out / f"shots-{page:03}.jpg", quality=92
            )

    def tile(frame, i, t, page, index):
        if page not in pages:
            used[page] = []
            pages[page] = Image.new(
                "RGB", (w * 4, (h + 25) * (4 if clips else 5)), "#161619"
            )
        used[page].append(index)
        x, y = (index % 4) * w, (index // 4) * (h + 25)
        pages[page].paste(Image.fromarray(frame), (x, y))
        ImageDraw.Draw(pages[page]).text(
            (x + 5, y + h + 3), f"{t:.3f}s   f{i}", fill="#eeeeee", font=font
        )

    cmd = ff(
        "-i",
        path,
        "-map",
        "0:v:0",
        "-an",
        "-vf",
        f"scale={w}:{h}:flags=area",
        "-fps_mode",
        "passthrough",
        "-pix_fmt",
        "rgb24",
        "-f",
        "rawvideo",
        "-",
    )
    prev = older = None
    last_change = 0
    slot = -1
    page = count = 0
    flashes, transitions, holds, flat = [], [], [], []
    hold_start = None
    with (
        sp.Popen(cmd, stdout=sp.PIPE) as proc,
        (out / "frames.csv").open("w", newline="") as stream,
    ):
        writer = csv.writer(stream)
        writer.writerow(
            ["frame", "pts_seconds", "mean_luma", "contrast", "mean_abs_delta"]
        )
        try:
            for i, t in enumerate(timestamps):
                raw = proc.stdout.read(w * h * 3)
                if len(raw) != w * h * 3:
                    raise ValueError(f"Short decode at frame {i}")
                rgb = np.frombuffer(raw, np.uint8).reshape(h, w, 3)
                lum = rgb.astype(np.float32) @ np.array(
                    [0.213, 0.715, 0.072], dtype=np.float32
                )
                delta = float(np.mean(abs(lum - prev))) if prev is not None else 0.0
                contrast = float(lum.std())
                writer.writerow(
                    [
                        i,
                        round(t, 6),
                        round(float(lum.mean()), 2),
                        round(contrast, 2),
                        round(delta, 3),
                    ]
                )
                if contrast < 2:
                    flat.append(i)
                if delta > 36:
                    transitions.append(i)
                if (
                    older is not None
                    and min(last_change, delta) > 16
                    and np.mean(abs(lum - older)) < 0.55 * min(last_change, delta)
                ):
                    flashes.append(i - 1)
                if i and delta < 0.20:
                    if hold_start is None:
                        hold_start = timestamps[i - 1]
                elif hold_start is not None:
                    if t - hold_start >= 0.5:
                        holds.append([hold_start, t])
                    hold_start = None
                older, prev, last_change = prev, lum, delta
                tick = int(t * 2) if clips else int(t)
                if tick != slot or (not clips and i == len(timestamps) - 1):
                    new_page = tick // 16 if clips else count // 20
                    if new_page != page:
                        save(page)
                    page, slot = new_page, tick
                    tile(rgb, i, t, page, tick % 16 if clips else count % 20)
                    samples.append([i, round(t, 5), page])
                    count += 1
            if proc.stdout.read(1):
                raise ValueError("Decoder produced extra frames")
        finally:
            proc.stdout.close()
        if proc.wait():
            raise ValueError("FFmpeg video decode failed")
    save(page)
    if hold_start is not None and duration - hold_start >= 0.5:
        holds.append([hold_start, duration])
    return {
        "single_frame_candidates": flashes,
        "hard_changes": transitions,
        "flat_frames": flat,
        "quiet_picture_intervals": holds,
        "sheet_frames": samples,
    }


def inspect(args):
    path = args.film.resolve(strict=True)
    streams = probe(path, "-show_streams")["streams"]
    v = next((s for s in streams if s["codec_type"] == "video"), None)
    a = next((s for s in streams if s["codec_type"] == "audio"), None)
    if not v or v["disposition"].get("attached_pic"):
        raise ValueError("Expected a film as the first video stream")
    frames = probe(
        path,
        "-select_streams",
        "v:0",
        "-show_frames",
        "-show_entries",
        "frame=best_effort_timestamp_time,duration_time,pkt_duration_time",
    )["frames"]
    if not frames:
        raise ValueError("No frames")
    pts = np.array([float(f["best_effort_timestamp_time"]) for f in frames])
    start = float(pts[0])
    pts -= start
    steps = np.diff(pts)
    step = float(np.median(steps)) if len(steps) else float(v.get("duration", 0))
    if step <= 0 or (steps <= 0).any():
        raise ValueError("Missing duration or non-increasing frame times")
    last = frames[-1]
    duration = float(pts[-1]) + float(
        last.get("duration_time", last.get("pkt_duration_time", step))
    )
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    aspect = v["width"] / v["height"]
    rotate = next(
        (s["rotation"] for s in v.get("side_data_list", []) if "rotation" in s), 0
    )
    if rotate % 180:
        aspect = 1 / aspect
    size = (
        (288, max(2, round(288 / aspect)))
        if aspect >= 1
        else (202, min(500, round(202 / aspect)))
    )
    report = {
        "file": path.name,
        "frames": len(pts),
        "duration_s": duration,
        "width": v["width"],
        "height": v["height"],
        "rotation": rotate,
        "rate": v["avg_frame_rate"],
        "large_pts_gaps_after": np.where(steps > step * 1.5)[0].tolist(),
        "subtitle_tracks": sum(s["codec_type"] == "subtitle" for s in streams),
    }
    report.update(scan(path, out, pts.tolist(), duration, size, args.clips))
    problems = []
    if args.expect_frames is not None and len(pts) != args.expect_frames:
        problems.append("Frame count differs from target")
    if args.reference:
        report["same_video_stream"] = fingerprint(path) == fingerprint(args.reference)
        if not report["same_video_stream"]:
            problems.append("Compressed picture changed")
    if a:
        report["audio"] = loudness(path)
        if "duration" in a:
            offset = float(a.get("start_time", start)) - start
            drift = offset + float(a["duration"]) - duration
            report["audio"].update(start_offset_s=offset, end_offset_s=drift)
            if max(abs(drift), abs(offset)) > max(0.050, step * 1.5):
                problems.append("Check audio start and end against picture")
        if args.require_audio and (
            report["audio"]["LUFS"] is None or report["audio"]["LUFS"] <= -69.9
        ):
            problems.append("Audio below the loudness gate")
        if args.clips:
            for i in range(math.ceil(round(duration, 5) / 8)):
                sp.run(
                    ff(
                        "-i",
                        path,
                        "-ss",
                        8 * i,
                        "-t",
                        8,
                        "-map",
                        "0:a:0",
                        "-ac",
                        1,
                        "-ar",
                        24000,
                        out / f"sound-{i:03}.wav",
                    ),
                    check=True,
                )
    elif args.require_audio:
        problems.append("Missing soundtrack")
    report["problems"] = problems
    (out / "report.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    print(
        f"{len(pts)} frames, {duration:.3f}s, {len(report['single_frame_candidates'])} "
        f"possible flashes. Inspect {out} and play the master with sound."
    )
    if a:
        print(report["audio"])
    for problem in problems:
        print(problem, file=sys.stderr)
    return int(bool(problems))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("film", type=Path)
    parser.add_argument("out", type=Path, help="New review directory")
    parser.add_argument(
        "--clips", action="store_true", help="Pair 8s audio extracts with denser sheets"
    )
    parser.add_argument("--require-audio", action="store_true")
    parser.add_argument(
        "--reference",
        type=Path,
        help="Require identical encoded video to an earlier cut",
    )
    parser.add_argument("--expect-frames", type=int)
    sys.exit(inspect(parser.parse_args()))
