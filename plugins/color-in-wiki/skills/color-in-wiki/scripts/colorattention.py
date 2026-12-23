#!/usr/bin/env python3
"""Color + attention: Wikipedia pageviews, edits and color words around dated events, on one page.

    python3 colorattention.py --pages "Charli XCX" "Brat (album)" --events events.csv --start 2024-01-01 --end 2024-12-31 [--edits] [--out DIR]
        [--claim "brat is green" --hue 79 --videos group.txt --baseline baseline.txt]   (optional color test; needs color-association-test's script, see --claimtest)

events.csv columns: date (YYYY-MM-DD), name, source (a link or citation you can read), type (your label: person, album, or other; used only to group the comparison).
An event without a source is skipped and listed. The tool never looks up or invents events.

Rules (fixed in the code; every number is reproducible):
  * Pageviews: Wikimedia REST API, en.wikipedia, all-access, agent=user (people, not crawlers), daily, UTC days.
  * Lift for an event on a page = mean daily views on days 0..6 after the event / mean on days -60..-31 before it. The before-window stops 30 days early so it is not full of the event's own build-up.
    If the before-mean is under 50 views a day the ratio is marked UNRELIABLE (near-zero baseline); read the real before/after numbers instead.
  * Spike = a day with views >= max(1000, 5 x that page's median day). Each spike is listed with the Wikipedia edit summaries of that day and any listed event from 1 day before to 5 days after it (being near an event is not proof of cause). A spike with no listed event in that window is marked
    UNEXPLAINED: look it up (Wikipedia, YouTube data, news) before saying anything about its cause.
  * --edits: edits per week (all revisions, bots NOT removed) and a raw count of color words in weekly snapshots of the page text (cleaned of citations, templates, files, URLs; word list below).
    Color words are raw word matches, not judgments ('Black Mirror' counts).
  * Nothing here is a significance test. It describes one period of attention. Attention is not influence.
"""
import argparse, csv, datetime as dt, html, json, os, re, statistics, subprocess, sys, time, urllib.parse, urllib.request
UA = {"User-Agent": "course-research-script/1.0 (classroom project; reads public Wikipedia pages)"}
WORDS = "red orange yellow green cyan teal blue purple pink brown black white gray grey lime chartreuse silver gold golden".split()


def get(url):
    for w in (0, 20, 60, 120):
        time.sleep(w + 0.7)
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read())
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            if e.code != 429: raise
    sys.exit("Wikipedia is rate limiting; wait a few minutes and run again.")


def wapi(**p): return get("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({"format": "json", "redirects": 1, **p}))


def pageviews(title, a, b):
    u = f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/{urllib.parse.quote(title.replace(' ', '_'), safe='')}/daily/{a:%Y%m%d}/{b:%Y%m%d}"
    d = get(u)
    return {dt.datetime.strptime(i["timestamp"][:8], "%Y%m%d").date(): i["views"] for i in (d or {}).get("items", [])}


def mean(D, a, b):
    v = [D[a + dt.timedelta(i)] for i in range((b - a).days + 1) if (a + dt.timedelta(i)) in D]
    return sum(v) / len(v) if v else None


def edits(title, a, b):
    out, cont = [], {}
    while True:
        d = wapi(action="query", prop="revisions", rvprop="timestamp|comment|user", rvlimit=500, rvstart=f"{b}T23:59:59Z", rvend=f"{a}T00:00:00Z", rvdir="older", titles=title, **cont)
        pg = list(d["query"]["pages"].values())[0]; out += pg.get("revisions", [])
        if "continue" not in d: return out
        cont = d["continue"]


def clean(x):
    x = re.sub(r"<ref[^>]*?/>|<ref[^>]*>.*?</ref>", " ", x, flags=re.S)
    for _ in range(6): x = re.sub(r"\{\{[^{}]*\}\}", " ", x)
    x = re.sub(r"\[\[(?:File|Image):[^\]]*(?:\[\[[^\]]*\]\][^\]]*)*\]\]", " ", x); return re.sub(r"https?://\S+", " ", x)


def snapshot(title, day, cache):
    fn = os.path.join(cache, f"{re.sub(r'[^A-Za-z0-9]+', '_', title)}_{day}.txt")
    if os.path.exists(fn): return open(fn, encoding="utf-8").read()
    d = wapi(action="query", prop="revisions", rvprop="content", rvslots="main", rvlimit=1, rvstart=f"{day}T00:00:00Z", rvdir="older", titles=title)
    pg = list(d["query"]["pages"].values())[0]; x = pg["revisions"][0]["slots"]["main"]["*"] if pg.get("revisions") else "\x00MISSING"
    open(fn, "w", encoding="utf-8").write(x); return x


def colorwords(x):
    if x.startswith("\x00"): return None
    t = clean(x).lower(); return sum(len(re.findall(rf"\b{w}\b", t)) for w in WORDS)


def page_html(R):
    start, end = dt.date.fromisoformat(R["start"]), dt.date.fromisoformat(R["end"]); span = (end - start).days or 1
    X = lambda d: 40 + (d - start).days / span * 880
    cols = ["#7FB5FF", "#FF7AB6", "#B6F36B", "#FFC857"]; allv = [v for p in R["pages"] for v in p["daily"].values()] or [1]; lo, hi = 1, max(allv)
    Y = lambda v: 250 - (max(v, lo) and (__import__("math").log10(max(v, lo)) / __import__("math").log10(hi)) * 220)
    lines = ""; leg = ""
    for i, p in enumerate(R["pages"]):
        pts = " ".join(f"{X(d):.1f},{Y(v):.1f}" for d, v in sorted(p["daily"].items())); lines += f'<polyline fill="none" stroke="{cols[i%4]}" stroke-width="1.5" points="{pts}"/>'; leg += f'<span style="color:{cols[i%4]}">&#9644; {html.escape(p["title"])}</span> '
    ev = "".join(f'<line x1="{X(dt.date.fromisoformat(e["date"])):.1f}" x2="{X(dt.date.fromisoformat(e["date"])):.1f}" y1="10" y2="250" stroke="#8D93A3" stroke-dasharray="2 3"/><text x="{X(dt.date.fromisoformat(e["date"])):.1f}" y="8" fill="#8D93A3" font-size="9" transform="rotate(-40 {X(dt.date.fromisoformat(e["date"])):.1f} 8)">{html.escape(e["name"][:22])}</text>' for e in R["events"] if start <= dt.date.fromisoformat(e["date"]) <= end)
    rows = "".join(f"<tr><td>{e['date']} {html.escape(e['name'])}<br><small>{html.escape(e['type'])} · {html.escape(e['source'])}</small></td><td>{html.escape(l['page'])}</td><td>{l['pre']:,.0f}</td><td>{l['post']:,.0f}</td><td>{('%.1f×' % l['lift']) + (' (unreliable: tiny baseline)' if l['unreliable'] else '')}</td></tr>" for e in R["events"] for l in e.get("lifts", []))
    sp = "".join(f"<tr><td>{s['page']}</td><td>{s['date']}</td><td>{s['views']:,}</td><td>{html.escape(s['status'])}</td><td><small>{html.escape(' | '.join(s['edit_summaries'])[:260])}</small></td></tr>" for s in R["spikes"])
    cmp_ = "".join(f"<li>{html.escape(t)}</li>" for t in R["type_comparison"])
    return f"""<!DOCTYPE html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Color and attention</title>
<style>body{{margin:0;background:#000;color:#C4C8D3;font:16px/1.6 system-ui,sans-serif;padding:40px 24px}}main{{max-width:980px;margin:auto}}h1{{color:#F2F3F7;margin:0 0 8px}}h2{{color:#F2F3F7;font-size:19px;margin:34px 0 8px}}table{{border-collapse:collapse;width:100%;font-size:14px}}td{{padding:6px 8px;border-bottom:1px solid #22252E;vertical-align:top}}small,.m{{color:#8D93A3}}svg{{width:100%;height:auto}}</style>
<main><h1>Attention around dated events</h1><p class=m>{start} to {end}. Daily Wikipedia pageviews (people only, UTC days, log scale). {leg}</p>
<svg id=ch tabindex=0 viewBox="0 0 940 270" role="img" aria-label="Daily pageviews with events marked. Focus and use arrow keys to read each day.">{lines}{ev}<line id=hl x1=0 x2=0 y1=10 y2=250 stroke="#F2F3F7" stroke-width=1 visibility=hidden /><text x="40" y="266" fill="#5E6475" font-size="10">{start}</text><text x="880" y="266" fill="#5E6475" font-size="10">{end}</text></svg>
<div id=tip style="position:fixed;display:none;background:#14161C;border:1px solid #3A3F4C;border-radius:8px;padding:8px 10px;font-size:13px;color:#F2F3F7;pointer-events:none;max-width:260px"></div><p class=m>Hover the chart (or focus it and use the arrow keys) to read each day.</p>
<h2>Lift around each event</h2><p class=m>Mean views/day, days 0 to 6 after, over days -60 to -31 before. Attention, not influence.</p><table><tr><td><b>Event</b></td><td><b>Page</b></td><td><b>Before/day</b></td><td><b>After/day</b></td><td><b>Lift</b></td></tr>{rows}</table>
<h2>Which page moved more, by event type (your labels)</h2><ul>{cmp_}</ul>
<h2>Spikes</h2><p class=m>Days at least 5× the page's median (and at least 1,000). Unexplained spikes need a lookup before any cause is stated.</p><table><tr><td><b>Page</b></td><td><b>Day</b></td><td><b>Views</b></td><td><b>Status</b></td><td><b>Wikipedia edit summaries that day</b></td></tr>{sp}</table>
{R.get('edits_html','')}{R.get('color_html','')}
<h2>Limits</h2><p class=m>Descriptions of one period, not tests. Bots are not removed from edit counts. Color words are raw matches. Skipped events (no source or outside the window): {html.escape(', '.join(R['skipped']) or 'none')}.</p></main>
<script>const DATA={json.dumps({"start": str(start), "span": span, "pages": [{"t": p["title"], "d": {str(k): v for k, v in p["daily"].items()}} for p in R["pages"]], "events": [{"d": e["date"], "n": e["name"]} for e in R["events"]]})};
const svg=document.getElementById("ch"),tip=document.getElementById("tip"),hl=document.getElementById("hl");let cur=null;
function show(day,cx,cy){{const d=new Date(Date.parse(DATA.start)+day*864e5),iso=d.toISOString().slice(0,10);cur=day;const X=40+day/DATA.span*880;hl.setAttribute("x1",X);hl.setAttribute("x2",X);hl.setAttribute("visibility","visible");
let h="<b>"+iso+"</b>";DATA.pages.forEach(p=>{{h+="<br>"+p.t+": "+(p.d[iso]!==undefined?p.d[iso].toLocaleString():"no data")}});DATA.events.filter(e=>e.d===iso).forEach(e=>{{h+="<br><i>"+e.n+"</i>"}});tip.innerHTML=h;tip.style.display="block";tip.style.left=Math.min(cx+14,innerWidth-280)+"px";tip.style.top=(cy+14)+"px"}}
svg.addEventListener("mousemove",e=>{{const r=svg.getBoundingClientRect(),t=((e.clientX-r.left)/r.width*940-40)/880;if(t<0||t>1)return;show(Math.round(t*DATA.span),e.clientX,e.clientY)}});
svg.addEventListener("mouseleave",()=>{{tip.style.display="none";hl.setAttribute("visibility","hidden")}});
svg.addEventListener("keydown",e=>{{if(e.key!=="ArrowLeft"&&e.key!=="ArrowRight")return;e.preventDefault();const r=svg.getBoundingClientRect(),n=Math.max(0,Math.min(DATA.span,(cur===null?0:cur)+(e.key==="ArrowRight"?1:-1)));show(n,r.left+(40+n/DATA.span*880)/940*r.width,r.top+20)}});</script></html>"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pages", nargs="+", required=True, help="Wikipedia page titles, e.g. 'Charli XCX' 'Brat (album)'")
    ap.add_argument("--events", required=True, help="CSV: date,name,source,type")
    ap.add_argument("--start", required=True); ap.add_argument("--end", required=True)
    ap.add_argument("--color-words", default="", help="the claimed color's own words, comma-separated (e.g. green,lime,chartreuse): shows when they first appear on each page and which edits mention them (turns on --edits)")
    ap.add_argument("--edits", action="store_true", help="also count edits per week and color words (slower: one request per page per week)")
    ap.add_argument("--claimtest", help="path to color-association-test's claimtest.py, to include a color test"); ap.add_argument("--association", "--claim", dest="claim"); ap.add_argument("--hue", type=float); ap.add_argument("--videos"); ap.add_argument("--baseline")
    ap.add_argument("--out", default="colorattention_out")
    a = ap.parse_args()
    if a.color_words.strip(): a.edits = True
    CW = [w.strip().lower() for w in a.color_words.split(",") if w.strip()]
    start, end = dt.date.fromisoformat(a.start), dt.date.fromisoformat(a.end)
    os.makedirs(os.path.join(a.out, "cache"), exist_ok=True)
    events, skipped = [], []
    for r in csv.DictReader(open(a.events, encoding="utf-8")):
        if not (r.get("source") or "").strip(): skipped.append(f"{r.get('date')} {r.get('name')} (no source)"); continue
        d = dt.date.fromisoformat(r["date"])
        if d - dt.timedelta(60) < start or d + dt.timedelta(6) > end: skipped.append(f"{r['date']} {r['name']} (windows outside {start}..{end})"); continue
        events.append({"date": r["date"], "name": r["name"], "source": r["source"], "type": (r.get("type") or "other").strip().lower()})
    P = []
    for t in a.pages:
        D = pageviews(t, start, end)
        if not D: sys.exit(f"No pageviews for '{t}'. Check the exact Wikipedia title.")
        P.append({"title": t, "daily": D})
    for e in events:
        d = dt.date.fromisoformat(e["date"]); e["lifts"] = []
        for p in P:
            pre, post = mean(p["daily"], d - dt.timedelta(60), d - dt.timedelta(31)), mean(p["daily"], d, d + dt.timedelta(6))
            if pre is None or post is None: continue
            e["lifts"].append({"page": p["title"], "pre": pre, "post": post, "lift": post / pre if pre else float("inf"), "unreliable": pre < 50, "event_day": p["daily"].get(d)})
    cmp_ = []
    types = sorted({e["type"] for e in events})
    for ty in types:
        for e in [x for x in events if x["type"] == ty]:
            ls = [l for l in e["lifts"] if not l["unreliable"]]
            if len(ls) >= 2: best = max(ls, key=lambda l: l["lift"]); cmp_.append(f"{ty}: {e['date']} {e['name']} — larger lift on {best['page']} ({best['lift']:.1f}×); " + "; ".join(f"{l['page']} {l['lift']:.1f}×" for l in ls))
            else: cmp_.append(f"{ty}: {e['date']} {e['name']} — not compared (a page has a baseline under 50 views/day or is missing)")
    spikes = []
    for p in P:
        med = statistics.median(p["daily"].values())
        for d, v in sorted(p["daily"].items()):
            if v >= max(1000, 5 * med):
                near = [e for e in events if -1 <= (d - dt.date.fromisoformat(e["date"])).days <= 5]
                rv = edits(p["title"], d.isoformat(), d.isoformat())
                spikes.append({"page": p["title"], "date": d.isoformat(), "views": v, "status": ("within 5 days after (or 1 day before) a listed event: " + "; ".join(e["name"] for e in near)) if near else "UNEXPLAINED: look it up (Wikipedia, YouTube data, news)", "edit_summaries": [r.get("comment", "") for r in rv][:6]})
    R = {"start": a.start, "end": a.end, "events": events, "skipped": skipped, "type_comparison": cmp_, "spikes": spikes, "pages": [{"title": p["title"], "daily": {k.isoformat(): v for k, v in p["daily"].items()}} for p in P]}
    R_html = {**R, "pages": [{"title": p["title"], "daily": p["daily"]} for p in P]}
    if a.edits:
        mon = [start - dt.timedelta(start.weekday()) + dt.timedelta(7 * i) for i in range(((end - start).days // 7) + 2)]; rows = []; ch = ""; eh = "<h2>Edits and color words</h2><table><tr><td><b>Page</b></td><td><b>Edits in period</b></td><td><b>Busiest weeks</b></td><td><b>Color words first → last</b></td></tr>"
        for p in P:
            rv = edits(p["title"], a.start, a.end); wk = {}
            for r in rv: d = dt.date.fromisoformat(r["timestamp"][:10]); m = d - dt.timedelta(d.weekday()); wk[m] = wk.get(m, 0) + 1
            cw = [(m, colorwords(snapshot(p["title"], m.isoformat(), os.path.join(a.out, "cache")))) for m in mon if m <= end]; have = [c for c in cw if c[1] is not None]
            row = {"page": p["title"], "edits": len(rv), "weekly_edits": {k.isoformat(): v for k, v in wk.items()}, "color_words": {m.isoformat(): c for m, c in cw}}
            if CW:
                own = []
                for m in mon:
                    if m > end: continue
                    x = snapshot(p["title"], m.isoformat(), os.path.join(a.out, "cache")); t = None if x.startswith("\x00") else clean(x).lower()
                    own.append((m, None if t is None else sum(len(re.findall(rf"\b{re.escape(w)}\b", t)) for w in CW)))
                firsts = [m for m, c in own if c]; summ = sorted([(r["timestamp"][:10], r.get("comment", "")) for r in rv if any(re.search(rf"\b{re.escape(w)}\b", r.get("comment", "").lower()) for w in CW)])
                row["claimed_color"] = {"words": CW, "weekly": {m.isoformat(): c for m, c in own}, "first_week": firsts[0].isoformat() if firsts else None, "edit_summaries": summ}
                ch += f"<h3>Mentions of {html.escape(', '.join(CW))} on {html.escape(p['title'])}</h3>"
                if not firsts: ch += "<p class=m>No mention of these words in any weekly snapshot.</p>"
                else:
                    fw = firsts[0]; ev = [e for e in events if fw <= dt.date.fromisoformat(e["date"]) < fw + dt.timedelta(7)]
                    mx = max(c for _, c in own if c is not None); bars = "".join(f"<span title='{m}: {c if c is not None else 'page missing'}' style='display:inline-block;width:8px;margin-right:1px;background:#B6F36B;height:{(0 if not c else max(2, round(c / mx * 40)))}px;vertical-align:bottom'></span>" for m, c in own)
                    ch += f"<p>First appears in the snapshot of the week starting <b style='color:#F2F3F7'>{fw}</b>" + (f" (events that week: {html.escape('; '.join(e['name'] for e in ev))})" if ev else " (no listed event that week)") + f". Count in the last snapshot: {[c for _, c in own if c is not None][-1]}.</p><div style='height:44px'>{bars}</div><p class=m>One bar per week; hover a bar for its count.</p>"
                if summ: ch += "<table><tr><td><b>Day</b></td><td><b>Edit summary that mentions the color</b></td></tr>" + "".join(f"<tr><td>{d}</td><td>{html.escape(c[:200])}</td></tr>" for d, c in summ[:14]) + "</table>"
            rows.append(row)
            top = sorted(wk.items(), key=lambda kv: -kv[1])[:3]
            eh += f"<tr><td>{html.escape(p['title'])}</td><td>{len(rv)}</td><td>{', '.join(f'{k} ({v})' for k, v in top)}</td><td>{(str(have[0][1]) + ' → ' + str(have[-1][1])) if have else 'page missing'}</td></tr>"
        R["edits"] = rows; R_html["edits_html"] = eh + "</table>" + ch
    if a.claimtest and a.claim and a.videos and a.baseline and a.hue is not None:
        o = os.path.join(a.out, "colortest"); subprocess.run([sys.executable, a.claimtest, "--claim", a.claim, "--hue", str(a.hue), "--videos", a.videos, "--baseline", a.baseline, "--out", o], check=True)
        cr = json.load(open(os.path.join(o, "results.json"))); pr = cr["primary"]
        R["color"] = pr; R_html["color_html"] = f"<h2>Color test: {html.escape(a.claim)}</h2><p>{pr['ratio']:.2f}× the baseline ({pr['group_mean']:.1%} vs {pr['base_mean']:.1%} of the frame); chance ceiling {pr['ceiling']:.1f}×; p = {pr['p']:.4f}; robust: {'yes' if cr['robust'] else 'no'}. {'Exploratory: no prediction was written first.' if not cr['prediction'] else 'Prediction: ' + html.escape(cr['prediction'])}</p>"
    json.dump(R, open(os.path.join(a.out, "results.json"), "w"), indent=1)
    with open(os.path.join(a.out, "lifts.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["date", "event", "type", "source", "page", "before_per_day", "after_per_day", "lift", "unreliable_baseline"])
        for e in events:
            for l in e["lifts"]: w.writerow([e["date"], e["name"], e["type"], e["source"], l["page"], f"{l['pre']:.1f}", f"{l['post']:.1f}", f"{l['lift']:.2f}", l["unreliable"]])
    open(os.path.join(a.out, "settings.txt"), "w", encoding="utf-8").write("pageviews: en.wikipedia, all-access, agent=user, daily UTC; lift = mean days 0..6 after / mean days -60..-31 before; unreliable if before < 50/day; spike >= max(1000, 5 x median); color words: " + ", ".join(WORDS) + "; bots not removed\n")
    open(os.path.join(a.out, "colorattention.html"), "w", encoding="utf-8").write(page_html(R_html))
    print(f"{len(events)} events, {len(skipped)} skipped, {len(spikes)} spikes ({sum('UNEXPLAINED' in s['status'] for s in spikes)} unexplained). Open {os.path.join(a.out, 'colorattention.html')}")
    for c in cmp_: print(" ", c)


if __name__ == "__main__":
    main()
