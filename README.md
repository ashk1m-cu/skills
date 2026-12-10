# color-dot-map

A Claude plugin that turns one YouTube video into a color dot map. Give it a link or search words for a video of five minutes or less (a music video, an ad, a trailer). It measures the video and makes a page where each second is one dot, colored by the biggest real color on screen in that second. Hover a dot to see its time and its hue, saturation and brightness; click it to open that moment on YouTube. It also writes the per-second numbers as JSON and CSV. Colors are shown as they are, and nothing is sorted into warm or cool.

## Install

**Claude Code**

```
/plugin marketplace add ashk1m-cu/color-dot-map-marketplace
/plugin install color-dot-map@ashk1m-cu-plugins
```

**Cowork**

Customize, Plugins, Add marketplace, then enter `ashk1m-cu/color-dot-map-marketplace`.

## What you need to supply

You bring the video and the software. The plugin includes none of these, and no keys or accounts are needed.

- **A YouTube link or search words.** A search uses the first match, so the plugin tells you which video it matched; check it is the one you meant.
- **Python 3** with `numpy` and `Pillow`: `pip install numpy pillow`.
- **FFmpeg** (includes `ffprobe`), from https://ffmpeg.org/download.html or a package manager such as Homebrew.
- **yt-dlp**, from https://github.com/yt-dlp/yt-dlp. YouTube changes often, so keep it up to date. Some videos also need a JavaScript runtime such as Node installed.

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
