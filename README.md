# ashk1m-cu plugins: color in video

Three Claude plugins for studying color in video.

- **color-map** turns one video into a color dot map, one dot per second.
- **color-association-test** tests a color association ("BLACKPINK and pink") against a set of videos and a comparison set, with an optional prediction written first.
- **color-in-wiki** tracks Wikipedia pageviews, editing activity and color words around a dated event such as an album release, optionally beside a color association test.

---

## color-map

A Claude plugin that turns one video into a color dot map. Give it a YouTube link or search words for a video of five minutes or less (a music video, an ad, a trailer). It measures the video and makes a page where each second is one dot, colored by the biggest real color on screen in that second. Hover a dot to see its time and its hue, saturation and brightness; click it to open that moment on YouTube. It also writes the per-second numbers as JSON and CSV. Colors are shown as they are, and nothing is sorted into warm or cool.

## Install

**Claude Code**

```
/plugin marketplace add ashk1m-cu/skills
/plugin install color-map@ashk1m-cu-plugins
/plugin install color-association-test@ashk1m-cu-plugins
/plugin install color-in-wiki@ashk1m-cu-plugins
```

**Cowork**

Customize, Plugins, Add marketplace, then enter `ashk1m-cu/skills`.

## What you need to supply

You bring the video and the software. The plugin includes none of these, and no keys or accounts are needed.

- **A YouTube link or search words.** A search uses the first match, so the plugin tells you which video it matched; check it is the one you meant.
- **Python 3** with `numpy` and `Pillow`: `pip install numpy pillow`.
- **FFmpeg** (includes `ffprobe`), from https://ffmpeg.org/download.html or a package manager such as Homebrew.
- **yt-dlp**, from https://github.com/yt-dlp/yt-dlp. YouTube changes often, so keep it up to date. Some videos also need a JavaScript runtime such as Node installed.

Not sure what you have? Run `python3 <the plugin's folder>/skills/color-map/scripts/dotmap.py --check` (color-association-test has the same `--check`). It prints `ok` or `MISSING` for each item, with the command that installs it. When Claude runs the skill it shows you that list and asks before installing anything.

## What it makes

For each video, a folder with `dotmap.html` (the dot map), `dotmap.json` and `dotmap.csv` (per-second color, brightness, saturation and hue shares), and `settings.txt` (every rule used). The downloaded video is deleted after measuring.

## What it cannot do

- It measures videos up to five minutes. A longer limit can be set, but it takes longer.
- It describes the colors of one video. It does not say what is typical of an artist or genre; that needs many videos measured the same way.
- It works from low-resolution YouTube video: twelve frames per second are measured and one dot is shown per second.
- Skin tones are not removed, so a close-up of a face can read as orange.
- Where one named color ends and the next begins (for example blue and purple) is a choice, not a fact. The defaults are in the skill and can be changed.
- It does not work on private or age-restricted videos, or where YouTube blocks the download.

## License

MIT. See [LICENSE](LICENSE). The plugin only calls FFmpeg, yt-dlp, NumPy and Pillow; each has its own license, and you install them yourself.

---

## color-association-test

Tests whether a set of videos uses an associated color more than a comparison set does, and whether the gap is bigger than chance.

**You bring:** the color association and where it comes from (the artist's statement, branding, artwork, fan culture, or your own reading); a hue in degrees; **your prediction, written first** (optional but encouraged: it is saved with the time before measuring, and a run without one is stamped exploratory); a text file of the group's videos; a text file of baseline videos (more of them than the group). Each line is a YouTube link or a path to a video file.

**You need:** Python 3 with `numpy` (`pip install numpy`) and **FFmpeg**. Add **yt-dlp** only if your lists contain links; local files need no download. No keys or accounts.

**It makes:** `claimtest.html` (one chart: the ratio, the band that chance alone can reach, the checks, each video), `results.json`, `results.csv`, `prediction.txt`, `settings.txt`.

**Run it by hand:**

```
python3 plugins/color-association-test/skills/color-association-test/scripts/claimtest.py --association "BLACKPINK and pink" --hue 330 \
  [--prediction "At least twice the baseline's share of pink."] --videos group.txt --baseline baseline.txt
```

**What it cannot do:** it counts color, not meaning; skin tones are not removed; the hue window and the baseline are your choices and change the answer; with two or three videos it gives a rank, not proof; trying many claims on the same data makes some pass by luck. It does not judge your prediction.

**Checked on:** 16 BLACKPINK videos against 41 chart videos (ratio 3.2×, p = 0.0001), and an association that should fail (the same group tested for green: 0.4×, p = 0.83).

---

## color-in-wiki

Shows how much people looked a Wikipedia page up around dated events (a release, a TV appearance, a concert, a news moment), and when edits and color words were added, on one page. It can also run color-association-test on the artist's videos and show that beside the attention.

**You bring:** exact Wikipedia page titles; a CSV of events with `date,name,source,type` (every event needs a source you can open; the tool skips events without one); a period. Optional: the color's own words (`--color-words green,lime`), a color association, a group list and a baseline list.

**You need:** Python 3 and internet access to Wikipedia's public data. No keys or accounts. The optional color test also needs FFmpeg, numpy and, for links, yt-dlp.

**It makes:** `colorattention.html` (timeline of daily pageviews with events marked and hover (or arrow keys) for each day, lift table, spikes with that day's edit summaries, optional edits and color words, optional color test), `results.json`, `lifts.csv`, `settings.txt`.

**Run it by hand:**

```
python3 plugins/color-in-wiki/skills/color-in-wiki/scripts/colorattention.py --pages "Charli XCX" "Brat (album)" \
  --events events.csv --start 2024-01-01 --end 2024-12-31 --color-words green,lime,chartreuse
```

**What it cannot do:** show that anything caused the attention; test significance (it describes one period); remove bots from edit counts; judge what a color word means; read social-media trending history. Unexplained spikes are flagged for you to look up, not explained.
