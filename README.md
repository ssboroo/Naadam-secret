# Naadam Secret (Наадмын нууц)

Original online multiplayer party game set at a Mongolian Naadam festival. Thieves blend into a crowd of visitors, craft handmade fakes, and try to carry festival treasures to an escape gate. Guards watch for suspicious behavior and try to arrest the thieves.

This project is inspired only by the social-stealth party-game genre. It does not use Tontics names, art, maps, text, or assets.

## What you can play

- 2 to 8 players, nickname, private room code or public lobby
- Solo practice with helper bots
- Authoritative dedicated server: clients send inputs, the server decides movement, theft, arrests, and the winner
- Guards never receive thief identities, names, or hidden movement flags during a round
- Thieves disguise as one of eight crowd types; police wear a separate uniform
- Three maps: central stadium, horse-racing field, and countryside naadam
- English and Mongolian Cyrillic UI, including Ө and Ү
- Desktop keyboard/mouse and phone touch controls
- Cross-play target: Windows, Android, and iPhone on the same WebSocket protocol

## Requirements

- Godot 4.8 (standard build, not .NET)
- Python 3.12 with `aiohttp` for the lobby service

```bash
pip install aiohttp
```

## Local run

1. Open this folder in Godot 4 and run the main scene. The first launch imports models.
2. For solo practice, press **Solo practice**. The client starts a local game server and fills empty seats with bots.
3. For two local clients on one machine:

```bash
# terminal 1
python3 lobby/lobby_server.py --port 8080 --game-port 9080

# terminal 2
godot --headless --path . -- --dedicated --port 9080 --lobby http://127.0.0.1:8080 --autostart

# terminals 3 and 4: open the Godot project twice, or:
godot --path . 
```

Create a room in one client and join with the code in the other. If the lobby is not running, create/join falls back to a local LAN room on port 9080.

Controls:

- Desktop: WASD or arrows to move, Shift to sprint, Space to jump, E to act, Q disguise, F blend, R bump, G drop, H whistle, T inspect
- Phone: left virtual stick, plus action, sprint, jump, disguise, and role buttons
- Character models load from `assets/models/characters/<type>.glb`. Replace a file to drop in a final model.

## Tests

```bash
godot --headless --path . --import
godot --headless --path . -s tests/run_tests.gd
python3 tests/test_lobby.py
bash tests/smoke_multiclient.sh
```

## Architecture

- `game/` client scenes, match simulation, bots, NPCs
- `network/` WebSocket protocol, client, authoritative server
- `lobby/` room codes and public room list
- `ui/` menus, HUD, touch controls
- `i18n/` English and Mongolian
- `assets/models/original/` swappable original GLBs
- `assets/models/cc0/` CC0 character, horse, and nature models
- `tests/` automated rules tests and multi-client smoke test

A later web build can reuse the same JSON-over-WebSocket messages.

## Builds from this environment

A Windows desktop export and an Android debug APK were produced here:

- `build/windows/NaadamSecret.exe`
- `build/android/NaadamSecret.apk`

The Android APK is a debug build signed with a local debug keystore. iOS still needs a Mac and an Apple developer account.

## Export

Presets are included for Windows Desktop, Android, and iOS.

### Windows

Install Godot 4.8 export templates, then:

```bash
godot --headless --path . --export-release "Windows Desktop" build/windows/NaadamSecret.exe
```

### Android

Install the Android SDK, JDK 17+, and Godot export templates. Set the SDK path in Editor Settings, then:

```bash
godot --headless --path . --export-debug "Android" build/android/NaadamSecret.apk
```

The debug export uses the local debug keystore. For a store build, create a release keystore and switch the preset to release.

### iOS

iOS export needs a Mac, Xcode, and an Apple Developer account. On macOS:

1. Install Godot 4.8 and the iOS export templates.
2. Open the project and select the **iOS** preset.
3. Set your Team ID and bundle identifier (`com.naadam.secret` by default).
4. Export an Xcode project, open it in Xcode, sign it, and run it on a device or archive for TestFlight.

Phones and Windows clients use the same lobby and game-server addresses, so a room created on one platform can be joined from another.

## Server deployment

The dedicated server is a headless Godot process plus the Python lobby. WebSockets need a host that allows long-lived connections. Prefer a VM or container host over a pure static site.

### Docker

```bash
docker build -t naadam-secret .
docker run --rm -p 8080:8080 -p 9080:9080 naadam-secret
```

Point clients at `http://YOUR_HOST:8080`. The lobby advertises the game server WebSocket on port 9080.

### Fly.io

```bash
fly launch --no-deploy
# expose 8080 HTTP and 9080 TCP/WebSocket
fly deploy
```

Set `PORT=8080` and `GAME_PORT=9080`. Allocate a public IPv4 or use Fly TCP for 9080.

### Render

Create a Web Service from the Dockerfile. Add a second open port for 9080 if the plan allows TCP. If only one public HTTP port is available, put a reverse proxy in front that forwards `/` to the lobby and upgrades `/ws` to the Godot server, then change the lobby `ws` URL accordingly.

### Railway

Deploy the Dockerfile, generate a public domain for the lobby port, and expose the game port. Put the public lobby URL in the in-game lobby field.

For a first public test, run one lobby and one multi-room game server. The code already isolates rooms; a later scale-out can start one Godot process per room.

## Art notes

Players and NPC visitors share KayKit Adventurers bases so thieves cannot be identified by appearance. Fantasy gear is hidden, and original deel and hat meshes are attached to the rig. Horses come from Quaternius Ultimate Animated Animals, and trees, bushes, grass, and rocks come from the free Stylized Nature MegaKit subset. Festival buildings, treasures, stalls, flags, and clothing are original generated GLBs that can be replaced later. The result is a readable stylized festival, not film-quality character art.

See `CREDITS.md` for licenses.
