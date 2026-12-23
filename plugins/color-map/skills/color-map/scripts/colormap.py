#!/usr/bin/env python3
"""Color explorer: measure any set of videos once, then build one page where the colors can be drawn, read, grouped and tested.

    python3 colormap.py check
    python3 colormap.py add "<YouTube link | search words | local file>" [more ...] [--group NAME] [--year YYYY] [--dir colormap_data]
    python3 colormap.py set VIDEO_ID [--group NAME] [--year YYYY] [--dir colormap_data]      (relabel without measuring again)
    python3 colormap.py list [--dir colormap_data]
    python3 colormap.py build [--dir colormap_data]        -> colormap_data/explorer.html (one file, works offline)

Step 1 (add) measures each video once and saves colormap_data/videos/<id>.json. Step 2 (build) reads every saved video and writes the page.
Add more videos any time and build again; nothing already measured is measured twice.

The measure (the same one the "Color Over the Years" site uses; every rule is written here before any result):
  * 1 frame per second, shrunk to 160x90. Black bars at the frame edge (letterbox, pillarbox) are cropped: a row or column is a bar
    if its brightest value is under 20/255 in at least 95% of frames, counted from the edge inward.
  * A pixel is COLORED if its HSL lightness is 15-90% and its HSL saturation is at least 15%. Its hue goes in a 1-degree bin.
    Colored pixels are kept in three saturation bands: 15-25%, 25-40%, 40% and up. The page lets you choose a floor of 15, 25 or 40%.
    The default floor is 25%.
  * Skin-range pixels (hue 15-45, HSV saturation 0.15-0.65, HSV value 0.25 or more) are also counted separately, so the page can
    leave them out. The denominator is always all pixels of the cropped frame.
  * Per second: a 3-color palette (median cut, with each color's share of the frame); the main hue (the most common 5-degree hue bin
    among pixels with HSL saturation 25%+ and lightness 15-90%, or none if under 2% of the frame is colored); and the mean lightness.
    The main hue agrees with the site's within 10 degrees about 95% of the time on four checked videos; it is not identical,
    because the site's per-second dots came from an earlier pipeline.
  * Nothing says warm or cool. A named hue range is a choice, and the page lets you change where each one starts and ends.
  * The video file is deleted after measuring (it is copyrighted).
"""
import argparse, glob, json, os, re, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dotmap as dm  # setup checks and the downloader are shared with the one-video dot map
np, Image = dm.np, dm.Image
W, H, K = 160, 90, 3
SKIN = dict(h0=15, h1=45, s0=0.15, s1=0.65, v0=0.25)


def frames(path):
    return dm.read_frames(path, 1)


def hsl(fr):
    x = fr.astype(np.float32) / 255
    mx, mn = x.max(-1), x.min(-1)
    d = mx - mn
    l = (mx + mn) / 2
    s = np.where(d == 0, 0, d / np.maximum(1 - np.abs(2 * l - 1), 1e-6))
    sv = np.where(mx == 0, 0, d / np.maximum(mx, 1e-6))
    r, g, b = x[..., 0], x[..., 1], x[..., 2]
    with np.errstate(divide="ignore", invalid="ignore"):
        h = np.where(d == 0, 0, np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4))) * 60
    return h, s, l, sv, mx


def run_len(flags):
    n = 0
    for v in flags:
        if v:
            n += 1
        else:
            break
    return n


def palette(frame):
    im = Image.fromarray(frame).quantize(colors=K, method=Image.Quantize.MEDIANCUT)
    pal = im.getpalette()[: K * 3]
    out = sorted(((n, tuple(pal[i * 3:i * 3 + 3])) for n, i in im.getcolors()), reverse=True)
    return [["%02x%02x%02x" % c, int(round(100 * n / (W * H)))] for n, c in out]


def hex_hsl(h):
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    mx, mn = max(r, g, b), min(r, g, b)
    d, l = mx - mn, (mx + mn) / 2
    s = 0 if d == 0 else d / max(1 - abs(2 * l - 1), 1e-6)
    if d == 0:
        hue = 0
    elif mx == r:
        hue = (((g - b) / d) % 6) * 60
    elif mx == g:
        hue = ((b - r) / d + 2) * 60
    else:
        hue = ((r - g) / d + 4) * 60
    return hue, s, l


def measure(path):
    fr = frames(path)
    if len(fr) == 0:
        sys.exit("No frames could be read from that video.")
    mxx = fr.max(3)
    rowbar = (mxx.max(2) < 20).mean(0) >= .95
    colbar = (mxx.max(1) < 20).mean(0) >= .95
    t, b, l, r = run_len(rowbar), run_len(rowbar[::-1]), run_len(colbar), run_len(colbar[::-1])
    cr = fr[:, t:H - b, l:W - r]
    h, s, L, sv, v = hsl(cr)
    n = cr.shape[0] * cr.shape[1] * cr.shape[2]
    base = (s >= .15) & (L >= .15) & (L <= .90)
    band = np.where(s >= .40, 2, np.where(s >= .25, 1, 0))
    skin = (h >= SKIN["h0"]) & (h <= SKIN["h1"]) & (sv >= SKIN["s0"]) & (sv <= SKIN["s1"]) & (v >= SKIN["v0"])
    bins = np.clip(h.astype(int), 0, 359)
    bands, noskin = [], []
    for k in range(3):
        m = base & (band == k)
        bands.append([int(round(x * 1e6)) for x in np.bincount(bins[m], minlength=360) / n])
        noskin.append([int(round(x * 1e6)) for x in np.bincount(bins[m & ~skin], minlength=360) / n])
    # joint histogram for the page's sliders: hue (1 degree) x saturation (5% bins) x lightness (5% bins), colored candidates only
    # (HSL saturation 5% or more). Stored sparse: key = hue*400 + sat_bin*20 + light_bin; k/c = key and pixel count; sk/sc = the same for the skin-range pixels only.
    sb, lb = np.clip((s * 20).astype(int), 0, 19), np.clip((L * 20).astype(int), 0, 19)
    sel = sb >= 1
    key = (bins * 400 + sb * 20 + lb)
    cnt, skc = np.bincount(key[sel], minlength=144000), np.bincount(key[sel & skin], minlength=144000)
    nz = np.nonzero(cnt)[0]
    kz = np.nonzero(skc)[0]
    hist = dict(k=nz.tolist(), c=cnt[nz].tolist(), sk=kz.tolist(), sc=skc[kz].tolist(), n=int(n))
    pal, dots = [], []
    for i, f in enumerate(fr):
        p = palette(f)
        pal.append(p)
        fh, fs, fl, _, _ = hsl(f)
        m = (fs >= .25) & (fl >= .15) & (fl <= .90)
        hue = -1
        if m.mean() >= .02:  # the main hue is the most common 5-degree hue bin among colored pixels, if at least 2% of the frame is colored
            hue = int(np.bincount(np.clip(fh[m].astype(int), 0, 359) // 5, minlength=72).argmax() * 5 + 2)
        dots.append([hue, int(round(float(fl.mean()) * 100))])
    colored = base & (s >= .25)
    _, _, Lall, svall, _ = hsl(fr)
    return dict(secs=int(fr.shape[0]), bars=[int(t), int(b), int(l), int(r)], bands=bands, noskin=noskin, hist=hist, pal=pal, dots=dots,
                mean=dict(lightness=round(float(Lall.mean()) * 100, 1), saturation=round(float(svall.mean()) * 100, 1),
                          colored=round(float(colored.sum()) / n * 100, 2)))


def vdir(a):
    return os.path.join(a.dir, "videos")


def cmd_add(a):
    dm.require(any(not os.path.exists(s) for s in a.sources), dm.PKGS)
    os.makedirs(vdir(a), exist_ok=True)
    skipped = []
    for src in a.sources:
        looks_like_file = src.startswith(("/", "~", "./", "../")) or os.path.splitext(src)[1].lower() in (".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v")
        if looks_like_file and not os.path.exists(src):
            skipped.append((src, "No such file. Check the path (if you meant a search, leave out the file ending)."))
            print(f"Skipped {src!r}: no such file.", flush=True)
            continue
        work = tempfile.mkdtemp(prefix="colormap_")
        try:
            try:
                path, info = dm.fetch(src, work, a.max_seconds)
            except SystemExit as e:  # one bad source (too long, not found) must not stop the others
                skipped.append((src, str(e.code)))
                print(f"Skipped {src!r}: {e.code}", flush=True)
                continue
            if os.path.exists(src):
                info["title"] = os.path.splitext(info["title"])[0]
            out = os.path.join(vdir(a), info["id"] + ".json")
            if os.path.exists(out) and not a.redo:
                print(f"Already measured: {info['title']!r} ({info['id']}). Use --redo to measure again; use `set` to change its group or year.")
                continue
            print(f"Measuring {info['title']!r} ...", flush=True)
            m = measure(path)
            year = a.year or (int(info["upload_date"][:4]) if info.get("upload_date") else None)
            rec = dict(id=info["id"], title=info["title"], url=info.get("url", ""), uploader=info.get("uploader", ""), upload_date=info.get("upload_date", ""),
                       year=year, group=a.group or "All videos", **m)
            json.dump(rec, open(out, "w"), separators=(",", ":"))
            print(f"  saved {out} ({m['secs']} s, group {rec['group']!r}, year {year})")
        finally:
            shutil.rmtree(work, ignore_errors=True)
    if skipped:
        print(f"\n{len(skipped)} skipped:" + "".join(f"\n  - {s}: {why}" for s, why in skipped))
    if len(skipped) == len(a.sources):
        print("Nothing was added.")
        return
    print("Next: python3 colormap.py build" + ("" if a.dir == "colormap_data" else f" --dir {a.dir}"))


def load(a):
    vs = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(vdir(a), "*.json")))]
    if not vs:
        sys.exit(f"No measured videos in {vdir(a)}. Run `add` first.")
    return vs


def cmd_set(a):
    p = os.path.join(vdir(a), a.id + ".json")
    if not os.path.exists(p):
        sys.exit(f"No saved video with id {a.id}. `list` shows the ids.")
    r = json.load(open(p))
    if a.group:
        r["group"] = a.group
    if a.year:
        r["year"] = a.year
    json.dump(r, open(p, "w"), separators=(",", ":"))
    print(f"{r['id']}: group {r['group']!r}, year {r['year']}")


def cmd_list(a):
    for r in load(a):
        print(f"{r['id']:<14} {str(r['year']):<5} {r['group']:<24} {r['secs']:>4} s  {r['title'][:60]}")


def cmd_build(a):
    vs = load(a)
    old = [r["id"] for r in vs if "hist" not in r]
    if old:
        print(f"Note: {len(old)} video(s) were measured before the saturation and lightness sliders existed ({', '.join(old[:5])}{'...' if len(old) > 5 else ''}).\n"
              "The page will offer the three fixed saturation floors (15, 25, 40%) until every video is measured again with `add --redo`.")
    tpl = open(os.path.join(HERE, "explorer_template.html"), encoding="utf-8").read()
    data = json.dumps(vs, separators=(",", ":")).replace("</", "<\\/")
    out = os.path.join(a.dir, "explorer.html")
    open(out, "w", encoding="utf-8").write(tpl.replace("/*DATA*/[]", data))
    print(f"{len(vs)} videos -> {out} ({os.path.getsize(out) / 1e6:.2f} MB). Open it in a browser.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.set_defaults(f=lambda a: dm.print_check(True, dm.PKGS))
    for name, fn in (("add", cmd_add), ("set", cmd_set), ("list", cmd_list), ("build", cmd_build)):
        p = sub.add_parser(name)
        p.add_argument("--dir", default="colormap_data")
        if name == "add":
            p.add_argument("sources", nargs="+")
            p.add_argument("--group")
            p.add_argument("--year", type=int)
            p.add_argument("--max-seconds", type=int, default=300)
            p.add_argument("--redo", action="store_true")
        if name == "set":
            p.add_argument("id")
            p.add_argument("--group")
            p.add_argument("--year", type=int)
        p.set_defaults(f=fn)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
