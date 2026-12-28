class_name GameServer
extends Node

signal room_updated

var port: int = Protocol.DEFAULT_GAME_PORT
var lobby_url: String = ""
var dedicated: bool = false
var autostart: bool = false
var _tcp := TCPServer.new()
var _peers: Dictionary = {} # ws -> peer state
var _rooms: Dictionary = {} # code -> room
var _accum: float = 0.0
var _http: HTTPRequest

func start(listen_port: int, lobby: String = "", is_dedicated: bool = false) -> Error:
	port = listen_port
	lobby_url = lobby
	dedicated = is_dedicated
	var err := _tcp.listen(port)
	if err != OK:
		push_error("Game server failed to listen on %d" % port)
		return err
	_http = HTTPRequest.new()
	add_child(_http)
	if dedicated and lobby_url != "":
		_register_lobby()
	autostart = OS.get_cmdline_user_args().has("--autostart")
	print("Naadam game server listening on ws://0.0.0.0:%d" % port)
	return OK

func ensure_room(code: String, is_public: bool = false, practice: bool = false, map_id: String = "stadium") -> void:
	if _rooms.has(code):
		return
	var sim := MatchSim.new(randi())
	sim.practice = practice
	sim.apply_settings(0, {"map": map_id})
	if practice:
		var args := OS.get_cmdline_user_args()
		for i in args.size():
			if str(args[i]) == "--role" and i + 1 < args.size():
				sim.forced_role = str(args[i + 1])
	_rooms[code] = {
		"code": code,
		"public": is_public,
		"practice": practice,
		"sim": sim,
		"peers": [],
	}

func _process(delta: float) -> void:
	_accept_new()
	_poll_peers()
	_accum += delta
	var step := 1.0 / 20.0
	while _accum >= step:
		_accum -= step
		_tick_rooms(step)

func _accept_new() -> void:
	while _tcp.is_connection_available():
		var conn := _tcp.take_connection()
		var ws := WebSocketPeer.new()
		var err := ws.accept_stream(conn)
		if err != OK:
			continue
		_peers[ws] = {"ws": ws, "id": 0, "room": "", "name": "", "hello": false}

func _poll_peers() -> void:
	var dead: Array = []
	for ws in _peers.keys():
		ws.poll()
		var state: int = ws.get_ready_state()
		if state == WebSocketPeer.STATE_OPEN:
			while ws.get_available_packet_count() > 0:
				var text: String = ws.get_packet().get_string_from_utf8()
				_handle_message(ws, Protocol.decode(text))
		elif state == WebSocketPeer.STATE_CLOSED:
			dead.append(ws)
	for ws in dead:
		_drop_peer(ws)

func _handle_message(ws: WebSocketPeer, msg: Dictionary) -> void:
	if msg.is_empty():
		return
	var peer: Dictionary = _peers[ws]
	var kind := str(msg.get("t", ""))
	if kind == "hello":
		_hello(ws, msg)
		return
	if peer.room == "" or not _rooms.has(peer.room):
		return
	var room: Dictionary = _rooms[peer.room]
	var sim: MatchSim = room.sim
	match kind:
		"input":
			sim.set_input(peer.id, float(msg.get("mx", 0)), float(msg.get("mz", 0)), bool(msg.get("sprint", false)), float(msg.get("yaw", 0)))
		"action":
			sim.apply_action(peer.id, str(msg.get("a", "")), msg.get("target", null))
		"settings":
			sim.apply_settings(peer.id, msg)
		"ready":
			sim.set_ready(peer.id, bool(msg.get("ready", true)))
			if sim.phase == "waiting" and (sim.practice or sim.all_ready()):
				if sim.practice or _human_count(room) >= 2:
					sim.start_round()
		"start":
			if sim.phase == "waiting" or sim.phase == "results":
				if sim.practice:
					_fill_bots(sim)
				sim.start_round()
		"chat":
			var channel := str(msg.get("channel", "proximity"))
			if channel == "proximity" and sim.players.has(peer.id) and sim.players[peer.id].role == "guard" and str(msg.get("msg", "")).begins_with("/r "):
				channel = "radio"
				msg.msg = str(msg.msg).substr(3)
			for delivery in sim.add_chat(peer.id, str(msg.get("msg", "")), channel):
				_send_to_player(room, int(delivery.peer), {"t": "chat", "actor": delivery.actor, "msg": delivery.msg, "channel": delivery.channel})
		"again":
			sim.phase = "waiting"
			sim.winner = ""
			for p in sim.players.values():
				p.ready = p.bot
		_:
			pass

func _hello(ws: WebSocketPeer, msg: Dictionary) -> void:
	var peer: Dictionary = _peers[ws]
	var code := str(msg.get("room", "LOCAL")).to_upper()
	var nickname := str(msg.get("name", "Visitor"))
	var practice := bool(msg.get("practice", false))
	ensure_room(code, bool(msg.get("public", false)), practice, str(msg.get("map", "stadium")))
	var room: Dictionary = _rooms[code]
	if room.peers.size() >= Protocol.MAX_PLAYERS:
		_send(ws, {"t": "error", "code": "room_full"})
		return
	var pid: int = int(Time.get_ticks_usec() % 100000) + int(room.peers.size()) + 1
	while room.sim.players.has(pid):
		pid += 1
	peer.id = pid
	peer.room = code
	peer.name = nickname
	peer.hello = true
	room.peers.append(ws)
	room.sim.add_player(pid, nickname, false)
	if practice:
		_fill_bots(room.sim)
	_send(ws, {"t": "welcome", "id": pid, "room": code})
	_broadcast_room(room)

func _fill_bots(sim: MatchSim) -> void:
	var names := ["Bat", "Sarangerel", "Temujin", "Nara", "Bold", "Oyuun", "Ganzorig"]
	var i := 0
	while sim.players.size() < 4:
		var bid := 50 + i
		if not sim.players.has(bid):
			sim.add_player(bid, names[i % names.size()], true)
		i += 1
		if i > 8:
			break

func _human_count(room: Dictionary) -> int:
	var n := 0
	for p in room.sim.players.values():
		if not p.bot:
			n += 1
	return n

func _tick_rooms(dt: float) -> void:
	for code in _rooms.keys():
		var room: Dictionary = _rooms[code]
		var sim: MatchSim = room.sim
		if autostart and sim.phase == "waiting" and _human_count(room) >= 2:
			sim.start_round()
		sim.tick_sim(dt)
		for ws in room.peers:
			if not _peers.has(ws):
				continue
			var viewer_id := int(_peers[ws].id)
			for ev in sim.events_for(viewer_id):
				_send(ws, {"t": "event", "event": ev})
				if str(ev.get("e", "")) == "craft_start":
					_send(ws, {"t": "craft", "treasure": ev.get("treasure", ""), "pattern": ev.get("pattern", []), "easy": ev.get("easy", true)})
		_broadcast_room(room)
		if sim.phase == "assign":
			for p in sim.players.values():
				if not p.bot:
					_send_to_player(room, p.id, {"t": "role", "role": sim.private_role(p.id)})

func _broadcast_room(room: Dictionary) -> void:
	var sim: MatchSim = room.sim
	for ws in room.peers:
		if not _peers.has(ws):
			continue
		var peer: Dictionary = _peers[ws]
		_send(ws, sim.snapshot_for(peer.id))
		var lobby_msg := {"t": "lobby", "phase": sim.phase, "code": room.code, "map": sim.map_id}
		if sim.phase == "waiting" or sim.phase == "results":
			lobby_msg["players"] = sim.lobby_rows()
		_send(ws, lobby_msg)

func _lobby_players(sim: MatchSim) -> Array:
	var rows: Array = []
	for p in sim.players.values():
		rows.append({"id": p.id, "name": p.name, "ready": p.ready, "bot": p.bot})
	return rows

func _broadcast(room: Dictionary, msg: Dictionary) -> void:
	for ws in room.peers:
		_send(ws, msg)

func _send_to_player(room: Dictionary, player_id: int, msg: Dictionary) -> void:
	for ws in room.peers:
		if _peers.has(ws) and int(_peers[ws].id) == player_id:
			_send(ws, msg)

func _send(ws: WebSocketPeer, msg: Dictionary) -> void:
	if ws.get_ready_state() == WebSocketPeer.STATE_OPEN:
		ws.send_text(Protocol.encode(msg))

func _drop_peer(ws: WebSocketPeer) -> void:
	if not _peers.has(ws):
		return
	var peer: Dictionary = _peers[ws]
	if peer.room != "" and _rooms.has(peer.room):
		var room: Dictionary = _rooms[peer.room]
		room.peers.erase(ws)
		room.sim.remove_player(peer.id)
		_broadcast(room, {"t": "event", "event": {"e": "disconnect"}})
	_peers.erase(ws)

func _register_lobby() -> void:
	var body := JSON.stringify({"port": port, "host": "127.0.0.1"})
	_http.request(lobby_url.rstrip("/") + "/internal/register", ["Content-Type: application/json"], HTTPClient.METHOD_POST, body)

func room_list() -> Array:
	var rows: Array = []
	for room in _rooms.values():
		rows.append({
			"code": room.code,
			"public": room.public,
			"players": room.sim.players.size(),
			"phase": room.sim.phase,
			"map": room.sim.map_id,
		})
	return rows
