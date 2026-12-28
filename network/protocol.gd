class_name Protocol
extends RefCounted

const DEFAULT_LOBBY := "http://127.0.0.1:8080"
const DEFAULT_GAME_PORT := 9080
const MAX_PLAYERS := 8
const MIN_PLAYERS := 2

static func encode(msg: Dictionary) -> String:
	return JSON.stringify(msg)

static func decode(text: String) -> Dictionary:
	var parsed: Variant = JSON.parse_string(text)
	if typeof(parsed) != TYPE_DICTIONARY:
		return {}
	return parsed

static func ws_url(host: String, port: int) -> String:
	return "ws://%s:%d" % [host, port]
