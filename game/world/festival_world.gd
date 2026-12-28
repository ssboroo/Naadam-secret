class_name FestivalWorld
extends Node3D

var actors: Dictionary = {}
var treasures: Dictionary = {}
var camera: Camera3D
var follow_id: int = 0
var closeup: bool = false
var cam_yaw: float = 0.0
var map_id: String = ""
var built: bool = false
var wide_shot: bool = false
var ger_spots: Array[Vector3] = []

func build(next_map: String = "stadium") -> void:
	if built and map_id == next_map:
		return
	for child in get_children():
		child.queue_free()
	actors.clear()
	treasures.clear()
	ger_spots.clear()
	camera = null
	map_id = next_map
	built = true
	_make_environment()
	_make_ground()
	_make_hills()
	match map_id:
		"horse_race":
			_build_horse_race()
		"countryside":
			_build_countryside()
		_:
			_build_stadium()
	camera = Camera3D.new()
	camera.fov = 58
	camera.current = true
	add_child(camera)

func _process(_delta: float) -> void:
	if wide_shot:
		_update_camera({})

func sync_snapshot(snap: Dictionary) -> void:
	var next_map := str(snap.get("map", map_id))
	if next_map != "" and next_map != map_id:
		build(next_map)
	var seen: Dictionary = {}
	var allies: Array = snap.get("allies", [])
	for row in snap.get("actors", []):
		_sync_actor(row, allies)
		seen[int(row.id)] = true
	for id in actors.keys():
		if not seen.has(id):
			actors[id].queue_free()
			actors.erase(id)
	for t in snap.get("treasures", []):
		_sync_treasure(t)
	_update_camera(snap)

func _sync_actor(data: Dictionary, allies: Array) -> void:
	var id := int(data.id)
	var crowd_type := str(data.get("type", "young_man"))
	if actors.has(id) and actors[id].type_id != crowd_type:
		actors[id].queue_free()
		actors.erase(id)
	if not actors.has(id):
		var view := CharacterView.new()
		add_child(view)
		view.setup(id, crowd_type)
		actors[id] = view
	var view: CharacterView = actors[id]
	var speech := str(data.get("speech", ""))
	if speech.begins_with("qc_"):
		speech = Loc.t(speech)
	view.apply_pose(
		float(data.x), float(data.get("y", 0.0)), float(data.z), float(data.yaw),
		str(data.get("anim", "idle")), str(data.get("anim", "")) == "carried",
		bool(data.get("puff", false)), str(data.get("carry", "")), bool(data.get("bundle", false)),
		str(data.get("emote", "")), speech
	)
	view.set_ally(allies.has(id))

func _sync_treasure(data: Dictionary) -> void:
	var id := str(data.id)
	if not treasures.has(id):
		var root := Node3D.new()
		add_child(root)
		var ped := AssetLib.instantiate_model("res://assets/models/original/pedestal.glb")
		root.add_child(ped)
		var item := AssetLib.instantiate_model(_prize_model(id))
		item.position = Vector3(0, 1.05, 0)
		root.add_child(item)
		treasures[id] = root
	var node: Node3D = treasures[id]
	node.position = Vector3(float(data.x), 0, float(data.z))
	node.visible = not bool(data.get("missing", false))

func _prize_model(id: String) -> String:
	match id:
		"belt":
			return "res://assets/models/original/treasure_belt.glb"
		"bridle", "saddle":
			return "res://assets/models/original/treasure_bridle.glb"
		_:
			return "res://assets/models/original/treasure_cup.glb"

func _update_camera(snap: Dictionary) -> void:
	if camera == null:
		return
	var target := Vector3(0, 1.4, 0)
	var yaw := cam_yaw
	var you: Dictionary = snap.get("you", {})
	var follow := int(you.get("actor", follow_id))
	for row in snap.get("actors", []):
		if int(row.id) == follow:
			target = Vector3(float(row.x), 1.35 + float(row.get("y", 0.0)), float(row.z))
			if absf(cam_yaw) < 0.01:
				yaw = float(row.yaw)
			else:
				yaw = cam_yaw
			break
	var back := Vector3(sin(yaw), 0, cos(yaw))
	var desired: Vector3
	if closeup:
		desired = target + back * 3.1 + Vector3(0, 1.05, 0)
	else:
		desired = target - back * 7.2 + Vector3(0, 2.35, 0)
		desired.y = maxf(desired.y, 2.2)
	if wide_shot:
		camera.fov = 50
		match map_id:
			"horse_race":
				camera.global_position = Vector3(18.0, 8.5, 28.0)
				camera.look_at(Vector3(0.0, 1.4, -4.0), Vector3.UP)
			"countryside":
				camera.global_position = Vector3(0.0, 7.5, 26.0)
				camera.look_at(Vector3(0.0, 1.6, 0.0), Vector3.UP)
			_:
				camera.global_position = Vector3(0.0, 8.0, 22.0)
				camera.look_at(Vector3(0.0, 1.5, -2.0), Vector3.UP)
		return
	desired = _clear_of_gers(desired)
	if camera.global_position == Vector3.ZERO:
		camera.global_position = desired
	else:
		camera.global_position = camera.global_position.lerp(desired, 0.18)
	camera.look_at(target + Vector3(0, 0.35, 0), Vector3.UP)

func _clear_of_gers(desired: Vector3) -> Vector3:
	for ger in ger_spots:
		var flat := Vector2(desired.x - ger.x, desired.z - ger.z)
		if flat.length() < 4.4 and desired.y < 3.8:
			var push := flat.normalized() if flat.length() > 0.05 else Vector2(0, 1)
			desired.x = ger.x + push.x * 4.6
			desired.z = ger.z + push.y * 4.6
			desired.y = maxf(desired.y, 2.4)
	return desired

func _make_environment() -> void:
	var env := WorldEnvironment.new()
	var e := Environment.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.42, 0.64, 0.88)
	sky_mat.sky_horizon_color = Color(0.86, 0.90, 0.92)
	sky_mat.ground_bottom_color = Color(0.46, 0.58, 0.38)
	sky_mat.ground_horizon_color = Color(0.78, 0.84, 0.74)
	sky_mat.sun_angle_max = 22.0
	sky_mat.sky_curve = 0.10
	var sky := Sky.new()
	sky.sky_material = sky_mat
	e.background_mode = Environment.BG_SKY
	e.sky = sky
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.86, 0.80, 0.70)
	e.ambient_light_energy = 0.36
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	e.tonemap_exposure = 0.82
	e.fog_enabled = true
	e.fog_light_color = Color(0.74, 0.82, 0.88)
	e.fog_density = 0.0014
	e.fog_aerial_perspective = 0.28
	e.glow_enabled = false
	e.ssao_enabled = false
	env.environment = e
	add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-46, 38, 0)
	sun.light_color = Color(1.0, 0.86, 0.68)
	sun.light_energy = 1.12
	sun.shadow_enabled = not OS.has_feature("mobile")
	sun.shadow_blur = 1.4
	add_child(sun)
	var fill := DirectionalLight3D.new()
	fill.rotation_degrees = Vector3(-18, -150, 0)
	fill.light_color = Color(0.62, 0.74, 0.96)
	fill.light_energy = 0.34
	add_child(fill)

func _make_ground() -> void:
	var ground := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(220, 220)
	ground.mesh = plane
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.37, 0.66, 0.31)
	mat.roughness = 0.82
	if ResourceLoader.exists("res://assets/textures/steppe.png"):
		mat.albedo_color = Color(1, 1, 1)
		mat.albedo_texture = load("res://assets/textures/steppe.png")
		mat.uv1_scale = Vector3(22, 22, 22)
	ground.material_override = mat
	add_child(ground)
	_rolling_rim()

func _rolling_rim() -> void:
	# Soft hills sit outside the flat play area so characters stay on y=0.
	var spots := [
		Vector3(-70, -2.0, 24), Vector3(72, -2.2, -8), Vector3(-24, -2.4, 76),
		Vector3(20, -2.2, -78), Vector3(78, -2.0, 32), Vector3(-76, -2.2, -28),
	]
	for i in spots.size():
		_hill(spots[i], Vector3(20, 8.0 + float(i % 3), 14), Color(0.35, 0.55, 0.32) if i % 2 == 0 else Color(0.40, 0.56, 0.70))

func _sty(kind: String) -> String:
	return "res://assets/models/stylized/%s.glb" % kind

func _paint(node: Node, color: Color) -> void:
	if node is MeshInstance3D:
		var mesh := node as MeshInstance3D
		var mat := StandardMaterial3D.new()
		mat.albedo_color = color
		mat.roughness = 0.7
		mesh.material_override = mat
	for child in node.get_children():
		_paint(child, color)

func _place(path: String, pos: Vector3, scale: float = 1.0, yaw: float = 0.0) -> Node3D:
	var node := AssetLib.instantiate_model(path)
	node.position = pos
	node.scale = Vector3.ONE * scale
	node.rotation.y = yaw
	add_child(node)
	return node

func _dirt_patch(pos: Vector3, size: Vector2) -> void:
	var mesh := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = size
	mesh.mesh = plane
	mesh.position = pos
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.85, 0.76, 0.58)
	mat.roughness = 0.82
	if ResourceLoader.exists("res://assets/textures/dirt.png"):
		mat.albedo_texture = load("res://assets/textures/dirt.png")
		mat.uv1_scale = Vector3(maxf(2.0, size.x * 0.18), maxf(2.0, size.y * 0.18), 1)
	mesh.material_override = mat
	add_child(mesh)

func _bunting_line(from: Vector3, to: Vector3, count: int) -> void:
	for i in count:
		var t := float(i) / float(maxi(1, count - 1))
		var pos := from.lerp(to, t)
		var yaw := atan2(to.x - from.x, to.z - from.z)
		_place(_sty("bunting"), pos, 1.0, yaw)

func _fence_line(from: Vector3, to: Vector3, count: int) -> void:
	for i in count:
		var t := float(i) / float(maxi(1, count - 1))
		var pos := from.lerp(to, t)
		var yaw := atan2(to.x - from.x, to.z - from.z)
		_place(_sty("fence"), pos, 1.0, yaw)

func _rail_line(from: Vector3, to: Vector3, count: int) -> void:
	for i in count:
		var t := float(i) / float(maxi(1, count - 1))
		var pos := from.lerp(to, t)
		var yaw := atan2(to.x - from.x, to.z - from.z) + PI * 0.5
		_place(_sty("rail"), pos, 1.0, yaw)

func _spawn_horse(pos: Vector3, yaw: float, gait: String, wander: bool, rider: bool) -> void:
	var horse := HorseView.new()
	var horse_path := "res://assets/models/stylized/horse.glb"
	if not ResourceLoader.exists(horse_path):
		horse_path = "res://assets/models/cc0/quaternius/horse.glb"
	var model := AssetLib.instantiate_model(horse_path)
	horse.add_child(model)
	horse.position = pos
	horse.rotation.y = yaw
	horse.scale = Vector3.ONE * 0.95
	add_child(horse)
	horse.setup(gait, wander)
	if rider:
		var person := CharacterView.new()
		horse.add_child(person)
		person.setup(0, "horse_trainer")
		person.scale = Vector3.ONE / 0.95
		person.position = Vector3(0.0, 1.28 / 0.95, 0.05)
		person.rotation.y = 0.0
		person.play_state("idle")

func _ger(pos: Vector3, scale: float = 1.0, yaw: float = INF) -> void:
	ger_spots.append(pos)
	var face := yaw
	if face == INF:
		# Door sits on local +Z after glTF import, so aim that face toward the camp center.
		face = atan2(-pos.x, -pos.z)
	_place(_sty("ger"), pos, scale, face)

func _detention(pos: Vector3) -> void:
	_ger(pos, 1.0)
	_dirt_patch(pos + Vector3(0, 0.03, 2.6), Vector2(2.4, 1.2))

func _dress_market(spots: Array) -> void:
	for spot in spots:
		var pos: Vector3 = spot
		_place(_sty("tent"), pos, 1.0, pos.x * 0.02)
		_place(_sty("crate"), pos + Vector3(1.6, 0, 0.4), 1.0, 0.3)
		_place(_sty("crate"), pos + Vector3(1.9, 0, -0.3), 0.8, -0.2)

func _build_stadium() -> void:
	_place(_sty("stadium"), Vector3.ZERO, 1.0)
	_place(_sty("arch"), Vector3(0, 0, -32), 1.15, PI)
	_dirt_patch(Vector3(0, 0.03, 0), Vector2(16, 16))
	_place(_sty("ring"), Vector3.ZERO, 1.0)
	_ger(Vector3(-18, 0, 14), 1.12)
	_ger(Vector3(18, 0, 14), 1.12)
	_ger(Vector3(-20, 0, -6), 1.06)
	_ger(Vector3(20, 0, 4), 1.06)
	_ger(Vector3(-12, 0, 20), 1.0)
	_ger(Vector3(12, 0, 20), 1.0)
	_detention(Vector3(18, 0, -22))
	_place(_sty("crate"), Vector3(18, 0, -16), 1.0)
	_place(_sty("crate"), Vector3(-18, 0, 16), 1.0, 0.4)
	_dress_market([Vector3(-14, 0, 8), Vector3(14, 0, 8), Vector3(-12, 0, -2)])
	_place(_sty("cart"), Vector3(-10, 0, 12), 1.0, 0.4)
	_place(_sty("hay_cart"), Vector3(11, 0, 11), 1.0, -0.5)
	_place(_sty("bench"), Vector3(-6, 0, 14), 1.0, PI)
	_place(_sty("bench"), Vector3(6, 0, 14), 1.0, PI)
	_bunting_line(Vector3(-16, 0, 16), Vector3(16, 0, 16), 6)
	_bunting_line(Vector3(-18, 0, -14), Vector3(-8, 0, -18), 3)
	_bunting_line(Vector3(8, 0, -18), Vector3(18, 0, -14), 3)
	_spawn_horse(Vector3(-8, 0, -10), 0.5, "idle", false, false)
	_spawn_horse(Vector3(9, 0, -9), -0.4, "idle", false, false)
	_place("res://assets/models/original/archery_target.glb", Vector3(12, 0, -4), 1.0)
	_place("res://assets/models/original/escape_gate.glb", Vector3(-22, 0, -24), 1.0, 0.5)

func _build_horse_race() -> void:
	# Curved dirt oval with rails. The straight lanes stay inside the old collision lanes.
	for i in 28:
		var ang := float(i) / 28.0 * TAU
		var pos := Vector3(cos(ang) * 16.0, 0.03, sin(ang) * 26.0)
		_dirt_patch(pos, Vector2(9.2, 9.2))
		var outward := Vector3(cos(ang), 0, sin(ang))
		_place(_sty("rail"), pos + outward * 4.2, 1.0, ang)
		_place(_sty("rail"), pos - outward * 4.2, 1.0, ang)
	_place(_sty("arch"), Vector3(0, 0, -26), 1.2, 0.0)
	_place(_sty("arch"), Vector3(0, 0, 26), 1.05, PI)
	_ger(Vector3(-20, 0, 16), 1.05)
	_ger(Vector3(20, 0, 14), 1.05)
	_ger(Vector3(-22, 0, -12), 1.0, 0.4)
	_ger(Vector3(22, 0, -10), 1.0, -0.3)
	_detention(Vector3(24, 0, -22))
	_dress_market([Vector3(-14, 0, 18), Vector3(14, 0, 16), Vector3(-16, 0, -16)])
	_place(_sty("hay_cart"), Vector3(-12, 0, 6), 1.0, 0.2)
	_place(_sty("hay_cart"), Vector3(12, 0, -4), 1.0, -0.4)
	_place(_sty("cart"), Vector3(-13, 0, -8), 1.0, 1.0)
	_place(_sty("cart"), Vector3(13, 0, 8), 1.0, -0.8)
	_bunting_line(Vector3(-16, 0, 22), Vector3(16, 0, 22), 7)
	_bunting_line(Vector3(-16, 0, -22), Vector3(16, 0, -22), 7)
	for i in 6:
		var ang := float(i) / 6.0 * TAU
		_spawn_horse(Vector3(cos(ang) * 16.0, 0, sin(ang) * 26.0), ang + PI * 0.5, "gallop", true, true)
	_spawn_horse(Vector3(-22, 0, 2), 1.2, "idle", false, false)
	_spawn_horse(Vector3(22, 0, 0), -1.1, "walk", true, false)
	_spawn_horse(Vector3(-8, 0, -18), 0.2, "gallop", false, true)
	_spawn_horse(Vector3(6, 0, -20), -0.3, "walk", false, true)
	_place("res://assets/models/original/escape_gate.glb", Vector3(28, 0, 26), 1.0)

func _build_countryside() -> void:
	for i in 10:
		var ang := float(i) / 10.0 * TAU - PI * 0.5
		var ger := Vector3(cos(ang) * 16.5, 0, sin(ang) * 16.5)
		_ger(ger, 1.08, atan2(ger.x, ger.z))
	_ger(Vector3(-24, 0, 8), 1.0, 0.4)
	_ger(Vector3(24, 0, 6), 1.0, -0.3)
	_dirt_patch(Vector3(0, 0.03, 0), Vector2(12, 12))
	_place(_sty("ring"), Vector3.ZERO, 1.0)
	_place(_sty("ovoo"), Vector3(0, 0, -28), 1.15)
	_place(_sty("pine"), Vector3(-8, 0, -26), 1.3)
	_place(_sty("pine"), Vector3(8, 0, -27), 1.15)
	_place(_sty("pine"), Vector3(-20, 0, -8), 1.4)
	_place(_sty("pine"), Vector3(21, 0, -4), 1.25)
	_place("res://assets/models/original/archery_target.glb", Vector3(-10, 0, 6), 1.0)
	_place("res://assets/models/original/archery_target.glb", Vector3(-12, 0, 6), 1.0, 0.1)
	_place(_sty("arch"), Vector3(0, 0, 22), 1.0, PI)
	_fence_line(Vector3(-14, 0, 20), Vector3(14, 0, 20), 8)
	_fence_line(Vector3(-18, 0, -18), Vector3(-8, 0, -22), 4)
	_fence_line(Vector3(8, 0, -22), Vector3(18, 0, -18), 4)
	_detention(Vector3(-24, 0, -18))
	_dress_market([Vector3(-10, 0, -14), Vector3(10, 0, -14), Vector3(-16, 0, 2)])
	_place(_sty("cart"), Vector3(-8, 0, 14), 1.0, 0.3)
	_place(_sty("hay_cart"), Vector3(9, 0, 13), 1.0, -0.4)
	_place(_sty("bench"), Vector3(-5, 0, 8), 1.0, 0.2)
	_bunting_line(Vector3(-12, 0, 18), Vector3(12, 0, 18), 5)
	_spawn_horse(Vector3(18, 0, -12), 0.4, "idle", false, false)
	_spawn_horse(Vector3(20, 0, -10), -0.6, "walk", true, true)
	_spawn_horse(Vector3(-18, 0, -6), -0.3, "idle", false, false)
	_place("res://assets/models/original/escape_gate.glb", Vector3(26, 0, 24), 1.0)

func _hill(pos: Vector3, size: Vector3, color: Color) -> void:
	var mesh := MeshInstance3D.new()
	var sphere := SphereMesh.new()
	sphere.radius = 1.0
	sphere.height = 2.0
	sphere.radial_segments = 20
	sphere.rings = 12
	mesh.mesh = sphere
	mesh.position = pos
	mesh.scale = size
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mat.roughness = 0.82
	mesh.material_override = mat
	add_child(mesh)

func _cloud(pos: Vector3, scale: float) -> void:
	for puff in 3:
		var mesh := MeshInstance3D.new()
		var sphere := SphereMesh.new()
		sphere.radius = 2.2 + float(puff) * 0.35
		sphere.height = sphere.radius * 1.3
		mesh.mesh = sphere
		mesh.position = pos + Vector3(float(puff) * 2.6 - 2.4, float(puff % 2) * 0.5, 0.0)
		mesh.scale = Vector3(scale, scale * 0.62, scale * 0.7)
		var mat := StandardMaterial3D.new()
		mat.albedo_color = Color(0.98, 0.99, 1.0)
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mesh.material_override = mat
		mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(mesh)

func _make_hills() -> void:
	var clouds := [
		Vector3(-36, 18, -62), Vector3(-6, 20, -68), Vector3(24, 19, -60),
		Vector3(46, 17, -46), Vector3(-50, 17, -42),
	]
	for i in clouds.size():
		_cloud(clouds[i], 1.15 + float(i % 3) * 0.12)
	var peaks := [
		Vector3(-78, -3, -86), Vector3(-34, -3, -94), Vector3(12, -3, -96),
		Vector3(62, -3, -88), Vector3(-92, -3, -48), Vector3(90, -3, -42),
	]
	for i in peaks.size():
		var color := Color(0.46, 0.62, 0.74) if i % 2 == 0 else Color(0.38, 0.56, 0.40)
		_hill(peaks[i], Vector3(22, 9 + float(i % 3) * 1.5, 16), color)
		_hill(peaks[i] + Vector3(10, 1.5, 4), Vector3(14, 7, 11), color.lightened(0.08))
