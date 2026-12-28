extends Node

var server: GameServer
var client: GameClient
var world: FestivalWorld
var hud: GameHud
var touch: TouchControls
var sfx: Sfx
var menu: Control
var font: Font
var my_role: String = ""
var last_snap: Dictionary = {}
var move_vec := Vector2.ZERO
var sprinting := false
var nickname: String = "Visitor"
var lobby_url: String = Protocol.DEFAULT_LOBBY
var status_label: Label
var nick_edit: LineEdit
var code_edit: LineEdit
var lobby_edit: LineEdit
var rooms_box: VBoxContainer
var howto_panel: PanelContainer
var in_match := false
var autoplay := false
var http: HTTPRequest
var ui_layer: CanvasLayer
var preview_world: FestivalWorld

func _ready() -> void:
	font = load("res://assets/fonts/NotoSans-Regular.ttf")
	_apply_theme()
	var boot_args := _parse_args()
	if boot_args.has("lang"):
		Loc.set_language(str(boot_args.lang))
	sfx = Sfx.new()
	add_child(sfx)
	http = HTTPRequest.new()
	add_child(http)
	var args := _parse_args()
	if args.get("dedicated", false):
		_start_dedicated(args)
		return
	if args.get("demo_solo", false):
		_build_menu()
		nick_edit.text = "Nara"
		_on_solo()
		if world and args.get("closeup", false):
			world.closeup = true
		return
	if args.get("client", false):
		autoplay = bool(args.get("autoplay", false))
		nickname = str(args.get("name", "Bot"))
		_build_game_layer()
		_connect_game(str(args.get("url", "ws://127.0.0.1:9080")), str(args.get("room", "SMOKE")), false, false)
		return
	_build_menu()

func _process(_delta: float) -> void:
	if client == null or not in_match:
		return
	var mx := move_vec.x
	var mz := move_vec.y
	if not touch or not touch.visible:
		mx = Input.get_action_strength("move_right") - Input.get_action_strength("move_left")
		mz = Input.get_action_strength("move_back") - Input.get_action_strength("move_forward")
		if Input.is_action_pressed("sprint"):
			sprinting = true
		elif not Input.is_action_pressed("sprint") and (touch == null or not touch.sprint_on):
			sprinting = false
	if autoplay:
		_autoplay_step()
	client.send_input(mx, mz, sprinting)
	if Input.is_action_just_pressed("interact"):
		_do_interact()

func _start_dedicated(args: Dictionary) -> void:
	server = GameServer.new()
	add_child(server)
	var port := int(args.get("port", Protocol.DEFAULT_GAME_PORT))
	server.start(port, str(args.get("lobby", "")), true)
	print("Dedicated Naadam server ready")

func _ensure_ui_layer() -> void:
	if ui_layer == null:
		ui_layer = CanvasLayer.new()
		add_child(ui_layer)

func _build_menu() -> void:
	_ensure_ui_layer()
	menu = Control.new()
	menu.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui_layer.add_child(menu)
	if preview_world:
		preview_world.queue_free()
	preview_world = FestivalWorld.new()
	add_child(preview_world)
	preview_world.build()
	preview_world.closeup = false
	if preview_world.camera:
		preview_world.camera.global_position = Vector3(8, 4.2, 16)
		preview_world.camera.look_at(Vector3(0, 1.2, 2), Vector3.UP)
	var shade := ColorRect.new()
	shade.color = Color(0.04, 0.08, 0.12, 0.28)
	shade.set_anchors_preset(Control.PRESET_FULL_RECT)
	menu.add_child(shade)
	var panel := PanelContainer.new()
	panel.set_anchors_preset(Control.PRESET_CENTER)
	panel.offset_left = -430
	panel.offset_right = 70
	panel.offset_top = -292
	panel.offset_bottom = 292
	panel.add_theme_stylebox_override("panel", _panel_style(Color(0.10, 0.16, 0.24, 0.94), Color(0.92, 0.74, 0.28)))
	menu.add_child(panel)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 8)
	panel.add_child(v)
	var title := _title(Loc.t("game_title"), 36)
	title.add_theme_color_override("font_color", Color(0.98, 0.86, 0.42))
	v.add_child(title)
	v.add_child(_title(Loc.t("game_subtitle"), 15))
	nick_edit = LineEdit.new()
	nick_edit.placeholder_text = Loc.t("nickname")
	nick_edit.text = nickname
	v.add_child(nick_edit)
	v.add_child(_styled_btn(Loc.t("solo"), _on_solo, Color(0.78, 0.22, 0.18)))
	v.add_child(_styled_btn(Loc.t("create_private"), func(): _on_create(false), Color(0.16, 0.38, 0.68)))
	v.add_child(_styled_btn(Loc.t("create_public"), func(): _on_create(true), Color(0.16, 0.48, 0.36)))
	var join_row := HBoxContainer.new()
	code_edit = LineEdit.new()
	code_edit.placeholder_text = Loc.t("room_code")
	code_edit.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	join_row.add_child(code_edit)
	join_row.add_child(_styled_btn(Loc.t("join"), _on_join, Color(0.72, 0.52, 0.14)))
	v.add_child(join_row)
	v.add_child(_styled_btn(Loc.t("public_rooms"), _refresh_rooms, Color(0.22, 0.28, 0.40)))
	rooms_box = VBoxContainer.new()
	v.add_child(rooms_box)
	var lang := HBoxContainer.new()
	lang.add_child(_styled_btn(Loc.t("english"), func(): _set_lang("en"), Color(0.20, 0.24, 0.34)))
	lang.add_child(_styled_btn(Loc.t("mongolian"), func(): _set_lang("mn"), Color(0.20, 0.24, 0.34)))
	v.add_child(lang)
	v.add_child(_styled_btn(Loc.t("how_to_play"), _show_howto, Color(0.28, 0.22, 0.16)))
	var advanced := _styled_btn(Loc.t("advanced"), func(): lobby_edit.visible = not lobby_edit.visible, Color(0.18, 0.18, 0.22))
	v.add_child(advanced)
	lobby_edit = LineEdit.new()
	lobby_edit.placeholder_text = Loc.t("lobby_url")
	lobby_edit.text = lobby_url
	lobby_edit.visible = false
	v.add_child(lobby_edit)
	status_label = _title("", 14)
	v.add_child(status_label)
	howto_panel = PanelContainer.new()
	howto_panel.visible = false
	howto_panel.set_anchors_preset(Control.PRESET_CENTER)
	howto_panel.offset_left = -280
	howto_panel.offset_right = 280
	howto_panel.offset_top = -180
	howto_panel.offset_bottom = 180
	menu.add_child(howto_panel)
	var hv := VBoxContainer.new()
	howto_panel.add_child(hv)
	var body := _title(Loc.t("howto_body"), 15)
	body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	hv.add_child(body)
	hv.add_child(_btn(Loc.t("back"), func(): howto_panel.visible = false))

func _build_game_layer() -> void:
	if menu:
		menu.visible = false
	if preview_world:
		preview_world.queue_free()
		preview_world = null
	_ensure_ui_layer()
	world = FestivalWorld.new()
	add_child(world)
	world.build()
	hud = GameHud.new()
	ui_layer.add_child(hud)
	hud.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	hud.setup(font)
	hud.chat_sent.connect(func(text): client.send_chat(text))
	hud.emote.connect(func(kind): client.send_action("emote", kind))
	hud.craft_finished.connect(_on_craft_finished)
	hud.action_pressed.connect(_do_interact)
	hud.again_pressed.connect(func(): client.send_again(); client.send_start())
	hud.leave_pressed.connect(_leave_match)
	touch = TouchControls.new()
	ui_layer.add_child(touch)
	touch.moved.connect(func(v): move_vec = Vector2(v.x, v.y))
	touch.sprint_changed.connect(func(on): sprinting = on)
	touch.action_pressed.connect(_do_interact)
	in_match = true

func _ensure_local_server() -> void:
	if server != null:
		return
	server = GameServer.new()
	add_child(server)
	var err := server.start(Protocol.DEFAULT_GAME_PORT)
	if err != OK:
		# Port may already be taken by a dedicated process; clients can still join it.
		server.queue_free()
		server = null

func _on_solo() -> void:
	nickname = nick_edit.text.strip_edges()
	if nickname == "":
		nickname = "Visitor"
	_ensure_local_server()
	_build_game_layer()
	_connect_game("ws://127.0.0.1:%d" % Protocol.DEFAULT_GAME_PORT, "SOLO", false, true)

func _on_create(is_public: bool) -> void:
	nickname = nick_edit.text.strip_edges()
	lobby_url = lobby_edit.text.strip_edges()
	status_label.text = Loc.t("connecting")
	var body := JSON.stringify({"nickname": nickname, "public": is_public})
	var err := http.request(lobby_url.rstrip("/") + "/rooms", ["Content-Type: application/json"], HTTPClient.METHOD_POST, body)
	if err != OK:
		_fallback_local_room()
		return
	http.request_completed.connect(_on_created, CONNECT_ONE_SHOT)

func _on_created(_result, code, _headers, body: PackedByteArray) -> void:
	if code != 200:
		_fallback_local_room()
		return
	var data: Dictionary = JSON.parse_string(body.get_string_from_utf8())
	_build_game_layer()
	_connect_game(str(data.ws), str(data.code), bool(data.get("public", false)), false)
	if hud:
		hud.add_chat("Naadam", "%s %s" % [Loc.t("room_code"), data.code])

func _fallback_local_room() -> void:
	_ensure_local_server()
	var code := "LAN1"
	_build_game_layer()
	_connect_game("ws://127.0.0.1:%d" % Protocol.DEFAULT_GAME_PORT, code, false, false)

func _on_join() -> void:
	nickname = nick_edit.text.strip_edges()
	lobby_url = lobby_edit.text.strip_edges()
	var code := code_edit.text.strip_edges().to_upper()
	status_label.text = Loc.t("connecting")
	var body := JSON.stringify({"nickname": nickname})
	var err := http.request(lobby_url.rstrip("/") + "/rooms/%s/join" % code, ["Content-Type: application/json"], HTTPClient.METHOD_POST, body)
	if err != OK:
		_build_game_layer()
		_connect_game("ws://127.0.0.1:%d" % Protocol.DEFAULT_GAME_PORT, code, false, false)
		return
	http.request_completed.connect(_on_joined.bind(code), CONNECT_ONE_SHOT)

func _on_joined(_result, code_http, _headers, body: PackedByteArray, room_code: String) -> void:
	if code_http != 200:
		_build_game_layer()
		_connect_game("ws://127.0.0.1:%d" % Protocol.DEFAULT_GAME_PORT, room_code, false, false)
		return
	var data: Dictionary = JSON.parse_string(body.get_string_from_utf8())
	_build_game_layer()
	_connect_game(str(data.ws), str(data.code), false, false)

func _refresh_rooms() -> void:
	lobby_url = lobby_edit.text.strip_edges()
	var err := http.request(lobby_url.rstrip("/") + "/rooms")
	if err != OK:
		status_label.text = Loc.t("connection_failed")
		return
	http.request_completed.connect(_on_rooms, CONNECT_ONE_SHOT)

func _on_rooms(_result, code, _headers, body: PackedByteArray) -> void:
	for c in rooms_box.get_children():
		c.queue_free()
	if code != 200:
		status_label.text = Loc.t("connection_failed")
		return
	var data: Dictionary = JSON.parse_string(body.get_string_from_utf8())
	var rooms: Array = data.get("rooms", [])
	if rooms.is_empty():
		rooms_box.add_child(_title(Loc.t("no_rooms"), 13))
		return
	for room in rooms:
		var b := _btn("%s (%d)" % [room.code, int(room.players)], func():
			code_edit.text = str(room.code)
			_on_join()
		)
		rooms_box.add_child(b)

func _connect_game(url: String, room: String, is_public: bool, practice: bool) -> void:
	client = GameClient.new()
	add_child(client)
	client.welcomed.connect(_on_welcome)
	client.snapshot.connect(_on_snap)
	client.lobby_state.connect(_on_lobby)
	client.role_assigned.connect(_on_role)
	client.game_event.connect(_on_event)
	client.craft_requested.connect(func(_t): hud.show_craft())
	client.failed.connect(func(reason): 
		if status_label:
			status_label.text = Loc.t(reason)
	)
	client.closed.connect(_leave_match)
	client.connect_to(url, {"t": "hello", "name": nickname, "room": room, "public": is_public, "practice": practice})

func _on_welcome(id: int, _room: String) -> void:
	world.follow_id = id
	sfx.success()
	if autoplay or (client and last_snap.get("phase", "waiting") == "waiting"):
		client.send_ready(true)
		if autoplay:
			client.send_start()

func _on_snap(data: Dictionary) -> void:
	last_snap = data
	if world:
		world.follow_id = client.my_id
		world.sync_snapshot(data)
	if hud:
		hud.apply_snapshot(data, client.my_id, my_role)

func _on_lobby(data: Dictionary) -> void:
	if autoplay and str(data.get("phase", "")) == "waiting":
		client.send_ready(true)
		client.send_start()

func _on_role(data: Dictionary) -> void:
	my_role = str(data.get("role", ""))

func _on_event(ev: Dictionary) -> void:
	var kind := str(ev.get("e", ""))
	if kind == "chat" and hud:
		hud.add_chat(str(ev.get("name", "")), str(ev.get("msg", "")))
	elif kind == "inspect" and hud:
		hud.add_chat(Loc.t("guard"), Loc.t("fake_poor") if bool(ev.get("poor", false)) else Loc.t("fake_good"))
	elif kind in ["arrest_innocent", "panic"]:
		sfx.alert()
	elif kind in ["swap", "deliver", "craft_done"]:
		sfx.success()
	elif kind == "craft_start" and hud:
		hud.show_craft()
	elif kind == "disconnect" and hud:
		hud.add_chat("Naadam", Loc.t("disconnected"))

func _on_craft_finished(score: float) -> void:
	client.send_action("craft_result", score)
	if hud:
		hud.add_chat(Loc.t("craft"), Loc.t("craft_done", {"score": int(score * 100)}))

func _do_interact() -> void:
	if client:
		client.send_action("interact")
		sfx.click()

func _autoplay_step() -> void:
	if last_snap.is_empty():
		return
	var me := {}
	for p in last_snap.get("players", []):
		if int(p.id) == client.my_id:
			me = p
			break
	if me.is_empty():
		return
	var dest := Vector2(0, 16)
	if my_role == "thief":
		var you: Dictionary = last_snap.get("you", {})
		if str(you.get("carrying", "")) != "":
			dest = Vector2(-28, -28)
		else:
			dest = Vector2(0, 18)
	var pos := Vector2(float(me.x), float(me.z))
	var dir := dest - pos
	if dir.length() > 0.4:
		dir = dir.normalized()
		move_vec = Vector2(dir.x, dir.y)
		sprinting = my_role == "thief"
	else:
		move_vec = Vector2.ZERO
		client.send_action("interact")
		if my_role == "thief":
			client.send_action("observe")
			client.send_action("craft_result", 0.8)
			client.send_action("swap")
			client.send_action("escape")

func _leave_match() -> void:
	in_match = false
	if client:
		client.close()
		client.queue_free()
		client = null
	if world:
		world.queue_free()
		world = null
	if hud:
		hud.queue_free()
		hud = null
	if touch:
		touch.queue_free()
		touch = null
	if menu:
		menu.visible = true
	else:
		_build_menu()

func _set_lang(code: String) -> void:
	Loc.set_language(code)
	if menu:
		menu.queue_free()
	_build_menu()

func _show_howto() -> void:
	howto_panel.visible = true

func _apply_theme() -> void:
	if font == null:
		return
	var theme := Theme.new()
	theme.default_font = font
	theme.default_font_size = 16
	get_tree().root.theme = theme

func _title(text: String, size: int) -> Label:
	var l := Label.new()
	l.text = text
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	if font:
		l.add_theme_font_override("font", font)
	l.add_theme_font_size_override("font_size", size)
	return l

func _btn(text: String, cb: Callable) -> Button:
	return _styled_btn(text, cb, Color(0.20, 0.28, 0.40))

func _styled_btn(text: String, cb: Callable, color: Color) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(0, 36)
	b.pressed.connect(cb)
	var normal := _panel_style(color, color.lightened(0.25))
	var hover := _panel_style(color.lightened(0.12), Color(0.98, 0.86, 0.42))
	b.add_theme_stylebox_override("normal", normal)
	b.add_theme_stylebox_override("hover", hover)
	b.add_theme_stylebox_override("pressed", hover)
	b.add_theme_color_override("font_color", Color(1, 0.97, 0.9))
	if font:
		b.add_theme_font_override("font", font)
	return b

func _panel_style(fill: Color, border: Color) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = fill
	sb.border_color = border
	sb.set_border_width_all(3)
	sb.set_corner_radius_all(14)
	sb.shadow_color = Color(0, 0, 0, 0.35)
	sb.shadow_size = 8
	sb.content_margin_left = 12
	sb.content_margin_right = 12
	sb.content_margin_top = 8
	sb.content_margin_bottom = 8
	return sb

func _parse_args() -> Dictionary:
	var out := {}
	var args := OS.get_cmdline_user_args()
	var i := 0
	while i < args.size():
		var a := str(args[i])
		if a == "--dedicated":
			out["dedicated"] = true
		elif a == "--client":
			out["client"] = true
		elif a == "--autoplay":
			out["autoplay"] = true
		elif a == "--practice":
			out["practice"] = true
		elif a == "--demo-solo":
			out["demo_solo"] = true
		elif a == "--closeup":
			out["closeup"] = true
		elif a == "--lang" and i + 1 < args.size():
			out["lang"] = args[i + 1]
			i += 1
		elif a.begins_with("--") and i + 1 < args.size():
			out[a.substr(2)] = args[i + 1]
			i += 1
		i += 1
	return out
