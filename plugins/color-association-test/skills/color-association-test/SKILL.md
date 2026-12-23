---
name: color-association-test
description: Test a color association against evidence. Use when someone links an artist, brand, film, album or era to a color ("BLACKPINK and pink", "this director loves teal") and wants to know whether their videos really use that color more than other videos do, and whether that gap could be chance. Takes a color association, a hue, a set of videos and a comparison set; makes one chart with a chance band, plus checks. Not for describing one video's colors (use color-map for that).
---

# Color association test

Takes a color association, a set of videos that the association is about, and a baseline set of other videos. It measures how much of each video's frame is in the chosen hue, compares the group with the baseline, and says whether the gap is bigger than chance can make. The result is one chart plus the numbers behind it.

The tool encourages one habit: **write the prediction before any video is measured.** The prediction is optional. If the user gives one, it is saved with the time before measuring. If not, the chart is stamped *exploratory*, and you should say so.

## What to ask the user for, in this order

1. **The color association, in words** ("Olivia Rodrigo's Sour and purple") and **where it comes from**: the artist's own statement, official branding, album artwork, fan culture or press, or "my own interpretation", with a link or citation when there is one. Do not invent a source.
2. **The hue, in degrees** (red 0, yellow 60, green 120, cyan 180, blue 240, magenta 300). If the user names a color, propose a degree and say that where one color ends and the next begins is their choice. The window is ±25° unless they change it. Never pick the hue after looking at results.
3. **The prediction (optional).** Ask once: "What result do you expect, and what would count as a miss?" Write it down exactly as they say it and never write it for them. If they would rather not, run without `--prediction`; the result is then marked exploratory.
4. **The group**: a text file of links or file paths, one per line, for the videos the association is about.
5. **The baseline**: a text file of other videos that the association is *compared with*. It must have more videos than the group. Help the user choose one that makes sense (same years, same kind of video, the artist's own videos removed) and write down why. A baseline is a choice; say so.

## How to run

```
python3 "<this skill's folder>/scripts/claimtest.py" --association "<association>" --hue <degrees> \
   [--prediction "<their words>"] --association-source "<source>" \
   --videos group.txt --baseline baseline.txt --out claimtest_out
```

**First run: check the setup before anything else.** Run:

```
python3 "<this skill's folder>/scripts/claimtest.py" --check
```

It prints `ok` or `MISSING` for `ffmpeg` (with `ffprobe`), `yt-dlp` (needed only if the lists contain links) and `numpy`, with the command that installs each missing one. Show the user the list. If something is missing, say what each command does and **ask before running it**. Do not download or install anything without a yes. Run `--check` again after installing. Local video files need no download. `<this skill's folder>` is the folder this `SKILL.md` is in.

Links are downloaded at 480p or lower, video only, and deleted after measuring. Ask before downloading more than a handful of videos, and say about how many megabytes it is.

## What it makes

In the output folder: `prediction.txt` (with the time it was written, before measuring), `claimtest.html` (the chart: a dot for the ratio, a gray band for what chance alone can reach, the checks, each video), `results.json`, `results.csv`, `settings.txt` (every rule used), and a `cache/` of per-video measurements so a rerun is fast.

## How to read the chart to the user

- The vertical line is "same as the baseline" (1×). The gray bar runs from 1× to the *chance ceiling*: the ratio that random groups of the same size, drawn from the baseline, stay under 95% of the time.
- **Filled dot beyond the bar**: the gap is bigger than chance explains (p ≤ 0.05). **Hollow dot inside the bar**: not distinguishable from chance. A hollow dot is a result, not a failure of the tool.
- **Robust** means p ≤ 0.05 in at least 80% of the 9 settings (window 15/25/35° × saturation floor 0.15/0.25/0.40) *and* after dropping each group video in turn. A result can be beyond chance and still not robust, for instance when one video carries it. Say which.
- If there is a prediction, print it beside the result and let *them* say whether it held. Do not judge it for them. If there is none, say the result is exploratory.

## What to say about limits

- Pixels are not meaning. This counts color, not what it feels like or whether viewers notice it.
- Skin tones are not removed. A warm color (orange, yellow) can be inflated by faces.
- With only two or three videos there is little to test; read it as a rank against the baseline, not as proof. The script needs more baseline videos than group videos.
- The hue window is a choice. Show the settings table so the user sees how much the answer moves.
- If the user tries several associations on the same data, some will pass by luck. Say how many associations were tried, and that a stricter line is 0.05 divided by that number.
- Never say the color "caused" anything or "belongs to" the artist. The result is a comparison of share of frame.

## Quick check

Test an association that should fail first if something looks wrong. A group tested against its own baseline for a hue it does not use (for instance a pink-themed group tested for green) should land near 1× or below, with p well above 0.05.
