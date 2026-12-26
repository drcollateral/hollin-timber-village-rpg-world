"""The real client code against a mock API: request shape, parsing, streaming, refusals, and plain error messages."""
import asyncio
import json

import anthropic
import httpx2
import pytest

from game import llm, schemas
from conftest import act

USAGE = dict(input_tokens=10, output_tokens=5, cache_creation_input_tokens=100, cache_read_input_tokens=900)


def client(handler):
    c = llm.Claude()
    c.client = anthropic.AsyncAnthropic(api_key="test", max_retries=0, http_client=anthropic.DefaultAsyncHttpxClient(transport=httpx2.MockTransport(handler)))
    return c


def message(text, stop="end_turn"):
    return dict(id="msg_1", type="message", role="assistant", model="claude-sonnet-5-6", content=[dict(type="text", text=text)] if text else [], stop_reason=stop, stop_sequence=None, usage=USAGE)


def test_structured_answer():
    seen = {}
    want = schemas.Ruling(acts=[act("say", speech="Morning.")], aside="")

    def h(req):
        seen.update(json.loads(req.content), beta=req.headers.get("anthropic-beta"))
        return httpx2.Response(200, json=message(want.model_dump_json()))
    c = client(h)
    got = asyncio.run(c.ask(schemas.Ruling, "claude-sonnet-5-6", [llm.block("s", True)], [{"role": "user", "content": "x"}]))
    assert got == want
    fmt = seen["output_config"]["format"]
    assert fmt["type"] == "json_schema" and seen["output_config"]["effort"] == "low"
    assert seen["fallbacks"] == "default" and "server-side-fallback-2026-07-01" in seen["beta"]
    assert "thinking" not in seen and "temperature" not in seen

    def closed(s):
        if isinstance(s, dict):
            if s.get("type") == "object":
                assert s["additionalProperties"] is False and set(s["required"]) == set(s["properties"])
            assert not {"minimum", "maximum", "nullable"} & set(s)
            [closed(v) for v in s.values()]
        elif isinstance(s, list):
            [closed(v) for v in s]
    closed(fmt["schema"])
    assert c.used == [("claude-sonnet-5-6", 10, 100, 900, 5)]


def test_streaming():
    ev = [("message_start", dict(message={**message(""), "stop_reason": None})), ("content_block_start", dict(index=0, content_block=dict(type="text", text=""))),
          ("content_block_delta", dict(index=0, delta=dict(type="text_delta", text="Cold "))), ("content_block_delta", dict(index=0, delta=dict(type="text_delta", text="morning."))),
          ("content_block_stop", dict(index=0)), ("message_delta", dict(delta=dict(stop_reason="end_turn", stop_sequence=None), usage=dict(output_tokens=9))), ("message_stop", {})]
    body = "".join(f"event: {t}\ndata: {json.dumps(dict(type=t, **d))}\n\n" for t, d in ev)

    async def go():
        c = client(lambda r: httpx2.Response(200, content=body.encode(), headers={"content-type": "text/event-stream"}))
        return [t async for t in c.speak("claude-opus-5-6", [llm.block("s")], [{"role": "user", "content": "x"}])], c.used
    out, used = asyncio.run(go())
    assert "".join(out) == "Cold morning." and used[0][4] == 9


def test_refusal_and_errors_are_plain():
    call = lambda c: asyncio.run(c.ask(schemas.Chronicle, "claude-sonnet-5-6", [llm.block("s")], [{"role": "user", "content": "SECRET"}]))
    with pytest.raises(llm.Declined):
        call(client(lambda r: httpx2.Response(200, json=message("", "refusal"))))
    for code, word in ((401, "credentials"), (429, "rate limiting"), (404, "model names"), (500, "error")):
        with pytest.raises(llm.TurnError) as e:
            call(client(lambda r, code=code: httpx2.Response(code, json=dict(type="error", error=dict(type="x", message="SECRET")))))
        assert word in str(e.value) and "SECRET" not in str(e.value)
    with pytest.raises(llm.TurnError):  # unreadable twice running
        call(client(lambda r: httpx2.Response(200, json=message('{"people": [', "max_tokens"))))
