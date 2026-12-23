#!/usr/bin/env python3
"""Check that an exported ad has the right technical spec before it is uploaded.

    python tools/spec.py ad.mp4 --size 1080x1920 --fps 30 --lufs -16

Always checks: h264, yuv420p, bt709 color, even dimensions, AAC 48 kHz stereo, audio as long
as the picture, and true peak under -1 dBTP. Exits with 1 if anything fails."""
import argparse
import json
import re
import subprocess
import sys


def loudness(path):
    log = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    return (float(re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", log)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", log)[-1]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--size", metavar="WxH")
    ap.add_argument("--fps", type=float)
    ap.add_argument("--lufs", type=float)
    a = ap.parse_args()

    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", a.video],
                                     capture_output=True, text=True, check=True).stdout)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    au = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    num, den = v["r_frame_rate"].split("/")
    fps, failed = float(num) / float(den), 0

    def check(ok, name, got):
        nonlocal failed
        failed += not ok
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}: {got}")

    print(a.video)
    check(v["codec_name"] == "h264", "codec", v["codec_name"])
    check(v.get("pix_fmt") == "yuv420p", "pixel format", v.get("pix_fmt"))
    check(v.get("color_space") == "bt709", "color", v.get("color_space", "not tagged"))
    check(v["width"] % 2 == 0 and v["height"] % 2 == 0, "even dimensions", f"{v['width']}x{v['height']}")
    if a.size:
        check(f"{v['width']}x{v['height']}" == a.size.lower(), f"size {a.size}", f"{v['width']}x{v['height']}")
    if a.fps:
        check(abs(fps - a.fps) < 0.01, f"{a.fps:g} fps", f"{fps:g}")
    if au is None:
        check(False, "audio", "missing")
    else:
        check(au["codec_name"] == "aac" and au.get("sample_rate") == "48000" and au.get("channels") == 2,
              "audio format", f"{au['codec_name']} {au.get('sample_rate')} Hz, {au.get('channels')} ch")
        gap = float(au.get("duration", 0)) - float(v.get("duration", 0))
        check(abs(gap) <= 1.5 / fps + 0.05, "audio length vs picture", f"{gap:+.3f}s")
        integrated, peak = loudness(a.video)
        if a.lufs is not None:
            check(abs(integrated - a.lufs) <= 1, f"loudness {a.lufs:g} LUFS", f"{integrated:.1f}")
        check(peak <= -1, "true peak", f"{peak:.1f} dBTP")
    print("PASS" if not failed else f"FAILED: {failed} check(s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
