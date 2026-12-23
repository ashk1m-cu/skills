#!/usr/bin/env python3
"""Color association test: does a set of videos use an associated color more than a comparison set does, by more than chance?

    python3 claimtest.py --association "BLACKPINK and pink" --hue 330 --prediction "At least 2x the baseline" \
        --videos group.txt --baseline baseline.txt [--out claimtest_out] [options]

group.txt and baseline.txt: one source per line, a local video file path or a YouTube link (a link is downloaded at 480p or lower, video only, and deleted after measuring).
Needs: ffmpeg, numpy; yt-dlp only for links.  Run with --check to see what is missing.

Order of work (this is the point of the tool):
  1. The prediction is optional but encouraged. If given, it is written to prediction.txt with the time BEFORE any video is measured. If not, the result is stamped EXPLORATORY.
  2. Each video is measured the same way: 1 frame per second at 160x90, letterbox bars cropped (a row or column is a bar if its brightest pixel is under 20/255
     in at least 95% of frames, counted in from the edge), a pixel is "colored" if HSL saturation >= --min-sat (0.25) and lightness is 0.15-0.90; hue in 1-degree bins;
     share = colored pixels inside the claimed window (hue +/- --window, default 25 degrees) divided by ALL cropped pixels.
  3. Result: group mean vs baseline mean (ratio, points). Chance test: draw as many videos from the baseline as the group has, 10,000 times; p = (hits + 1) / (draws + 1) for
     'group mean minus baseline mean' at least as large as observed, one-sided. Chance ceiling = 95th percentile of the ratios those random draws give.
  4. Checks: 9 settings (window 15/25/35 degrees x saturation floor 0.15/0.25/0.40), and dropping each group video in turn.
     Robust = p <= 0.05 in at least 80% of settings AND in every drop-one run. (Settings runs use 2,000 draws.)
  5. The tool does not judge your prediction. It prints it next to the result (or says none was written).
Skin tones are NOT removed. Where one color ends and the next begins is your choice: --window and --hue are the claim.
"""
import argparse, datetime, hashlib, html, importlib.util, json, os, platform, shutil, subprocess, sys, tempfile
try:
    import numpy as np
except ImportError:  # reported by --check or by require() below, with the install command
    np = None

W, H = 160, 90
PKGS = [("numpy", "numpy")]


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
SATS = (0.15, 0.25, 0.40)


def sh(cmd):
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode:
        sys.exit(f"{cmd[0]} failed: {p.stderr.decode(errors='replace').strip()[:400]}")
    return p.stdout


def fetch(src, tmp):
    if os.path.exists(src):
        return src, False
    if shutil.which("yt-dlp") is None:
        sys.exit(f"'{src}' is not a file, and yt-dlp is not installed to download it.")
    sh(["yt-dlp", "--no-warnings", "-q", "-f", "bv*[height<=480][ext=mp4]/bv*[height<=480]/b[height<=480]", "--no-audio", "-o", os.path.join(tmp, "v.%(ext)s"), src])
    for f in os.listdir(tmp):
        if f.startswith("v."):
            return os.path.join(tmp, f), True
    sys.exit(f"Could not download {src}")


def hsl(a):
    mx, mn = a.max(-1), a.min(-1)
    d = mx - mn
    l = (mx + mn) / 2
    s = np.where(d == 0, 0, d / np.maximum(1 - np.abs(2 * l - 1), 1e-6))
    with np.errstate(divide="ignore", invalid="ignore"):
        h = np.where(d == 0, 0, np.where(mx == a[..., 0], ((a[..., 1] - a[..., 2]) / d) % 6,
                     np.where(mx == a[..., 1], (a[..., 2] - a[..., 0]) / d + 2, (a[..., 0] - a[..., 1]) / d + 4))) * 60
    return h, s, l


def measure(path, max_seconds):
    raw = sh(["ffmpeg", "-v", "error", "-t", str(max_seconds), "-i", path, "-vf", f"fps=1,scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
    fr = np.frombuffer(raw, np.uint8)
    n = len(fr) // (W * H * 3)
    if n < 3:
        sys.exit(f"{path}: fewer than 3 frames could be read.")
    fr = fr[: n * W * H * 3].reshape(n, H, W, 3)
    mx = fr.max(-1)
    dark_r = ((mx.max(2) < 20).mean(0) >= .95)   # per row, share of frames fully dark
    dark_c = ((mx.max(1) < 20).mean(0) >= .95)
    def edge(v):
        a = 0
        while a < len(v) and v[a]: a += 1
        b = 0
        while b < len(v) - a and v[len(v) - 1 - b]: b += 1
        return a, b
    t, b = edge(dark_r); l, r = edge(dark_c)
    fr = fr[:, t:H - b, l:W - r, :]
    total = fr.shape[0] * fr.shape[1] * fr.shape[2]
    h, s, li = hsl(fr.astype(np.float32) / 255)
    ok_l = (li >= .15) & (li <= .90)
    bins = np.clip(h.astype(int), 0, 359)
    out = {}
    for sat in SATS:
        m = ok_l & (s >= sat)
        out[str(sat)] = (np.bincount(bins[m], minlength=360) / total).tolist()
    return {"seconds": int(n), "crop": [int(t), int(b), int(l), int(r)], "hist": out}


def win(hist, hue, half):
    hh = np.arange(360) + .5
    d = np.abs(hh - hue); d = np.minimum(d, 360 - d)
    return float(np.asarray(hist)[d <= half].sum())


def perm(g, b, D, seed):
    """Returns observed ratio, p, chance ceiling (95th percentile of random-draw ratios)."""
    g, b = np.asarray(g), np.asarray(b)
    n = len(g)
    if len(b) <= n:
        sys.exit(f"Baseline needs more videos than the group (group {n}, baseline {len(b)}).")
    obs = g.mean() - b.mean()
    rng = np.random.default_rng(seed)
    idx = rng.random((D, len(b))).argsort(1)
    drawn = b[idx[:, :n]].mean(1)
    rest = b[idx[:, n:]].mean(1)
    p = (int((drawn - rest >= obs).sum()) + 1) / (D + 1)
    ceil = float(np.percentile(drawn / np.maximum(rest, 1e-12), 95))
    with np.errstate(divide="ignore", invalid="ignore"):
        return float(g.mean() / b.mean()), p, ceil


def lines(path):
    return [x.strip() for x in open(path, encoding="utf-8") if x.strip() and not x.startswith("#")]


def page(R):
    pos = lambda r: (np.log2(max(r, .25)) + 2) / 6 * 100
    ok = R["primary"]["p"] <= .05
    col = f"hsl({R['hue']} 85% 60%)"
    rows = "".join(f"<tr><td>{html.escape(v['source'])}</td><td>{v['share']:.1%}</td></tr>" for v in R["group_videos"])
    sens = "".join(f"<tr><td>±{s['window']}°, saturation ≥ {s['sat']}</td><td>{s['ratio']:.2f}×</td><td>{s['p']:.4f}</td></tr>" for s in R["settings"])
    return f"""<!DOCTYPE html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Color association test: {html.escape(R['claim'])}</title>
<style>body{{margin:0;background:#000;color:#C4C8D3;font:17px/1.6 system-ui,sans-serif;padding:48px 24px}}main{{max-width:720px;margin:auto}}h1{{color:#F2F3F7;font-size:34px;line-height:1.1;margin:0 0 8px}}h2{{color:#F2F3F7;font-size:19px;margin:36px 0 8px}}
.q{{border-left:2px solid {col};padding:2px 0 2px 16px;color:#F2F3F7;margin:20px 0}}.trk{{position:relative;height:30px;margin:26px 0 4px}}.one{{position:absolute;left:33.3%;top:-6px;bottom:-6px;border-left:1px solid #8D93A3}}
.band{{position:absolute;top:13px;height:4px;background:#2A2E39;left:33.3%;width:{pos(R['primary']['ceiling'])-33.3:.1f}%;border-radius:2px}}.dot{{position:absolute;top:5px;width:20px;height:20px;margin-left:-10px;border-radius:50%;border:2px solid {col};background:{col if ok else '#000'};left:{pos(R['primary']['ratio']):.1f}%;{'box-shadow:0 0 18px -2px '+col if ok else ''}}}
.ax{{position:relative;height:16px;font-size:12px;color:#5E6475}}.ax span{{position:absolute;transform:translateX(-50%)}}table{{border-collapse:collapse;width:100%;font-size:15px}}td{{padding:6px 8px;border-bottom:1px solid #22252E}}.m{{color:#8D93A3;font-size:14px}}</style>
<main><h1>{html.escape(R['claim'])}</h1><p class=m>Hue {R['hue']}° (window ±{R['window']}°). {len(R['group_videos'])} videos against a baseline of {R['n_baseline']}.</p>
{('<h2>Your prediction, written before measuring ('+html.escape(R['prediction_time'])+')</h2><p class=q>'+html.escape(R['prediction'])+'</p>') if R['prediction'] else '<p class=q>Exploratory: no prediction was written before measuring. Read this as a description, not a test of something you committed to.</p>'}
<h2>Result</h2><p>The videos use <b style="color:#F2F3F7">{R['primary']['ratio']:.2f}×</b> as much of that color as the baseline ({R['primary']['group_mean']:.1%} vs {R['primary']['base_mean']:.1%} of the frame). Chance alone reaches up to {R['primary']['ceiling']:.1f}× (95th percentile); p = {R['primary']['p']:.4f}.</p>
<div class=trk role=img aria-label="Ratio {R['primary']['ratio']:.2f} times the baseline; chance ceiling {R['primary']['ceiling']:.1f} times"><span class=one></span><span class=band></span><span class=dot></span></div>
<div class=ax>{''.join(f'<span style="left:{pos(v):.1f}%">{v}×</span>' for v in (.25,.5,1,2,4,8,16))}</div>
<p class=m>Line = same as baseline. Gray bar = how far chance alone can reach. A filled dot beyond the bar is beyond chance; a hollow dot inside it is not distinguishable from chance.</p>
<h2>Checks</h2><p>Across {len(R['settings'])} settings the gap is beyond chance in {R['frac_sig']:.0%}. Dropping one video at a time, p ranges {R['loo_min_p']:.3f} to {R['loo_max_p']:.3f}. Robust by the written rule (≥ 80% of settings and every drop-one): <b style="color:#F2F3F7">{'yes' if R['robust'] else 'no'}</b>.</p>
<table><tr><td><b>Setting</b></td><td><b>Ratio</b></td><td><b>p</b></td></tr>{sens}</table>
<h2>Each video</h2><table>{rows}</table>
<h2>Limits</h2><p class=m>Pixels are not meaning. Skin tones are not removed. The window is a choice. This tool does not judge your prediction; read it beside the result.</p></main></html>"""


def main():
    if "--check" in sys.argv:
        print_check(True, PKGS)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--association", "--claim", dest="claim", required=True, help="the color association in words, e.g. 'BLACKPINK and pink'")
    ap.add_argument("--hue", type=float, required=True, help="hue in degrees, 0-360 (red 0, green 120, blue 240)")
    ap.add_argument("--prediction", default="", help="what you expect, written BEFORE measuring (optional; without it the result is stamped exploratory)")
    ap.add_argument("--association-source", "--claim-source", dest="claim_source", default="", help="where the association comes from (the artist's statement, branding, artwork, fan culture, your own reading; a link or citation if there is one)")
    ap.add_argument("--videos", required=True, help="text file: the group, one link or file path per line")
    ap.add_argument("--baseline", required=True, help="text file: the baseline set, one link or file path per line")
    ap.add_argument("--out", default="claimtest_out")
    ap.add_argument("--window", type=float, default=25)
    ap.add_argument("--min-sat", type=float, default=0.25, choices=SATS)
    ap.add_argument("--max-seconds", type=int, default=600)
    ap.add_argument("--draws", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=20261221)
    ap.add_argument("--check", action="store_true", help="check that ffmpeg, yt-dlp and numpy are installed, then stop")
    a = ap.parse_args()
    a.prediction = a.prediction.strip()
    if a.prediction and len(a.prediction) < 10:
        sys.exit("A prediction needs at least 10 characters: what result would you expect, and what would count as a miss? Leave it out to run as exploratory.")
    G, B = lines(a.videos), lines(a.baseline)
    require(any(not os.path.exists(x) for x in G + B), PKGS)
    os.makedirs(os.path.join(a.out, "cache"), exist_ok=True)
    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    open(os.path.join(a.out, "prediction.txt"), "w", encoding="utf-8").write(f"Written {now}, before any video was measured.\nClaim: {a.claim}\nHue: {a.hue} deg, window +/-{a.window}\nSource of the claim: {a.claim_source or '(none given)'}\nPrediction: {a.prediction or 'NONE WRITTEN FIRST. This run is exploratory.'}\n")
    def get(src):
        key = os.path.join(a.out, "cache", hashlib.sha1(src.encode()).hexdigest()[:16] + ".json")
        if os.path.exists(key):
            return json.load(open(key))
        tmp = tempfile.mkdtemp()
        try:
            p, dl = fetch(src, tmp)
            m = measure(p, a.max_seconds)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        m["source"] = src
        json.dump(m, open(key, "w"))
        return m
    print(f"Measuring {len(G)} group + {len(B)} baseline videos...", flush=True)
    GM = [get(s) for s in G]; BM = [get(s) for s in B]
    sat = str(a.min_sat)
    g = [win(m["hist"][sat], a.hue, a.window) for m in GM]; b = [win(m["hist"][sat], a.hue, a.window) for m in BM]
    ratio, p, ceil = perm(g, b, a.draws, a.seed)
    settings = []
    for w in (15, 25, 35):
        for s in SATS:
            gg = [win(m["hist"][str(s)], a.hue, w) for m in GM]; bb = [win(m["hist"][str(s)], a.hue, w) for m in BM]
            r, pp, _ = perm(gg, bb, 2000, a.seed + 1)
            settings.append({"window": w, "sat": s, "ratio": r, "p": pp})
    frac = float(np.mean([s["p"] <= .05 for s in settings]))
    loo = []
    if len(g) > 2:
        for i in range(len(g)):
            loo.append(perm(g[:i] + g[i + 1:], b, 2000, a.seed + 2)[1])
    robust = frac >= .8 and all(x <= .05 for x in loo) if loo else frac >= .8
    R = {"claim": a.claim, "hue": a.hue, "window": a.window, "min_sat": a.min_sat, "prediction": a.prediction, "prediction_time": now, "claim_source": a.claim_source,
         "n_baseline": len(B), "primary": {"ratio": ratio, "p": p, "ceiling": ceil, "group_mean": float(np.mean(g)), "base_mean": float(np.mean(b))},
         "settings": settings, "frac_sig": frac, "loo_min_p": min(loo) if loo else float("nan"), "loo_max_p": max(loo) if loo else float("nan"), "robust": bool(robust),
         "group_videos": [{"source": m["source"], "seconds": m["seconds"], "share": s_} for m, s_ in zip(GM, g)], "baseline_videos": [{"source": m["source"], "share": s_} for m, s_ in zip(BM, b)]}
    json.dump(R, open(os.path.join(a.out, "results.json"), "w"), indent=1)
    with open(os.path.join(a.out, "results.csv"), "w", encoding="utf-8") as f:
        f.write("set,source,seconds,share_in_window\n")
        for m, s_ in zip(GM, g): f.write(f"group,{m['source']},{m['seconds']},{s_:.5f}\n")
        for m, s_ in zip(BM, b): f.write(f"baseline,{m['source']},{m['seconds']},{s_:.5f}\n")
    open(os.path.join(a.out, "settings.txt"), "w", encoding="utf-8").write(f"hue {a.hue}, window +/-{a.window}, min saturation {a.min_sat}, lightness 0.15-0.90, 1 frame/s at {W}x{H}, bars cropped (<20/255 in >=95% of frames), draws {a.draws}, seed {a.seed}, skin tones not removed\n")
    open(os.path.join(a.out, "claimtest.html"), "w", encoding="utf-8").write(page(R))
    if np.mean(b) < 0.0005 or not np.isfinite(ratio):
        print(f"\n{a.claim}: group {np.mean(g):.1%} vs baseline {np.mean(b):.1%} of the frame. The baseline has almost none of this color, so a ratio is not meaningful; compare the shares. p = {p:.4f}; robust: {'yes' if robust else 'no'}")
    else:
        print(f"\n{a.claim}: {ratio:.2f}x the baseline ({np.mean(g):.1%} vs {np.mean(b):.1%}); chance ceiling {('%.1fx' % ceil) if ceil < 1e6 else 'not meaningful here'}; p = {p:.4f}; robust: {'yes' if robust else 'no'}")
    print(f"Your prediction was: {a.prediction or 'none written first (exploratory)'}\nOpen {os.path.join(a.out, 'claimtest.html')}")


if __name__ == "__main__":
    main()
