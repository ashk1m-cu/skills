---
name: color-map
description: Make a color dot map of one video: one dot per second, each colored by that second's biggest real color, as a hover-able HTML page plus a data file (JSON and CSV). Use when someone gives a YouTube link or search words and wants to see a video's colors second by second, or says "dot map", "color map" or "what colors does this video use". Works on any video up to five minutes (music video, ad, trailer), not only one artist's.
---

# Color dot map

Reads one YouTube link or search, and makes a page where every second of the video is one dot, colored by what is on screen in that second. The colors are shown as they are: hue, saturation and brightness. Nothing is sorted into warm or cool.

## What it reads

- One YouTube link, or search words (the first match is used), for a video of **five minutes or less**.
- Say which video it matched before doing anything else. A search can match the wrong video (a cover, a lyric video, a different cut), so tell the user the title, channel and length and let them correct it.
- If the video is longer than the limit, nothing is downloaded. The user can raise the limit with `--max-seconds`, and should know it takes longer.

## What it makes

In `dotmap_out/<video id>/` (or the folder given with `--out`):

| File | What it is |
|---|---|
| `dotmap.html` | The dot map. Hover a dot for its time and color (hex, hue, saturation, brightness); click to open that moment on YouTube. |
| `dotmap.json` | Per second: dot color, 3-color palette with shares, brightness, saturation, share of colored pixels, a 72-bin hue histogram (5° each), and the share in each named hue range. Also the settings and video info. |
| `dotmap.csv` | The same per-second numbers as a table. |
| `settings.txt` | Every rule used, so the result can be reproduced. |

The video file is deleted after measuring (it is copyrighted). `--keep-video` keeps it.

## How to run it

```
python3 "<this skill's folder>/scripts/dotmap.py" "<link or search words>" --out dotmap_out
```

**First run: check the setup before anything else.** Run:

```
python3 "<this skill's folder>/scripts/dotmap.py" --check
```

It prints `ok` or `MISSING` for `ffmpeg` (with `ffprobe`), `yt-dlp`, `numpy` and `Pillow`, with the command that installs each missing one. Show the user the list. If something is missing, say what each install command does and **ask before running it**; the person may use a different Python environment or package manager. Do not download or install anything without a yes. Run `--check` again after installing. A local video file needs no `yt-dlp`. `<this skill's folder>` is the folder this `SKILL.md` is in. Open `dotmap.html` in a browser when it finishes.

## The rules, and how to change them

These are defaults, written before looking at any results. The user can change any of them, and the output records what was used.

| Rule | Default | Option |
|---|---|---|
| Frames sampled per second, shrunk to 160×90 | 12 | `--fps` |
| A pixel is "colored" if brightness (value) is at least | 0.10 | `--min-value` |
| ...and saturation is at least | 0.15 | `--min-sat` |
| Longest video | 300 s | `--max-seconds` |
| Named hue ranges, in degrees | red 345–15, orange 15–45, yellow 45–70, green 70–165, cyan 165–200, blue 200–240, purple 240–300, pink 300–345 | `--ranges "name:lo-hi,..."` |

- **The dot color** is the biggest of a 3-color median cut, from the middle frame of each second. A black fade shows as a black dot; nothing is dropped.
- **Black, white and gray pixels** never get a hue. A second with no colored pixels reads "no clear hue".
- **The hue ranges are choices, not facts.** Where blue ends and purple begins moves results (a cover at 246° is blue under a 260° border and purple under 240–300°). Say this when you report share-by-range, and let the user change `--ranges`.
- **Skin tones** are not removed here. They sit in the orange range and can make a close-up read warmer than the set.

## What to say about the result

- Describe, don't judge. Read the strongest patterns off the CSV (the longest run of one hue, the darkest stretch, where the palette changes) and give the second for each.
- A dot map of one video is one video. Do not call its colors typical of an artist or genre; that needs a set of videos measured the same way.
- State the limits when you hand it over: the audio and video quality come from YouTube at low resolution, one frame per second is shown while twelve are measured, and the named ranges are the settings above.

## Quick check

Run it on a short clip of known colors first if something looks wrong. A solid orange clip should read about hue 24° and land in the orange range; a solid purple (`#6a1b9a`) clip should read about hue 278° and land in purple.
