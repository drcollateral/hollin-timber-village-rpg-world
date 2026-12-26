"""The real client code against a stand-in `claude` program: what it is given, streaming, refusals, limits, and that nothing can be billed to a key."""
import asyncio
import json
import os
import sys

import pytest

from game import llm, schemas
from conftest import act

pytestmark = pytest.mark.skipif(os.name == "nt", reason="the stand-in is a shell script")

STUB = r'''#!{py}
import json, os, sys, pathlib
here = pathlib.Path(__file__).parent
if sys.argv[1:3] == ["auth", "status"]:
    print((here / "auth.json").read_text()); sys.exit()
sent = json.loads(sys.stdin.readline())
n = len(list(here.glob("call*")))
(here / f"call{{n}}").write_text(json.dumps(dict(args=sys.argv[1:], sent=sent, env=dict(os.environ), cwd=os.getcwd(), files=os.listdir("."))))
plan = json.loads((here / "plan.json").read_text())
r = plan[min(n, len(plan) - 1)]
if r.get("stderr"):
    print(r["stderr"], file=sys.stderr); sys.exit(1)
for t in r.get("say", []):
    print(json.dumps(dict(type="stream_event", event=dict(type="content_block_delta", delta=dict(type="text_delta", text=t)))), flush=True)
print(json.dumps(dict(type="result", is_error=r.get("status") is not None or r.get("bad", False), api_error_status=r.get("status"), stop_reason=r.get("stop", "end_turn"),
      result=r.get("result", "".join(r.get("say", []))), usage=dict(input_tokens=10, cache_creation_input_tokens=100, cache_read_input_tokens=900, output_tokens=5))))
'''


@pytest.fixture
def stub(tmp_path, monkeypatch):
    f = tmp_path / "claude"
    f.write_text(STUB.format(py=sys.executable))
    f.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")

    def plan(*replies, auth=None):
        (tmp_path / "plan.json").write_text(json.dumps(replies))
        (tmp_path / "auth.json").write_text(json.dumps(auth or dict(loggedIn=True, authMethod="claude.ai")))
        return lambda i=0: json.loads((tmp_path / f"call{i}").read_text())
    return plan


USER = [{"role": "user", "content": "SECRET"}]


def ask(schema=schemas.Chronicle):
    c = llm.Claude()
    return asyncio.run(c.ask(schema, "m", [llm.block("s", True)], USER)), c


def test_structured_answer(stub):
    want = schemas.Ruling(acts=[act("say", speech="Morning.")], aside="")
    call = stub(dict(say=["```json\n", want.model_dump_json(), "\n```"]))
    got, c = ask(schemas.Ruling)
    assert got == want and c.used == [("m", 10, 100, 900, 5)]
    seen = call()
    assert "SECRET" not in " ".join(seen["args"]) and "SECRET" in json.dumps(seen["sent"])
    a = seen["args"]
    assert a[a.index("--tools") + 1] == "" and "--no-session-persistence" in a and "--safe-mode" in a
    assert seen["files"] == [] and open(a[a.index("--system-prompt-file") + 1]).read().endswith("\n\ns")


def test_only_the_subscription_is_used(stub, monkeypatch):
    for k in llm.BILLED:
        monkeypatch.setenv(k, "x")
    call = stub(dict(say=[schemas.Chronicle(people=[], places=[], prices=[], timber=[], hearsay=[], talk=[]).model_dump_json()]))
    ask()
    assert not set(llm.BILLED) & set(call()["env"])
    assert os.listdir(call()["env"]["ANTHROPIC_CONFIG_DIR"]) == []
    assert llm.trouble() is None
    stub({}, auth=dict(loggedIn=True, authMethod="api_key"))
    assert "billed by use" in llm.trouble()
    stub({}, auth=dict(loggedIn=False, authMethod="none"))
    assert "claude auth login" in llm.trouble()
    monkeypatch.setattr(llm, "_program", lambda: None)
    assert "not installed" in llm.trouble()


def test_streaming_and_one_cache_marker(stub):
    call = stub(dict(say=["Cold ", "morning."]))

    async def go():
        msgs = [{"role": "user", "content": [llm.block("past 1"), llm.block("past 2", True), llm.block("now")]}]
        return [t async for t in llm.Claude().speak("m", [llm.block("a", True), llm.block("b", True)], msgs)]
    assert asyncio.run(go()) == ["Cold ", "morning."]
    sent = call()["sent"]["message"]["content"]
    assert [b["text"] for b in sent] == ["b", "past 1", "past 2", "now"]
    assert ["cache_control" in b for b in sent] == [False, False, True, False]


def test_marker_is_dropped_if_claude_code_needs_them_all(stub):
    call = stub(dict(status=400, result="API Error: 400 A maximum of 4 blocks with cache_control may be provided."), dict(say=["Fine."]))

    async def go():
        return [t async for t in llm.Claude().speak("m", [llm.block("a", True), llm.block("b", True)], USER)]
    assert asyncio.run(go()) == ["Fine."]
    assert "cache_control" not in json.dumps(call(1)["sent"])


def test_refusal_and_errors_are_plain(stub):
    stub(dict(stop="refusal"))
    with pytest.raises(llm.Declined):
        ask()


@pytest.mark.parametrize("reply,word", [
    (dict(status=429, result="You've hit your session limit · resets 3:45pm"), "resets 3:45pm"),
    (dict(status=401, result="SECRET Not logged in · Please run /login"), "claude auth login"),
    (dict(status=404, result="SECRET There's an issue with the selected model"), "models"),
    (dict(status=500, result="API Error: SECRET"), "error (500)"),
    (dict(stderr="error: unknown option '--safe-mode' SECRET"), "claude update"),
    (dict(say=['{"people": [SECRET']), "could not be read"),
])
def test_errors(stub, reply, word):
    stub(reply)
    with pytest.raises(llm.TurnError) as e:
        ask()
    assert word in str(e.value) and "SECRET" not in str(e.value)


def test_a_crowd_waits_for_the_first_and_nobody_is_left_waiting(stub):
    stub(dict(status=500, result="API Error"), dict(say=["Aye."]))

    async def go():
        c = llm.Claude()

        async def one():
            return "".join([t async for t in c.speak("m", [llm.block("same")], USER)])
        return await asyncio.wait_for(asyncio.gather(*(one() for _ in range(5)), return_exceptions=True), 20)
    out = asyncio.run(go())
    assert isinstance(out[0], llm.TurnError) and out[1:] == ["Aye."] * 4


def test_a_launch_that_fails_does_not_block_the_next(stub, monkeypatch):
    stub(dict(say=["Aye."]))
    real = asyncio.create_subprocess_exec
    tries = []

    async def flaky(*a, **k):
        tries.append(1)
        if len(tries) == 1:
            raise OSError("no")
        return await real(*a, **k)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", flaky)

    async def go():
        c = llm.Claude()

        async def one():
            return "".join([t async for t in c.speak("m", [llm.block("same")], USER)])
        return await asyncio.wait_for(asyncio.gather(one(), one(), return_exceptions=True), 20)
    out = asyncio.run(go())
    assert isinstance(out[0], OSError) and out[1] == "Aye."
