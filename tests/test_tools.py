"""End-to-end tests on synthetic clips. Needs ffmpeg. Run: python -m unittest discover tests"""
import json
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent


def tool(name, *args):
    return subprocess.run([sys.executable, str(ROOT / "tools" / name), *map(str, args)], capture_output=True, text=True)


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


def clicks(path, bpm, seconds, sr=48000):
    x = np.zeros(int(seconds * sr))
    t = np.arange(int(0.09 * sr)) / sr
    for k in range(int(seconds * bpm / 60)):
        i = int(k * 60 / bpm * sr)
        hit = np.sin(2 * np.pi * (60 if k % 4 == 0 else 900) * t) * np.exp(-t * 40) * (0.6 if k % 4 == 0 else 0.35)
        x[i:i + len(hit)] += hit[:len(x) - i]
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, sr, 0, "NONE", ""))
        w.writeframes((x * 32767).astype(np.int16).tobytes())


class Tools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = cls.d = Path(cls.tmp.name)
        clicks(d / "music.wav", 110, 20)
        enc = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
        ffmpeg("-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=4", *enc, d / "moving.mp4")
        ffmpeg("-f", "lavfi", "-i", "color=c=gray:s=1080x1920:r=30:d=4", *enc, d / "still.mp4")
        ffmpeg("-i", d / "moving.mp4", "-f", "lavfi", "-i", "sine=f=300:r=48000:d=4", "-ac", "2", "-c:v", "copy", "-c:a", "aac", d / "ad.mp4")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_moving_ad_passes(self):
        self.assertEqual(tool("attention.py", self.d / "moving.mp4", "--hook").returncode, 0)

    def test_still_ad_fails(self):
        r = tool("attention.py", self.d / "still.mp4", "--hook")
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAIL", r.stdout)

    def test_declared_hold_is_allowed(self):
        self.assertEqual(tool("attention.py", self.d / "still.mp4", "--hold", "0-4").returncode, 0)

    def test_tempo(self):
        out = self.d / "beats.json"
        self.assertEqual(tool("beats.py", self.d / "music.wav", "--json", out).returncode, 0)
        r = json.loads(out.read_text())
        self.assertAlmostEqual(r["bpm"], 110, delta=0.5)
        self.assertLess(r["grid_error_ms"], 10)

    def test_spec(self):
        self.assertEqual(tool("spec.py", self.d / "ad.mp4", "--size", "1080x1920", "--fps", 30).returncode, 0)
        self.assertEqual(tool("spec.py", self.d / "moving.mp4").returncode, 1)


if __name__ == "__main__":
    unittest.main()
