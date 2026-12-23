---
name: ad-video-qa
description: Check a video ad before it goes live. Finds moments where nothing moves, slow hooks, cuts that miss the beat and wrong export settings. Use when someone asks to review, check or fix a video ad, or before uploading one.
---

# Check a video ad

1. **Attention.** Run `python tools/attention.py <ad> --hook`. If the ad has an end card that is still on purpose, declare it with `--hold START-END`.
   - `FAIL` on a range: change something there. Add a cut, a text change, a zoom or b-roll.
   - `FAIL` on the hook: something has to move or change in the first second.
   - `warn`: look at the frames before you change anything. A slow camera move can look still to the tool.
2. **Music.** If the ad has music and cuts, run `python tools/beats.py <track> --json beats.json` and move each cut to the nearest beat. If the grid error is over 20 ms, ask the user to confirm the tempo.
3. **Export.** Run `python tools/spec.py <ad> --size 1080x1920 --fps 30`. Fix the export settings, not the check.
4. Run the failed tools again until they pass, up to three rounds. Then show the user what you changed and what is still open.

Work on a copy. Never overwrite the original file. Do not say an ad will perform well: these tools check the video, not the results.
