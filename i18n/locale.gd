extends Node

signal language_changed

var language: String = "en"
var _tables: Dictionary = {}

func _ready() -> void:
	_tables["en"] = _load_table("res://i18n/en.json")
	_tables["mn"] = _load_table("res://i18n/mn.json")
	var saved := str(ProjectSettings.get_setting("naadam/language", ""))
	if saved in _tables:
		language = saved
	elif OS.get_locale_language() == "mn":
		language = "mn"

func set_language(code: String) -> void:
	if code not in _tables:
		return
	language = code
	language_changed.emit()

func t(key: String, args: Dictionary = {}) -> String:
	var table: Dictionary = _tables.get(language, {})
	var text := str(table.get(key, _tables.get("en", {}).get(key, key)))
	for k in args.keys():
		text = text.replace("{%s}" % str(k), str(args[k]))
	return text

func _load_table(path: String) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		push_error("Missing translation file: %s" % path)
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if typeof(parsed) != TYPE_DICTIONARY:
		push_error("Invalid translation file: %s" % path)
		return {}
	return parsed
