"""Skills that have been given another name. Whatever was written under the old one, in a save or in a packet, is read as the new one."""
import json

NOW = {"woodcraft": "fieldcraft"}  # it was taken for working wood


def text(t):
    """In stored lists and tables only the name standing alone is a skill. In anything said or told it is a word, and stays."""
    for a, b in NOW.items():
        t = t.replace(f'"{a}"', f'"{b}"')
    return t


def packet(d):
    return json.loads(text(json.dumps(d))) if d else d


HELD = (("meta", "value"), ("places", "details"))


def old(w):
    return any(w.val(f"SELECT 1 FROM {t} WHERE instr({c}, ?) LIMIT 1", f'"{a}"') for t, c in HELD for a in NOW)


def rename(w):
    """Levels, practice, the day's tries and everything else kept under the old name go on as they were under the new one."""
    for t, c in HELD:
        for a in NOW:
            for r in w.all(f"SELECT rowid AS _r, {c} AS v FROM {t} WHERE instr({c}, ?)", f'"{a}"'):
                w.x(f"UPDATE {t} SET {c}=? WHERE rowid=?", text(r["v"]), r["_r"])
