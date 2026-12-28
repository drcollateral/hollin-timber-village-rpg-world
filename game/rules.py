"""Clock, calendar, light, weather words and dice. Pure functions of the world seed, so the same save replays the same way."""
import hashlib
import random

MONTHS = ["Thaw", "Mud", "Sowing", "Leaf", "Shearing", "Hay", "Harvest", "Nutting", "Slaughter", "Frost", "Deepwinter", "Lean"]
MEAN_TEMP = [3, 6, 9, 13, 16, 18, 16, 11, 6, 1, -2, 0]
SUNRISE = [6.9, 6.2, 5.4, 4.7, 4.1, 3.9, 4.4, 5.4, 6.3, 7.2, 7.9, 7.6]
SUNSET = [17.6, 18.4, 19.2, 20.0, 20.6, 20.8, 20.1, 18.9, 17.7, 16.6, 16.1, 16.7]
SKILLS = ["woodwork", "bonework", "leatherwork", "needlework", "clay and stone", "metalwork", "cooking", "timber", "fieldcraft", "labour", "notice", "footing", "fighting", "shooting", "healing"]
DIFFICULTY = {"easy": 8, "ordinary": 11, "hard": 14, "very_hard": 17, "extreme": 20}


def rng(world, *key):
    h = hashlib.sha256("|".join([str(world.get("seed"))] + [str(k) for k in key]).encode()).digest()
    return random.Random(int.from_bytes(h[:8], "big"))


def roll(world, stream, bonus, dc):
    """2d10 + bonus against a target number. A bell curve: skill matters more than luck."""
    n = world.get("rolls", 0) + 1
    world.set("rolls", n)
    r = rng(world, "dice", stream, n)
    a, b = r.randint(1, 10), r.randint(1, 10)
    total = a + b + bonus
    return dict(dice=[a, b], bonus=bonus, total=total, dc=dc, margin=total - dc, ok=total >= dc)


def day(minute):
    return minute // 1440


def tod(minute):
    return minute % 1440


def date(world, minute):
    n = world.get("start_dom") - 1 + day(minute)
    m = (world.get("start_month") - 1 + n // 30) % 12
    return m, n % 30 + 1


def is_rest(minute):
    return day(minute) % 7 == 6


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def clock(minute):
    t = tod(minute)
    return f"{t // 60}:{t % 60:02d}"


def stamp(world, minute):
    m, d = date(world, minute)
    return f"{ordinal(d)} of {MONTHS[m]}, {clock(minute)}"


def light(world, minute):
    m, _ = date(world, minute)
    h = tod(minute) / 60
    up, down = SUNRISE[m], SUNSET[m]
    if up + .5 <= h <= down - .5:
        return "daylight"
    if up - .6 <= h <= down + .6:
        return "half light"
    return "dark"


def temperature(world, minute, weather):
    m, _ = date(world, minute)
    h = tod(minute) / 60
    swing = [6.5, 5, 3.5, 2.5][weather["cloud"]]
    curve = 1 - abs(((h - 15) % 24) - 12) / 6  # +1 near 3am, -1 at 3pm
    return round(MEAN_TEMP[m] + weather["offset"] - swing * curve * 1.0, 1)


def step_weather(world, w, minute):
    """Advance the weather by one hour."""
    r = rng(world, "weather", minute // 60)
    m, _ = date(world, minute)
    h = tod(minute) / 60
    w = dict(w)
    if r.random() < .22:
        w["cloud"] = max(0, min(3, w["cloud"] + r.choice([-1, -1, 1, 1, 2, -2])))
    if r.random() < .30:
        w["blow"] = max(0, min(6, w["blow"] + r.choice([-2, -1, -1, 1, 1, 2])))
    night = not SUNRISE[m] < h < SUNSET[m]
    w["wind"] = max(0, w["blow"] - (2 if night and w["cloud"] < 2 else 0))
    if w["cloud"] >= 2 and r.random() < (.14 if w["cloud"] == 2 else .30):
        w["rain"] = r.choice([1, 1, 1, 2, 2, 3])
    elif r.random() < .45:
        w["rain"] = 0
    if minute % 1440 < 60:
        w["offset"] = round(max(-6, min(6, w["offset"] * .7 + r.uniform(-2.5, 2.5))), 1)
    w["dry_hours"] = 0 if w["rain"] else w["dry_hours"] + 1
    return w


def weather_words(world, minute, w):
    t = temperature(world, minute, w)
    feel = "bitter cold" if t < -4 else "freezing" if t < 1 else "cold" if t < 7 else "cool" if t < 12 else "mild" if t < 18 else "warm" if t < 24 else "hot"
    wind = ["dead still", "hardly a breath of wind", "a light breeze", "a steady breeze", "a fresh wind", "a strong wind", "a gale"][w["wind"]]
    if w["rain"]:
        fall = ("light snow", "snow", "heavy snow") if t < 1 else ("drizzle", "rain", "hard rain")
        sky = fall[w["rain"] - 1]
    else:
        sky = ["clear", "patchy cloud", "cloudy", "overcast"][w["cloud"]]
    return f"{feel}, {sky}, {wind}"


def money(copper):
    """A hundred copper to the silver, a hundred silver to the gold. Everything is counted in copper underneath."""
    c = max(0, round(copper))
    return " ".join(f"{n} {word}" for n, word in ((c // 10000, "gold"), (c // 100 % 100, "silver"), (c % 100, "copper")) if n) or "0 copper"
