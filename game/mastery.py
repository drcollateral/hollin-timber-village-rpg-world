"""How good the makers of the world are at what they do. Nobody decides how many masters there are: it is what comes of the lives people have led.

A life at a craft is run a year at a time. Whoever taught them can bring them nearly as far as they went themselves. After that a hand improves only on work
that is harder than it is used to, and most work is ordinary, so nearly everybody levels off. Better hands are brought harder work. Old age takes a little back.
The same rule goes on running, a week at a time, for as long as the game is played."""
import json

from . import rules

START, STAY = 13, 7   # the age most are bound to somebody, and how many years they stay
TEACH, STRETCH, FADE = .20, .10, .05


def nature(w, nid):
    """What dice settle about somebody for good: how quick their hands are, and how far out of their way they go for hard work."""
    r = rules.rng(w, "nature", nid)
    return dict(gift=max(.4, min(1.8, r.gauss(1, .25))), drive=r.gauss(0, 1))


def year(s, age, began, taught_by, gift, drive, extra=0):
    """What one year does to a level. extra: harder work that came by some other way."""
    gain = 0
    if age - began < STAY:
        gain += TEACH * gift * max(0, taught_by - .5 - s)
    work = 2.4 + .6 * s + .7 * drive + extra  # how hard the usual run of their work is
    gain += STRETCH * gift * max(0, work - s)
    return max(1, min(10, s + gain - (FADE if age > 55 else 0)))


def level_at(n, own, taught_by, began=START):
    s = 1.0
    for age in range(began, max(began, n["age"])):
        s = year(s, age, began, taught_by, own["gift"], own["drive"])
    return s


def teacher_of(w, n, craft):
    """How good whoever taught them was: an older maker of the same craft near by, if there is one, or else somebody gone by now, who had a life at it too."""
    r = rules.rng(w, "bound to", n["id"])
    s = 3.0
    for back in (2, 1):  # their teacher's teacher, then their teacher
        s = level_at(dict(age=r.randint(32, 62)), dict(gift=max(.4, min(1.8, r.gauss(1, .25))), drive=r.gauss(0, 1)), s)
    known = w.get("working", {})
    near = [known[o["id"]]["s"] for o in w.all("SELECT id FROM npcs WHERE home=? AND age>=? ORDER BY age DESC", n["home"], n["age"] + 14) if o["id"] in known and known[o["id"]]["craft"] == craft]
    return max([s] + near) if n["age"] < 25 else s


def begin(w, n, craft, settled=None):
    """The state of one maker now. settled: a level the world has already shown, which stands."""
    own, all_ = nature(w, n["id"]), w.get("working", {})
    t = teacher_of(w, n, craft)
    s = settled + .4 if settled else level_at(n, own, t)
    all_[n["id"]] = dict(s=round(s, 3), craft=craft, taught=round(t, 2), **{k: round(v, 3) for k, v in own.items()})
    w.set("working", all_)
    return int(s)


def week(w):
    """A week more at the bench or the fire, for everybody who has one."""
    all_, levels = w.get("working", {}), w.get("makers", {})
    for n in w.all("SELECT id, age, doing, place FROM npcs"):
        d = all_.get(n["id"])
        if d and n["doing"] != "dead":
            d["s"] = round(d["s"] + (year(d["s"], n["age"], START, d["taught"], d["gift"], d["drive"], d.pop("extra", 0)) - d["s"]) / 52, 4)
            levels[n["id"]] = int(d["s"])
    w.set("working", all_)
    w.set("makers", levels)


def stretched(w, nid, by):
    """They have had something in hand that asked more of them than usual."""
    all_ = w.get("working", {})
    if nid in all_:
        all_[nid]["extra"] = by
        w.set("working", all_)
