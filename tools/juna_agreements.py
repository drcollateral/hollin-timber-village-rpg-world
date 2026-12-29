"""Recreate published agreements on a new copy. Never overwrite a save."""
import argparse
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from game import agreements, people, rules
from game.db import World


def restore(w):
    if w.turn != 106 or w.minute != 14090 or w.me["name"] != "Juna" or w.get("agreements"):
        raise ValueError("Expected the unmodified turn 106 example")
    carrier, maker, carver = "k25oyelle", "k25ilario", "k25quiteria"
    water = w.one("SELECT id FROM prices WHERE seller=? AND name='jar of sweet water'", carrier)["id"]
    rafts = w.one("SELECT id FROM prices WHERE seller=? AND name='set of llama foot rafts'", maker)["id"]
    home = w.val("SELECT holder_id FROM items WHERE name='mirror board' AND holder_type='place' AND owner='player'")
    if not home:
        raise ValueError("Could not identify the player's home")
    day = rules.day(w.minute) + 1
    dawn = day * 1440
    book = agreements.current(w)
    for owner, name, terms in [(carrier, "water jar", dict(due=dawn + 1200)),
                               ("k169veronka", "filled fat lamp", dict(condition="when Nazario is found"))]:
        item = w.one("SELECT id FROM items WHERE holder_type='player' AND owner=? AND name=?", owner, name)
        book["loans"].append(dict(npc=owner, item=item["id"], **terms))
    job = next(j for j in w.get("jobs") if j["id"] == 11 and j["npc"] == carrier and not j["done"])
    w.set("jobs", [j for j in w.get("jobs") if j["id"] != job["id"]])
    book.update(fitting=dict(job=job, maker=maker, cost=260, stock=rafts, water=water, jar=book["loans"][0]["item"],
                             state="waiting", start=dawn + 480, end=dawn + 600),
                evening=dict(npc="k203maite", place=home))
    book["rounds"].append(dict(npc=carrier, price=water, last=day - 1))
    agreements.tariff(w, water, dawn, 1, 3, 5)
    line, _ = people.take_order(w, w.npc(carver), "promise m:glue 23", 0)
    if not line:
        raise ValueError("Unable to register the outstanding glue")
    w.set("agreements", book)


def create(source, dest):
    with dest.open("xb"):
        pass
    try:
        with sqlite3.connect(source.resolve().as_uri()+"?mode=ro", uri=True) as src, sqlite3.connect(dest) as dst:
            src.backup(dst)
        src.close()
        dst.close()
        w = World(dest)
        try:
            w.begin()
            restore(w)
            w.commit()
        finally:
            w.con.close()
    except Exception:
        dest.unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    create(args.source, args.destination)
