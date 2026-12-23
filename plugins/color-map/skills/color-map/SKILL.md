---
name: color-map
description: Measure the colors of one or more videos once, then build a single offline page where you can draw them five ways (dots, each video, rings, quilt, barcode), read each second four ways, highlight a color, move the color borders, leave out skin tones, group the videos, and test one group against another with a shuffle test. Use when someone gives YouTube links, search words or video files and wants to see, customize or test the colors in them, or says "color map", "dot map", "color explorer", "compare the colors of these videos" or "what colors does this video use". Works on any videos up to five minutes (music videos, ads, trailers), not only one artist's, and needs no comparison set.
---

# Color map

Measures videos once and builds one page, `explorer.html`, that recalculates everything in the browser. The same measure runs for every video, so groups can be compared. Colors are shown as they are: hue, saturation and brightness. Nothing is sorted into warm or cool unless the user defines a range that way.

There are two steps, so videos can be added later without measuring the old ones again:

1. `add` measures each video and saves its numbers.
2. `build` reads every saved video and writes the page.

## First run: check the setup

```
python3 "<this skill's folder>/scripts/colormap.py" check
```

It prints `ok` or `MISSING` for `ffmpeg` (with `ffprobe`), `yt-dlp`, `numpy` and `Pillow`, with the command that installs each missing one. Show the user the list. If something is missing, say what each install command does and **ask before running it**; the person may use a different Python environment or package manager. Do not install anything without a yes. Run `check` again afterward. Local video files need no `yt-dlp`. `<this skill's folder>` is the folder this `SKILL.md` is in.

## Step 1: add videos

```
python3 ".../scripts/colormap.py" add "<link | search words | video file>" [more ...] --group "Name" [--year 2019] [--dir colormap_data]
```

- **Say what will be downloaded before running it.** For a link or search, a video is downloaded temporarily (360p or lower), measured, and deleted; the video file is copyrighted. A search can match the wrong video (a cover, a lyric video, a different cut), so give the title, channel and length from the match and let the user correct it. For several links, list them all and ask once.
- **`--group`** is the label the page groups by (an album, a year range, "before" and "after"; whatever the user wants to compare). Give each batch its own group. Without it, videos go in "All videos".
- **`--year`** is optional. Without it, the upload year is used (a link's upload year is not always the release year; say so if it matters). Change a label later, without measuring again, with `set VIDEO_ID --group "New" --year 2020`.
- A video longer than `--max-seconds` (300) is skipped and listed at the end; the other videos in the same command are still measured. The user can raise the limit, and should know it takes longer.
- `list` shows what has been measured.

## Step 2: build the page

```
python3 ".../scripts/colormap.py" build [--dir colormap_data]
```

Writes `colormap_data/explorer.html`, one file that works offline. Open it in a browser. Build again after adding or relabeling videos.

## What the page lets the user do

- **Group** the videos by label, by year, or each video alone.
- **Draw each group as** Dots, Each video, Rings, Quilt or Barcode.
- **Read each second as** Weighted (all three main colors), Dominant (the biggest color), Chromatic (the biggest clearly colored one) or Main hue (hue only). This changes the picture, not the numbers behind the tables.
- **Highlight a color** to dim everything else.
- **Move the color borders.** Every named range (red, orange, yellow, green, cyan, blue, purple, pink) has a start and an end in degrees that the user can edit; the picture, table and tests follow.
- **Leave out skin tones**, and **set what counts as colored with sliders**: the lowest saturation, and the darkest and lightest lightness, in steps of 5%. The defaults are the project's settings (saturation 25% or more, lightness 15% to 90%), with a button to return to them. The tables, the tests, the bars and the CSV follow the sliders. The pictures do not, because they are drawn from each second's three saved colors.
- **See the share** of the image in each color, per group, plus brightness, saturation and colored share.
- **Compare two groups** on a color range, brightness, saturation or colored share, with a shuffle test written in plain words. With few videos it counts every possible split (exact); otherwise it uses 3,000 seeded shuffles. It also shows the result without the group's highest video, because one video often carries a result.
- **See every video on its own** as bars, click to open it, and **download the numbers** as CSV.

Hover a drawing for the time and color (hex, hue, saturation, brightness); click to open the video at that second.

## The measure

Written before any result and recorded on the page. It is the same measure used in the "Color Over the Years" project.

- 1 frame per second, shrunk to 160×90. Black bars at the frame edge are cropped (a row or column is a bar if its brightest value is under 20/255 in at least 95% of frames, from the edge inward).
- A pixel is **colored** if HSL lightness is 15–90% and HSL saturation is at least 15%. Its hue goes in a 1° bin, in three saturation bands (15–25%, 25–40%, 40%+). The page default counts 25% and up.
- **Skin tones** (hue 15–45°, HSV saturation 0.15–0.65, HSV value 0.25+) are also counted separately so the page can leave them out. This is a rough filter: it removes other muted oranges too.
- Per second: a 3-color palette (median cut, with shares), a main hue (most common 5° bin among colored pixels, if at least 2% of the frame is colored), and mean lightness.
- Live in the page, in 5% steps: the saturation floor and the lightness limits, from a saved histogram of hue × saturation × lightness. At the defaults it agrees with the whole-video numbers to within about 0.01% of the image per hue bin (a 5% step cannot land exactly on a pixel at the boundary). Not live: the frame rate and the crop rule; changing them means editing `scripts/colormap.py` and measuring again with `add --redo`.
- Size: the histogram adds about 250 KB per video to the page file (7 videos made a 2.6 MB page). Videos measured before the sliders existed show three fixed saturation floors (15, 25, 40%) until they are measured again with `add --redo`.

Whole-video hue numbers were checked against the project's own saved numbers for two videos and matched exactly (difference 0 of 1,000,000 in every bin; skin-removed numbers within 1). The per-second main hue agrees within 10° about 95% of the time on four checked videos; it is not identical because the project's per-second dots came from an earlier pipeline.

## What to say about the result

- **Describe, don't judge.** Read patterns off the page's tables and name the video or group each comes from. Do not call a color "warm" or "cool" unless the user set a range that way.
- **One video is one video.** Do not call its colors typical of an artist or genre; that needs a set of videos measured the same way.
- **There is no baseline.** The skill reports shares, not whether a share is high. To say high or low, the user adds a comparison group of their own videos, then compares.
- **The ranges are choices.** Where blue ends and purple begins changes results (a cover at 246° is blue under a 260° border and purple under 240–300°). Tell the user to move a border and check that a conclusion survives.
- **The test describes the videos chosen.** A small p means shuffling the labels rarely gives a gap that big. It does not say why. With 3 or 4 videos per group the test has little power, and a result can depend on one video.
- State the limits when you hand it over: YouTube at low resolution, one frame per second, compression and fades are part of what is measured.

## Quick check

Make a short clip of known colors and measure it. A solid orange (`#E8811A`) clip should peak at about 30°, in orange; a solid purple (`#6a1b9a`) clip at about 277°, in purple; a solid gray clip should have no colored pixels. Black bars added around a clip should be cropped (the page records how many rows and columns).

## The older one-video dot map

`scripts/dotmap.py` still makes a single fixed dot map of one video (`dotmap.html`, JSON, CSV) with different defaults (12 frames per second, HSV rules). Use `colormap.py` when numbers need to match other videos or the user wants to customize or compare.
