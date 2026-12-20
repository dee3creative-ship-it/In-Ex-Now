#!/usr/bin/env python3
"""Build catalog.json for In · Ex · Now.

Sources, in order (later ones win on title and length):
  1. data/seed.tsv          hand-checked starter list
  2. catalog.json           the last good build, so a blocked fetch loses nothing
  3. yt-dlp (with --fetch)  each channel's sources in data/channels.json

Then data/overrides.json sets levels and tags by hand and hides videos,
and data/challenge.json (the curated 30-day plan) is copied in as is.

Levels are inferred, not read from the videos: length sets a base
(under 13 min beginner, 13-18 intermediate, 18+ experienced), words in
the title move it one step up (holds, retention, DMT, Wim Hof, rounds...)
or up to two steps down (calm, sleep, box, coherence, humming...).
"Beginner" or "advanced" in a title decides it outright.

"Good for" tags are inferred from title words too (up to three per
session); a session with no match is tagged Daily practice.

Usage:
  python3 scripts/build_catalog.py            # seed + last build + overrides
  python3 scripts/build_catalog.py --fetch    # also pull fresh lists with yt-dlp
"""
import argparse
import datetime
import json
import pathlib
import re
import subprocess
import sys
import unicodedata

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "catalog.json"
MIN_SECONDS = 240          # nothing under 4 minutes
FETCH_LIMIT = 200          # newest N per source
LEVELS = ["beginner", "intermediate", "experienced"]

UP = [
    r"retention", r"breath ?holds?", r"\bholds?\b", r"\bdmt\b", r"psychedel", r"tummo",
    r"wim hof", r"\bwhm\b", r"hormesis", r"hypoxic", r"kumbhaka", r"power breathing", r"breath of fire", r"kapalbhati",
    r"bhastrika", r"\b([4-9]|1\d) (guided )?rounds", r"intense|extreme", r"\bpowerful\b",
    r"natural high|feel high|get high", r"euphori", r"altered state", r"kundalini",
    r"\bjourney\b", r"conscious connected|holotropic",
]
DOWN = [
    r"\bcalm", r"relax", r"sleep", r"4[- ]?7[- ]?8|\b478\b", r"box breath", r"coheren",
    r"resonan", r"\bhrv\b", r"exhale", r"gentle", r"\beasy\b", r"\bslow", r"nervous system",
    r"anxiety", r"panic", r"stress", r"humming|bhramari", r"nadi shodhana|alternate nostril",
    r"nsdr|yoga nidra|non-sleep", r"\b6[- ]?(3[- ]?)?9\b", r"\bsigh", r"mindful", r"triangle",
    r"unwind|soothe|\bpeace|wind[- ]down", r"grounding", r"vagus", r"\byin\b", r"no hyperventilation",
    r"heart focus|loving kindness|gratitude", r"parasympathetic",
]
# What a session is good for: id, label, one-line note, title words.
TAGS = [
    ("calm", "Calm", "Stress, anxiety, settling down",
     r"\bcalm|stress|anxi|panic|relax|sooth|nervous system|vagus|parasympathetic|\bpeace|quiet|unwind|overthink|racing mind"
     r"|cortisol|\bchill|\bsigh|coheren|resonan|\bhrv\b|box breath|4[- ]?7[- ]?8|\b478\b|\b6[- ]?(3[- ]?)?9\b|\b3-7\b|2:1"
     r"|ground|balanc|blood pressure|cooling|fears?\b|monkey mind|humming|bhramari|nadi shodhana|alternate nostril|do nothing|chaos|\bslow\b(?! pace)|restore"
     r"|6 breaths a minute|mindful|meditation|anchor|heal naturally"),
    ("sleep", "Sleep", "Winding down, rest, falling asleep",
     r"sleep|insomnia|bed ?time|night ?time|evening|nidra|nsdr|non-sleep|rest & repair|release the day|wind[- ]down"),
    ("energy", "Energy", "Waking up, a lift, mornings",
     r"energ|morning|\bwake|\bawake\b|coffee|(?<!hrv )boost|motivat|metabolism|activat|kapalbhati|bhastrika|breath of fire|\bpower|elevate"
     r"|inner fire|alpha ready|altitude|electronic|start your day|start the day|vitality|recharge"),
    ("focus", "Focus", "Clear head, presence, getting in the zone",
     r"focus|clarity|concentrat|presence|in the moment|awareness|into the zone|flow state|mental|overthink|racing mind"
     r"|procrastinat|productiv|attention|monk-mode|monkey mind|brain"),
    ("mood", "Mood", "Lifting your mood, heart and gratitude",
     r"depress|dopamine|happ|\bjoy|gratitude|\bheart\b|heart opening|\blove|positiv|\bmood|emotion|feel better|feel amazing"
     r"|euphori|bliss|natural high|naturally high|feel high|get high|high naturally|anger|loving kindness|abundance|manifest"
     r"|purpose|potential|limiting beliefs|confiden"),
    ("release", "Deep release", "Longer journeys, DMT-style and emotional release",
     r"\bdmt\b|psychedel|(?<!yoga )journey|trauma|kundalini|altered state|transform|shamanic|awakening|let go"
     r"|stuck energy|somatic|pineal|subconscious|expansion|reprogram|emotional|release (?:what|anger|of dmt)|dmt release"),
    ("resilience", "Resilience", "Breath holds, Wim Hof style, lungs and immunity",
     r"wim hof|\bwhm\b|hormesis|hypoxic|ice bath|retention|breath ?holds?|\bholds\b|tummo|kumbhaka|immun|lung capacity|oxygenat|navy seal|resilien|diaphragm"
     r"|lymph|detox|\bcold\b|strength|winter|nitric oxide"),
    ("daily", "Daily practice", "Everyday routines and courses",
     r"daily|every ?day|routine|challenge|\bday \d|tutorial|simple|practice"),
]
MAX_TAGS = 3


def tag(title):
    t = title.lower()
    found = [tid for tid, _, _, pat in TAGS if tid != "daily" and re.search(pat, t)]
    if len(found) < MAX_TAGS and re.search(TAGS[-1][3], t):
        found.append("daily")
    return found[:MAX_TAGS] or ["daily"]


GLOBAL_EXCLUDE = r"#shorts|\bshorts?\b|trailer|teaser|\bpromo\b|giveaway|unboxing"


def classify(title, seconds, cap=None):
    t = title.lower().replace("mini breath holds", "")
    explicit = None
    if re.search(r"\bbeginners?\b", t) and not re.search(r"beginners? to advanced", t):
        explicit = 0
    elif re.search(r"\badvanced\b|level (9|1[0-2])", t) and not re.search(r"beginners? to advanced", t):
        explicit = 2
    if explicit is not None:
        return LEVELS[explicit]
    base = 0 if seconds < 780 else 1 if seconds < 1080 else 2
    up = any(re.search(p, t) for p in UP)
    down = sum(1 for p in DOWN if re.search(p, t))
    score = max(0, min(2, base + (1 if up else 0) - min(down, 2)))
    if cap:
        score = min(score, LEVELS.index(cap))
    return LEVELS[score]


def latin_only(title):
    for ch in title:
        if ch.isalpha() and not unicodedata.name(ch, "").startswith("LATIN"):
            return False
    return True


def keep(title, seconds, ch):
    t = title.lower()
    if seconds < MIN_SECONDS:
        return False
    if re.search(GLOBAL_EXCLUDE, t):
        return False
    if ch.get("include") and not re.search(ch["include"], t):
        return False
    if ch.get("exclude") and re.search(ch["exclude"], t):
        return False
    if ch.get("latin_only") and not latin_only(title):
        return False
    return True


def read_seed():
    rows = []
    path = DATA / "seed.tsv"
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        ch, vid, sec, title = line.split("\t", 3)
        approx = sec.startswith("~")
        rows.append({"id": vid, "ch": ch, "title": title.strip(), "sec": int(sec.lstrip("~")), "approx": approx})
    return rows


def fetch_source(url):
    cmd = ["yt-dlp", "--flat-playlist", "-J", "--no-warnings", "--playlist-end", str(FETCH_LIMIT), url]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip().splitlines()[-1] if out.stderr.strip() else "yt-dlp failed")
    data = json.loads(out.stdout)
    for e in data.get("entries") or []:
        if not e or not e.get("id") or not e.get("duration"):
            continue
        if "/shorts/" in (e.get("url") or ""):
            continue
        yield {"id": e["id"], "title": e.get("title") or "", "sec": int(e["duration"])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true", help="pull fresh lists with yt-dlp")
    args = ap.parse_args()

    channels = json.loads((DATA / "channels.json").read_text(encoding="utf-8"))
    by_id = {c["id"]: c for c in channels}
    overrides = json.loads((DATA / "overrides.json").read_text(encoding="utf-8"))

    videos = {}
    previous = None
    for r in read_seed():
        if r["ch"] in by_id:
            videos[r["id"]] = r
    if OUT.exists():
        try:
            previous = json.loads(OUT.read_text(encoding="utf-8"))
            for v in previous.get("videos", []):
                if v["ch"] not in by_id:
                    continue
                if v["id"] not in videos:
                    videos[v["id"]] = {"id": v["id"], "ch": v["ch"], "title": v["title"], "sec": v["sec"], "approx": v.get("approx", False)}
                elif not v.get("approx"):
                    # a weekly --fetch already wrote YouTube's own title and exact length:
                    # keep them, so a build without --fetch never undoes the refresh
                    videos[v["id"]].update(title=v["title"], sec=v["sec"], approx=False)
        except (ValueError, KeyError) as err:
            print(f"! could not read previous catalog: {err}", file=sys.stderr)

    problems = []
    if args.fetch:
        for ch in channels:
            for url in ch["sources"]:
                try:
                    n = 0
                    for e in fetch_source(url):
                        if e["id"] in videos:
                            videos[e["id"]].update(title=e["title"], sec=e["sec"], approx=False)
                        elif keep(e["title"], e["sec"], ch):
                            videos[e["id"]] = {**e, "ch": ch["id"], "approx": False}
                            n += 1
                    print(f"{ch['id']}: {url} -> {n} new")
                except Exception as err:  # keep going; the last good list stays
                    problems.append(f"{ch['id']}: {url}: {err}")
                    print(f"! {ch['id']}: {url}: {err}", file=sys.stderr)

    hide = set(overrides.get("hide", []))
    levels = overrides.get("levels", {})
    tag_over = overrides.get("tags", {})
    known_tags = {t[0] for t in TAGS}
    out = []
    for v in videos.values():
        if v["id"] in hide:
            continue
        ch = by_id[v["ch"]]
        lvl = levels.get(v["id"]) or classify(v["title"], v["sec"], ch.get("cap"))
        tags = [x for x in tag_over.get(v["id"], []) if x in known_tags] or tag(v["title"])
        row = {"id": v["id"], "ch": v["ch"], "title": v["title"], "sec": v["sec"], "level": lvl, "tags": tags}
        if v.get("approx"):
            row["approx"] = True
        if v["id"] in levels:
            row["set"] = True
        out.append(row)
    order = {c["id"]: i for i, c in enumerate(channels)}
    out.sort(key=lambda r: (order[r["ch"]], r["sec"]))

    challenge = None
    cpath = DATA / "challenge.json"
    if cpath.exists():
        raw = json.loads(cpath.read_text(encoding="utf-8"))
        have = {r["id"] for r in out}
        challenge = {"weeks": raw.get("weeks", [])}
        for k in ("weekday", "weekend"):
            ids = raw.get(k, [])
            gone = [x for x in ids if x not in have]
            if gone:  # the page swaps in a session of similar length
                print(f"! challenge {k}: not in the catalog: {', '.join(gone)}", file=sys.stderr)
            challenge[k] = ids

    built = datetime.date.today().isoformat()
    if previous and previous.get("videos") == out and previous.get("built"):
        built = previous["built"]  # nothing changed: keep the date so git sees no diff
    catalog = {
        "built": built,
        "levels_note": "Levels and tags are a guess from length and title words; set your own in data/overrides.json.",
        "tags": [{"id": t[0], "label": t[1], "note": t[2]} for t in TAGS],
        "channels": [{"id": c["id"], "name": c["name"], "short": c["short"], "url": c["url"]} for c in channels],
        "videos": out,
    }
    if challenge:
        catalog["challenge"] = challenge
    OUT.write_text(json.dumps(catalog, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    counts = {c["id"]: sum(1 for r in out if r["ch"] == c["id"]) for c in channels}
    print(f"wrote {OUT.name}: {len(out)} sessions {counts}")
    if problems and len(problems) == sum(len(c["sources"]) for c in channels):
        print("! every source failed; kept the last good list", file=sys.stderr)


if __name__ == "__main__":
    main()
