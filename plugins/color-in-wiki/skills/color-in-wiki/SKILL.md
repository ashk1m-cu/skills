---
name: color-in-wiki
description: Track Wikipedia activity around a dated event, such as an album release, for an artist, album, film or brand: daily pageviews, the lift around each event, spikes, edit activity and how often color words appear across a page's revision history, on one page. Optionally shown beside a color association test of their videos. Use when someone asks whether a release, appearance, concert, award or news moment changed how much people looked something up, when color words were added to a Wikipedia page, or wants to line up "what happened" with "what the colors are". Describes attention; does not show influence.
---

# Color in Wikipedia

Takes one or more Wikipedia pages and a list of **dated, sourced events**, and puts the attention data around those events on one page. If the user also has a color association and videos, it runs the color-association-test on them and shows that result alongside.

It does not need a prediction first. It describes what happened to the pageviews and edits; it never says the events or the colors caused it.

## What to ask the user for

1. **The Wikipedia page titles**, exactly as Wikipedia writes them ("Charli XCX", "Brat (album)"). Offer to check the exact titles. Two pages (for example the person and the work) let the tool compare which one moved.
2. **A list of events, each with a date and a source** the user (or you) can open: an article, a press release, a Wikipedia page and its revision, a YouTube upload date. Write them into `events.csv` with columns `date,name,source,type`. `type` is the user's own label (`person`, `album`, `other`): it is used only to group a comparison, and the user decides it.
   - **Never invent or recall a date.** If the user names an event with no source, find a source (Wikipedia's own text, YouTube metadata, named news outlets) and show it, or leave the event out. The tool skips events with no source and lists them.
   - Dates are UTC days, because the pageview data is in UTC. An evening event in the US can fall on the next UTC day.
3. **The period** (`--start`, `--end`). Each event needs data from 60 days before to 6 days after, so events near the edges are skipped and listed.
4. Optional: **the color's own words** (`--color-words green,lime,chartreuse`; turns on `--edits`; slower, one request per page per week). Ask the user which words belong to the claimed color; do not choose them for them. Warn if a word is part of the artist's name or a title (for example "pink" in song titles). Also optional: a **color association** with a hue, a group list and a baseline list (see color-association-test).

## How to run

```
python3 "<this skill's folder>/scripts/colorattention.py" --pages "Charli XCX" "Brat (album)" \
   --events events.csv --start 2024-01-01 --end 2024-12-31 [--color-words green,lime,chartreuse] [--edits] \
   [--claimtest "<color-association-test folder>/scripts/claimtest.py" --association "brat and lime green" --hue 79 --videos group.txt --baseline baseline.txt] --out colorattention_out
```

Needs Python 3 and internet access to Wikipedia's public data. No keys. The optional color test needs what color-association-test needs (FFmpeg, numpy, yt-dlp for links); run color-association-test's `scripts/claimtest.py --check` to see what is missing, and ask the user before installing anything. Wikipedia rate-limits; if it asks to wait, wait a few minutes and rerun (results are cached).

## What it makes

`colorattention.html` (a dark page: pageview timeline with events marked and a hover/arrow-key tooltip for every day, the lift table, which page moved more by event type, spikes with that day's edit summaries, edits and color words if asked, and the color test if given), `results.json`, `lifts.csv`, `settings.txt` (every rule), and a `cache/`.

## The rules, in plain words

- **Lift** = average views per day in the week after the event ÷ average per day from 60 to 31 days before. The before-window stops 30 days early so it is not full of the event's own buildup.
- **Under 50 views a day before** = the ratio is marked UNRELIABLE. A page that goes from 1 to 14 views a day is a "14×" that means little. Report the real numbers.
- **Spike** = a day at least 5× the page's median and at least 1,000 views. Each is listed with that day's Wikipedia edit summaries and any listed event from 1 day before to 5 days after it. Being near an event is not proof of cause.
- **Color words** (`--color-words`): the page text is read at weekly snapshots and only those words are counted. The page reports the first week one appears (and any listed event that week) and every edit summary that mentions one. Edit summaries often do not name the color even when the edit is about it, so no match there is not proof of no edit.
- **Edits** count everyone, bots included. **Color words** are raw matches from a fixed list in cleaned page text ("Black Mirror" counts). Say so.

## What you must do when it reports a spike

An `UNEXPLAINED` spike means no listed event falls from 1 day before to 5 days after it. **Look it up before saying anything about the cause**: the page's Wikipedia edit summaries (shown), YouTube data (upload and premiere dates, titles, view counts via `yt-dlp` metadata), and named news outlets. Report what you found with the source and its date, and say plainly what you could not check (social media trending history is usually login-walled and not archived). Do not state a cause the sources do not give, and add the event to `events.csv` with its source only once you can read one.

## What to say about the result

- Attention, not influence. A lift says people looked a page up more, not why, and not that a color or an event caused it.
- No chance test is run. It is one period of one page; say "in this case".
- The type comparison is the user's own labels on a handful of events. Read it as a description, not a rule about all artists. A general conclusion needs several artists measured the same way.
- Timing can be off by a day: UTC days, and the event's own time zone.
- Pages created or redirected near an event have near-zero before-views; use the real numbers.

## Quick check

Run it on a page and an event whose date you know: the event day or the next should show the highest views or a clear lift. If a famous release shows no lift, check the exact page title (a redirect or a differently named page can hold the traffic).
