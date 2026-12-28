class_name TouchControls
extends Control

signal moved(vec: Vector2)
signal sprint_changed(on: bool)
signal action_pressed
signal jump_pressed
signal disguise_pressed
signal blend_pressed
signal bump_pressed
signal drop_pressed
signal whistle_pressed
signal inspect_pressed
signal look_drag(delta: Vector2)

var stick_value := Vector2.ZERO
var sprint_on := false
var role: String = ""
var _stick_origin := Vector2.ZERO
var _stick_touch := -1
var _look_touch := -1
var _base: Panel
var _knob: Panel
var _buttons: Dictionary = {}

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_preset(Control.PRESET_FULL_RECT)
	_base = _circle(Color(0.08, 0.1, 0.14, 0.45), 78)
	_knob = _circle(Color(0.95, 0.86, 0.45, 0.9), 34)
	add_child(_base)
	add_child(_knob)
	_add_button("action", "●", func(): action_pressed.emit())
	_add_button("sprint", "»", Callable())
	_add_button("jump", "⤒", func(): jump_pressed.emit())
	_add_button("disguise", "☺", func(): disguise_pressed.emit())
	_add_button("blend", "◌", func(): blend_pressed.emit())
	_add_button("bump", "➤", func(): bump_pressed.emit())
	_add_button("drop", "↓", func(): drop_pressed.emit())
	_add_button("whistle", "♪", func(): whistle_pressed.emit())
	_add_button("inspect", "◉", func(): inspect_pressed.emit())
	var sprint: Button = _buttons.sprint
	sprint.button_down.connect(func():
		sprint_on = true
		sprint_changed.emit(true)
	)
	sprint.button_up.connect(func():
		sprint_on = false
		sprint_changed.emit(false)
	)
	_layout()
	visible = DisplayServer.is_touchscreen_available() or OS.has_feature("mobile") or OS.get_cmdline_user_args().has("--touch")

func set_role(next_role: String) -> void:
	role = next_role
	_layout()

func _add_button(id: String, text: String, cb: Callable) -> void:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_NONE
	if cb.is_valid():
		b.pressed.connect(cb)
	add_child(b)
	_buttons[id] = b

func _notification(what: int) -> void:
	if what == NOTIFICATION_RESIZED:
		_layout()

func _layout() -> void:
	if _base == null:
		return
	var s := get_viewport_rect().size
	var safe := 18.0
	_base.position = Vector2(safe + 10, s.y - 78 * 2 - safe)
	_knob.position = _base.position + Vector2(44, 44)
	_stick_origin = _base.position + Vector2(78, 78)
	var order: Array = ["action", "sprint", "jump", "drop"]
	if role == "thief" or role == "":
		order.append_array(["disguise", "blend", "bump"])
	if role == "guard" or role == "":
		order.append_array(["whistle", "inspect"])
	var i := 0
	for id in _buttons.keys():
		var b: Button = _buttons[id]
		b.visible = order.has(id)
		if not b.visible:
			continue
		var col := i % 3
		var row := int(i / 3)
		b.position = Vector2(s.x - 118 - col * 78, s.y - 128 - row * 78)
		b.size = Vector2(68, 68)
		_style_round(b, Color(0.82, 0.24, 0.18) if id == "action" else Color(0.16, 0.38, 0.62))
		i += 1

func _input(event: InputEvent) -> void:
	if not visible:
		return
	if event is InputEventScreenTouch:
		var e := event as InputEventScreenTouch
		if e.pressed and e.position.distance_to(_stick_origin) < 110:
			_stick_touch = e.index
			_update_stick(e.position)
		elif e.pressed and e.position.x > get_viewport_rect().size.x * 0.45 and e.position.y < get_viewport_rect().size.y * 0.62:
			_look_touch = e.index
		elif not e.pressed and e.index == _stick_touch:
			_stick_touch = -1
			stick_value = Vector2.ZERO
			_knob.position = _base.position + Vector2(44, 44)
			moved.emit(stick_value)
		elif not e.pressed and e.index == _look_touch:
			_look_touch = -1
	elif event is InputEventScreenDrag and event.index == _stick_touch:
		_update_stick(event.position)
	elif event is InputEventScreenDrag and event.index == _look_touch:
		look_drag.emit(event.relative)

func _update_stick(pos: Vector2) -> void:
	var delta := pos - _stick_origin
	if delta.length() > 70:
		delta = delta.normalized() * 70
	_knob.position = _stick_origin + delta - Vector2(34, 34)
	stick_value = Vector2(delta.x / 70.0, delta.y / 70.0)
	moved.emit(stick_value)

func _circle(color: Color, radius: float) -> Panel:
	var p := Panel.new()
	p.size = Vector2(radius * 2, radius * 2)
	var sb := StyleBoxFlat.new()
	sb.bg_color = color
	sb.corner_radius_top_left = int(radius)
	sb.corner_radius_top_right = int(radius)
	sb.corner_radius_bottom_left = int(radius)
	sb.corner_radius_bottom_right = int(radius)
	p.add_theme_stylebox_override("panel", sb)
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return p

func _style_round(button: Button, color: Color) -> void:
	var sb := StyleBoxFlat.new()
	sb.bg_color = color
	sb.set_corner_radius_all(28)
	sb.set_border_width_all(3)
	sb.border_color = Color(1, 0.92, 0.7)
	button.add_theme_stylebox_override("normal", sb)
	button.add_theme_stylebox_override("hover", sb)
	button.add_theme_stylebox_override("pressed", sb)
	button.add_theme_color_override("font_color", Color(1, 1, 1))
	button.add_theme_font_size_override("font_size", 22)
