# ashk1m-cu plugins: color in video

Two Claude plugins for studying color in video. They were built for the project *Color Over the Years*, which compares the colors in music videos with the colors we associate with artists and albums.

- **color-map** measures any set of videos once, then builds one offline page where you can draw their colors five ways, move the color borders, leave out skin tones, group the videos and test one group against another.
- **color-association-test** tests a color association ("BLACKPINK and pink") against a set of videos and a comparison set, with an optional prediction written first.

## Install

**Claude Code**

```
/plugin marketplace add ashk1m-cu/skills
/plugin install color-map@ashk1m-cu-plugins
/plugin install color-association-test@ashk1m-cu-plugins
```

**Cowork**

Customize, Plugins, Add marketplace, then enter `ashk1m-cu/skills`.

Then describe what you want in plain words, for example "use color-map on these three YouTube links, grouped by album", and Claude runs the plugin. Everything runs on your computer.

---

## color-map

Give it YouTube links, search words or video files (a music video, an ad, a trailer; each up to five minutes). It measures each video once and saves the numbers. Then it builds `explorer.html`, one file that works offline. The page recalculates everything in your browser, so you can change the rules and watch the result move. Colors are shown as they are, by hue, saturation and brightness. Nothing is sorted into warm or cool unless you define a range that way.

**Two steps, so you can add videos later without measuring the old ones again:**

1. `add` measures each video and saves its numbers. Label a batch with `--group` (an album, a year range, "before" and "after") and, if you like, `--year`.
2. `build` reads every saved video and writes the page.

**What you can do on the page:**

- Group the videos by label, by year, or one video each.
- Draw each group as **Dots, Each video, Rings, Quilt or Barcode**.
- Read each second as **Weighted, Dominant, Chromatic or Main hue**.
- Highlight one color and dim the rest.
- Move the borders of each named color (red, orange, yellow, green, cyan, blue, purple, pink) in degrees on the color wheel.
- Leave out skin tones (a rough filter that also removes other muted oranges), and set what counts as colored with sliders for the lowest saturation and the darkest and lightest brightness.
- See each color's share of the image per group, plus brightness, saturation and colored share.
- Compare two groups with a shuffle test written in plain words. With few videos it counts every possible split; otherwise it uses 3,000 seeded shuffles. It also shows the result without the group's highest video, because one video often carries a result.
- Hover for the time and color of any moment, click to open the video at that second, and download the numbers as CSV.

**The measure** is written down before any result and recorded on the page: one frame per second, shrunk to 160 by 90 pixels, black bars cropped. A pixel counts as colored if its lightness is 15% to 90% and its saturation is at least 25% (you can change both on the page). Hues are counted in 1-degree bins. The full rules are in `skills/color-map/SKILL.md`.

### What you need to supply

You bring the videos and the software. The plugin includes none of these, and no keys or accounts are needed.

- **YouTube links, search words or video files.** A search uses the first match, so the plugin tells you which video it matched; check that it is the one you meant. A link or search is downloaded temporarily at 360p or lower, measured, and deleted.
- **Python 3** with `numpy` and `Pillow`: `pip install numpy pillow`.
- **FFmpeg** (includes `ffprobe`), from https://ffmpeg.org/download.html or a package manager such as Homebrew.
- **yt-dlp**, from https://github.com/yt-dlp/yt-dlp, only if you use links or search words (local files need no download). YouTube changes often, so keep it up to date. Some videos also need a JavaScript runtime such as Node installed.

Not sure what you have? Run `python3 <the plugin's folder>/skills/color-map/scripts/colormap.py check`. It prints `ok` or `MISSING` for each item, with the command that installs it. When Claude runs the skill it shows you that list and asks before installing anything.

### Run it by hand

```
python3 plugins/color-map/skills/color-map/scripts/colormap.py add "<link | search words | file>" [more ...] --group "Name" [--year 2019]
python3 plugins/color-map/skills/color-map/scripts/colormap.py list
python3 plugins/color-map/skills/color-map/scripts/colormap.py build
```

`set VIDEO_ID --group "New" --year 2020` relabels a video without measuring it again. `add --redo` measures it again. Files go in `colormap_data/` unless you give `--dir`.

### What it makes

In `colormap_data/`: `explorer.html` (the page), and one `videos/<id>.json` for each measured video. The page adds a CSV download of its tables. The downloaded video itself is deleted after measuring. The older `dotmap.py` still makes a single fixed dot map of one video (`dotmap.html`, JSON and CSV); use `colormap.py` when numbers need to match other videos.

### What it cannot do

- It measures videos up to five minutes (`--max-seconds` raises the limit, and it takes longer).
- It has **no baseline of its own**. It reports shares, not whether a share is high. To say high or low, add a comparison group of your own videos and compare.
- One video is one video. Its colors say nothing about what is typical of an artist or genre; that needs many videos measured the same way.
- It works from low-resolution YouTube video, one frame per second. Compression and fades are part of what is measured.
- Where one named color ends and the next begins (for example blue and purple) is a choice, not a fact. Move a border and check whether your conclusion survives.
- A small p-value describes the videos you chose; it does not say why. With three or four videos per group the test has little power.
- It does not work on private or age-restricted videos, or where YouTube blocks the download.

### License

MIT. See [LICENSE](LICENSE). The plugin only calls FFmpeg, yt-dlp, NumPy and Pillow; each has its own license, and you install them yourself.

---

## color-association-test

Tests whether a set of videos uses an associated color more than a comparison set does, and whether the gap is bigger than chance.

**You bring:** the color association and where it comes from (the artist's statement, branding, artwork, fan culture, or your own reading); a hue in degrees; **your prediction, written first** (optional but encouraged: it is saved with the time before measuring, and a run without one is stamped exploratory); a text file of the group's videos; a text file of baseline videos (more of them than the group). Each line is a YouTube link or a path to a video file.

**You need:** Python 3 with `numpy` (`pip install numpy`) and **FFmpeg**. Add **yt-dlp** only if your lists contain links; local files need no download. No keys or accounts. To see what you have, run `python3 plugins/color-association-test/skills/color-association-test/scripts/claimtest.py --check`.

**It makes:** `claimtest.html` (one chart: the ratio, the band that chance alone can reach, the checks, each video), `results.json`, `results.csv`, `prediction.txt`, `settings.txt`.

**Run it by hand:**

```
python3 plugins/color-association-test/skills/color-association-test/scripts/claimtest.py --association "BLACKPINK and pink" --hue 330 \
  [--prediction "At least twice the baseline's share of pink."] --videos group.txt --baseline baseline.txt
```

**What it cannot do:** it counts color, not meaning; skin tones are not removed; the hue window and the baseline are your choices and change the answer; with two or three videos it gives a rank, not proof; trying many claims on the same data makes some pass by luck. It does not judge your prediction.

**Checked on:** 16 BLACKPINK videos against 41 chart videos (ratio 3.2×, p = 0.0001, 10,000 draws), and an association that should fail (the same group tested for green: 0.4×, p = 0.83). Re-run on 2026-12-23 with the plugin in this repository.
