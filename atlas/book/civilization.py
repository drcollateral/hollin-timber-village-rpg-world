"""Read-only authoring checks. Run from any directory with Python 3.10+."""
import argparse
import json
from pathlib import Path
import re
import sys

BOOK = Path(__file__).resolve().parent
# Match pack.py without importing it (importing would rebuild all assets).
BAD = re.compile(r"whisper|ancient|tapestry|testament|echo(es)?\b|it is said|some say|legend has it|—|–|\bnot just\b", re.I)
STATES = [
    {"Queued", "Research", "Draft", "Review", "Ready", "Published"},
    {"Unchecked", "Checked", "Follow-up"},
    {"Unassessed", "Documented", "Partial", "Tested"},
]


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key}")
        result[key] = value
    return result


def read(path):
    return json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique)


def tracker(book, plan):
    rows = []
    for line in (book / "CIVILIZATION_PROGRESS.md").read_text(encoding="utf8").splitlines():
        if line.startswith("| ") and not line.startswith(("| People |", "| --- |")):
            row = [cell.strip() for cell in line.strip("|").split("|")]
            if len(row) != 6 or not row[-1]:
                raise ValueError("expected six progress columns including next action")
            for value, allowed in zip(row[2:5], STATES):
                if value not in allowed:
                    raise ValueError(f"{row[1]}: unknown progress value {value}")
            rows.append(row[:2])
    if rows != plan["order"] or len({s for _, s in rows}) != len(rows):
        raise ValueError("progress names and slugs must match plan.json once each in order")
    return f"{len(rows)} progress rows match plan.json"


def brief(book, name, slug):
    places = read(book / "site/places.json")
    current = next(p for p in places if p["slug"] == slug and not p.get("part"))
    chart = read(book.parent / "board/maps.json")[slug]
    jobs = read(book / "professions/professions.json")["local"][name]
    # Leads only. The short name of a place can also be an ordinary word.
    pattern = re.compile(r"(?<!\w)" + re.escape(name) + r"(?!\w)")
    mentions = [p["name"] for p in places if p != current and
                pattern.search(" ".join([p["place"], *p["f"]]))]
    return f"""# {name} · {current['land']} · {slug}

Published summary — {current['place']}

Read entries/{slug}.json, canon.md, globe/wonders.js and board/maps.json.
Map — {chart['title']}. {chart['maker']} {chart['marvel']} {chart['wrong']}
Possible mentions in other chapters (check by hand) — {', '.join(mentions) or 'none found'}
Local jobs — {', '.join(j['name'] for j in jobs)}

## Decisions and evidence
- Core promise, fixed facts and dates, source for each, conflicting accounts
- Real mechanism, sources and limits of comparison
- New proposals, owner decisions needed, open questions
- Witness, employer, route, dates, access, direct observations and hearsay

## How the place works
- Loaded journey and return, distance, daylight, limiting season
- First shelter, water, waste, heat, repair crew, annual replacement calculation
- Seasonal calendar, labour bottleneck, recovery after a shock
- Food chain, second resource, delayed effect, substitute and unaffected control
- Two households, each with paid hours, unpaid hours, income, costs and lean week
- Import and export, load, receiver, tolls, losses, return cargo and reciprocal evidence
- Jurisdiction, excluded voices, contested right, consequences and appeal
- Ordinary arrival, work, childhood, affection, old age and remembrance

## Handoff
- Journal and short entry, what the witness cannot verify
- Plate and map comparison, conflicts and follow-ups
- Changed jobs and playable kit
- Game scenario, initial state, action, expected state, evidence, remaining gaps
- Independent findings, fixes, checks run, next action and owner"""


def check(book, plan, name, slug):
    fields = plan["fields"]
    entry = read(book / f"entries/{slug}.json")
    if not isinstance(entry, dict) or list(entry) != fields:
        raise ValueError("entry keys or order differ from plan.json")
    for key, value in entry.items():
        limit = 110 if key == "tale" else 55
        if not isinstance(value, str) or len(value.strip()) < 15 or len(value.split()) > limit:
            raise ValueError(f"{key}: expected 15+ characters and at most {limit} words")
        if BAD.search(value):
            raise ValueError(f"{key}: see pack.py wording check")
    journal = book / f"ecology/{slug}.md"
    if not journal.is_file() or not journal.read_text(encoding="utf8").strip():
        raise ValueError(f"missing or empty {journal.name} journal")

    places = [p for p in read(book / "site/places.json") if p["slug"] == slug and not p.get("part")]
    if len(places) != 1 or places[0]["name"] != name or places[0]["f"] != list(entry.values()):
        raise ValueError("site/places.json differs from entry")
    place = places[0]
    globe = (book.parent / "globe/wonders.js").read_text(encoding="utf8")
    wonder = next(w for w in json.loads(globe.split("=", 1)[1]) if w[0] == name)
    if place["place"] != wonder[5] or place["what"] != wonder[6].split(" · ")[0]:
        raise ValueError("site/places.json differs from globe description")
    chart = read(book.parent / "board/maps.json")[slug]
    if place.get("map") != [chart[k] for k in ("title", "maker", "marvel", "wrong")]:
        raise ValueError("packed map caption differs from board")
    html = (book / "site/index.html").read_text(encoding="utf8")
    headings = json.loads(html.split("const HEADS=", 1)[1].split(";", 1)[0])
    lines = [f"## {name}", f"{place['what']}. {place['place']}", "",
             f'**Their own map, "{place["map"][0]}".** ' + " ".join(place["map"][1:]), ""]
    for title, value in zip(headings, entry.values(), strict=True):
        lines.extend([f"**{title}.** {value}", ""])
    md = (book / "site/encyclopedia.md").read_text(encoding="utf8")
    if "\n".join(lines) not in md:
        raise ValueError("site/encyclopedia.md differs from chapter")

    data = book / "professions/professions.json"
    if data.read_bytes() != (book.parents[1] / "game/trades.json").read_bytes():
        raise ValueError("game/trades.json differs from professions.json")
    jobs = read(data)["local"][name]
    if not jobs or len(set(j["name"] for j in jobs)) != len(jobs):
        raise ValueError("missing or duplicate local jobs")
    for job in jobs:
        if sum(job["skills"].values()) != 6 or not job["kit"]:
            raise ValueError(f"{job['name']}: check starter skills and kit")
    return f"{name}: journal present, {len(fields)} fields, exports, map caption and {len(jobs)} local jobs checked"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("tracker")
    for action in ("brief", "check"):
        commands.add_parser(action).add_argument("slug")
    args = parser.parse_args()
    try:
        plan = read(BOOK / "plan.json")
        if args.action == "tracker":
            print(tracker(BOOK, plan))
        else:
            names = {slug: name for name, slug in plan["order"]}
            if args.slug not in names:
                parser.error("unknown slug, see CIVILIZATION_PROGRESS.md")
            if args.action == "brief":
                print(brief(BOOK, names[args.slug], args.slug))
            else:
                print(check(BOOK, plan, names[args.slug], args.slug))
    except (ValueError, KeyError, TypeError, OSError, IndexError, StopIteration) as error:
        sys.exit(f"{args.action} failed: {error or 'missing atlas record'}")


if __name__ == "__main__":
    main()
