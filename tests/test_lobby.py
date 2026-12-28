#!/usr/bin/env python3
import json
import sys
import threading
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lobby.lobby_server import make_app
from aiohttp import web

def test_lobby_roundtrip():
    app = make_app()
    runner = web.AppRunner(app)
    loop_holder = {}

    def run():
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop_holder["loop"] = loop
        loop.run_until_complete(runner.setup())
        site = web.TCPSite(runner, "127.0.0.1", 18081)
        loop.run_until_complete(site.start())
        loop.run_forever()

    t = threading.Thread(target=run, daemon=True)
    t.start()
    time.sleep(0.4)
    health = json.load(urllib.request.urlopen("http://127.0.0.1:18081/health"))
    assert health["ok"] is True
    req = urllib.request.Request(
        "http://127.0.0.1:18081/rooms",
        data=json.dumps({"nickname": "Nara", "public": True}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    created = json.load(urllib.request.urlopen(req))
    assert len(created["code"]) == 4
    listed = json.load(urllib.request.urlopen("http://127.0.0.1:18081/rooms"))
    assert any(r["code"] == created["code"] for r in listed["rooms"])
    join_req = urllib.request.Request(
        f"http://127.0.0.1:18081/rooms/{created['code']}/join",
        data=json.dumps({"nickname": "Bold"}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    joined = json.load(urllib.request.urlopen(join_req))
    assert joined["code"] == created["code"]
    print("LOBBY TEST PASSED")
    loop_holder["loop"].call_soon_threadsafe(loop_holder["loop"].stop)

if __name__ == "__main__":
    test_lobby_roundtrip()
