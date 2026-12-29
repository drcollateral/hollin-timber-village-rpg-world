"""Play Hollin from a command line instead of the browser. The game must be running.
    chat.py begin NAME PRONOUNS | chat.py act < words.txt | chat.py state | chat.py things | chat.py journal [tab] | chat.py log [n] | chat.py almanac | chat.py look AGE < words.txt
Prints only what the game would show the player."""
import json, os, sys
from websockets.sync.client import connect
sys.stdout.reconfigure(encoding="utf-8"); sys.stdin.reconfigure(encoding="utf-8")
PORT = os.environ.get("HOLLIN_PORT", "8010")
END = {"open", "unsaid", "void"}


def scene(s):
    m = s["me"]
    print(f"\n[{s['when']} | {s['place']['name']} | {s['weather']}, {s['light']} | {m['coin']} | {', '.join(m['body'])}]")
    if m.get("look"):
        print("Looks:", f"{m['look']['age']}. {m['look']['text']} Today: {', '.join(m['look']['today'])}")
    else:
        print("Wearing:", ", ".join(m["today"]))
    print("With you:", "; ".join(f"{p['name']} ({p['doing']})" for p in s["present"]) or "nobody")
    print("Carrying:", "; ".join([h["name"] + " in " + h["where"] for h in s["hands"]] + s["belt"] + s["back"] + s["bag"] + s["worn"]) or "nothing")
    print("Here:", "; ".join(s["here"]) or "nothing")
    print("Ways:", "; ".join(f"{w['name']} {w['minutes']}m" for w in s["ways"]))
    print("Working on:", "; ".join(f"{w['name']} {w['done']}%" for w in s["work"]) or "nothing")
    print("Skills:", "; ".join(f"{k['name']} {k['level']} ({k['done']}%)" for k in s["skills"] if k["used"]), "| calls", s["calls"])


def main():
    cmd, rest = (sys.argv[1] if len(sys.argv) > 1 else "state"), sys.argv[2:]
    words = sys.stdin.read().strip() if cmd in ("act", "look") else ""
    if cmd == "act" and not words:
        sys.exit("Nothing to do.")
    with connect(f"ws://127.0.0.1:{PORT}/ws", origin=f"http://localhost:{PORT}", max_size=None) as ws:
        hello = json.loads(ws.recv())
        s = hello["state"]
        if hello["trouble"]:
            print("TROUBLE:", hello["trouble"])
        if cmd == "begin":
            if s["begun"]:
                sys.exit("Already begun.")
            ws.send(json.dumps(dict(type="begin", name=rest[0], pronouns=rest[1])))
            while (m := json.loads(ws.recv()))["type"] != "state":
                pass
            s = m["state"]
        elif cmd == "look":  # how the character looks: once in a life
            ws.send(json.dumps(dict(type="look", age=rest[0] if rest else "", text=words)))
            while (m := json.loads(ws.recv()))["type"] != "state":
                if m["type"] in ("look_no", "notice"):
                    print(m["text"])
            s = m["state"]
        elif cmd in ("journal", "things"):
            rest = ["things"] if cmd == "things" else rest
            for t in s["journal"]:
                if not rest or t["id"] == rest[0]:
                    print("##", t["name"])
                    for e in t["entries"]:
                        print("-", e["title"], "|", e["sub"], "|", e["body"], "|", " / ".join(e["notes"])) if cmd == "journal" else print(f"{e['title']}{' (' + e['sub'] + ')' if e['sub'] else ''}: {'; '.join([*([e['body']] if e['body'] else []), *e['notes']]) or 'nothing'}")
            return
        elif cmd == "log":
            for r in hello["log"][-int(rest[0] if rest else 30):]:
                print(f"({r['kind']}) {r['speaker']}: {r['text']}")
            return
        elif cmd == "almanac":
            print(hello["almanac"]); return
        elif cmd == "act":
            if not s["begun"]:
                sys.exit("Not begun.")
            ws.send(json.dumps(dict(type="act", text=words)))
            mine, buf = False, ""
            while True:
                m = json.loads(ws.recv(timeout=540)); k = m["type"]
                if not mine:  # the last turn may still be tidying up
                    mine = k == "begin_turn" and m["text"] == words
                    continue
                if k in ("narration_start", "voice_start"):
                    buf = f"\n{m['name']}: " if k == "voice_start" else "\n"; head = buf
                elif k == "delta": buf += m["text"]
                elif k == "replace": buf = head + m["text"]
                elif k == "end": print(buf, flush=True)
                elif k in ("roll", "aside", "deed", "busy", "notice", "void"): print(f"\n({k}) {m['text']}", flush=True)
                elif k == "state": s = m["state"]
                if k in END: break
        scene(s)


main()
