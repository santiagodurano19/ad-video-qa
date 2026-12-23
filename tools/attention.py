#!/usr/bin/env python3
"""Find the moments in a video ad where nothing moves on screen.

    python tools/attention.py ad.mp4 --hook
    python tools/attention.py ad.mp4 --warn 2 --max 3 --hold 55.6-60

Frames are scaled down to 160x90 so film grain does not count as motion. A frame is
"still" when it is almost identical to the one before it.

  --warn   seconds of stillness that raise a warning (default 0.8)
  --max    seconds of stillness that fail the check (default 1.5)
  --hold   a range that is still on purpose, like an end card (repeatable)
  --hook   also check how long the first visible change takes

Exits with 1 if the check fails, so an agent can loop on it."""
import argparse
import json
import subprocess
import sys

import numpy as np

W, H = 160, 90


def frame_rate(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "json", path],
        capture_output=True, text=True, check=True).stdout
    num, den = json.loads(out)["streams"][0]["r_frame_rate"].split("/")
    return float(num) / float(den)


def still_frames(path):
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={W}:{H}:flags=area,format=gray", "-f", "rawvideo", "-"],
        capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)
    diff = np.abs(np.diff(frames, axis=0))
    return (diff.mean(axis=(1, 2)) < 0.35) & ((diff > 6).mean(axis=(1, 2)) < 0.001)


def runs(still, fps):
    found, i = [], 0
    while i < len(still):
        if not still[i]:
            i += 1
            continue
        j = i
        while j < len(still) and still[j]:
            j += 1
        found.append(((i + 1) / fps, (j + 1) / fps))
        i = j
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--warn", type=float, default=0.8)
    ap.add_argument("--max", type=float, default=1.5)
    ap.add_argument("--hold", action="append", default=[], metavar="START-END")
    ap.add_argument("--hook", action="store_true")
    a = ap.parse_args()

    fps = frame_rate(a.video)
    still = still_frames(a.video)
    holds = [tuple(map(float, h.split("-"))) for h in a.hold]
    on_purpose = lambda r: any(r[0] >= s - 1 / fps and r[1] <= e + 1 / fps for s, e in holds)
    failures = 0

    print(f"{a.video}: {len(still) + 1} frames at {fps:g} fps, {still.mean():.0%} still")
    for start, end in runs(still, fps):
        length = end - start
        if length <= a.warn:
            continue
        if on_purpose((start, end)):
            label = "hold"
        elif length > a.max:
            label, failures = "FAIL", failures + 1
        else:
            label = "warn"
        print(f"  {label:4}  {start:6.2f}s to {end:6.2f}s  ({length:.2f}s with no movement)")

    if a.hook:
        moving = np.flatnonzero(~still)
        first = (moving[0] + 1) / fps if len(moving) else float("inf")
        if first > 2.5:
            failures += 1
            when = f"first visible change at {first:.2f}s" if len(moving) else "nothing ever moves"
            print(f"  FAIL  hook: {when} (limit 2.5s)")
        elif first > 1:
            print(f"  warn  hook: first visible change at {first:.2f}s (aim for under 1s)")

    print("PASS" if not failures else f"FAILED: {failures} problem(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
