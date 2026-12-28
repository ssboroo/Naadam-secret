class_name GameClient
extends Node

signal welcomed(id: int, room: String)
signal snapshot(data: Dictionary)
signal lobby_state(data: Dictionary)
signal role_assigned(data: Dictionary)
signal game_event(data: Dictionary)
signal craft_requested(data: Dictionary)
signal chat_heard(data: Dictionary)
signal failed(reason: String)
signal closed

var my_id: int = 0
var room_code: String = ""
var connected: bool = false
var _ws := WebSocketPeer.new()
var _url: String = ""
var _hello: Dictionary = {}
var _sent_hello: bool = false

func connect_to(url: String, hello: Dictionary) -> void:
	_url = url
	_hello = hello
	_sent_hello = false
	connected = false
	var err := _ws.connect_to_url(url)
	if err != OK:
		failed.emit("connection_failed")

func close() -> void:
	_ws.close()
	connected = false

func send_input(mx: float, mz: float, sprint: bool, yaw: float = 0.0) -> void:
	_send({"t": "input", "mx": mx, "mz": mz, "sprint": sprint, "yaw": yaw})

func send_action(action: String, target: Variant = null) -> void:
	var msg := {"t": "action", "a": action}
	if target != null:
		msg["target"] = target
	_send(msg)

func send_ready(ready: bool = true) -> void:
	_send({"t": "ready", "ready": ready})

func send_start() -> void:
	_send({"t": "start"})

func send_chat(text: String, channel: String = "proximity") -> void:
	_send({"t": "chat", "msg": text, "channel": channel})

func send_settings(settings: Dictionary) -> void:
	var msg := {"t": "settings"}
	for key in settings.keys():
		msg[key] = settings[key]
	_send(msg)

func send_again() -> void:
	_send({"t": "again"})

func _process(_delta: float) -> void:
	_ws.poll()
	var state := _ws.get_ready_state()
	if state == WebSocketPeer.STATE_OPEN:
		connected = true
		if not _sent_hello:
			_send(_hello)
			_sent_hello = true
		while _ws.get_available_packet_count() > 0:
			_handle(Protocol.decode(_ws.get_packet().get_string_from_utf8()))
	elif state == WebSocketPeer.STATE_CLOSED:
		if connected:
			connected = false
			closed.emit()

func _handle(msg: Dictionary) -> void:
	if msg.is_empty():
		return
	match str(msg.get("t", "")):
		"welcome":
			my_id = int(msg.get("id", 0))
			room_code = str(msg.get("room", ""))
			print("WELCOME ", my_id, " ", room_code)
			welcomed.emit(my_id, room_code)
		"snap":
			if int(msg.get("tick", 0)) % 20 == 0:
				print("SNAP ", msg.get("tick", 0), " ", msg.get("phase", ""))
			snapshot.emit(msg)
		"lobby":
			lobby_state.emit(msg)
		"role":
			role_assigned.emit(msg.get("role", {}))
		"event":
			game_event.emit(msg.get("event", {}))
		"craft":
			craft_requested.emit(msg)
		"chat":
			chat_heard.emit(msg)
		"error":
			failed.emit(str(msg.get("code", "connection_failed")))

func _send(msg: Dictionary) -> void:
	if _ws.get_ready_state() == WebSocketPeer.STATE_OPEN:
		_ws.send_text(Protocol.encode(msg))
