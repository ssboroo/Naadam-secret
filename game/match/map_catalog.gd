class_name MapCatalog
extends RefCounted

const IDS := ["stadium", "horse_race", "countryside"]

static func load_map(map_id: String) -> Dictionary:
	var id := map_id
	if id == "random" or not IDS.has(id):
		id = "stadium"
	var path := "res://game/maps/%s.json" % id
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if typeof(parsed) != TYPE_DICTIONARY:
		return {}
	return parsed

static func resolve(map_id: String, rng: RandomNumberGenerator) -> String:
	if map_id == "random" or not IDS.has(map_id):
		return IDS[rng.randi() % IDS.size()]
	return map_id
