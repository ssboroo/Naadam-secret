#!/usr/bin/env python3
"""Lobby service for Naadam Secret.

Creates rooms, issues join codes, and lists public rooms.
The authoritative match still runs on the Godot game server.
"""
from __future__ import annotations

import argparse
import json
import random
import string
import time
from aiohttp import web

ROOMS: dict[str, dict] = {}
GAME = {"host": "127.0.0.1", "port": 9080}


def _code() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    while True:
        code = "".join(random.choice(alphabet) for _ in range(4))
        if code not in ROOMS:
            return code


def _public_room(room: dict) -> dict:
    return {
        "code": room["code"],
        "public": room["public"],
        "players": room["players"],
        "host": room["host_name"],
        "map": room.get("map", "stadium"),
        "ws": f"ws://{GAME['host']}:{GAME['port']}",
    }


async def health(_request: web.Request) -> web.Response:
    return web.json_response({"ok": True, "rooms": len(ROOMS), "game": GAME})


async def register(request: web.Request) -> web.Response:
    data = await request.json()
    GAME["host"] = str(data.get("host", GAME["host"]))
    GAME["port"] = int(data.get("port", GAME["port"]))
    return web.json_response({"ok": True, "game": GAME})


async def create_room(request: web.Request) -> web.Response:
    data = await request.json()
    nickname = str(data.get("nickname", "Visitor"))[:18]
    public = bool(data.get("public", False))
    map_id = str(data.get("map", "stadium"))
    code = _code()
    token = "".join(random.choice(string.ascii_letters + string.digits) for _ in range(16))
    ROOMS[code] = {
        "code": code,
        "public": public,
        "players": 1,
        "host_name": nickname,
        "map": map_id,
        "created": time.time(),
        "tokens": {token: nickname},
    }
    return web.json_response({
        "code": code,
        "token": token,
        "ws": f"ws://{GAME['host']}:{GAME['port']}",
        "public": public,
    })


async def join_room(request: web.Request) -> web.Response:
    code = request.match_info["code"].upper()
    data = await request.json()
    nickname = str(data.get("nickname", "Visitor"))[:18]
    room = ROOMS.get(code)
    if room is None:
        return web.json_response({"error": "missing"}, status=404)
    if room["players"] >= 8:
        return web.json_response({"error": "room_full"}, status=409)
    room["players"] += 1
    token = "".join(random.choice(string.ascii_letters + string.digits) for _ in range(16))
    room["tokens"][token] = nickname
    return web.json_response({
        "code": code,
        "token": token,
        "ws": f"ws://{GAME['host']}:{GAME['port']}",
        "public": room["public"],
    })


async def list_rooms(_request: web.Request) -> web.Response:
    rows = [_public_room(r) for r in ROOMS.values() if r["public"]]
    return web.json_response({"rooms": rows})


async def report(request: web.Request) -> web.Response:
    data = await request.json()
    code = str(data.get("code", "")).upper()
    if code in ROOMS:
        ROOMS[code]["players"] = int(data.get("players", ROOMS[code]["players"]))
    return web.json_response({"ok": True})


def make_app() -> web.Application:
    app = web.Application()
    app.router.add_get("/health", health)
    app.router.add_post("/internal/register", register)
    app.router.add_post("/internal/report", report)
    app.router.add_post("/rooms", create_room)
    app.router.add_post("/rooms/{code}/join", join_room)
    app.router.add_get("/rooms", list_rooms)
    return app


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--game-host", default="127.0.0.1")
    parser.add_argument("--game-port", type=int, default=9080)
    args = parser.parse_args()
    GAME["host"] = args.game_host
    GAME["port"] = args.game_port
    web.run_app(make_app(), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
