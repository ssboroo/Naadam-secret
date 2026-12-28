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

func build(next_map: String = "stadium") -> void:
	if built and map_id == next_map:
		return
	for child in get_children():
		child.queue_free()
	actors.clear()
	treasures.clear()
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
	camera.fov = 55
	camera.current = true
	add_child(camera)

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
			target = Vector3(float(row.x), 1.45 + float(row.get("y", 0.0)), float(row.z))
			if absf(cam_yaw) < 0.01:
				yaw = float(row.yaw)
			else:
				yaw = cam_yaw
			break
	var back := Vector3(sin(yaw), 0, cos(yaw))
	var desired: Vector3
	if closeup:
		desired = target + back * 3.1 + Vector3(0, 1.15, 0)
	else:
		desired = target - back * 7.2 + Vector3(0, 3.3, 0)
		# Keep the camera out of gers and stands by lifting it when the follow point is tight.
		desired.y = maxf(desired.y, 3.1)
	if camera.global_position == Vector3.ZERO:
		camera.global_position = desired
	else:
		camera.global_position = camera.global_position.lerp(desired, 0.18)
	camera.look_at(target + Vector3(0, 0.7, 0), Vector3.UP)

func _make_environment() -> void:
	var env := WorldEnvironment.new()
	var e := Environment.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.18, 0.46, 0.92)
	sky_mat.sky_horizon_color = Color(0.62, 0.80, 0.96)
	sky_mat.ground_bottom_color = Color(0.28, 0.42, 0.24)
	sky_mat.ground_horizon_color = Color(0.55, 0.72, 0.88)
	var sky := Sky.new()
	sky.sky_material = sky_mat
	e.background_mode = Environment.BG_SKY
	e.sky = sky
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.62, 0.74, 0.88)
	e.ambient_light_energy = 0.55
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	e.tonemap_exposure = 0.92
	e.fog_enabled = true
	e.fog_light_color = Color(0.70, 0.82, 0.94)
	e.fog_density = 0.0016
	var phone := OS.has_feature("mobile")
	e.glow_enabled = not phone
	e.ssao_enabled = not phone
	env.environment = e
	add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-42, 28, 0)
	sun.light_color = Color(1.0, 0.97, 0.92)
	sun.light_energy = 1.05
	sun.shadow_enabled = not phone
	add_child(sun)
	var fill := DirectionalLight3D.new()
	fill.rotation_degrees = Vector3(-20, -140, 0)
	fill.light_color = Color(0.55, 0.70, 0.95)
	fill.light_energy = 0.28
	add_child(fill)

func _make_ground() -> void:
	var ground := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(110, 110)
	ground.mesh = plane
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.42, 0.62, 0.28)
	mat.roughness = 0.95
	if ResourceLoader.exists("res://assets/textures/steppe.png"):
		mat.albedo_texture = load("res://assets/textures/steppe.png")
		mat.uv1_scale = Vector3(18, 18, 18)
	ground.material_override = mat
	add_child(ground)

func _place(path: String, pos: Vector3, scale: float = 1.0, yaw: float = 0.0) -> Node3D:
	var node := AssetLib.instantiate_model(path)
	node.position = pos
	node.scale = Vector3.ONE * scale
	node.rotation.y = yaw
	add_child(node)
	return node

func _stand(pos: Vector3, size: Vector3, color: Color) -> void:
	var mesh := MeshInstance3D.new()
	var box := BoxMesh.new()
	box.size = size
	mesh.mesh = box
	mesh.position = pos + Vector3(0, size.y * 0.5, 0)
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mesh.material_override = mat
	add_child(mesh)

func _detention(pos: Vector3) -> void:
	_place("res://assets/models/original/ger.glb", pos, 1.05)
	_stand(pos + Vector3(0, 0.02, 2.4), Vector3(2.2, 0.08, 0.4), Color(0.75, 0.18, 0.14))

func _spawn_horse(pos: Vector3, yaw: float) -> void:
	var horse := AssetLib.instantiate_model("res://assets/models/cc0/quaternius/horse.glb")
	horse.position = pos
	horse.rotation.y = yaw
	horse.scale = Vector3.ONE * 0.55
	add_child(horse)

func _build_stadium() -> void:
	_stand(Vector3(0, 0, 34), Vector3(60, 4.2, 4.6), Color(0.55, 0.42, 0.32))
	_stand(Vector3(0, 0, -36), Vector3(60, 3.6, 4.2), Color(0.50, 0.38, 0.30))
	_stand(Vector3(-34, 0, 0), Vector3(4.6, 4.0, 56), Color(0.52, 0.40, 0.30))
	_stand(Vector3(34, 0, 0), Vector3(4.6, 4.0, 56), Color(0.52, 0.40, 0.30))
	_place("res://assets/models/original/wrestling_ring.glb", Vector3(0, 0, 0), 1.15)
	_place("res://assets/models/original/archery_target.glb", Vector3(16, 0, -6), 1.0)
	_place("res://assets/models/original/archery_target.glb", Vector3(18.2, 0, -4.2), 1.0)
	_place("res://assets/models/original/food_stall.glb", Vector3(-16, 0, 12), 1.0)
	_place("res://assets/models/original/food_stall.glb", Vector3(16, 0, 12), 1.0)
	_place("res://assets/models/original/craft_table.glb", Vector3(18, 0, -16), 1.0)
	_place("res://assets/models/original/craft_table.glb", Vector3(-18, 0, 16), 1.0)
	_place("res://assets/models/original/escape_gate.glb", Vector3(-32, 0, -30), 1.0, 0.6)
	_place("res://assets/models/original/ger.glb", Vector3(-20, 0, 18), 1.0)
	_place("res://assets/models/original/ger.glb", Vector3(20, 0, 18), 1.0)
	_detention(Vector3(24, 0, -28))
	_place("res://assets/models/original/banner.glb", Vector3(0, 0, -30), 1.0)
	for i in 8:
		_place("res://assets/models/original/flag.glb", Vector3(-28 + i * 8.0, 0, 30), 0.9)
	_spawn_horse(Vector3(-22, 0, -8), 0.4)
	_spawn_horse(Vector3(-20, 0, -10), -0.5)

func _build_horse_race() -> void:
	_stand(Vector3(0, 0.03, 0), Vector3(4.5, 0.06, 48), Color(0.62, 0.50, 0.30))
	_place("res://assets/models/original/banner.glb", Vector3(0, 0, 8), 1.1)
	_place("res://assets/models/original/horse_pen.glb", Vector3(-26, 0, 0), 1.0)
	_place("res://assets/models/original/horse_pen.glb", Vector3(26, 0, 0), 1.0, PI)
	for i in 5:
		_spawn_horse(Vector3(-24, 0, -8 + i * 3.2), 1.2)
		_spawn_horse(Vector3(24, 0, -8 + i * 3.2), -1.2)
	_place("res://assets/models/original/ger.glb", Vector3(-24, 0, 20), 1.0)
	_place("res://assets/models/original/ger.glb", Vector3(22, 0, 18), 1.0)
	_place("res://assets/models/original/ger.glb", Vector3(-22, 0, -16), 0.95)
	_place("res://assets/models/original/craft_table.glb", Vector3(-16, 0, 18), 1.0)
	_place("res://assets/models/original/craft_table.glb", Vector3(14, 0, -18), 1.0)
	_place("res://assets/models/original/food_stall.glb", Vector3(-8, 0, 22), 1.0)
	_place("res://assets/models/original/food_stall.glb", Vector3(10, 0, 20), 1.0)
	_stand(Vector3(32, 0, 30), Vector3(4.2, 1.8, 2.4), Color(0.35, 0.28, 0.22))
	_detention(Vector3(28, 0, -26))
	_place("res://assets/models/original/flag.glb", Vector3(-28, 0, -28), 1.0)

func _build_countryside() -> void:
	var gers: Array[Vector3] = [
		Vector3(-14, 0, 10), Vector3(-8, 0, 16), Vector3(8, 0, 16),
		Vector3(14, 0, 10), Vector3(14, 0, -6), Vector3(-14, 0, -8),
	]
	for ger in gers:
		_place("res://assets/models/original/ger.glb", ger, 1.0, ger.x * 0.04)
	_place("res://assets/models/original/wrestling_ring.glb", Vector3(0, 0, 0), 0.85)
	_place("res://assets/models/original/horse_pen.glb", Vector3(22, 0, -14), 1.0)
	_spawn_horse(Vector3(21, 0, -14), 0.3)
	_spawn_horse(Vector3(23.2, 0, -13), -0.8)
	_place("res://assets/models/original/food_stall.glb", Vector3(-6, 0, -14), 1.0)
	_place("res://assets/models/original/food_stall.glb", Vector3(6, 0, -14), 1.0)
	_place("res://assets/models/original/craft_table.glb", Vector3(-12, 0, 14), 1.0)
	_place("res://assets/models/original/craft_table.glb", Vector3(16, 0, -12), 1.0)
	_stand(Vector3(30, 0, 28), Vector3(2.4, 1.1, 1.4), Color(0.40, 0.26, 0.14))
	_detention(Vector3(-26, 0, -22))
	_place("res://assets/models/original/steppe_rock.glb", Vector3(0, 0, 26), 1.6)
	for i in 6:
		_place("res://assets/models/original/flag.glb", Vector3(-18 + i * 6.0, 0, 24), 0.85)

func _make_hills() -> void:
	var spots: Array[Vector3] = [
		Vector3(-52, -1.2, 18), Vector3(50, -1.4, -10), Vector3(-20, -1.6, 54),
		Vector3(18, -1.5, -54), Vector3(54, -1.3, 28), Vector3(-54, -1.2, -24),
	]
	for i in spots.size():
		_place("res://assets/models/original/hill.glb", spots[i], 1.0 + (i % 3) * 0.15, i * 0.7)
	var peaks: Array[Vector3] = [Vector3(-74, -2, 30), Vector3(72, -3, -20), Vector3(-30, -4, 78), Vector3(24, -3, -78)]
	for i in peaks.size():
		_place("res://assets/models/original/mountain.glb", peaks[i], 1.3 + i * 0.15, i * 0.8)
