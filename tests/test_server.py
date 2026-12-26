import re
import subprocess

from fastapi.testclient import TestClient

from game import backup, config
from game.server import create_app


def drain(s, stop):
    out = []
    while True:
        m = s.receive_json()
        out.append(m)
        if m["type"] in stop and (m["type"] != "open" or sum(x["type"] == "open" for x in out) == 2):
            return out


def test_socket_plays_a_turn(world, llm):
    world.set("begun", False)
    with TestClient(create_app(world, llm, saves=False)) as c:
        assert c.get("/").status_code == 200
        for path in ("/docs", "/openapi.json", "/world.db", "/web/../world.db", "/game/seed.bin"):
            assert c.get(path).status_code == 404
        with c.websocket_connect("/ws", headers={"origin": "http://localhost:8000"}) as s:
            hello = s.receive_json()
            assert not hello["state"]["begun"]
            s.send_json(dict(type="begin", name="Clev", pronouns="he/him"))
            assert s.receive_json()["state"]["me"]["name"] == "Clev"
            s.send_json(dict(type="act", text="go shop; say @odrun Morning."))
            kinds = [m["type"] for m in drain(s, ("open", "void"))]
            assert "void" not in kinds and "voice_start" in kinds and "delta" in kinds


def test_other_websites_cannot_connect(world, llm):
    import pytest
    from starlette.websockets import WebSocketDisconnect
    with TestClient(create_app(world, llm, saves=False)) as c:
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect("/ws", headers={"origin": "http://evil.example"}) as s:
                s.receive_json()


def test_faults_do_not_quote_hidden_text(world, llm, capsys):
    llm.fail_on = "speak"
    with TestClient(create_app(world, llm, saves=False)) as c:
        with c.websocket_connect("/ws", headers={"origin": "http://localhost:8000"}) as s:
            s.receive_json()
            s.send_json(dict(type="act", text="go shop"))
            last = drain(s, ("void",))[-1]
    assert "planted failure" not in str(last) + capsys.readouterr().err


def test_git_saves_and_rewinds(world, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(config, "WORLD_DB", tmp_path / "world.db")
    backup.ensure()
    for t in (1, 2, 3):
        world.set("turn", t)
        backup.save(t, "a morning")
    assert len(backup.turns()) == 4
    backup.rewind(2)
    from game.db import World
    assert World(tmp_path / "world.db").turn == 1


def test_the_table_runs_with_the_game_and_the_page_hears_only_counts(world, llm, monkeypatch):
    import time
    from game import llm as claude, table
    from test_table import NATURE, P
    monkeypatch.setattr(claude, "PLAN", {"five_hour": (.1, time.time() + 9000)})
    writer = type(llm)()
    writer.packets = dict(NaturePacket=[P(NATURE)], PlacePacket=[])
    box = table.Box(":memory:")
    with TestClient(create_app(world, llm, saves=False, box=box, writer=writer)) as c:
        for _ in range(50):
            if box.written():
                break
            time.sleep(.05)
        with c.websocket_connect("/ws", headers={"origin": "http://localhost:8000"}) as s:
            hello = s.receive_json()
            assert hello["table"]["text"].startswith(("writing", "resting")) and "greywort" not in str(hello)
    assert box.written() == 1
