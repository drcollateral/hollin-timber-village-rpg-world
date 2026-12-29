"""wait.py JOBS_FOLDER : wait for new questions or for the turn to end, then print the question files (never their contents) and any finished scene."""
import sys, time
from pathlib import Path
jobs = Path(sys.argv[1]).resolve()
sys.stdout.reconfigure(encoding="utf-8")
told, scene, done = jobs / "told", jobs / "scene.log", jobs / "scene.done"
seen = set(told.read_text().split()) if told.exists() else set()
new = lambda: [p for p in sorted(jobs.glob("*-*.txt")) if p.stem not in seen]
end = time.monotonic() + 105
while time.monotonic() < end and not new() and not done.exists():
    time.sleep(.2)
time.sleep(1)
fresh = new()
told.write_text(" ".join(seen | {p.stem for p in fresh}))
for p in fresh:
    print("ASK", p.as_posix(), p.stat().st_size, "bytes")
if done.exists():
    print("SCENE\n" + scene.read_text(encoding="utf-8")); done.unlink()
elif not fresh:
    print("still waiting:", [p.stem for p in jobs.glob("*-*.txt")])
