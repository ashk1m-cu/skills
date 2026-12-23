#!/usr/bin/env python3
"""Color dot map for one video: one dot per second, colored by that second's biggest real color.

    python3 dotmap.py "<YouTube link | search words | local video file>" [--out DIR] [options]

Writes DIR/<id>/dotmap.html (hover any dot for its time and color), dotmap.json, dotmap.csv, settings.txt.
Needs: ffmpeg, yt-dlp (only for links and searches), numpy, Pillow.  Run with --check to see what is missing.

Rules (written before results, every one can be changed with an option):
  * Frames sampled at --fps (default 12), shrunk to 160x90. Per second, the frames are pooled.
  * A pixel counts as "colored" if value >= --min-value (0.10) and saturation >= --min-sat (0.15).
    Black, white and gray pixels are not colored; they never get a hue.
  * The dot color is the biggest color (median cut to 3 colors) of the middle frame of that second. Nothing is dropped:
    black fades show as black dots.
  * Hue is kept as a 72-bin histogram (5 degrees each), so any hue range can be asked about later. Named ranges
    are choices, set with --ranges; the default is: red 345-15, orange 15-45, yellow 45-70, green 70-165,
    cyan 165-200, blue 200-240, purple 240-300, pink 300-345.
  * Nothing says warm or cool. A color is shown as hue, saturation and brightness, as it is.
  * The video file is deleted after measuring unless --keep-video is given.
"""
import argparse, csv, importlib.util, json, os, platform, re, shutil, subprocess, sys, tempfile
try:
    import numpy as np
    from PIL import Image
except ImportError:  # reported by --check or by require() below, with the install command
    np = Image = None

W, H, K = 160, 90, 3
PKGS = [("numpy", "numpy"), ("PIL", "pillow")]


# ---- first-run check: what is installed, what is missing, and the command to fix it ----
def _hints():
    s = platform.system()
    if s == "Darwin":
        return {"ffmpeg": "brew install ffmpeg", "yt-dlp": "brew install yt-dlp"}
    if s == "Windows":
        return {"ffmpeg": "winget install ffmpeg", "yt-dlp": "winget install yt-dlp"}
    return {"ffmpeg": "sudo apt install ffmpeg   (or your package manager)", "yt-dlp": "pipx install yt-dlp   (or: python3 -m pip install yt-dlp)"}


def setup_status(need_ytdlp, pkgs):
    """List of (name, ok, how to install). ffprobe comes with ffmpeg."""
    h, out = _hints(), []
    out.append(("ffmpeg", shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None, h["ffmpeg"]))
    out.append(("yt-dlp" + ("" if need_ytdlp else " (only for links)"), shutil.which("yt-dlp") is not None or not need_ytdlp, h["yt-dlp"]))
    for mod, pipname in pkgs:
        out.append((mod, importlib.util.find_spec(mod) is not None, f"{sys.executable} -m pip install {pipname}"))
    return out


def require(need_ytdlp, pkgs):
    missing = [(n, how) for n, ok, how in setup_status(need_ytdlp, pkgs) if not ok]
    if missing:
        sys.exit("Setup is not finished. Missing:\n" + "\n".join(f"  - {n}: {how}" for n, how in missing)
                 + "\nInstall those, then run the same command again. (Check any time with --check.)")


def print_check(need_ytdlp, pkgs):
    rows = setup_status(need_ytdlp, pkgs)
    for n, ok, how in rows:
        print(("ok       " if ok else "MISSING  ") + n + ("" if ok else "   -> " + how))
    print("\nAll set." if all(ok for _, ok, _ in rows) else "\nInstall what is missing, then run --check again.")
    sys.exit(0 if all(ok for _, ok, _ in rows) else 1)
DEFAULT_RANGES = "red:345-15,orange:15-45,yellow:45-70,green:70-165,cyan:165-200,blue:200-240,purple:240-300,pink:300-345"


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        sys.exit(f"{cmd[0]} failed: {p.stderr.strip()[:400]}")
    return p.stdout


def parse_ranges(s):
    out = []
    for part in s.split(","):
        name, rng = part.split(":")
        lo, hi = (float(x) for x in rng.split("-"))
        out.append((name.strip(), lo % 360, hi % 360))
    return out


def in_range(deg, lo, hi):
    return (lo <= deg < hi) if lo < hi else (deg >= lo or deg < hi)


def fetch(source, work, max_seconds):
    """Returns (video_path, info). A local file is used as is."""
    if os.path.exists(source):
        d = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", source]).strip() or 0)
        if d > max_seconds:
            sys.exit(f"The file is {d:.0f} s long; the limit is {max_seconds} s (change with --max-seconds).")
        return source, {"id": re.sub(r"\W+", "-", os.path.splitext(os.path.basename(source))[0]), "title": os.path.basename(source),
                        "url": "", "duration": d, "uploader": "", "upload_date": ""}
    target = source if re.match(r"https?://", source) else f"ytsearch1:{source}"
    meta = json.loads(run(["yt-dlp", "--no-playlist", "-J", "--skip-download", target]))
    if meta.get("entries"):
        meta = meta["entries"][0]
    info = {"id": meta["id"], "title": meta.get("title", ""), "url": meta.get("webpage_url", ""),
            "duration": meta.get("duration") or 0, "uploader": meta.get("uploader", ""), "upload_date": meta.get("upload_date", "")}
    print(f"Matched: {info['title']!r} by {info['uploader']} ({info['duration']} s) {info['url']}", flush=True)
    if info["duration"] > max_seconds:
        sys.exit(f"That video is {info['duration']} s; the limit is {max_seconds} s (change with --max-seconds). Nothing was downloaded.")
    path = os.path.join(work, info["id"] + ".mp4")
    run(["yt-dlp", "--no-playlist", "-f", "bv*[height<=360]/b[height<=360]/worst", "--merge-output-format", "mp4",
         "-o", path, meta["webpage_url"]])
    return path, info


def read_frames(path, fps):
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-an", "-vf", f"fps={fps},scale={W}:{H}",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    if p.returncode:
        sys.exit("ffmpeg failed: " + p.stderr.decode(errors="replace")[:400])
    a = np.frombuffer(p.stdout, np.uint8)
    return a[: a.size // (W * H * 3) * W * H * 3].reshape(-1, H, W, 3)


def hsv(frame):
    f = frame.astype(np.float32) / 255.0
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    mx, mn = f.max(-1), f.min(-1)
    d = mx - mn
    with np.errstate(divide="ignore", invalid="ignore"):
        s = np.where(mx > 0, d / mx, 0.0)
        h = np.where(d == 0, 0.0, np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4))) * 60.0
    return h, s, mx


def palette(frame):
    im = Image.fromarray(frame).quantize(colors=K, method=Image.Quantize.MEDIANCUT)
    pal = im.getpalette()[: K * 3]
    out = sorted(((n, tuple(pal[i * 3:i * 3 + 3])) for n, i in im.getcolors()), reverse=True)
    return [["#%02x%02x%02x" % c, round(n / (W * H), 3)] for n, c in out]


def measure(frames, fps, min_value, min_sat, ranges):
    per = max(1, int(round(fps)))
    rows = []
    for sec in range(len(frames) // per + (1 if len(frames) % per else 0)):
        chunk = frames[sec * per:(sec + 1) * per]
        hist = np.zeros(72)
        lum = sat_sum = 0.0
        n = valid_n = col_n = 0
        for fr in chunk:
            h, s, v = hsv(fr)
            valid = v >= min_value
            col = valid & (s >= min_sat)
            hist += np.bincount((h[col] // 5).astype(int) % 72, minlength=72)
            lum += float(v.sum()); n += v.size
            sat_sum += float(s[valid].sum()); valid_n += int(valid.sum()); col_n += int(col.sum())
        pal = palette(chunk[len(chunk) // 2])
        row = {"second": sec, "color": pal[0][0], "palette": pal,
               "brightness": round(lum / n, 4), "saturation": round(sat_sum / valid_n, 4) if valid_n else None,
               "colored_share": round(col_n / n, 4), "hue_hist": [int(x) for x in hist]}
        tot = hist.sum()
        for name, lo, hi in ranges:
            row["share_" + name] = round(float(sum(hist[i] for i in range(72) if in_range(i * 5 + 2.5, lo, hi)) / tot), 4) if tot else None
        rows.append(row)
    return rows


def hsv_text(hexc):
    n = int(hexc[1:], 16)
    r, g, b = (n >> 16) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255
    mx, mn = max(r, g, b), min(r, g, b)
    d = mx - mn
    h = 0 if not d else (((g - b) / d) % 6 if mx == r else (b - r) / d + 2 if mx == g else (r - g) / d + 4) * 60 % 360
    s = d / mx if mx else 0
    return ("no clear hue" if s < .05 or mx < .05 else f"hue {round(h)}°") + f" · sat {round(s * 100)}% · bright {round(mx * 100)}%"


PAGE = """<!doctype html><meta charset=utf-8><title>__TITLE__ - color dot map</title>
<style>body{margin:0;background:#111;color:#ddd;font:14px system-ui;display:flex;flex-direction:column;align-items:center;padding:18px}
h1{font-size:16px;font-weight:600;margin:0 0 4px}p{margin:2px 0 12px;color:#999;max-width:720px;text-align:center}
canvas{background:#000;max-width:100%}#tip{position:fixed;pointer-events:none;background:#222;border:1px solid #444;border-radius:6px;padding:6px 8px;display:none;font-size:13px}
.sw{display:inline-block;width:10px;height:10px;border-radius:5px;vertical-align:-1px}</style>
<h1>__TITLE__</h1><p>One dot per second. Each dot is that second's biggest real color, shown as it is (hue, saturation, brightness), not sorted warm or cool. Hover a dot for its time; click to open that moment.</p>
<canvas id=c></canvas><div id=tip></div>
<script>
const D=__DATA__,URL=D.info.url,rows=D.seconds,n=rows.length,SIDE=Math.min(innerWidth-36,innerHeight-150,760),cv=document.getElementById('c');
cv.width=cv.height=SIDE;const x=cv.getContext('2d');
const cols=Math.ceil(Math.sqrt(n*1)),rws=Math.ceil(n/cols),cw=SIDE/cols,ch=SIDE/rws,cs=Math.min(cw,ch);
x.fillStyle='#000';x.fillRect(0,0,SIDE,SIDE);
rows.forEach((r,i)=>{const c=i%cols,q=Math.floor(i/cols);x.beginPath();x.arc(c*cw+cw/2,q*ch+ch/2,cs*.42,0,7);x.fillStyle=r.color;x.fill();});
const mmss=s=>Math.floor(s/60)+':'+String(s%60).padStart(2,'0');
function hsvText(c){const v=parseInt(c.slice(1),16),r=(v>>16)/255,g=((v>>8)&255)/255,b=(v&255)/255,mx=Math.max(r,g,b),mn=Math.min(r,g,b),d=mx-mn;let h=0;if(d){const t=mx===r?((g-b)/d)%6:mx===g?(b-r)/d+2:(r-g)/d+4;h=(t*60+360)%360}const S=mx?d/mx:0;return(S<.05||mx<.05?'no clear hue':'hue '+Math.round(h)+'°')+' · sat '+Math.round(S*100)+'% · bright '+Math.round(mx*100)+'%'}
const at=e=>{const b=cv.getBoundingClientRect(),px=(e.clientX-b.left)*SIDE/b.width,py=(e.clientY-b.top)*SIDE/b.height,k=Math.floor(py/ch)*cols+Math.floor(px/cw);return k>=0&&k<n?k:-1};
const tip=document.getElementById('tip');
cv.onmousemove=e=>{const k=at(e);if(k<0){tip.style.display='none';return}const r=rows[k];tip.innerHTML='<b>'+mmss(r.second)+'</b> (second '+r.second+')<br><span class=sw style="background:'+r.color+'"></span> '+r.color+' · '+hsvText(r.color)+(URL?'<br><span style="color:#999">click to open on YouTube</span>':'');tip.style.display='block';tip.style.left=e.clientX+14+'px';tip.style.top=e.clientY+14+'px';cv.style.cursor=URL?'pointer':''};
cv.onmouseleave=()=>tip.style.display='none';
cv.onclick=e=>{const k=at(e);if(k>=0&&URL)open(URL+(URL.includes('?')?'&':'?')+'t='+rows[k].second,'_blank')};
</script>"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", nargs="?", default="", help="YouTube link, search words, or a local video file")
    ap.add_argument("--check", action="store_true", help="check that ffmpeg, yt-dlp, numpy and Pillow are installed, then stop")
    ap.add_argument("--out", default="dotmap_out")
    ap.add_argument("--fps", type=float, default=12.0)
    ap.add_argument("--min-value", type=float, default=0.10)
    ap.add_argument("--min-sat", type=float, default=0.15)
    ap.add_argument("--ranges", default=DEFAULT_RANGES, help="name:lo-hi,... in degrees; a range may wrap past 360")
    ap.add_argument("--max-seconds", type=int, default=300)
    ap.add_argument("--keep-video", action="store_true")
    a = ap.parse_args()
    if a.check:
        print_check(True, PKGS)
    if not a.source:
        ap.error("give a YouTube link, search words, or a video file (or --check to test your setup)")
    require(not os.path.exists(a.source), PKGS)
    ranges = parse_ranges(a.ranges)
    work = tempfile.mkdtemp(prefix="dotmap_")
    path, info = fetch(a.source, work, a.max_seconds)
    frames = read_frames(path, a.fps)
    if not len(frames):
        sys.exit("No frames could be read from that video.")
    rows = measure(frames, a.fps, a.min_value, a.min_sat, ranges)
    out = os.path.join(a.out, info["id"])
    os.makedirs(out, exist_ok=True)
    settings = {"fps": a.fps, "frame_size": [W, H], "min_value": a.min_value, "min_sat": a.min_sat,
                "ranges_deg": {n: [lo, hi] for n, lo, hi in ranges}, "dot_color": "biggest of a 3-color median cut, middle frame of each second"}
    data = {"info": info, "settings": settings, "seconds": rows}
    json.dump(data, open(os.path.join(out, "dotmap.json"), "w"), separators=(",", ":"))
    names = [n for n, _, _ in ranges]
    with open(os.path.join(out, "dotmap.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["second", "time", "color", "hue_sat_bright", "brightness", "saturation", "colored_share"] + ["share_" + n for n in names])
        for r in rows:
            w.writerow([r["second"], f"{r['second'] // 60}:{r['second'] % 60:02d}", r["color"], hsv_text(r["color"]), r["brightness"],
                        r["saturation"], r["colored_share"]] + [r["share_" + n] for n in names])
    open(os.path.join(out, "settings.txt"), "w").write(
        f"Video: {info['title']} ({info['url'] or 'local file'})\nSeconds measured: {len(rows)}\n" + json.dumps(settings, indent=2) + "\n")
    safe = json.dumps(data).replace("</", "<\\/")
    open(os.path.join(out, "dotmap.html"), "w").write(PAGE.replace("__TITLE__", re.sub(r"[<>&]", "", info["title"])).replace("__DATA__", safe))
    if os.path.dirname(os.path.abspath(path)) == os.path.abspath(work):
        if a.keep_video:
            shutil.move(path, os.path.join(out, os.path.basename(path)))
        shutil.rmtree(work, ignore_errors=True)
    print(f"{len(rows)} dots -> {out}/dotmap.html (also dotmap.json, dotmap.csv, settings.txt)")


if __name__ == "__main__":
    main()
