class_name GameHud
extends Control

signal chat_sent(text: String)
signal emote(kind: String)
signal craft_finished(taps: Array)
signal action_pressed
signal again_pressed
signal leave_pressed
signal disguise_picked(type_id: String)
signal quickchat(phrase: String)
signal settings_changed(settings: Dictionary)
signal escape_tapped

var role_label: Label
var timer_label: Label
var info_label: Label
var slots: HBoxContainer
var chat_box: RichTextLabel
var chat_edit: LineEdit
var craft_panel: PanelContainer
var results_panel: PanelContainer
var results_label: Label
var action_button: Button
var chat_panel: VBoxContainer
var disguise_panel: PanelContainer
var escape_panel: PanelContainer
var escape_label: Label
var settings_box: VBoxContainer
var lobby_label: Label
var quick_box: HFlowContainer
var _quick_role: String = ""
var _font: Font
var _pattern: Array = []
var _taps: Array = []
var _role: String = ""
var _marker: float = 0.0

func setup(font: Font) -> void:
	_font = font
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_build()
	_layout_hud()

func _notification(what: int) -> void:
	if what == NOTIFICATION_RESIZED:
		_layout_hud()

func _chip(fill: Color) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = fill
	sb.border_color = fill.lightened(0.28)
	sb.set_border_width_all(3)
	sb.set_corner_radius_all(16)
	sb.content_margin_left = 10
	sb.content_margin_right = 10
	sb.content_margin_top = 6
	sb.content_margin_bottom = 6
	return sb

func _layout_hud() -> void:
	var s := get_viewport_rect().size
	var role_back := get_node_or_null("RoleBack") as Panel
	if role_back:
		var role_w := minf(448.0, maxf(280.0, s.x * 0.42))
		role_back.position = Vector2(12, 12)
		role_back.size = Vector2(role_w, 112)
	if role_label:
		var role_w2 := minf(424.0, maxf(256.0, s.x * 0.42 - 24.0))
		role_label.position = Vector2(24, 20)
		role_label.size = Vector2(role_w2, 96)
	var timer_back := get_node_or_null("TimerBack") as Panel
	if timer_back:
		timer_back.position = Vector2(s.x * 0.5 - 110, 12)
		timer_back.size = Vector2(220, 54)
	if timer_label:
		timer_label.position = Vector2(s.x * 0.5 - 110, 14)
		timer_label.size = Vector2(220, 52)
	if info_label:
		info_label.position = Vector2(s.x * 0.5 - 240, 70)
		info_label.size = Vector2(480, 28)
	if slots:
		slots.position = Vector2(s.x * 0.5 - 240, s.y - 78)
		slots.size = Vector2(480, 40)
	if action_button:
		action_button.position = Vector2(s.x - 168, s.y - 188)
		action_button.size = Vector2(132, 48)
		action_button.visible = s.x > 980
	if craft_panel:
		craft_panel.position = Vector2(s.x * 0.5 - 190, s.y * 0.5 - 130)
		craft_panel.size = Vector2(380, 250)
	if results_panel:
		results_panel.position = Vector2(s.x * 0.5 - 240, s.y * 0.5 - 140)
		results_panel.size = Vector2(480, 280)
	if chat_panel:
		var chat_w := minf(236.0, s.x * 0.26)
		chat_panel.position = Vector2(s.x - chat_w - 14.0, 74.0)
		chat_panel.size = Vector2(chat_w, 96.0)
		var chat_back := get_node_or_null("ChatBack") as Panel
		if chat_back:
			chat_back.position = chat_panel.position - Vector2(6, 4)
			chat_back.size = chat_panel.size + Vector2(12, 8)
	if disguise_panel:
		disguise_panel.position = Vector2(s.x * 0.5 - 210, s.y * 0.5 - 150)
	if escape_panel:
		escape_panel.position = Vector2(s.x * 0.5 - 180, s.y * 0.5 - 80)

func apply_snapshot(snap: Dictionary, _my_id: int, role: String) -> void:
	_role = role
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
		role_label.text = Loc.t("you_are_police")
	else:
		role_label.text = Loc.t("role_hidden")
	_refresh_slots(snap, role)
	_refresh_quick(role)
	var you: Dictionary = snap.get("you", {})
	escape_panel.visible = bool(you.get("jailed", false)) and phase == "playing"
	if escape_panel.visible:
		_marker = float(you.get("escape_marker", 0.0))
		escape_label.text = "%s  %d/%d" % [Loc.t("escape_rope"), int(you.get("escape_done", 0)), int(you.get("escape_need", 5))]
		info_label.text = Loc.t("jailed_hint")
	results_panel.visible = phase == "results"
	if phase == "results":
		var lines := Loc.t("thieves_win") if str(snap.get("winner", "")) == "thieves" else Loc.t("police_win")
		for row in snap.get("reveal", []):
			lines += "\n%s — %s" % [str(row.get("name", "")), Loc.t("thief") if str(row.get("role", "")) == "thief" else Loc.t("police")]
		results_label.text = lines
	if disguise_panel:
		disguise_panel.visible = disguise_panel.visible and role == "thief"
	if settings_box:
		settings_box.visible = phase == "waiting" and bool(snap.get("host", false))

func show_lobby(data: Dictionary) -> void:
	if lobby_label == null:
		return
	var names: Array = []
	for p in data.get("players", []):
		names.append(str(p.get("name", "")))
	lobby_label.text = "%s: %s" % [Loc.t("players"), ", ".join(names)]
	lobby_label.visible = str(data.get("phase", "")) == "waiting"

func show_craft(pattern: Array) -> void:
	_pattern = pattern.duplicate()
	_taps.clear()
	craft_panel.visible = true
	_update_craft_label()

func toggle_disguise() -> void:
	if disguise_panel:
		disguise_panel.visible = not disguise_panel.visible

func add_chat(msg: String) -> void:
	chat_box.append_text("%s\n" % msg)

func _build() -> void:
	timer_label = _label(34)
	timer_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	timer_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	timer_label.add_theme_color_override("font_color", Color(0.18, 0.28, 0.48))
	timer_label.add_theme_color_override("font_outline_color", Color(1, 0.98, 0.92))
	timer_label.add_theme_constant_override("outline_size", 8)
	var timer_back := Panel.new()
	timer_back.name = "TimerBack"
	var timer_style := StyleBoxFlat.new()
	timer_style.bg_color = Color(1.0, 0.96, 0.86, 0.94)
	timer_style.border_color = Color(0.95, 0.62, 0.22)
	timer_style.set_border_width_all(4)
	timer_style.set_corner_radius_all(22)
	timer_back.add_theme_stylebox_override("panel", timer_style)
	timer_back.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(timer_back)
	add_child(timer_label)

	var role_back := Panel.new()
	role_back.name = "RoleBack"
	var role_style := StyleBoxFlat.new()
	role_style.bg_color = Color(0.12, 0.16, 0.22, 0.42)
	role_style.set_corner_radius_all(14)
	role_back.add_theme_stylebox_override("panel", role_style)
	role_back.mouse_filter = Control.MOUSE_FILTER_IGNORE
	role_back.set_anchors_preset(Control.PRESET_TOP_LEFT)
	role_back.offset_left = 12
	role_back.offset_top = 12
	role_back.offset_right = 460
	role_back.offset_bottom = 124
	add_child(role_back)
	role_label = _label(16)
	role_label.set_anchors_preset(Control.PRESET_TOP_LEFT)
	role_label.offset_left = 24
	role_label.offset_top = 18
	role_label.offset_right = 448
	role_label.offset_bottom = 118
	role_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	role_label.clip_text = true
	add_child(role_label)

	lobby_label = _label(14)
	lobby_label.set_anchors_preset(Control.PRESET_TOP_LEFT)
	lobby_label.offset_left = 16
	lobby_label.offset_top = 72
	lobby_label.offset_right = 520
	lobby_label.offset_bottom = 110
	add_child(lobby_label)

	info_label = _label(18)
	info_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(info_label)

	slots = HBoxContainer.new()
	slots.alignment = BoxContainer.ALIGNMENT_CENTER
	add_child(slots)

	action_button = Button.new()
	action_button.text = "●  " + Loc.t("interact")
	action_button.add_theme_stylebox_override("normal", _chip(Color(0.95, 0.45, 0.28)))
	action_button.add_theme_stylebox_override("hover", _chip(Color(1.0, 0.58, 0.36)))
	action_button.pressed.connect(func(): action_pressed.emit())
	add_child(action_button)

	var chat_back := Panel.new()
	chat_back.name = "ChatBack"
	var chat_style := StyleBoxFlat.new()
	chat_style.bg_color = Color(0.10, 0.14, 0.20, 0.28)
	chat_style.set_corner_radius_all(12)
	chat_back.add_theme_stylebox_override("panel", chat_style)
	chat_back.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(chat_back)
	chat_panel = VBoxContainer.new()
	add_child(chat_panel)
	chat_box = RichTextLabel.new()
	chat_box.custom_minimum_size = Vector2(160, 32)
	chat_box.scroll_following = true
	chat_panel.add_child(chat_box)
	var row := HBoxContainer.new()
	chat_panel.add_child(row)
	chat_edit = LineEdit.new()
	chat_edit.placeholder_text = Loc.t("chat")
	chat_edit.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(chat_edit)
	var send_button := Button.new()
	send_button.text = Loc.t("send")
	send_button.custom_minimum_size = Vector2(52, 26)
	send_button.pressed.connect(_send_chat)
	row.add_child(send_button)
	chat_edit.text_submitted.connect(func(_t): _send_chat())
	quick_box = HFlowContainer.new()
	chat_panel.add_child(quick_box)
	_refresh_quick("")

	var emotes := HBoxContainer.new()
	emotes.set_anchors_preset(Control.PRESET_TOP_LEFT)
	emotes.offset_left = 16
	emotes.offset_top = 112
	emotes.offset_right = 320
	emotes.offset_bottom = 150
	add_child(emotes)
	for pair in [["✦", "wave", Color(0.28, 0.62, 0.95)], ["★", "cheer", Color(0.96, 0.62, 0.18)], ["↓", "bow", Color(0.32, 0.72, 0.46)]]:
		var b := Button.new()
		b.text = str(pair[0])
		b.tooltip_text = Loc.t("emote_" + str(pair[1]))
		b.custom_minimum_size = Vector2(52, 44)
		var kind: String = str(pair[1])
		var fill: Color = pair[2]
		b.add_theme_stylebox_override("normal", _chip(fill))
		b.add_theme_stylebox_override("hover", _chip(fill.lightened(0.12)))
		b.add_theme_font_size_override("font_size", 22)
		b.pressed.connect(func(): emote.emit(kind))
		emotes.add_child(b)

	craft_panel = PanelContainer.new()
	craft_panel.visible = false
	add_child(craft_panel)
	var cv := VBoxContainer.new()
	craft_panel.add_child(cv)
	var title := _label(20)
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

	disguise_panel = PanelContainer.new()
	disguise_panel.visible = false
	add_child(disguise_panel)
	var dv := VBoxContainer.new()
	disguise_panel.add_child(dv)
	var dt := _label(18)
	dt.text = Loc.t("disguise")
	dv.add_child(dt)
	for type_id in MatchSim.CROWD_TYPES:
		var db := Button.new()
		db.text = Loc.t("type_" + type_id)
		var picked: String = type_id
		db.pressed.connect(func():
			disguise_panel.visible = false
			disguise_picked.emit(picked)
		)
		dv.add_child(db)

	escape_panel = PanelContainer.new()
	escape_panel.visible = false
	add_child(escape_panel)
	var ev := VBoxContainer.new()
	escape_panel.add_child(ev)
	escape_label = _label(16)
	ev.add_child(escape_label)
	var tap := Button.new()
	tap.text = Loc.t("escape_tap")
	tap.custom_minimum_size = Vector2(160, 48)
	tap.pressed.connect(func(): escape_tapped.emit())
	ev.add_child(tap)

	results_panel = PanelContainer.new()
	results_panel.visible = false
	add_child(results_panel)
	var rv := VBoxContainer.new()
	results_panel.add_child(rv)
	results_label = _label(16)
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

	settings_box = VBoxContainer.new()
	settings_box.set_anchors_preset(Control.PRESET_TOP_LEFT)
	settings_box.offset_left = 16
	settings_box.offset_top = 160
	settings_box.offset_right = 280
	settings_box.offset_bottom = 360
	settings_box.visible = false
	add_child(settings_box)
	var st := _label(14)
	st.text = Loc.t("host_settings")
	settings_box.add_child(st)
	for map_id in ["stadium", "horse_race", "countryside", "random"]:
		var mb := Button.new()
		mb.text = Loc.t("map_" + map_id) if map_id != "random" else Loc.t("map_random")
		var chosen: String = map_id
		mb.pressed.connect(func(): settings_changed.emit({"map": chosen}))
		settings_box.add_child(mb)
	var time_btn := Button.new()
	time_btn.text = Loc.t("round_long")
	time_btn.pressed.connect(func(): settings_changed.emit({"round_seconds": 480}))
	settings_box.add_child(time_btn)
	var police_btn := Button.new()
	police_btn.text = Loc.t("police_two")
	police_btn.pressed.connect(func(): settings_changed.emit({"police_count": 2}))
	settings_box.add_child(police_btn)
	var obj_btn := Button.new()
	obj_btn.text = Loc.t("objectives_two")
	obj_btn.pressed.connect(func(): settings_changed.emit({"objective_count": 2}))
	settings_box.add_child(obj_btn)
	var lock_btn := Button.new()
	lock_btn.text = Loc.t("type_lock")
	lock_btn.pressed.connect(func(): settings_changed.emit({"type_lock": true}))
	settings_box.add_child(lock_btn)

func _refresh_quick(role: String) -> void:
	if quick_box == null or role == _quick_role:
		return
	_quick_role = role
	for child in quick_box.get_children():
		child.queue_free()
	var phrases: Array = ["qc_police", "qc_go", "qc_help", "qc_fake", "qc_carry"]
	if role == "guard":
		phrases = ["qc_suspect", "qc_backup", "qc_booking", "qc_search", "qc_clear"]
	for phrase in phrases:
		var qb := Button.new()
		qb.text = Loc.t(str(phrase))
		qb.custom_minimum_size = Vector2(0, 22)
		qb.add_theme_font_size_override("font_size", 12)
		var key: String = str(phrase)
		qb.pressed.connect(func(): quickchat.emit(key))
		quick_box.add_child(qb)

func _refresh_slots(snap: Dictionary, role: String) -> void:
	for c in slots.get_children():
		c.queue_free()
	var you: Dictionary = snap.get("you", {})
	var carrying := str(you.get("carrying", ""))
	for t in snap.get("treasures", []):
		var chip := _label(12)
		var mark := "○"
		if bool(t.get("missing", false)):
			mark = "✓"
		elif carrying == str(t.id):
			mark = "◆"
		chip.text = "%s %s" % [mark, Loc.t(str(t.get("name_key", "treasure_cup")))]
		slots.add_child(chip)
	if role == "guard":
		var w := _label(12)
		w.text = "%s %d" % [Loc.t("arrest_chances"), int(snap.get("chances", 0))]
		slots.add_child(w)

func _craft_tap(idx: int) -> void:
	_taps.append(idx)
	if _taps.size() >= _pattern.size():
		craft_panel.visible = false
		craft_finished.emit(_taps.duplicate())
	else:
		_update_craft_label()

func _update_craft_label() -> void:
	var hint := craft_panel.find_child("CraftHint", true, false)
	if hint:
		var names := ["R", "B", "Y", "G"]
		var shown := ""
		for i in _pattern:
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
