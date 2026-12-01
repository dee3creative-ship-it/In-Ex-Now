# In · Ex · Now

One page that pulls guided breathwork sessions from a handful of YouTube
practitioners. Spin the wheel for a random pick, or browse the library by
teacher, length, intensity or what a session is good for. No feed, no scrolling.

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

## Channels

Edit `data/channels.json` to add or drop a practitioner. Each entry lists its
YouTube sources plus optional `include` / `exclude` title patterns that keep
talks, podcasts and shorts off the wheel.

## Playing videos

`const EMBED = true` at the top of the script plays each session inside the
page (youtube-nocookie, `rel=0`, our own end screen so no recommendations show).
Set it to `false` to link out to YouTube instead.
