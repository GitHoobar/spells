# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=1.24", "pillow>=10.1"]
# ///
"""Exercise the installed CLI path with tiny synthetic fixtures."""

import json
import subprocess as sp
import sys
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "skills/launch-film/scripts"


def ff(*args):
    sp.run(["ffmpeg", "-v", "error", "-nostdin", *args], check=True)


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "folder with spaces"
        self.root.mkdir()
        self.pic = self.root / "lock.mp4"
        ff(
            "-f",
            "lavfi",
            "-i",
            "color=black:s=160x90:d=2:r=30",
            "-vf",
            "drawbox=color=white:t=fill:enable='eq(n,17)'",
            "-c:v",
            "libx264",
            self.pic,
        )
        ff(
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=444:sample_rate=48000:duration=2",
            self.root / "voice.wav",
        )
        self.edl = {
            "picture": "lock.mp4",
            "voice": "voice.wav",
            "bed": "voice.wav",
            "duck_db": 6,
            "cuts": [
                {"in": 0.15, "out": 0.55, "at": 0.2, "text": "One."},
                {"in": 0.85, "out": 1.16, "at": 1.2, "text": "Two."},
            ],
        }

    def invoke(self, script, *args, ok=True):
        result = sp.run(
            [sys.executable, TOOLS / (script + ".py"), *args],
            check=False,
            capture_output=True,
            text=True,
            cwd=self.root,
        )
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result.stderr

    def conform(self, ok=True):
        (self.root / "plan.json").write_text(json.dumps(self.edl))
        return self.invoke("conform", "plan.json", "mix", ok=ok)

    def test_edit_and_flag_insert(self):
        self.conform()
        self.invoke(
            "review",
            "mix/film.mp4",
            "qc",
            "--clips",
            "--require-audio",
            "--expect-frames",
            "60",
            "--reference",
            self.pic,
        )
        qc = self.root / "qc"
        report = json.loads((qc / "report.json").read_text())
        self.assertEqual(report["single_frame_candidates"], [17])
        self.assertEqual(report["subtitle_tracks"], 1)
        self.assertTrue(report["same_video_stream"])
        self.assertLess(report["audio"]["true_peak_dBTP"], 0)
        self.assertTrue((qc / "sound-000.wav").is_file())
        self.assertTrue((qc / "shots-000.jpg").is_file())
        with wave.open(str(qc / "sound-000.wav")) as w:
            self.assertEqual(w.getframerate(), 24000)
        captions = sp.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                self.root / "mix/film.mp4",
                "-map",
                "0:s:0",
                "-f",
                "srt",
                "-",
            ],
            text=True,
        )
        self.assertIn("00:00:00,200 --> 00:00:00,600", captions)
        self.assertIn("Two.", captions)

        def read(track):
            b = sp.check_output(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-i",
                    self.root / "mix" / (track + ".wav"),
                    "-ac",
                    "1",
                    "-f",
                    "f32le",
                    "-",
                ]
            )
            return np.frombuffer(b, "<f4")

        dry, bed = read("voice"), read("bed")
        self.assertEqual(len(dry), 96000)
        self.assertLess(abs(dry[:9500]).max(), 1e-5)
        self.assertGreater(abs(dry[10500:25000]).max(), 0.05)
        self.assertLess(abs(bed[16000:19000]).max(), 0.6 * abs(bed[0:3000]).max())
        self.assertIn("File exists", self.conform(ok=False))

    def test_errors_are_actionable(self):
        self.edl["cuts"][1]["at"] = 0.3
        self.assertIn("overlaps", self.conform(ok=False))
        self.edl["cuts"][1]["out"] = 2.5
        self.assertIn("outside recording", self.conform(ok=False))
        self.assertFalse((self.root / "mix").exists())
        result = self.invoke(
            "review",
            self.pic,
            "qc",
            "--require-audio",
            "--expect-frames",
            "59",
            ok=False,
        )
        self.assertIn("Missing soundtrack", result)
        self.assertIn("Frame count differs", result)

    def test_muted_track_and_changed_picture(self):
        ff(
            "-f",
            "lavfi",
            "-i",
            "color=red:s=90x160:r=24:d=2",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=d=2:r=48000",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            self.root / "mute.mp4",
        )
        result = self.invoke(
            "review",
            "mute.mp4",
            "qc",
            "--require-audio",
            "--reference",
            self.pic,
            ok=False,
        )
        self.assertIn("below the loudness gate", result)
        self.assertIn("Compressed picture changed", result)


if __name__ == "__main__":
    unittest.main()
