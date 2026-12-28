class_name GameHud
extends Control

signal chat_sent(text: String)
signal emote(kind: String)
signal craft_finished(score: float)
signal action_pressed
signal ready_pressed
signal again_pressed
signal leave_pressed

var role_label: Label
var timer_label: Label
var info_label: Label
var slots: HBoxContainer
var chat_box: RichTextLabel
var chat_edit: LineEdit
var portraits: HBoxContainer
var craft_panel: PanelContainer
var results_panel: PanelContainer
var results_label: Label
var action_button: Button
var chat_panel: VBoxContainer
var send_button: Button
var _craft_sequence: Array = []
var _craft_progress: int = 0
var _craft_misses: int = 0
var _font: Font

func setup(font: Font) -> void:
	_font = font
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_build()
	_layout_hud()

func _notification(what: int) -> void:
	if what == NOTIFICATION_RESIZED:
		_layout_hud()

func _layout_hud() -> void:
	var s := get_viewport_rect().size
	if timer_label:
		timer_label.position = Vector2(s.x * 0.5 - 80, 8)
		timer_label.size = Vector2(160, 36)
	if info_label:
		info_label.position = Vector2(s.x * 0.5 - 220, 44)
		info_label.size = Vector2(440, 28)
	if slots:
		slots.position = Vector2(s.x * 0.5 - 220, s.y - 78)
		slots.size = Vector2(440, 40)
	if action_button:
		action_button.position = Vector2(s.x - 168, s.y - 188)
		action_button.size = Vector2(132, 48)
		action_button.visible = s.x > 900
	if craft_panel:
		craft_panel.position = Vector2(s.x * 0.5 - 180, s.y * 0.5 - 120)
		craft_panel.size = Vector2(360, 240)
	if results_panel:
		results_panel.position = Vector2(s.x * 0.5 - 220, s.y * 0.5 - 90)
		results_panel.size = Vector2(440, 180)
	if chat_panel:
		var chat_w := minf(260.0, s.x * 0.34)
		chat_panel.position = Vector2(s.x - chat_w - 16.0, 78.0)
		chat_panel.size = Vector2(chat_w, 120.0)
	if chat_box:
		chat_box.custom_minimum_size = Vector2(minf(240.0, get_viewport_rect().size.x * 0.30), 64)

func refresh_texts() -> void:
	if action_button:
		action_button.text = Loc.t("interact")

func apply_snapshot(snap: Dictionary, my_id: int, role: String) -> void:
	var phase := str(snap.get("phase", ""))
	timer_label.text = "%s  %d" % [Loc.t("timer"), int(ceil(float(snap.get("time", 0))))]
	if phase == "assign":
		info_label.text = Loc.t("phase_assign")
	elif phase == "waiting":
		info_label.text = Loc.t("waiting")
	elif float(snap.get("panic", 0)) > 0.0:
		info_label.text = Loc.t("panic")
	else:
		info_label.text = ""
	if role == "thief":
		role_label.text = Loc.t("you_are_thief")
	elif role == "guard":
		role_label.text = Loc.t("you_are_guard")
	else:
		role_label.text = Loc.t("role_hidden")
	_refresh_portraits(snap.get("players", []))
	_refresh_slots(snap, role)
	results_panel.visible = phase == "results"
	if phase == "results":
		results_label.text = Loc.t("thieves_win") if str(snap.get("winner", "")) == "thieves" else Loc.t("guards_win")
	var you: Dictionary = snap.get("you", {})
	if bool(you.get("arrested", false)):
		info_label.text = Loc.t("spectating")

func show_craft() -> void:
	craft_panel.visible = true
	_craft_sequence = [randi() % 4, randi() % 4, randi() % 4, randi() % 4]
	_craft_progress = 0
	_craft_misses = 0
	_update_craft_label()

func add_chat(name: String, msg: String) -> void:
	chat_box.append_text("%s: %s\n" % [name, msg])

func _build() -> void:
	portraits = HBoxContainer.new()
	portraits.set_anchors_preset(Control.PRESET_TOP_LEFT)
	portraits.offset_left = 16
	portraits.offset_top = 12
	portraits.offset_right = 420
	portraits.offset_bottom = 90
	portraits.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(portraits)

	timer_label = _label(30)
	timer_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	timer_label.add_theme_color_override("font_color", Color(1.0, 0.92, 0.55))
	add_child(timer_label)

	role_label = _label(16)
	role_label.set_anchors_preset(Control.PRESET_TOP_LEFT)
	role_label.offset_left = 16
	role_label.offset_top = 100
	role_label.offset_right = 700
	role_label.offset_bottom = 150
	role_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(role_label)

	info_label = _label(18)
	info_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(info_label)

	slots = HBoxContainer.new()
	slots.alignment = BoxContainer.ALIGNMENT_CENTER
	add_child(slots)

	action_button = Button.new()
	action_button.text = Loc.t("interact")
	action_button.pressed.connect(func(): action_pressed.emit())
	var action_style := StyleBoxFlat.new()
	action_style.bg_color = Color(0.78, 0.22, 0.16)
	action_style.set_corner_radius_all(12)
	action_style.set_border_width_all(2)
	action_style.border_color = Color(0.98, 0.84, 0.4)
	action_button.add_theme_stylebox_override("normal", action_style)
	action_button.add_theme_color_override("font_color", Color(1, 1, 1))
	add_child(action_button)

	chat_panel = VBoxContainer.new()
	add_child(chat_panel)
	chat_box = RichTextLabel.new()
	chat_box.custom_minimum_size = Vector2(220, 64)
	chat_box.scroll_following = true
	chat_panel.add_child(chat_box)
	var row := HBoxContainer.new()
	chat_panel.add_child(row)
	chat_edit = LineEdit.new()
	chat_edit.placeholder_text = Loc.t("chat")
	chat_edit.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(chat_edit)
	send_button = Button.new()
	send_button.text = Loc.t("send")
	send_button.custom_minimum_size = Vector2(64, 32)
	send_button.pressed.connect(_send_chat)
	row.add_child(send_button)
	chat_edit.text_submitted.connect(func(_t): _send_chat())

	var emotes := HBoxContainer.new()
	emotes.set_anchors_preset(Control.PRESET_TOP_LEFT)
	emotes.offset_left = 16
	emotes.offset_top = 156
	emotes.offset_right = 320
	emotes.offset_bottom = 196
	add_child(emotes)
	for pair in [["emote_wave", "wave"], ["emote_cheer", "cheer"], ["emote_bow", "bow"]]:
		var b := Button.new()
		b.text = Loc.t(pair[0])
		var kind: String = pair[1]
		b.pressed.connect(func(): emote.emit(kind))
		emotes.add_child(b)

	craft_panel = PanelContainer.new()
	craft_panel.visible = false
	add_child(craft_panel)
	var cv := VBoxContainer.new()
	craft_panel.add_child(cv)
	var title := _label(20)
	title.name = "CraftTitle"
	title.text = Loc.t("craft_title")
	cv.add_child(title)
	var hint := _label(14)
	hint.name = "CraftHint"
	hint.text = Loc.t("craft_hint")
	cv.add_child(hint)
	var colors := HBoxContainer.new()
	cv.add_child(colors)
	var palette := [Color(0.8, 0.15, 0.15), Color(0.15, 0.35, 0.8), Color(0.9, 0.75, 0.15), Color(0.15, 0.55, 0.3)]
	for i in 4:
		var b := Button.new()
		b.custom_minimum_size = Vector2(64, 64)
		var sb := StyleBoxFlat.new()
		sb.bg_color = palette[i]
		b.add_theme_stylebox_override("normal", sb)
		var idx := i
		b.pressed.connect(func(): _craft_tap(idx))
		colors.add_child(b)

	results_panel = PanelContainer.new()
	results_panel.visible = false
	add_child(results_panel)
	var rv := VBoxContainer.new()
	results_panel.add_child(rv)
	results_label = _label(20)
	results_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	rv.add_child(results_label)
	var again := Button.new()
	again.text = Loc.t("play_again")
	again.pressed.connect(func(): again_pressed.emit())
	rv.add_child(again)
	var leave := Button.new()
	leave.text = Loc.t("leave")
	leave.pressed.connect(func(): leave_pressed.emit())
	rv.add_child(leave)

func _refresh_portraits(players: Array) -> void:
	for c in portraits.get_children():
		c.queue_free()
	for p in players:
		var box := VBoxContainer.new()
		var frame := PanelContainer.new()
		var deel: Array = p.get("deel", [0.6, 0.2, 0.2])
		var style := StyleBoxFlat.new()
		style.bg_color = Color(float(deel[0]), float(deel[1]), float(deel[2]))
		style.set_corner_radius_all(22)
		style.set_border_width_all(3)
		style.border_color = Color(0.98, 0.84, 0.38)
		frame.add_theme_stylebox_override("panel", style)
		frame.custom_minimum_size = Vector2(46, 46)
		var face := Label.new()
		face.text = str(p.get("name", "?")).substr(0, 1).to_upper()
		face.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		face.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		face.add_theme_font_size_override("font_size", 20)
		face.add_theme_color_override("font_color", Color(1, 1, 1))
		frame.add_child(face)
		box.add_child(frame)
		var n := _label(12)
		n.text = str(p.get("name", ""))
		box.add_child(n)
		portraits.add_child(box)

func _refresh_slots(snap: Dictionary, role: String) -> void:
	for c in slots.get_children():
		c.queue_free()
	var you: Dictionary = snap.get("you", {})
	var carrying := str(you.get("carrying", ""))
	for t in snap.get("treasures", []):
		var chip := PanelContainer.new()
		var style := StyleBoxFlat.new()
		style.bg_color = Color(0.12, 0.16, 0.22, 0.88)
		style.set_corner_radius_all(8)
		style.set_border_width_all(2)
		style.border_color = Color(0.92, 0.74, 0.28) if carrying == str(t.id) or bool(t.get("delivered", false)) else Color(0.45, 0.48, 0.52)
		chip.add_theme_stylebox_override("panel", style)
		var lab := _label(12)
		var mark := "○"
		if bool(t.get("delivered", false)):
			mark = "✓"
		elif carrying == str(t.id):
			mark = "◆"
		lab.text = "%s %s" % [mark, Loc.t(str(t.get("name_key", "treasure_cup")))]
		chip.add_child(lab)
		slots.add_child(chip)
	if role == "guard":
		var w := _label(12)
		w.text = "%s %d/3" % [Loc.t("wrong_arrests"), int(snap.get("wrong", 0))]
		slots.add_child(w)

func _craft_tap(idx: int) -> void:
	if _craft_progress >= _craft_sequence.size():
		return
	if idx == int(_craft_sequence[_craft_progress]):
		_craft_progress += 1
	else:
		_craft_misses += 1
	if _craft_progress >= _craft_sequence.size() or _craft_misses >= 3:
		var score := clampf(1.0 - float(_craft_misses) * 0.22, 0.2, 1.0)
		craft_panel.visible = false
		craft_finished.emit(score)
	else:
		_update_craft_label()

func _update_craft_label() -> void:
	var hint := craft_panel.find_child("CraftHint", true, false)
	if hint:
		var names := ["R", "B", "Y", "G"]
		var shown := ""
		for i in _craft_sequence:
			shown += names[int(i)] + " "
		hint.text = "%s  %s" % [Loc.t("craft_hint"), shown]

func _send_chat() -> void:
	var text := chat_edit.text.strip_edges()
	if text != "":
		chat_sent.emit(text)
		chat_edit.text = ""

func _label(size: int) -> Label:
	var l := Label.new()
	if _font:
		l.add_theme_font_override("font", _font)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", Color(1, 1, 1))
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	l.add_theme_constant_override("outline_size", 6)
	return l
