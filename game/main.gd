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
var look_yaw := 0.0
var nickname: String = "Visitor"
var lobby_url: String = Protocol.DEFAULT_LOBBY
var chosen_map: String = "stadium"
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
var shot_path: String = ""
var shot_wait: float = 0.0
var shot_ready_ms: int = 0
var shot_boot_ms: int = 0
var _cast_vp: SubViewport

func _ready() -> void:
	font = load("res://assets/fonts/NotoSans-Regular.ttf")
	_apply_theme()
	var boot_args := _parse_args()
	if boot_args.has("lang"):
		Loc.set_language(str(boot_args.lang))
	if boot_args.has("map"):
		chosen_map = str(boot_args.map)
	sfx = Sfx.new()
	add_child(sfx)
	http = HTTPRequest.new()
	add_child(http)
	var args := _parse_args()
	if args.get("dedicated", false):
		_start_dedicated(args)
		return
	if args.has("cast-sheet"):
		_render_cast_sheet(str(args["cast-sheet"]), str(args.get("cast-mode", "turn")))
		return
	if args.get("demo_solo", false):
		autoplay = bool(args.get("autoplay", false))
		_build_menu()
		nick_edit.text = "Nara"
		_on_solo()
		if world and args.get("closeup", false):
			world.closeup = true
		if world and args.get("wide", false):
			world.wide_shot = true
			world.sync_snapshot(last_snap)
			if hud:
				hud.visible = false
		if args.has("shot"):
			shot_path = str(args.shot)
			shot_wait = 8.0
			shot_boot_ms = Time.get_ticks_msec()
			print("SHOTWAIT ", shot_path)
		return
	if args.get("client", false):
		autoplay = bool(args.get("autoplay", false))
		nickname = str(args.get("name", "Bot"))
		_build_game_layer()
		_connect_game(str(args.get("url", "ws://127.0.0.1:9080")), str(args.get("room", "SMOKE")), false, false)
		return
	_build_menu()

func _process(delta: float) -> void:
	if shot_path != "" and in_match:
		var playing := str(last_snap.get("phase", "")) == "playing"
		if playing and shot_ready_ms == 0:
			shot_ready_ms = Time.get_ticks_msec()
		var waited := shot_ready_ms > 0 and Time.get_ticks_msec() - shot_ready_ms >= 8000
		var timed_out := shot_boot_ms > 0 and Time.get_ticks_msec() - shot_boot_ms >= 180000
		if waited or timed_out:
			var path := shot_path
			shot_path = ""
			print("SHOTBEGIN ", path)
			_save_shot(path)
	if client == null or not in_match:
		return
	var mx := move_vec.x
	var mz := move_vec.y
	if not touch or not touch.visible:
		mx = Input.get_action_strength("move_right") - Input.get_action_strength("move_left")
		mz = Input.get_action_strength("move_back") - Input.get_action_strength("move_forward")
		sprinting = Input.is_action_pressed("sprint")
	if autoplay:
		_autoplay_step()
	var yaw := look_yaw
	if Vector2(mx, mz).length() > 0.08:
		yaw = atan2(mx, mz)
	client.send_input(mx, mz, sprinting, yaw)
	if Input.is_action_just_pressed("interact"):
		_do_interact()
	if Input.is_action_just_pressed("jump"):
		client.send_action("jump")
	if Input.is_action_just_pressed("disguise") and hud:
		hud.toggle_disguise()
	if Input.is_action_just_pressed("blend"):
		client.send_action("blend")
	if Input.is_action_just_pressed("bump"):
		client.send_action("bump")
	if Input.is_action_just_pressed("drop"):
		client.send_action("drop")
	if Input.is_action_just_pressed("whistle"):
		client.send_action("whistle")
	if Input.is_action_just_pressed("inspect_person"):
		client.send_action("inspect_person")

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT):
		look_yaw -= event.relative.x * 0.005
		if world:
			world.cam_yaw = look_yaw

func _render_cast_sheet(out_dir: String, mode: String) -> void:
	DirAccess.make_dir_recursive_absolute(out_dir)
	var shot := SubViewport.new()
	shot.name = "CastShot"
	shot.size = Vector2i(3600, 1400) if mode != "close" else Vector2i(1400, 1750)
	shot.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	shot.msaa_3d = Viewport.MSAA_4X
	shot.positional_shadow_atlas_size = 4096
	shot.own_world_3d = true
	add_child(shot)
	_cast_vp = shot
	var root := Node3D.new()
	shot.add_child(root)
	var env := WorldEnvironment.new()
	var e := Environment.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.42, 0.64, 0.88)
	sky_mat.sky_horizon_color = Color(0.86, 0.90, 0.92)
	sky_mat.ground_bottom_color = Color(0.46, 0.58, 0.38)
	sky_mat.ground_horizon_color = Color(0.78, 0.84, 0.74)
	sky_mat.sun_angle_max = 22.0
	var sky := Sky.new()
	sky.sky_material = sky_mat
	e.background_mode = Environment.BG_SKY
	e.sky = sky
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.86, 0.80, 0.70)
	e.ambient_light_energy = 0.36
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	e.tonemap_exposure = 0.82
	env.environment = e
	root.add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-46, 38, 0)
	sun.light_color = Color(1.0, 0.86, 0.68)
	sun.light_energy = 1.12
	sun.shadow_enabled = true
	root.add_child(sun)
	var fill := DirectionalLight3D.new()
	fill.rotation_degrees = Vector3(-18, -150, 0)
	fill.light_color = Color(0.62, 0.74, 0.96)
	fill.light_energy = 0.42
	root.add_child(fill)
	var ground := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(40, 40)
	ground.mesh = plane
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.40, 0.60, 0.34)
	mat.roughness = 0.9
	ground.material_override = mat
	root.add_child(ground)
	var names := ["wrestler", "grandfather_blue", "woman_green", "archer", "horse_trainer", "khuushuur_seller", "young_man", "young_woman", "police"]
	var views: Array[CharacterView] = []
	for i in names.size():
		var view := CharacterView.new()
		root.add_child(view)
		view.setup(i, names[i])
		view.play_state("idle")
		_cast_full_detail(view)
		views.append(view)
	var cam := Camera3D.new()
	cam.current = true
	root.add_child(cam)
	if mode == "close":
		for i in views.size():
			for j in views.size():
				views[j].visible = j == i
			views[i].position = Vector3.ZERO
			views[i].rotation.y = 0.18
			cam.fov = 26.0
			cam.position = Vector3(0.12, 1.52, 1.72)
			cam.look_at(Vector3(0.0, 1.22, 0.0), Vector3.UP)
			await _cast_settle()
			_write_view("%s/close_%d.png" % [out_dir, i])
	else:
		for i in views.size():
			views[i].visible = true
			views[i].position = Vector3((i - 4) * 1.62, 0, 0)
		cam.fov = 34.0
		cam.position = Vector3(0, 1.12, 9.6)
		cam.look_at(Vector3(0, 0.82, 0), Vector3.UP)
		for turn in [0.0, PI * 0.5, PI]:
			for view in views:
				view.rotation.y = turn
			await _cast_settle()
			_write_view("%s/turn_%d.png" % [out_dir, int(round(rad_to_deg(turn)))])
	print("CASTSHEET DONE ", mode)
	get_tree().quit()

func _cast_full_detail(node: Node) -> void:
	if node is GeometryInstance3D:
		var geo := node as GeometryInstance3D
		geo.lod_bias = 8.0
		geo.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	if node is MeshInstance3D:
		var mesh := (node as MeshInstance3D).mesh
		if mesh:
			for surface in mesh.get_surface_count():
				var mat := mesh.surface_get_material(surface)
				if mat is BaseMaterial3D:
					(mat as BaseMaterial3D).texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	for child in node.get_children():
		_cast_full_detail(child)

func _cast_settle() -> void:
	for _i in 10:
		await get_tree().process_frame
		await RenderingServer.frame_post_draw

func _write_view(path: String) -> void:
	var img := _cast_vp.get_texture().get_image() if _cast_vp else get_viewport().get_texture().get_image()
	if img:
		img.save_png(path)
		print("CAST ", path, " ", img.get_width(), "x", img.get_height())

func _save_shot(path: String) -> void:
	await get_tree().process_frame
	await RenderingServer.frame_post_draw
	await get_tree().process_frame
	await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	if img:
		img.save_png(path)
		print("SHOT ", path, " ", img.get_width(), "x", img.get_height())
	print("SHOTREADY ", path)
	# Keep the window open briefly so an external grab can catch the drawn frame.
	await get_tree().create_timer(4.0).timeout
	get_tree().quit()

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
	preview_world.build(chosen_map if chosen_map != "random" else "stadium")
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
	panel.offset_right = 90
	panel.offset_top = -310
	panel.offset_bottom = 310
	panel.add_theme_stylebox_override("panel", _panel_style(Color(0.10, 0.16, 0.24, 0.94), Color(0.92, 0.74, 0.28)))
	menu.add_child(panel)
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size = Vector2(480, 580)
	panel.add_child(scroll)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 8)
	scroll.add_child(v)
	var title := _title(Loc.t("game_title"), 36)
	title.add_theme_color_override("font_color", Color(0.98, 0.86, 0.42))
	v.add_child(title)
	v.add_child(_title(Loc.t("game_subtitle"), 15))
	nick_edit = LineEdit.new()
	nick_edit.placeholder_text = Loc.t("nickname")
	nick_edit.text = nickname
	v.add_child(nick_edit)
	var maps := HBoxContainer.new()
	for map_id in ["stadium", "horse_race", "countryside"]:
		var id: String = map_id
		maps.add_child(_styled_btn(Loc.t("map_" + id), func(): _pick_map(id), Color(0.22, 0.32, 0.28) if chosen_map == id else Color(0.18, 0.22, 0.30)))
	v.add_child(maps)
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
	howto_panel.offset_top = -200
	howto_panel.offset_bottom = 200
	menu.add_child(howto_panel)
	var hv := VBoxContainer.new()
	howto_panel.add_child(hv)
	var body := _title(Loc.t("howto_body"), 15)
	body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	hv.add_child(body)
	hv.add_child(_btn(Loc.t("back"), func(): howto_panel.visible = false))

func _pick_map(map_id: String) -> void:
	chosen_map = map_id
	if menu:
		menu.queue_free()
	_build_menu()

func _build_game_layer() -> void:
	if menu:
		menu.visible = false
	if preview_world:
		preview_world.queue_free()
		preview_world = null
	_ensure_ui_layer()
	world = FestivalWorld.new()
	add_child(world)
	world.build(chosen_map if chosen_map != "random" else "stadium")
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
	hud.disguise_picked.connect(func(type_id): client.send_action("transform", type_id))
	hud.quickchat.connect(func(phrase): client.send_action("quickchat", phrase))
	hud.settings_changed.connect(func(settings): client.send_settings(settings))
	hud.escape_tapped.connect(func(): client.send_action("escape_tap"))
	touch = TouchControls.new()
	ui_layer.add_child(touch)
	touch.moved.connect(func(v): move_vec = Vector2(v.x, v.y))
	touch.sprint_changed.connect(func(on): sprinting = on)
	touch.action_pressed.connect(_do_interact)
	touch.jump_pressed.connect(func(): client.send_action("jump"))
	touch.disguise_pressed.connect(func(): hud.toggle_disguise())
	touch.blend_pressed.connect(func(): client.send_action("blend"))
	touch.bump_pressed.connect(func(): client.send_action("bump"))
	touch.drop_pressed.connect(func(): client.send_action("drop"))
	touch.whistle_pressed.connect(func(): client.send_action("whistle"))
	touch.inspect_pressed.connect(func(): client.send_action("inspect_person"))
	touch.look_drag.connect(func(delta):
		look_yaw -= delta.x * 0.005
		if world:
			world.cam_yaw = look_yaw
	)
	in_match = true

func _ensure_local_server() -> void:
	if server != null:
		return
	server = GameServer.new()
	add_child(server)
	var err := server.start(Protocol.DEFAULT_GAME_PORT)
	if err != OK:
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
	var body := JSON.stringify({"nickname": nickname, "public": is_public, "map": chosen_map})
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
		hud.add_chat("%s %s" % [Loc.t("room_code"), data.code])

func _fallback_local_room() -> void:
	_ensure_local_server()
	_build_game_layer()
	_connect_game("ws://127.0.0.1:%d" % Protocol.DEFAULT_GAME_PORT, "LAN1", false, false)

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
		var map_name := str(room.get("map", ""))
		var b := _btn("%s (%d) %s" % [room.code, int(room.players), map_name], func():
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
	client.chat_heard.connect(_on_chat)
	client.craft_requested.connect(_on_craft)
	client.failed.connect(func(reason):
		if status_label:
			status_label.text = Loc.t(reason)
	)
	client.closed.connect(_leave_match)
	client.connect_to(url, {"t": "hello", "name": nickname, "room": room, "public": is_public, "practice": practice, "map": chosen_map})

func _on_welcome(_id: int, _room: String) -> void:
	sfx.success()
	if client:
		client.send_settings({"map": chosen_map})
	if autoplay or (client and last_snap.get("phase", "waiting") == "waiting"):
		client.send_ready(true)
		if autoplay or shot_path != "":
			client.send_start()

func _on_snap(data: Dictionary) -> void:
	last_snap = data
	if world:
		world.sync_snapshot(data)
	if hud:
		hud.apply_snapshot(data, client.my_id, my_role)
	if touch:
		touch.set_role(my_role)

func _on_lobby(data: Dictionary) -> void:
	if hud:
		hud.show_lobby(data)
	if autoplay and str(data.get("phase", "")) == "waiting":
		client.send_ready(true)
		client.send_start()

func _on_role(data: Dictionary) -> void:
	my_role = str(data.get("role", ""))

func _on_chat(data: Dictionary) -> void:
	if hud == null:
		return
	var msg := str(data.get("msg", ""))
	if msg.begins_with("qc_"):
		msg = Loc.t(msg)
	var channel := str(data.get("channel", "proximity"))
	if channel == "radio":
		hud.add_chat("%s %s" % [Loc.t("radio"), msg])
	else:
		hud.add_chat(msg)

func _on_craft(data: Dictionary) -> void:
	if hud:
		hud.show_craft(data.get("pattern", []))

func _on_event(ev: Dictionary) -> void:
	var kind := str(ev.get("e", ""))
	if kind == "inspect" and hud:
		hud.add_chat(Loc.t("fake_poor") if bool(ev.get("poor", false)) else Loc.t("fake_good"))
	elif kind == "inspect_person" and hud:
		var hint := Loc.t("hint_hurried") if str(ev.get("hint", "")) == "hurried" else Loc.t("hint_calm")
		if bool(ev.get("bundle", false)):
			hint += " " + Loc.t("hint_bundle")
		hud.add_chat(hint)
	elif kind in ["panic", "wrong_arrest"]:
		sfx.alert()
	elif kind in ["swap", "deliver", "craft_done", "prize_taken"]:
		sfx.success()
	elif kind == "craft_start" and hud:
		hud.show_craft(ev.get("pattern", []))
	elif kind == "disconnect" and hud:
		hud.add_chat(Loc.t("disconnected"))
	elif kind == "need_observe" and hud:
		hud.add_chat(Loc.t("need_observe"))
	elif kind == "need_fake" and hud:
		hud.add_chat(Loc.t("need_fake"))
	elif kind == "craft_done" and hud:
		hud.add_chat(Loc.t("craft_done", {"score": int(float(ev.get("quality", 0)) * 100)}))

func _on_craft_finished(taps: Array) -> void:
	client.send_action("craft_submit", taps)

func _do_interact() -> void:
	if client:
		client.send_action("interact")
		sfx.click()

func _autoplay_step() -> void:
	if last_snap.is_empty() or client == null:
		return
	var you: Dictionary = last_snap.get("you", {})
	var actor := int(you.get("actor", 0))
	var me := {}
	for row in last_snap.get("actors", []):
		if int(row.id) == actor:
			me = row
			break
	if me.is_empty():
		return
	var dest := Vector2(0, 4)
	var treasures: Array = last_snap.get("treasures", [])
	if treasures.size() > 0:
		dest = Vector2(float(treasures[0].x), float(treasures[0].z))
	if my_role == "thief" and str(you.get("carrying", "")) != "":
		var esc: Array = last_snap.get("escape", [-32, -30])
		dest = Vector2(float(esc[0]), float(esc[1]))
	var pos := Vector2(float(me.x), float(me.z))
	var dir := dest - pos
	if dir.length() > 0.5:
		dir = dir.normalized()
		move_vec = Vector2(dir.x, dir.y)
		sprinting = false
	else:
		move_vec = Vector2.ZERO
		client.send_action("interact")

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
		elif a == "--demo-solo" or a == "--demo_solo":
			out["demo_solo"] = true
		elif a == "--closeup":
			out["closeup"] = true
		elif a == "--wide":
			out["wide"] = true
		elif a == "--lang" and i + 1 < args.size():
			out["lang"] = args[i + 1]
			i += 1
		elif a.begins_with("--") and i + 1 < args.size():
			out[a.substr(2)] = args[i + 1]
			i += 1
		i += 1
	return out
