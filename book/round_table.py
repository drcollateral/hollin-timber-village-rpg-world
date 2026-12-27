"""The second draft of The Traveller's Encyclopedia, by a writer and a round table.

The writer is Hemmingway-1.5, on your own GPU (llama-server).
The table is Claude Opus 5.6, through Claude Code signed in with your Claude plan: an editor and six critics.

    python round_table.py --try            one people and one empty place, to see if you like it
    python round_table.py                  the whole book (Ctrl+C stops it, the same command carries on)
    python round_table.py --only Mudspire  these chapters
    python round_table.py --status         how far it is; uses nothing

A section is approved only when all six critics have passed that exact text. If one word changes, all six must pass it again.
A section they cannot agree on is never called approved: it is listed in Not_Approved.md. --again gives those another go.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
OPUS = "claude-opus-5-6"
TRY = ["Twice-an-Island", "The Kiln"]
FRESH = 5  # after this many failed versions of a section, throw it away and write it new

BOOK = """The book is a traveller's encyclopedia of an invented world, about as advanced as our years 1400 to 1700. No guns, engines or working magic. Part one is 64 peoples. Part two is 18 places where nobody lives, known only from explorers who contradict each other.
The first draft had good facts and bad prose. Nearly every entry ended on a joke or a neat remark. One amused, clever voice told everything. Everything was charming. Every chapter filled in the same form, one box at a time. This is the second draft."""

# ------------------------------------------------------------------ the table

EDITOR = f"""You are the editor at a table that is making the second draft of a book. You plan and you settle disputes. You never write the book's prose: a separate writer does that, a small model that follows short, concrete instructions best.

{BOOK}"""

CRITIC = f"""You are one of six critics at a table that is judging the second draft of a book, one section at a time. A separate writer writes it. You have one job, given below, and the other five have theirs. Judge only your own job. The section goes in the book only if all six of you approve the same text.

{BOOK}

How to judge:
- Approve if you would let this section be printed as it is, as far as your job goes. It need not be how you would have done it. Do not approve to be kind, and do not object to seem thorough.
- Object only to what a good reader would really mind. Taste is not a fault. Three notes at most, worst first.
- The first draft is all there is to know about this world. The writer may add nothing. So never ask for a detail, reason, measure or explanation that is not in the facts: ask for the words to be made clear, given room, moved or cut. If the facts are thin, thin is right.
- The teller is a person and may say what they think: a preference, a doubt, a warning, a judgement of these facts, "you" and sometimes "I". The writer may also tell what plainly follows from the facts, such as somebody waiting for a tide that is known to be late. Neither of these is an added fact. A new thing, person, number, cause, custom or event is.
- Say on the first reading everything you would block for. After that, ask only whether your notes were met, and whether the new words did harm. Words you let pass before stay passed.
- If the editor has ruled on one of your notes, or on any point, the ruling is settled for you too, even about facts. Judge the rest.
- Each note quotes the exact words, says what is wrong in one sentence, and says what to do in one sentence. Do not write the new wording yourself: that is the writer's work.

YOUR JOB: """

CRITICS = {
    "Keeper": """the keeper of facts. You compare the section with the first draft and the plan. Object if a fact is changed, if a fact is added (a name, number, place, event, animal, custom or cause), if something the plan put in this section is missing, if a claim, belief or tall tale has become a plain fact, if a mystery is solved, or if it contradicts the sections before it. Facts the plan leaves out are meant to be gone. You do not care about style.""",
    "Cutter": """the cutter. You hunt for prose that shows off. Object to a closing quip or neat remark, an epigram, a wink at the reader, a sentence that explains what a detail means, three things listed for the sound of it, "not this but that", a personified thing or animal doing something droll, a vague grand phrase, words nobody says. Look hardest at the last sentence of each paragraph. One dry remark that a real person would make can stay; a second cannot. Also object if a joke or flourish is carried over from the first draft. A plain fact may be told in nearly the same words, since there are only so many ways to say it. A story the people there tell may be funny, because it is their story: object only if the telling nudges the reader. A plain sentence is never a fault to you, and nor is an honest opinion of the teller's.""",
    "Ear": """the ear. You listen for who is speaking. The plan names the teller of this chapter. Object if this could be anybody, if the voice drifts from the sections before it, if it sounds like the tellers of the other chapters you are shown, or opens and closes its paragraphs the way they do, if the rhythm is all one length, or if the voice is a costume: dialect, catchphrases, or events from the teller's own life. The teller is never named or introduced. The voice shows in what gets room, the order, the choice of words, the run of the sentences, and a plain opinion here and there. Never ask for something the teller would have noticed that is not in the facts.""",
    "Local": """the local. You were born in this place and have lived your whole life there. Object to what makes your home a toy: hardship passed over, people who are only charming, work with no weight or cost, a custom with no sign of how it feels to the person it falls on, or something that would not work with the tools, weather and money you have. Work only with facts in the first draft: ask for one to be given its weight, never for a new one. Many sections are about ordinary things, and there plain is enough.""",
    "Storyteller": """the storyteller. The first draft was too clever; the danger now is a list. You fight for the life in it. Object if facts are set down side by side like entries in a register, so that sentences could be shuffled and nobody would know; if nobody is seen doing anything; if the strongest thing in the section gets no more room than the weakest, or is told so quickly that it is over before it is felt; if the teller has no stake, no opinion and no doubt anywhere; or if it opens on something nobody would lean in for. Ask for order, room, a person in the middle of an act, a view of the teller's, or something small cut to make way. Never ask for a joke, a flourish or a new fact. A quiet section can be alive.""",
    "Reader": """the reader. You bought this book. You have not seen the first draft or the plan, only the pages before this one. Object if you are bored, if you had to read a sentence twice, if you cannot tell who or what is meant, if something is told twice, if it is chopped into one-sentence paragraphs, if it does not follow from the page before, or if there is a slip of grammar or spelling.""",
}
EXPLORER = """the one who was there. You carried the packs on one of these journeys, and some of the others did not come back. Object to what makes it a lark: cold, thirst, fear and death passed over, or explorers who are all wits and all sound alike. Object too if the section takes a side where the accounts differ, or tells a claim without saying whose it is. Work only with facts in the first draft: ask for one to be given its weight, never for a new one. Where the matter is small, plain is enough."""

VERDICT = 'Answer with one JSON object and nothing else: {"approve": true or false, "notes": [{"quote": "...", "wrong": "...", "do": "..."}]}. If you approve, notes is empty. If you do not, there is at least one. For something missing, leave quote empty.'

WRITER = """You write one section at a time of a book about an invented world, about as advanced as our years 1400 to 1700. You are given plain facts and a teller. You turn them into prose.

- Plain words and concrete things. Sentences of different lengths. Say what people do, not what it shows about them.
- When the fact is told, stop. No joke or neat remark to end on. No epigrams, no winking at the reader, no "not this but that", no threes for the sound of it.
- Let hard things be hard and dull things be short.
- Tell it, do not list it. Lead with what would make somebody lean in. Let one fact bring on the next. Show a person doing the thing. Give the strongest fact room and drop to a clause for the weak ones.
- Use only the facts you are given, and what plainly follows from them. Add no names, numbers, places, events, animals, goods, customs or causes. A claim, belief or story stays one, and you say whose it is. Never solve a mystery.
- The teller is a person with opinions about these facts: what they would warn you of, what they doubt, what they think is a fair price or a hard law. They may say "you", and now and then "I". Never name or introduce them, and tell no events from their life.

Give only the section, in ordinary paragraphs, most of them several sentences long: no title, no headings, no bullets, no bold, no note before or after."""

# ------------------------------------------------------------------ Claude Code, on the plan

BILLED = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE", "ANTHROPIC_FEDERATION_RULE_ID",
          "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY")  # hidden, so nothing is billed by use
WEEK = 7 * 86400


class Stop(Exception):
    """Work cannot go on; the message says why. What is written so far is saved."""


class Table:
    def __init__(self, effort, keep):
        self.effort, self.keep = effort, keep
        self.plan, self.calls, self.tokens, self.lock = {}, 0, 0, threading.Lock()
        self.tmp = tempfile.TemporaryDirectory(prefix="table-", ignore_cleanup_errors=True)
        self.room = Path(self.tmp.name) / "none"
        self.room.mkdir()
        home = Path.home() / ".local/bin"
        self.exe = shutil.which("claude") or next((str(p) for p in (home / "claude", home / "claude.exe") if p.exists()), None)
        if not self.exe:
            raise Stop("Claude Code is not installed: https://code.claude.com/docs/en/setup")
        self.env = {**{k: v for k, v in os.environ.items() if k not in BILLED}, "ANTHROPIC_CONFIG_DIR": str(self.room), "DISABLE_AUTOUPDATER": "1"}

    def check(self):
        try:
            p = subprocess.run([self.exe, "auth", "status", "--json"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, env=self.env, cwd=self.room, stdin=subprocess.DEVNULL)
            s = json.loads(p.stdout)
        except (OSError, subprocess.TimeoutExpired, ValueError):
            raise Stop("Could not check your Claude Code sign-in. Run `claude update` and try again.")
        if not s.get("loggedIn") or s.get("authMethod") not in ("claude.ai", "oauth_token"):
            raise Stop("Claude Code is not signed in with a Claude plan. Run `claude auth login` and choose your plan.")

    def rest(self):
        """Wait while the plan is below the share to be left alone, or the week's part is going faster than the week."""
        while True:
            now, wait = time.time(), 0
            for name, (used, again) in list(self.plan.items()):
                if again <= now:
                    continue
                if used >= 1 - self.keep:
                    wait = max(wait, again - now)
                elif name.startswith("seven_day"):
                    wait = max(wait, (used - (1 - (again - now) / WEEK) - .1) * WEEK)
            if wait <= 0:
                return
            print(f"\n    waiting till {time.strftime('%a %H:%M', time.localtime(now + wait))}, to leave some of your plan for you (--keep) ", flush=True)
            time.sleep(min(wait, 1800))
            if wait > 1800:
                continue
            return

    def _call(self, system, prompt):
        name = self.room.parent / f"{abs(hash(system))}.txt"
        with self.lock:
            if not name.exists():
                name.write_text(system, encoding="utf-8")
        args = [self.exe, "-p", "--model", OPUS, "--effort", self.effort, "--tools", "", "--safe-mode", "--strict-mcp-config", "--no-session-persistence",
                "--system-prompt-file", str(name), "--output-format", "stream-json", "--verbose"]
        try:
            p = subprocess.run(args, input=prompt, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900, env=self.env, cwd=self.room)
        except subprocess.TimeoutExpired:
            return None, "no answer in 15 minutes"
        result = {}
        for line in p.stdout.splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("type") == "rate_limit_event":
                for k, x in ((e.get("rate_limit_info") or {}).get("unifiedWindows") or {}).items():
                    try:
                        self.plan[k] = (float(x["utilization"]), float(x["resetsAt"]))
                    except (KeyError, TypeError, ValueError):
                        pass
            elif e.get("type") == "result":
                result = e
        u = result.get("usage") or {}
        with self.lock:
            self.calls += 1
            self.tokens += sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"))
        if not result or result.get("is_error"):
            return None, (str(result.get("result") or "") + " " + p.stderr).strip()[:300] or "no reason given"
        return result.get("result") or "", None

    def ask(self, system, prompt, good):
        """One answer as JSON that `good` accepts. `good` returns what is wrong with it, or None."""
        why, extra = "", ""
        for n in range(6):
            self.rest()
            text, why = self._call(system, prompt + extra)
            if text is None:
                low = why.lower()
                if "log in" in low or "login" in low or "authenticate" in low or "selected model" in low or "unknown option" in low:
                    raise Stop(f"Claude Code says: {why}")
                if re.search(r"you've (hit|reached) your", low):
                    print(f"\n    {why}. Trying again in half an hour. ", flush=True)
                    time.sleep(1800)
                else:
                    time.sleep(20 * (n + 1))
                continue
            try:
                d = json.loads(text[text.find("{"):text.rfind("}") + 1])
                why = good(d)
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                why = f"not the JSON asked for ({e})"
            if not why:
                return d
            extra = f"\n\nYour last answer could not be used: {why}. Answer again, in full."
        raise Stop(f"The table gave no usable answer six times: {why}")


# ------------------------------------------------------------------ the writer

class Writer:
    def __init__(self, url, think):
        self.url, self.think = url.rstrip("/"), think

    def write(self, prompt):
        on = self.think != "off"
        body = dict(messages=[dict(role="system", content=WRITER), dict(role="user", content=prompt)], temperature=1.0, top_p=0.95, top_k=20,
                    max_tokens=8000 if on else 1500, chat_template_kwargs={"enable_thinking": on, **({"reasoning_effort": self.think} if on else {})})
        req = urllib.request.Request(self.url + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
        for _ in range(4):
            try:
                with urllib.request.urlopen(req, timeout=3600) as r:
                    c = json.load(r)["choices"][0]
            except urllib.error.HTTPError as e:
                raise Stop(f"llama-server refused: {e.code} {e.read().decode(errors='replace')[:300]}")
            except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
                raise Stop(f"Cannot reach the writer at {self.url} ({e}). Is the llama-server window still open?")
            text = (c["message"].get("content") or "").split("</think>")[-1].strip()
            if text and c.get("finish_reason") != "length":
                return text
        raise Stop("The writer gave nothing usable four times running.")


# ------------------------------------------------------------------ the book

def chapters(md):
    out, part, land, name, buf = [], "", "", None, []

    def close():
        if name:
            text = "\n".join(buf).strip()
            entries, order = {}, []
            for para in re.split(r"\n\s*\n", text):
                m = re.match(r"\*\*(.+?)\*\*\s*(.*)", para.strip(), re.S)
                k, v = (m[1].rstrip("."), m[2]) if m else ("Opening", para.strip())
                k = "Their own map" if k.startswith("Their own map") else k
                if m and k == "Their own map":
                    v = m[1].split(",", 1)[-1].strip().rstrip(".") + ". " + v
                entries[k] = (entries[k] + "\n" + v) if k in entries else v
            out.append(dict(people="PEOPLES" in part, part=part, land=land, name=name, text=text, entries=entries))

    for line in md.splitlines():
        m = re.match(r"(#{1,2}) (.+)", line)
        if not m:
            buf.append(line)
            continue
        close()
        name, buf = None, []
        if m[1] == "##":
            name = m[2].strip()
        elif m[2].startswith("PART"):
            part = m[2].strip()
        else:
            land = m[2].strip()
    close()
    for c in out:
        c["key"] = c["name"] if c["people"] else "empty: " + c["name"]
    return out


NUM = "three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
VALUE = {w: str(i) for i, w in enumerate(NUM, 3)}
BIG = {"thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "hundred", "thousand", "million"}


def numbers(t):
    return {VALUE.get(w, w) for w in re.findall(r"[a-z]+|\d+", t.lower()) if w in VALUE or w in BIG or (w.isdigit() and int(w) > 2)}


def slips(new, c, target):
    """Faults a program can see. They go back to the writer before the table is troubled, which costs nothing."""
    bad = []
    n = len(new.split())
    if n < target * .5 or n > target * 1.7:
        bad.append(f"It has {n} words. It should have about {target}.")
    known = set(re.findall(r"[a-z]+", (c["text"] + " " + c["name"] + " " + c["land"]).lower()))
    names = sorted({m[0] for m in re.finditer(r"(?<=[a-z,;] )[A-Z][a-z]{2,}", new) if not {m[0].lower(), m[0].lower().rstrip("s"), m[0].lower() + "s"} & known})
    if names:
        bad.append("These names are not in the facts: " + ", ".join(names) + ". Take them out.")
    extra = sorted(numbers(new) - numbers(c["text"]))
    if extra:
        bad.append("These numbers are not in the facts: " + ", ".join(extra) + ". Take them out.")
    if re.search(r"^\s*(#|[-*] )|\*\*", new, re.M):
        bad.append("It has headings, bullets or bold. Use ordinary paragraphs only.")
    if any(not re.search(r"[.!?:…][\"'”’)]*$", x) for x in re.split(r"\n\s*\n", new.strip())):
        bad.append("A paragraph breaks off without a full stop. Finish it.")
    return bad


def make_plan(table, c, done, chs):
    used = [f"- {d['name']}: {done[d['key']]['plan']['teller']}" for d in chs if d["key"] in done and d["key"] != c["key"]][-30:]
    who = ("A teller for the chapter: an ordinary person with a reason to know this place, from inside it or outside, and with a way of seeing it that suits it. Say in two or three sentences what they notice, what they do not care about, what they think of the people there, and how their sentences go. Not a wit. No dialect or catchphrases. Invent nothing about the place in describing them: the voice must be one that can be kept up with the facts below and no others."
           if c["people"] else
           "The teller: a plain compiler who sets the accounts side by side and favours nobody. Say in two or three sentences how they write, and then, for each explorer or neighbour quoted, how that one person speaks, so that no two sound alike.")
    prompt = f"""Plan the chapter on {c['name']}{', in ' + c['land'] if c['people'] else ', where nobody lives'}.

1. {who}
2. Four to six sections. Do not follow the first draft's order or keep one box to a section. Put together what belongs together in this place, and begin with what this teller would tell first. Give the thing that matters most here the most room.
3. For each section, its facts, rewritten in fresh words as bare statements, with every joke, neat remark and flourish taken out. Make each one clear to somebody who has never heard of the place; where the first draft is vague, leave out the vague part. Add nothing. Keep every name, number and "people say". Mark what is a claim, belief or story, and whose. A tall tale or a joke that people there really tell is a fact about them, and may stay as a story they tell.
4. What to leave out: small things that make this chapter like all the others. A quarter of the entries at most. Keep what the place is, who lives there and how they came, what they sell and lack, who decides, their neighbours, what kills people, their map's name, and what nobody can explain, wherever the first draft has these.

{'Tellers already used, so choose somebody unlike them:' + chr(10) + chr(10).join(used) if used else 'This is the first chapter planned.'}

THE FIRST DRAFT
{chr(10).join(f'[{k}] {v}' for k, v in c['entries'].items())}

Answer with one JSON object and nothing else: {{"teller": "...", "sections": [{{"about": "a few words", "entries": ["names in square brackets above"], "facts": ["..."], "words": 120 to 260}}], "left_out": ["names in square brackets"]}}. Every bracketed name must appear in at least one section or in left_out."""

    def good(d):
        s = d["sections"]
        if not isinstance(d["teller"], str) or not 4 <= len(s) <= 6:
            return "there must be a teller and four to six sections"
        for x in s:
            if not x["entries"] or not x["facts"] or not isinstance(x["words"], int) or not isinstance(x["about"], str):
                return "each section needs about, entries, facts and words"
        got = {k for x in s for k in x["entries"]} | set(d["left_out"])
        if got - set(c["entries"]):
            return "no such entries: " + ", ".join(sorted(got - set(c["entries"])))
        if set(c["entries"]) - got:
            return "not placed: " + ", ".join(sorted(set(c["entries"]) - got))
        if len(d["left_out"]) > len(c["entries"]) / 4:
            return "too much is left out"
    d = table.ask(EDITOR, prompt, good)
    for x in d["sections"]:
        x["words"] = min(260, max(120, x["words"]))
    return d


def notes_text(notes):
    return "\n".join(f"- {'“' + n['quote'] + '”: ' if n['quote'] else ''}{n['wrong']} {n['do']}" for n in notes)


def task(c, plan, i, before, lessons):
    s = plan["sections"][i]
    return f"""The chapter is about {c['name']}. {'This is its beginning, so say what the place is.' if i == 0 else 'It is under way.'}

THE TELLER
{plan['teller']}

{'WHAT THE TABLE HAS HAD TO TELL YOU BEFORE' + chr(10) + chr(10).join('- ' + x for x in lessons) + chr(10) + chr(10) if lessons else ''}{'THE CHAPTER SO FAR' + chr(10) + before + chr(10) + chr(10) if before else ''}FACTS FOR THIS SECTION ({s['about']}), in any order that reads well
{chr(10).join('- ' + f for f in s['facts'])}

"""


def draft(writer, c, plan, i, before, lessons, old=None, order=None):
    s, base = plan["sections"][i], task(c, plan, i, before, lessons)
    if old:
        ask = f"YOUR LAST VERSION\n{old}\n\nWHAT MUST CHANGE\n{order}\n\nWrite the section again with these put right. Leave alone what nobody complained of. About {s['words']} words."
    else:
        ask = f"Write this section, about {s['words']} words. {'Follow on from the chapter so far without repeating it.' if before else ''}"
    text = best = writer.write(base + ask)
    bad = least = slips(text, c, s["words"])
    for _ in range(3):
        if not bad:
            break
        text = writer.write(base + f"YOUR LAST VERSION\n{text}\n\nWHAT MUST CHANGE\n" + (order + "\n" if order else "") + "\n".join("- " + b for b in bad) + "\n\nWrite the section again.")
        bad = slips(text, c, s["words"])
        if len(bad) < len(least):
            best, least = text, bad
    return best, least


def judge(table, who, c, plan, i, before, text, flagged, mine, near, ruled):
    """One critic, one text. They do not see what the others say. `mine` is what this critic said of the version before."""
    s = plan["sections"][i]
    source = "\n".join(f"[{k}] {c['entries'][k]}" for k in s["entries"])
    L = [f"The chapter: {c['name']}{', in ' + c['land'] if c['people'] else ', a place where nobody lives'}. This is section {i + 1} of {len(plan['sections'])}."]
    if who in ("Keeper", "Cutter", "Local"):
        L.append("THE FIRST DRAFT OF WHAT IS IN THIS SECTION\n" + source)
    if who not in ("Keeper", "Reader"):
        L.append("ALL THE FACTS THE WRITER HAS FOR THIS SECTION\n" + "\n".join("- " + f for f in s["facts"]))
    if who == "Keeper":
        L.append("THE PLAN FOR THIS SECTION\n" + "\n".join("- " + f for f in s["facts"]))
        L.append("THE REST OF THE FIRST DRAFT, for checking only; do not ask for these here\n" + "\n".join(f"[{k}] {v}" for k, v in c["entries"].items() if k not in s["entries"]))
        if flagged:
            L.append("A PROGRAM NOTICED, and may be wrong\n" + "\n".join("- " + f for f in flagged))
    if who == "Ear":
        L.append("THE TELLER OF THIS CHAPTER\n" + plan["teller"])
        if near:
            L.append("HOW SECTIONS OF OTHER CHAPTERS BEGIN AND END\n" + "\n".join(near))
    if before:
        L.append("THE CHAPTER SO FAR, which is not being judged\n" + before)
    if mine:
        L.append("THE VERSION YOU JUDGED LAST\n" + mine["text"] + "\n\nWHAT YOU SAID OF IT\n" + (notes_text(mine["notes"]) or "You approved it."))
    if ruled:
        L.append("THE EDITOR HAS RULED\n" + "\n".join("- " + x for x in ruled))
    L.append("THE SECTION TO JUDGE\n" + text)
    L.append(VERDICT)
    asked = []

    def good(d):
        if not isinstance(d["approve"], bool) or not isinstance(d["notes"], list):
            return "approve must be true or false, and notes a list"
        if d["approve"] == bool(d["notes"]):
            return "if you approve there are no notes, and if you do not there is at least one"
        for n in d["notes"]:
            if not all(isinstance(n[k], str) for k in ("quote", "wrong", "do")):
                return "each note needs quote, wrong and do"
        if mine and who != "Keeper" and not asked:  # sent back once; what they then say stands
            old = [n["quote"] for n in d["notes"] if n["quote"] and n["quote"] in mine["text"] and not any(n["quote"] in m["quote"] or m["quote"] in n["quote"] for m in mine["notes"] if m["quote"])]
            if old:
                asked.append(1)
                return "these words were in the version you judged last and you let them pass: " + " / ".join(old) + ". Keep such a note only if the changes round them have made them wrong"
    job = EXPLORER if who == "Local" and not c["people"] else CRITICS[who]
    d = table.ask(CRITIC + job, "\n\n".join(L), good)
    return dict(text=text, notes=d["notes"][:3])


def paragraphs(text):
    return [x.strip() for x in re.split(r"\n\s*\n", text) if x.strip()]


def settle(table, c, plan, i, text, said, log=(), ruled=()):
    """The editor turns the critics' notes into orders for single paragraphs, and rules where they cannot all be met."""
    ps = paragraphs(text)

    def good(d):
        if not isinstance(d["whole"], str) or not all(isinstance(x, str) for x in d["rulings"]):
            return "whole must be a string and rulings a list of sentences"
        for x in d["orders"]:
            if not (isinstance(x["from"], int) and isinstance(x["to"], int) and 1 <= x["from"] <= x["to"] <= len(ps) and isinstance(x["do"], str) and isinstance(x["cut"], bool)):
                return f"each order needs from and to (paragraphs 1 to {len(ps)}), cut and do"
        o = sorted(d["orders"], key=lambda x: x["from"])
        if any(p["to"] >= q["from"] for p, q in zip(o, o[1:])):
            return "orders overlap: put those paragraphs in one order"
        if not d["whole"] and not o and not d["rulings"]:
            return "nothing is ordered"
    return table.ask(EDITOR, f"""The table has sent back a section of the chapter on {c['name']}. Turn their notes into orders for the writer. Paragraphs you do not name stay exactly as they are, so name as few as will do.

- An order covers one paragraph, or several next to each other that must be written together. Say what to change, quoting the words. Do not write the new wording. A paragraph that should go is cut.
- Merge notes that ask for the same thing. Meet every note, unless two pull against each other or one asks for something that is not in the facts. Then rule on it, and give the ruling in one sentence that names the critic. Facts win over style. Where CUTTER and STORYTELLER pull apart, keep the life and cut the cleverness.
- Look at the earlier notes. If one critic asks for what another had taken out, or the same words keep coming back, it will go round for ever: end it now with a ruling. You may rule that a small fact is left out, or that wording stands. All the critics are bound by it.
- Only if the section is wrong as a whole, so that it cannot be mended paragraph by paragraph, say so in "whole" and give no orders. Otherwise "whole" is empty.

THE TELLER
{plan['teller']}

ALL THE FACTS FOR THE SECTION
{chr(10).join('- ' + f for f in plan['sections'][i]['facts'])}

THE SECTION
{chr(10).join(f'[{n}] {p}' for n, p in enumerate(ps, 1))}

{'EARLIER NOTES, oldest first' + chr(10) + chr(10).join(f'version {n}, {w}: {notes_text(x)}' for n, e in list(enumerate(log, 1))[-6:] for w, x in e['said'].items()) + chr(10) + chr(10) if log else ''}{'YOUR RULINGS SO FAR' + chr(10) + chr(10).join(ruled) + chr(10) + chr(10) if ruled else ''}THE NOTES NOW
{chr(10).join(who.upper() + chr(10) + notes_text(n) for who, n in said.items())}

Answer with one JSON object and nothing else: {{"orders": [{{"from": 2, "to": 2, "cut": false, "do": "..."}}], "whole": "", "rulings": []}}""", good)


def mend(writer, c, plan, i, before, lessons, text, d):
    """Write again only the paragraphs that were sent back. The others are not touched."""
    if d["whole"]:
        return draft(writer, c, plan, i, before, lessons, text, "- " + d["whole"])
    ps, base = paragraphs(text), task(c, plan, i, before, lessons)
    for o in sorted(d["orders"], key=lambda x: -x["from"]):
        a, b = o["from"] - 1, o["to"]
        if o["cut"]:
            ps[a:b] = []
            continue
        piece, want = "\n\n".join(ps[a:b]), len(" ".join(ps[a:b]).split())
        ask = (base + "THE SECTION AS IT STANDS\n" + "\n\n".join(ps) + "\n\nTHE PART TO WRITE AGAIN\n" + piece + "\n\nWHAT MUST CHANGE IN IT\n" + o["do"]
               + "\n\nWrite only that part again, to stand in the same place. Leave alone what is not complained of, and do not repeat what the other paragraphs say.")
        best, least = None, None
        for _ in range(3):
            new = writer.write(ask)
            bad = [x for x in slips(new, c, max(want, 40)) if not x.startswith("It has") or len(new.split()) > want * 2 + 40]
            if best is None or len(bad) < len(least):
                best, least = new, bad
            if not bad:
                break
        ps[a:b] = paragraphs(best)
    text = "\n\n".join(ps)
    return text, slips(text, c, plan["sections"][i]["words"])


def section(table, writer, c, plan, i, before, lessons, near, rounds):
    """Write, judge, write again, until all six approve the same text or the rounds run out."""
    text = order = None
    last, log, best, since, ruled = {}, [], None, 0, []
    for r in range(1, rounds + 1):
        if since >= FRESH:
            text, last, since = None, {}, 0  # it is going nowhere: a new start, keeping what was learned
            learned = lessons + ["In this section, last time: " + x for x in ([order["whole"]] if order["whole"] else [o["do"] for o in order["orders"]])[:4]]
            text, flagged = draft(writer, c, plan, i, before, learned)
        elif text:
            text, flagged = mend(writer, c, plan, i, before, lessons, text, order)
        else:
            text, flagged = draft(writer, c, plan, i, before, lessons)
        since += 1
        # Those who objected look first. The rest are only asked once they are satisfied, but everybody must pass this very text.
        first = [w for w in CRITICS if w in last and last[w]["notes"]] or list(CRITICS)
        said, passed = {}, []
        for group in (first, [w for w in CRITICS if w not in first]):
            if not group or said:
                continue
            with ThreadPoolExecutor(len(CRITICS)) as pool:
                got = list(pool.map(lambda w: (w, judge(table, w, c, plan, i, before, text, flagged, last.get(w), near, ruled)), group))
            for w, v in got:
                last[w] = v
                if v["notes"]:
                    said[w] = v["notes"]
                else:
                    passed.append(w)
        log.append(dict(text=text, passed=passed, said=said))
        print(f"[{'all six' if len(passed) == len(CRITICS) else 'back from ' + ', '.join(said)}] ", end="", flush=True)
        if len(passed) == len(CRITICS):
            return dict(text=text, approved=True, log=log)
        weight = sum(len(n) for n in said.values())
        if best is None or weight < best[0]:
            best = (weight, text)
        if r < rounds:
            order = settle(table, c, plan, i, text, said, log[:-1], ruled)
            ruled = (ruled + order["rulings"])[-6:]
            log[-1]["rulings"] = order["rulings"]
    return dict(text=best[1], approved=False, log=log)


def learn(table, lessons, ch):
    """What the writer keeps being told, kept short, so that later chapters need fewer rounds."""
    notes = [f"{w}: {n['wrong']} {n['do']}" for s in ch["sections"] for e in s["log"] for w, ns in e["said"].items() for n in ns]
    if not notes:
        return lessons
    d = table.ask(EDITOR, f"""Keep the writer's list of standing lessons: at most ten, one plain sentence each, useful in any chapter. Change it only for faults that came up more than once. Nothing about one place's facts.

THE LIST NOW
{chr(10).join('- ' + x for x in lessons) or '(empty)'}

WHAT THE CRITICS SAID DURING THE LAST CHAPTER
{chr(10).join('- ' + n for n in notes[-60:])}

Answer with one JSON object and nothing else: {{"lessons": ["..."]}}""", lambda d: None if all(isinstance(x, str) for x in d["lessons"]) else "lessons must be sentences")
    return d["lessons"][:10]


# ------------------------------------------------------------------ keeping it

def save(out, state, chs):
    out.mkdir(parents=True, exist_ok=True)

    def put(name, text):
        t = out / (name + ".tmp")
        t.write_text(text, encoding="utf-8")
        t.replace(out / name)
    put("state.json", json.dumps(state, ensure_ascii=False, indent=1))
    L, stuck, part, land = ["# The Traveller's Encyclopedia", "", "Second draft. Written with Hemmingway-1.5.", ""], [], "", ""
    for c in chs:
        ch = state["chapters"].get(c["key"])
        if not ch or not ch["sections"]:
            continue
        if c["part"] != part:
            L += [f"# {c['part']}", ""]
            part = c["part"]
        if c["people"] and c["land"] != land:
            L += [f"# {c['land']}", ""]
            land = c["land"]
        L += [f"## {c['name']}", ""]
        for n, s in enumerate(ch["sections"], 1):
            L += [s["text"], ""]
            if not s["approved"]:
                e = s["log"][-1]
                stuck += [f"## {c['name']}, section {n}", "", s["text"], "", "Last objections:", ""] + [f"**{w}**\n{notes_text(x)}\n" for w, x in e["said"].items()]
        T = [f"# The table on {c['name']}", "", f"Teller: {ch['plan']['teller']}", "", "Left out: " + (", ".join(ch["plan"]["left_out"]) or "nothing"), ""]
        for n, s in enumerate(ch["sections"], 1):
            T += [f"## Section {n}: {ch['plan']['sections'][n - 1]['about']}", ""]
            for r, e in enumerate(s["log"], 1):
                T += [f"### Version {r}", "", e["text"], "", "Passed: " + (", ".join(e["passed"]) or "nobody"), ""] + [f"**{w}**\n{notes_text(x)}\n" for w, x in e["said"].items()] + ["**Editor's ruling:** " + x + "\n" for x in e.get("rulings", [])]
        (out / "talk").mkdir(exist_ok=True)
        put("talk/" + re.sub(r"[^A-Za-z0-9]+", "_", c["key"]).strip("_") + ".md", "\n".join(T))
    put("Second_Draft.md", "\n".join(L))
    put("Not_Approved.md", "# Sections the table did not approve\n\n" + ("\n".join(stuck) or "None.") + "\n")


def status(state, chs):
    S = [s for ch in state["chapters"].values() for s in ch["sections"]]
    whole = [c for c in chs if (h := state["chapters"].get(c["key"])) and len(h["sections"]) == len(h["plan"]["sections"])]
    print(f"{len(whole)} of {len(chs)} chapters written. {sum(s['approved'] for s in S)} sections approved by all six, {sum(not s['approved'] for s in S)} not approved.")
    if S:
        print(f"{sum(len(s['log']) for s in S) / len(S):.1f} versions a section. {state['calls']} calls to the table, {state['tokens'] / 1e6:.2f} million tokens.")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--book", type=Path, default=HERE / "Travellers_Encyclopedia.md")
    a.add_argument("--out", type=Path, default=HERE / "out")
    a.add_argument("--url", default="http://127.0.0.1:8080", help="where llama-server is")
    a.add_argument("--try", dest="sample", action="store_true")
    a.add_argument("--only", nargs="+", metavar="NAME")
    a.add_argument("--again", action="store_true", help="take up the sections that were not approved")
    a.add_argument("--status", action="store_true")
    a.add_argument("--rounds", type=int, default=10, help="versions of a section before the table gives up")
    a.add_argument("--think", choices=["off", "low", "medium", "xhigh"], default="off", help="let the writer think first; slower")
    a.add_argument("--effort", choices=["low", "medium", "high"], default="medium", help="how hard the table thinks")
    a.add_argument("--keep", type=float, default=30, help="percent of your Claude plan never to touch")
    a = a.parse_args()
    chs = chapters(a.book.read_text(encoding="utf-8"))
    f = a.out / "state.json"
    state = json.loads(f.read_text(encoding="utf-8")) if f.exists() else dict(chapters={}, lessons=[], calls=0, tokens=0)
    if a.status:
        return status(state, chs)
    want = {w.lower() for w in (a.only or (TRY if a.sample else []))}
    if want - {c["name"].lower() for c in chs}:
        sys.exit("No chapter called: " + ", ".join(sorted(want - {c["name"].lower() for c in chs})))
    done, table = state["chapters"], None

    def keep():
        if table:
            state["calls"] += table.calls
            state["tokens"] += table.tokens
            table.calls = table.tokens = 0
        save(a.out, state, chs)
    try:
        table, writer = Table(a.effort, a.keep / 100), Writer(a.url, a.think)
        table.check()
        for at, c in enumerate(chs):
            if want and c["name"].lower() not in want:
                continue
            ch = done.get(c["key"])
            if ch and len(ch["sections"]) == len(ch["plan"]["sections"]) and not (a.again and any(not s["approved"] for s in ch["sections"])):
                continue
            print(f"\n{c['name']}", flush=True)
            if not ch:
                ch = done[c["key"]] = dict(plan=make_plan(table, c, done, chs), sections=[])
                keep()
            near = []
            for d in [d for d in chs if d["key"] in done and d["key"] != c["key"]][-6:]:
                for s in done[d["key"]]["sections"][:3]:
                    q = re.split(r"(?<=[.!?])\s+", s["text"].strip())
                    near.append(f"- {d['name']}: “{q[0]}” ... “{q[-1]}”")
            for i, p in enumerate(ch["plan"]["sections"]):
                have = ch["sections"][i] if i < len(ch["sections"]) else None
                if have and (have["approved"] or not a.again):
                    continue
                print(f"  {i + 1}. {p['about']}: ", end="", flush=True)
                t = time.time()
                before = "\n\n".join(s["text"] for s in ch["sections"][:i])
                s = section(table, writer, c, ch["plan"], i, before, state["lessons"], near, a.rounds)
                ch["sections"][i:i + 1] = [s]
                keep()
                print(f"{'approved' if s['approved'] else 'NOT approved'}, {len(s['log'])} versions, {(time.time() - t) / 60:.0f} min", flush=True)
            state["lessons"] = learn(table, state["lessons"], ch)
            keep()
    except KeyboardInterrupt:
        print("\nStopped. The same command carries on.")
    except Stop as e:
        print(f"\n{e}\nThe same command carries on.")
    keep()
    print()
    status(state, chs)
    if table and table.plan:
        print("Your plan: " + ", ".join(f"{k.replace('_', ' ')} {u:.0%} used" for k, (u, _) in table.plan.items()))
    print(a.out / "Second_Draft.md")


if __name__ == "__main__":
    main()
