class_name TouchControls
extends Control

signal moved(vec: Vector2)
signal sprint_changed(on: bool)
signal action_pressed
signal sprint_pressed

var stick_value := Vector2.ZERO
var sprint_on := false
var _stick_origin := Vector2.ZERO
var _stick_touch := -1
var _base: Panel
var _knob: Panel
var _action: Button
var _sprint: Button

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_preset(Control.PRESET_FULL_RECT)
	_base = _circle(Color(0.08, 0.1, 0.14, 0.45), 78)
	_knob = _circle(Color(0.95, 0.86, 0.45, 0.9), 34)
	add_child(_base)
	add_child(_knob)
	_action = _round_button("●")
	_sprint = _round_button("»")
	add_child(_action)
	add_child(_sprint)
	_action.pressed.connect(func(): action_pressed.emit())
	_sprint.button_down.connect(func():
		sprint_on = true
		sprint_changed.emit(true)
	)
	_sprint.button_up.connect(func():
		sprint_on = false
		sprint_changed.emit(false)
	)
	_layout()
	visible = DisplayServer.is_touchscreen_available() or OS.has_feature("mobile") or OS.get_cmdline_user_args().has("--touch")

func _notification(what: int) -> void:
	if what == NOTIFICATION_RESIZED:
		_layout()

func _layout() -> void:
	if _base == null:
		return
	var s := get_viewport_rect().size
	var margin := 28.0
	_base.position = Vector2(margin, s.y - 78 * 2 - margin)
	_knob.position = _base.position + Vector2(44, 44)
	_stick_origin = _base.position + Vector2(78, 78)
	_action.position = Vector2(s.x - 118, s.y - 128)
	_sprint.position = Vector2(s.x - 210, s.y - 108)
	_action.size = Vector2(88, 88)
	_sprint.size = Vector2(72, 72)
	_style_round(_action, Color(0.82, 0.24, 0.18))
	_style_round(_sprint, Color(0.16, 0.42, 0.72))

func _input(event: InputEvent) -> void:
	if not visible:
		return
	if event is InputEventScreenTouch:
		var e := event as InputEventScreenTouch
		if e.pressed and e.position.distance_to(_stick_origin) < 110:
			_stick_touch = e.index
			_update_stick(e.position)
		elif not e.pressed and e.index == _stick_touch:
			_stick_touch = -1
			stick_value = Vector2.ZERO
			_knob.position = _base.position + Vector2(44, 44)
			moved.emit(stick_value)
	elif event is InputEventScreenDrag and event.index == _stick_touch:
		_update_stick(event.position)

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

func _round_button(text: String) -> Button:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_NONE
	return b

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
	button.add_theme_font_size_override("font_size", 28)
