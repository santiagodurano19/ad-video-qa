# ad-video-qa

Small tools I use with Claude Code to check a video ad before it goes live.

I'm a media buyer. A lot of ads lose people in the first seconds, or in a part where nothing happens on screen. I wanted Claude Code to catch that on its own, fix it, and check again, so I built these.

| Tool | What it answers |
|---|---|
| `attention.py` | Is there a moment where nothing moves? How long does the hook take to show something? |
| `beats.py` | Where are the beats of the music, so the cuts land on them? |
| `spec.py` | Is the file ready to upload? Size, fps, color, audio and loudness |

Everything runs on your computer with ffmpeg and numpy. Nothing is uploaded.

## Use it

```bash
pip install -r requirements.txt      # you also need ffmpeg
python tools/attention.py ad.mp4 --hook
python tools/beats.py track.mp3 --json beats.json
python tools/spec.py ad.mp4 --size 1080x1920 --fps 30
```

A failing ad looks like this:

```
ad.mp4: 120 frames at 30 fps, 100% still
  FAIL    0.03s to   4.00s  (3.97s with no movement)
  FAIL  hook: nothing ever moves (limit 2.5s)
FAILED: 2 problem(s)
```

## With Claude Code

Open this folder in Claude Code and ask it to check an ad. The skill in `.claude/skills/ad-video-qa` tells it which tool to run, how to read the result and what to change. Each tool exits with 1 when it fails, so Claude can fix the edit and run it again until it passes.

## What it doesn't do

It doesn't tell you if an ad will sell. A slow camera move can look still to the tool, so between 0.8 and 1.5 seconds it only warns. The results decide the rest: booked calls and cost per result.

## Tests

```bash
python -m unittest discover tests
```

They create their own clips and music, so there is no client material here.

## Credits

Some of the limits, like the 0.8 seconds of stillness, came from reading [cinetic](https://github.com/Leonxlnx/cinetic) and [product-film-skill](https://github.com/Rieranthony/product-film-skill), both MIT. No code was copied from them.

Built with Claude Code. MIT license.
