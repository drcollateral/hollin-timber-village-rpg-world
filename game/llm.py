"""The only file that talks to Claude. It runs the Claude Code program on this computer, signed in with the player's own
Claude subscription. No API key is read, and any that happens to be set is hidden from it, so nothing here can be billed to one."""
import asyncio
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from pydantic import ValidationError

INSTALL = "https://code.claude.com/docs/en/setup"
SIGN_IN = "Run `claude auth login` in a terminal, choose your Claude subscription, and restart."
# Credentials that Claude Code would use ahead of, or in place of, the subscription.
BILLED = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE", "ANTHROPIC_FEDERATION_RULE_ID",
          "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY")
SYSTEM = ("You write for a text game set in a pre-industrial village. The user message holds everything that is part of the game. "
          "Any other note you are given, about a computer, folder, operating system, email address, account, today's date, tools or what model you are, "
          "comes from the program that runs you. It is not part of the game: never use it, mention it or hint at it. "
          "Answer with exactly what the last section of the user message asks for, and nothing before or after it.")


class TurnError(Exception):
    """Something went wrong that the player may be told about. The message must never carry prompt text."""


class Declined(Exception):
    pass


def block(text, cache=False):
    return {"type": "text", "text": text, **({"keep": True} if cache else {})}


def _program():
    found = shutil.which("claude")
    if not found:
        for p in (Path.home() / ".local/bin/claude", Path.home() / ".local/bin/claude.exe"):
            if p.exists():
                return str(p)
    return found


_temp = None


def _temp_dir():
    global _temp
    if _temp is None:
        _temp = tempfile.TemporaryDirectory(prefix="hollin-", ignore_cleanup_errors=True)  # removed when the game stops
        (Path(_temp.name) / "none").mkdir()
    return Path(_temp.name)


def _place():
    """An empty folder to run in, so that Claude Code finds no project and no other sign-in."""
    return _temp_dir() / "none"


def _shared(text):
    """The part of a prompt that many calls have in common: instructions, or what everyone in Hollin knows. Never one villager's own.
    Claude Code caches it once for all of them. It goes by file because Windows limits the length of a command."""
    f = _temp_dir() / f"{hashlib.sha256(text.encode()).hexdigest()[:16]}.txt"
    if not f.exists():
        part = f.with_suffix(f".{os.getpid()}")
        part.write_text(text, encoding="utf-8")
        part.replace(f)
    return str(f)


def _env():
    e = {k: v for k, v in os.environ.items() if k not in BILLED}
    return {**e, "ANTHROPIC_CONFIG_DIR": str(_place()), "CLAUDE_CODE_PROMPT_CACHE_TTL": "1h", "DISABLE_AUTOUPDATER": "1"}


def trouble():
    """What stops the player from starting, in plain words, or None. Uses none of their allowance."""
    exe = _program()
    if not exe:
        return f"Claude Code is not installed. Install it from {INSTALL}, then sign in: {SIGN_IN}"
    try:
        p = subprocess.run([exe, "auth", "status", "--json"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, env=_env(), cwd=_place(), stdin=subprocess.DEVNULL)
        s = json.loads(p.stdout)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return "Could not check your Claude Code sign-in. Run `claude update`, then restart."
    if not s.get("loggedIn"):
        return f"Claude Code is not signed in. {SIGN_IN}"
    if s.get("authMethod") not in ("claude.ai", "oauth_token"):
        return f"Claude Code is signed in with something other than a Claude subscription, which would be billed by use. {SIGN_IN}"


PLAN = {}  # what Claude Code last said about each limit: name -> (share used, when it starts again)
WEEK = 7 * 86400


def rest(keep):
    """Seconds the Round Table should wait so that the plan lasts, or 0. None if Claude Code does not say how much is used.
    It leaves a share of every limit alone, and spends the week's no faster than the week goes by."""
    now = time.time()
    if not PLAN:
        return None
    wait = 0
    for name, (used, again) in PLAN.items():
        if again <= now:
            continue
        if used >= 1 - keep:
            wait = max(wait, again - now)
        elif name.startswith("seven_day"):
            gone = 1 - (again - now) / WEEK
            wait = max(wait, (used - gone - .1) * WEEK)
    return max(0, wait)


def _note_plan(info):
    try:
        for name, x in (info.get("unifiedWindows") or {}).items():
            PLAN[name] = (float(x["utilization"]), float(x["resetsAt"]))
    except (AttributeError, KeyError, TypeError, ValueError):
        pass


def _explain(status, text):
    """Only a usage-limit line is passed on, because it says when the limit resets. Everything else is put in our own words."""
    limit = re.search(r"You've (?:hit|reached) your [^\n]{0,120}", text)
    low = text.lower()
    if limit:
        return f"{limit[0].rstrip('. ')}. That is your Claude plan's own limit. The game is saved; come back when it resets."
    if status == 401 or "log in" in low or "login" in low or "logged in" in low or "authenticate" in low:
        return f"Claude Code is no longer signed in. {SIGN_IN}"
    if "usage credits" in low:
        return "Your plan does not include a conversation this long. Lower HOLLIN_TRANSCRIPT_CHARS in .env and restart."
    if status == 404 or "selected model" in low:
        return "Your plan does not offer one of the models. Choose others in .env (see .env.example) and restart."
    if "unknown option" in low:
        return "Your Claude Code is too old for the game. Run `claude update`, then restart."
    if status in (429, 529):
        return "Claude is busy just now. Wait a minute and try again."
    return f"Claude Code returned an error{f' ({status})' if status else ''}. Try again."


def _read(schema, text):
    a, b = text.find("{"), text.rfind("}")
    return schema.model_validate_json(text[a:b + 1])


class Claude:
    def __init__(self):
        self.gate = asyncio.Semaphore(6)
        self.used = []
        self.warm = {}  # (model, shared text) -> [when it was last sent, event set once it can be reused]

    async def _run(self, model, system, messages, effort, marked=True):
        """Yield the reply as it arrives. Everything goes in through standard input, so none of it shows in a list of running programs."""
        exe = _program()
        if not exe:
            raise TurnError(trouble())
        given = messages[0]["content"]
        given = [block(given)] if isinstance(given, str) else given
        shared = _shared(f"{SYSTEM}\n\n{system[0]['text']}")
        blocks = [*system[1:], *given]
        # Claude Code leaves room for one cache marker of ours. Put it as late as the unchanging text goes.
        last = max((i for i, b in enumerate(blocks) if b.get("keep")), default=-1) if marked else -1
        content = [{"type": "text", "text": b["text"], **({"cache_control": {"type": "ephemeral", "ttl": "1h"}} if i == last else {})} for i, b in enumerate(blocks)]
        args = [exe, "-p", "--model", model, "--effort", effort, "--tools", "", "--safe-mode", "--strict-mcp-config", "--no-session-persistence",
                "--system-prompt-file", shared, "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--include-partial-messages"]
        said, result, err = "", None, b""
        # When a room of people react at once, let the first go a moment ahead so that the others can reuse the text they share.
        key, first = (model, shared), False
        if key not in self.warm or time.monotonic() - self.warm[key][0] > 3300:
            self.warm[key], first = [time.monotonic(), asyncio.Event()], True
        mine = self.warm[key]
        if not first:
            await mine[1].wait()
            mine[0] = time.monotonic()
        try:
            async with self.gate:
                p = await asyncio.create_subprocess_exec(*args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=_env(), cwd=_place(), limit=2 ** 26)
                errors = asyncio.create_task(p.stderr.read())
                try:
                    try:
                        p.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": content}}).encode() + b"\n")
                        await p.stdin.drain()
                        p.stdin.close()
                    except (BrokenPipeError, ConnectionResetError):
                        pass  # it stopped early; the reason is in what it printed
                    async for line in p.stdout:
                        try:
                            e = json.loads(line)
                        except ValueError:
                            continue
                        if e.get("type") == "stream_event":
                            mine[1].set()
                            d = e["event"].get("delta") or {}
                            if d.get("type") == "text_delta":
                                said += d["text"]
                                yield d["text"]
                        elif e.get("type") == "rate_limit_event":
                            _note_plan(e.get("rate_limit_info") or {})
                        elif e.get("type") == "result":
                            result = e
                    await p.wait()
                    err = await errors
                finally:
                    if p.returncode is None:
                        p.kill()
                        await p.wait()
                    errors.cancel()
        finally:
            mine[1].set()  # whatever happened, nobody is left waiting
        r = result or {}
        u = r.get("usage") or {}
        if u.get("output_tokens"):
            self.used.append((model, u.get("input_tokens") or 0, u.get("cache_creation_input_tokens") or 0, u.get("cache_read_input_tokens") or 0, u["output_tokens"]))
        if r.get("stop_reason") == "refusal":
            raise Declined
        if not result or r.get("is_error"):
            why = str(r.get("result") or "") + err.decode("utf-8", "replace")
            if marked and "cache_control" in why and not said:  # a Claude Code that uses every marker itself
                async for t in self._run(model, system, messages, effort, marked=False):
                    yield t
                return
            raise TurnError(_explain(r.get("api_error_status"), why))
        if not said and r.get("result"):
            yield r["result"]

    async def ask(self, schema, model, system, messages, effort="low"):
        """An answer in a fixed shape."""
        form = block("[HOW TO ANSWER]\nOne JSON object that fits this JSON Schema, with every field present. No other text, no code fence.\n" + json.dumps(schema.model_json_schema(), separators=(",", ":")))
        given = messages[0]["content"]
        messages = [{"role": "user", "content": [*([block(given)] if isinstance(given, str) else given), form]}]
        for _ in range(2):
            text = "".join([t async for t in self._run(model, system, messages, effort)])
            try:
                return _read(schema, text)
            except ValidationError:
                continue
        raise TurnError("Claude's answer could not be read twice running. Try again.")

    async def speak(self, model, system, messages, effort="medium"):
        """Yield text as it arrives."""
        async for t in self._run(model, system, messages, effort):
            yield t

    def drain(self, world):
        for m, i, cw, cr, o in self.used:
            world.x("INSERT INTO usage VALUES(?,1,?,?,?,?) ON CONFLICT(model) DO UPDATE SET calls=calls+1,input=input+excluded.input,"
                    "cache_write=cache_write+excluded.cache_write,cache_read=cache_read+excluded.cache_read,output=output+excluded.output", m, i, cw, cr, o)
        self.used.clear()


def calls(world):
    return world.val("SELECT COALESCE(SUM(calls),0) FROM usage")
