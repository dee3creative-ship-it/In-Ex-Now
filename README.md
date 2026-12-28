# In · Ex · Now

One page that pulls guided breathwork sessions from a handful of YouTube
practitioners. Spin the wheel for a random pick, browse the library by
teacher, length, intensity or what a session is good for, or follow the 30-day
challenge. Tap the heart on any session to keep it under Favorites; favorites
are saved by video id in that browser (`bw.favs` in localStorage), so they don't
follow anyone to another device. No feed, no scrolling.

## How it works

- `index.html` is the whole site. It loads `catalog.json` from the same folder.
- `catalog.json` is built by `scripts/build_catalog.py` from:
  1. `data/seed.tsv`, the hand-checked starter list (channel, video id, seconds, title),
  2. the last good `catalog.json`,
  3. with `--fetch`, each channel's latest uploads via `yt-dlp` (no API key).
- `.github/workflows/refresh.yml` runs the fetch every Monday and commits any
  new sessions. If YouTube blocks the runner that week, the list stays as it was.

## Length buckets

Rounded to the nearest 15 minutes: under 22.5 min is **15**, 22.5 to 37.5 is
**30**, longer is **45+**. Anything under 4 minutes is left out.

## Intensity levels are a guess

Each session gets beginner, intermediate or experienced from its length and
title: under 13 min starts at beginner, 13 to 18 at intermediate, 18+ at
experienced. Words like retention, breath holds, Wim Hof, DMT or 4+ rounds
move it up a step; calm, sleep, box breathing, coherence, humming and similar
move it down. "Beginner" or "advanced" in the title decides it outright.

## Good-for tags are a guess too

Each session gets up to 3 tags from title words: Calm, Sleep, Energy, Focus,
Mood, Deep release, Resilience and Daily practice (the fallback). The patterns
live in `TAGS` in `scripts/build_catalog.py`.

To fix a level or tags, add it to `data/overrides.json`:

```json
{
  "levels": { "VIDEO_ID": "beginner" },
  "tags": { "VIDEO_ID": ["calm", "sleep"] },
  "hide": ["VIDEO_ID_TO_DROP"]
}
```

Then run `python scripts/build_catalog.py` (or wait for Monday's refresh).

## 30-day challenge

`data/challenge.json` is a fixed, hand-picked plan: 22 weekday sessions (5 to
15 min) and 10 weekend sessions (22 to 45 min), in order, under five themes
(Settle, Wake up, Hold, Go deeper, Finish). The build copies it into
`catalog.json`.

Each calendar day from the start date takes the next session from the weekday
or weekend list, so Saturdays and Sundays always get the long ones. A run holds
8 to 10 weekend days, so when fewer fit, sessions drop from the middle of the
list and the gentle start and the last two (the finale) always stay. If a
session leaves the catalog, the page swaps in an unused one of similar length.

Progress lives in the browser only (`localStorage` key `bw.challenge`: start
date, the days marked done, and the 30 session ids picked at the start, so a
started plan never changes under someone). No accounts. A session played to
the end inside the page marks its day done; any day up to today can be marked
or unmarked by hand.

## Channels

Edit `data/channels.json` to add or drop a practitioner. Each entry lists its
YouTube sources plus optional `include` / `exclude` title patterns that keep
talks, podcasts and shorts off the wheel.

## Playing videos

`const EMBED = true` at the top of the script plays each session inside the
page (youtube-nocookie, `rel=0`, our own end screen so no recommendations show).
Set it to `false` to link out to YouTube instead.

## Sharing image

`og-image.jpg` (1200x630) is the link preview, set by the og: and twitter: tags in `index.html`. It is the wordmark in `og/wordmark-original.jpg`, scaled 1.5x and centred on the page background. The tags use absolute addresses on https://in-ex-now.pages.dev, so change them if the site moves to its own domain.

## Sharing a session

Every session has its own link, `/?s=VIDEO_ID`. Opening one shows that session
with "Back to library" under it, and the address bar switches to it whenever a
session is playing. The Share button on the session screen opens the phone's
share sheet (Messages, Mail and so on) with the session's name and link; on a
computer without one it copies the link.

`functions/_middleware.js` (a Cloudflare Pages Function, limited to `/` by
`_routes.json`) gives those links their own preview: the session's title,
teacher, length and YouTube thumbnail in place of the wordmark. If anything
goes wrong there, the page goes out unchanged with the usual preview.
