FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends curl unzip ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Godot 4 headless binary for the authoritative game server.
ARG GODOT_VERSION=4.8-stable
RUN curl -L -o /tmp/godot.zip "https://github.com/godotengine/godot/releases/download/${GODOT_VERSION}/Godot_v4.8-stable_linux.x86_64.zip" \
    && unzip /tmp/godot.zip -d /opt/godot \
    && mv /opt/godot/Godot_v4.8-stable_linux.x86_64 /usr/local/bin/godot \
    && chmod +x /usr/local/bin/godot \
    && rm /tmp/godot.zip

WORKDIR /app
COPY . /app
RUN pip install --no-cache-dir aiohttp

ENV PORT=8080
ENV GAME_PORT=9080
EXPOSE 8080 9080

# Import the project once so headless loads succeed, then run lobby + game server.
CMD godot --headless --path /app --import >/tmp/import.log 2>&1 || true; \
    python lobby/lobby_server.py --host 0.0.0.0 --port ${PORT} --game-host 0.0.0.0 --game-port ${GAME_PORT} & \
    godot --headless --path /app -- --dedicated --port ${GAME_PORT} --lobby http://127.0.0.1:${PORT} --autostart
