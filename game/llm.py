"""The only file that talks to Claude."""
import asyncio

import anthropic
from pydantic import ValidationError

from . import config

# $ per million tokens: input, 1h cache write, cache read, output
RATES = {"claude-opus-5-6": (4, 8, .20, 20), "claude-sonnet-5-6": (2, 4, .10, 10), "claude-haiku-5-5": (.1, .2, .01, .5)}
FALLBACK = dict(betas=["server-side-fallback-2026-07-01"], fallbacks="default")
HOUR = {"type": "ephemeral", "ttl": "1h"}


class TurnError(Exception):
    """Something went wrong that the player may be told about. The message must never carry prompt text."""


class Declined(Exception):
    pass


def block(text, cache=False):
    b = {"type": "text", "text": text}
    if cache:
        b["cache_control"] = HOUR
    return b


def _explain(e):
    if isinstance(e, anthropic.AuthenticationError):
        return "Claude did not accept your credentials. Run `ant auth login`, or set ANTHROPIC_API_KEY in .env, and restart."
    if isinstance(e, anthropic.PermissionDeniedError):
        return "Your Claude account is not allowed to use one of the models named in .env."
    if isinstance(e, anthropic.NotFoundError):
        return "One of the model names in .env does not exist."
    if isinstance(e, anthropic.RateLimitError):
        return "Claude is rate limiting this account. Wait a minute and try again."
    if isinstance(e, anthropic.APIStatusError):
        kind = (getattr(e, "body", None) or {}).get("error", {}).get("type", "") if isinstance(getattr(e, "body", None), dict) else ""
        if "credit" in str(e).lower():
            return "Your Claude account is out of API credit."
        return f"Claude returned an error ({e.status_code} {kind}). Try again."
    if isinstance(e, anthropic.APIConnectionError):
        return "Could not reach Claude. Check your connection."
    if isinstance(e, TypeError) and "auth" in str(e).lower():
        return "No Claude credentials found. Run `ant auth login`, or put ANTHROPIC_API_KEY in .env, and restart."
    return None


class Claude:
    def __init__(self):
        self.client = anthropic.AsyncAnthropic(max_retries=4)
        self.gate = asyncio.Semaphore(10)
        self.used = []

    def _count(self, model, u):
        self.used.append((model, u.input_tokens or 0, u.cache_creation_input_tokens or 0, u.cache_read_input_tokens or 0, u.output_tokens or 0))

    async def ask(self, schema, model, system, messages, effort="low"):
        for attempt in (1, 2):
            try:
                async with self.gate:
                    r = await self.client.beta.messages.parse(model=model, max_tokens=16000, system=system, messages=messages,
                                                              output_config={"effort": effort}, output_format=schema, **FALLBACK)
                self._count(model, r.usage)
                if r.stop_reason == "refusal":
                    raise Declined
                if r.stop_reason == "end_turn" and r.parsed_output is not None:
                    return r.parsed_output
            except (ValidationError, ValueError) as e:
                if _explain(e):
                    raise TurnError(_explain(e)) from None
            except (anthropic.APIError, TypeError) as e:
                raise TurnError(_explain(e) or "Something went wrong talking to Claude.") from None
        raise TurnError("Claude's answer could not be read twice running. Try again.")

    async def speak(self, model, system, messages, effort="medium"):
        """Yield text as it arrives."""
        try:
            async with self.gate:
                async with self.client.beta.messages.stream(model=model, max_tokens=16000, system=system, messages=messages,
                                                            output_config={"effort": effort}, **FALLBACK) as s:
                    async for t in s.text_stream:
                        yield t
                    final = await s.get_final_message()
            self._count(model, final.usage)
            if final.stop_reason == "refusal":
                raise Declined
        except (anthropic.APIError, TypeError) as e:
            raise TurnError(_explain(e) or "Something went wrong talking to Claude.") from None

    def drain(self, world):
        for m, i, cw, cr, o in self.used:
            world.x("INSERT INTO usage VALUES(?,1,?,?,?,?) ON CONFLICT(model) DO UPDATE SET calls=calls+1,input=input+excluded.input,"
                    "cache_write=cache_write+excluded.cache_write,cache_read=cache_read+excluded.cache_read,output=output+excluded.output", m, i, cw, cr, o)
        self.used.clear()


def spent(world):
    total = 0
    for u in world.all("SELECT * FROM usage"):
        r = RATES.get(u["model"])
        if r:
            total += (u["input"] * r[0] + u["cache_write"] * r[1] + u["cache_read"] * r[2] + u["output"] * r[3]) / 1e6
    return round(total, 2)
