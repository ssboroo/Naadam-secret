#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
GODOT="${GODOT:-$HOME/.local/bin/godot}"
cd "$ROOT"

python3 lobby/lobby_server.py --port 18080 --game-port 19080 >/tmp/naadam-lobby.log 2>&1 &
LOBBY_PID=$!
"$GODOT" --headless --path "$ROOT" -- --dedicated --port 19080 --lobby http://127.0.0.1:18080 --autostart >/tmp/naadam-server.log 2>&1 &
SERVER_PID=$!
cleanup() {
  kill "$LOBBY_PID" "$SERVER_PID" ${CLIENT_A:-} ${CLIENT_B:-} 2>/dev/null || true
}
trap cleanup EXIT

for i in $(seq 1 40); do
  if curl -sf http://127.0.0.1:18080/health >/dev/null; then
    break
  fi
  sleep 0.25
done

ROOM=$(curl -sf -X POST http://127.0.0.1:18080/rooms -H 'Content-Type: application/json' -d '{"nickname":"Alpha","public":true}')
CODE=$(python3 -c "import json,sys; print(json.loads(sys.argv[1])['code'])" "$ROOM")
curl -sf -X POST "http://127.0.0.1:18080/rooms/${CODE}/join" -H 'Content-Type: application/json' -d '{"nickname":"Beta"}' >/dev/null
curl -sf http://127.0.0.1:18080/rooms | grep -q "$CODE"

"$GODOT" --headless --path "$ROOT" -- --client --autoplay --name Alpha --room "$CODE" --url ws://127.0.0.1:19080 >/tmp/naadam-client-a.log 2>&1 &
CLIENT_A=$!
"$GODOT" --headless --path "$ROOT" -- --client --autoplay --name Beta --room "$CODE" --url ws://127.0.0.1:19080 >/tmp/naadam-client-b.log 2>&1 &
CLIENT_B=$!

ok=0
for i in $(seq 1 50); do
  if grep -q "WELCOME" /tmp/naadam-client-a.log && grep -q "WELCOME" /tmp/naadam-client-b.log; then
    ok=1
    break
  fi
  sleep 0.3
done
if [ "$ok" -ne 1 ]; then
  echo "Clients failed to join"
  echo "---- server ----"; cat /tmp/naadam-server.log
  echo "---- a ----"; cat /tmp/naadam-client-a.log
  echo "---- b ----"; cat /tmp/naadam-client-b.log
  exit 1
fi

# Let the authoritative server run a short stretch of the round.
sleep 6
if ! grep -q "SNAP" /tmp/naadam-client-a.log || ! grep -q "SNAP" /tmp/naadam-client-b.log; then
  echo "Clients did not receive snapshots"
  cat /tmp/naadam-client-a.log
  cat /tmp/naadam-client-b.log
  exit 1
fi
echo "SMOKE OK room=$CODE"
