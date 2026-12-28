class_name FestivalWorld
extends Node3D

var actors: Dictionary = {}
var treasures: Dictionary = {}
var camera: Camera3D
var follow_id: int = 0
var closeup: bool = false
var _sun: DirectionalLight3D

func build() -> void:
	_make_environment()
	_make_ground()
	_make_hills()
	_place("res://assets/models/original/wrestling_ring.glb", Vector3(0, 0, 0), 1.0)
	_place("res://assets/models/original/archery_target.glb", Vector3(18, 0, -2), 1.0)
	_place("res://assets/models/original/archery_target.glb", Vector3(20.2, 0, 0.4), 1.0)
	_place("res://assets/models/original/archery_target.glb", Vector3(22.2, 0, -1.6), 1.0)
	_place("res://assets/models/cc0/kenney/mini/weapon-bow.glb", Vector3(16.5, 0, -1), 1.4)
	_place("res://assets/models/original/horse_pen.glb", Vector3(-20, 0, -4), 1.0)
	_spawn_horse(Vector3(-20.4, 0, -4.2), 0.4)
	_spawn_horse(Vector3(-18.8, 0, -3.2), -0.6)
	_spawn_horse(Vector3(-21.2, 0, -2.6), 1.2)
	_spawn_horse(Vector3(-19.4, 0, -5.4), 2.4)
	for i in 6:
		_place("res://assets/models/original/ger.glb", Vector3(-30 + i * 5.2, 0, 27), 1.0, 0.15 * i)
	for i in 3:
		_place("res://assets/models/original/ger.glb", Vector3(24, 0, 8 + i * 5.4), 0.92, -0.6)
	for i in 5:
		_place("res://assets/models/original/festival_tent.glb", Vector3(8 + i * 4.6, 0, 23), 1.0, i * 0.2)
	_place("res://assets/models/original/festival_tent.glb", Vector3(-8, 0, -22), 1.0, 0.4)
	_place("res://assets/models/original/festival_tent.glb", Vector3(-13, 0, -20), 0.9, -0.3)
	var stalls: Array[Vector3] = [Vector3(-17, 0, 12), Vector3(-12.5, 0, 14.5), Vector3(-19, 0, 16), Vector3(14, 0, 12), Vector3(18.5, 0, 14)]
	for stall in stalls:
		_place("res://assets/models/original/food_stall.glb", stall, 1.0, stall.x * 0.02)
	_place("res://assets/models/original/craft_table.glb", Vector3(18, 0, -16), 1.0)
	_place("res://assets/models/original/escape_gate.glb", Vector3(-28, 0, -28), 1.0, 0.7)
	for i in 10:
		_place("res://assets/models/original/banner.glb", Vector3(-32 + i * 7.0, 0, -34), 1.0)
		_place("res://assets/models/original/flag.glb", Vector3(-28 + i * 6.2, 0, 33), 0.9, 0.2)
	_scatter_nature()
	_make_wrestlers()
	_make_archers()
	_make_spectators()
	camera = Camera3D.new()
	camera.fov = 55
	camera.current = true
	add_child(camera)

func sync_snapshot(snap: Dictionary) -> void:
	var seen: Dictionary = {}
	for p in snap.get("players", []):
		_sync_actor(p, false)
		seen[int(p.id)] = true
	for n in snap.get("npcs", []):
		_sync_actor(n, true)
		seen[int(n.id)] = true
	for id in actors.keys():
		if not seen.has(id):
			actors[id].queue_free()
			actors.erase(id)
	for t in snap.get("treasures", []):
		_sync_treasure(t)
	_update_camera(snap)

func _sync_actor(data: Dictionary, npc: bool) -> void:
	var id := int(data.id)
	if not actors.has(id):
		var view := CharacterView.new()
		add_child(view)
		var deel: Array = data.get("deel", [0.7, 0.2, 0.2])
		view.setup(id, int(data.get("body", 0)), deel, int(data.get("hat", 0)), npc)
		actors[id] = view
	var view: CharacterView = actors[id]
	var moving := false
	if data.has("sprint"):
		moving = bool(data.get("sprint", false))
	# Infer motion from recent pose if needed.
	var prev := view.global_position
	var nx := float(data.x)
	var nz := float(data.z)
	moving = Vector2(nx - prev.x, nz - prev.z).length() > 0.02
	view.apply_pose(nx, nz, float(data.yaw), moving, bool(data.get("sprint", false)), bool(data.get("arrested", false)))
	if npc:
		view.set_display_name("")
	else:
		view.set_display_name(str(data.get("name", "")))
	view.set_ally(bool(data.get("ally", false)))

func _sync_treasure(data: Dictionary) -> void:
	var id := str(data.id)
	if not treasures.has(id):
		var root := Node3D.new()
		add_child(root)
		var ped := AssetLib.instantiate_model("res://assets/models/original/pedestal.glb")
		root.add_child(ped)
		var model_path := "res://assets/models/original/treasure_cup.glb"
		if id == "belt":
			model_path = "res://assets/models/original/treasure_belt.glb"
		elif id == "bridle":
			model_path = "res://assets/models/original/treasure_bridle.glb"
		var item := AssetLib.instantiate_model(model_path)
		item.position = Vector3(0, 1.05, 0)
		root.add_child(item)
		treasures[id] = root
	var node: Node3D = treasures[id]
	node.position = Vector3(float(data.x), 0, float(data.z))
	node.visible = not bool(data.get("delivered", false))
	if bool(data.get("stolen", false)):
		node.scale = Vector3.ONE * 0.92
	else:
		node.scale = Vector3.ONE

func _update_camera(snap: Dictionary) -> void:
	if camera == null:
		return
	var target := Vector3(0, 1.4, 0)
	var yaw := 0.0
	for p in snap.get("players", []):
		if int(p.id) == follow_id:
			target = Vector3(float(p.x), 1.5, float(p.z))
			yaw = float(p.yaw)
			break
	var back := Vector3(sin(yaw), 0, cos(yaw))
	var desired: Vector3
	if closeup:
		desired = target + back * 3.1 + Vector3(0, 1.15, 0)
	else:
		desired = target - back * 5.4 + Vector3(0, 2.35, 0)
	if camera.global_position == Vector3.ZERO:
		camera.global_position = desired
	else:
		camera.global_position = camera.global_position.lerp(desired, 0.18)
	camera.look_at(target + Vector3(0, -0.05 if closeup else 0.85, 0), Vector3.UP)

func _make_environment() -> void:
	var env := WorldEnvironment.new()
	var e := Environment.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.18, 0.46, 0.92)
	sky_mat.sky_horizon_color = Color(0.62, 0.80, 0.96)
	sky_mat.ground_bottom_color = Color(0.28, 0.42, 0.24)
	sky_mat.ground_horizon_color = Color(0.55, 0.72, 0.88)
	sky_mat.sky_curve = 0.12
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
	e.adjustment_enabled = true
	e.adjustment_saturation = 1.12
	e.adjustment_contrast = 1.04
	var phone := OS.has_feature("mobile")
	e.glow_enabled = not phone
	e.glow_intensity = 0.25
	e.ssao_enabled = not phone
	e.ssao_radius = 1.2
	e.ssao_intensity = 1.4
	env.environment = e
	add_child(env)
	_sun = DirectionalLight3D.new()
	_sun.rotation_degrees = Vector3(-42, 28, 0)
	_sun.light_color = Color(1.0, 0.97, 0.92)
	_sun.light_energy = 1.05
	_sun.shadow_enabled = true
	_sun.directional_shadow_max_distance = 48.0 if OS.has_feature("mobile") else 80.0
	var fill := DirectionalLight3D.new()
	fill.rotation_degrees = Vector3(-20, -140, 0)
	fill.light_color = Color(0.55, 0.70, 0.95)
	fill.light_energy = 0.28
	fill.shadow_enabled = false
	add_child(fill)
	add_child(_sun)

func _make_ground() -> void:
	var ground := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(96, 96)
	ground.mesh = plane
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.86, 0.94, 0.72)
	mat.roughness = 0.95
	if ResourceLoader.exists("res://assets/textures/steppe.png"):
		mat.albedo_texture = load("res://assets/textures/steppe.png")
		mat.uv1_scale = Vector3(18, 18, 18)
	ground.material_override = mat
	add_child(ground)
	var dirt := MeshInstance3D.new()
	var path := PlaneMesh.new()
	path.size = Vector2(10, 70)
	dirt.mesh = path
	dirt.position = Vector3(0, 0.02, 0)
	var dmat := StandardMaterial3D.new()
	dmat.albedo_color = Color(0.62, 0.50, 0.30)
	dirt.material_override = dmat
	add_child(dirt)

func _place(path: String, pos: Vector3, scale: float, yaw: float = 0.0) -> Node3D:
	var node := AssetLib.instantiate_model(path)
	node.position = pos
	node.scale = Vector3.ONE * scale
	node.rotation.y = yaw
	add_child(node)
	return node

func _spawn_horse(pos: Vector3, yaw: float) -> void:
	var horse := AssetLib.instantiate_model("res://assets/models/cc0/quaternius/horse.glb")
	horse.position = pos
	horse.rotation.y = yaw
	horse.scale = Vector3.ONE * 0.55
	add_child(horse)
	var anim := _find_anim(horse)
	if anim:
		for anim_name in anim.get_animation_list():
			if str(anim_name).ends_with("Idle") or str(anim_name).contains("Idle"):
				anim.play(anim_name)
				break

func _scatter_nature() -> void:
	var trees := [
		"res://assets/models/cc0/quaternius/nature_megakit/CommonTree_1.gltf",
		"res://assets/models/cc0/quaternius/nature_megakit/CommonTree_3.gltf",
		"res://assets/models/cc0/quaternius/nature_megakit/Pine_1.gltf",
		"res://assets/models/cc0/quaternius/nature_megakit/Pine_3.gltf",
	]
	var rng := RandomNumberGenerator.new()
	rng.seed = 21
	for i in 22:
		var ang := rng.randf() * TAU
		var rad := rng.randf_range(34, 44)
		var path: String = trees[i % trees.size()]
		_place(path, Vector3(cos(ang) * rad, 0, sin(ang) * rad), rng.randf_range(0.9, 1.3), rng.randf() * TAU)
	for i in 14:
		_place("res://assets/models/original/steppe_rock.glb", Vector3(rng.randf_range(-34, 34), 0, rng.randf_range(-32, 32)), rng.randf_range(0.7, 1.15), rng.randf() * TAU)
		_place("res://assets/models/original/steppe_bush.glb", Vector3(rng.randf_range(-32, 32), 0, rng.randf_range(-30, 32)), 1.05)
		_place("res://assets/models/cc0/quaternius/nature_megakit/Grass_Common_Tall.gltf", Vector3(rng.randf_range(-30, 30), 0, rng.randf_range(-30, 30)), 1.15)
	var hides: Array[Vector3] = [Vector3(-6, 0, 8), Vector3(7, 0, -9), Vector3(-22, 0, 6), Vector3(11, 0, 6)]
	for hide in hides:
		_place("res://assets/models/original/steppe_bush.glb", hide, 1.15)
		_place("res://assets/models/original/steppe_rock.glb", hide + Vector3(1.4, 0, 0.6), 1.0)
	_place("res://assets/models/original/steppe_bush.glb", Vector3(-10, 0, 18), 1.2)
	_place("res://assets/models/cc0/quaternius/bonfire.glb", Vector3(8, 0, 20), 1.0)

func _make_hills() -> void:
	var spots: Array[Vector3] = [
		Vector3(-48, -1.2, 18), Vector3(46, -1.4, -10), Vector3(-20, -1.6, 52),
		Vector3(18, -1.5, -52), Vector3(50, -1.3, 28), Vector3(-52, -1.2, -24),
	]
	for i in spots.size():
		_place("res://assets/models/original/hill.glb", spots[i], 1.0 + (i % 3) * 0.15, i * 0.7)
	var peaks: Array[Vector3] = [Vector3(-70, -2, 30), Vector3(68, -3, -20), Vector3(-30, -4, 74), Vector3(24, -3, -76)]
	for i in peaks.size():
		_place("res://assets/models/original/mountain.glb", peaks[i], 1.3 + i * 0.15, i * 0.8)

func _make_spectators() -> void:
	for i in 8:
		var person := CharacterView.new()
		add_child(person)
		var palette: Array = [[0.75, 0.18, 0.2], [0.16, 0.38, 0.72], [0.18, 0.52, 0.34], [0.86, 0.62, 0.16]]
		person.setup(2200 + i, i % 4, palette[i % 4], i % 4, true, true)
		var ang := float(i) / 8.0 * TAU
		person.position = Vector3(cos(ang) * 8.4, 0, sin(ang) * 8.4)
		person.rotation.y = ang + PI
		person.play_state("idle")
		person.set_display_name("")

func _make_wrestlers() -> void:
	for i in 2:
		var body := CharacterView.new()
		add_child(body)
		body.setup(2000 + i, 3, [0.7, 0.15, 0.15], 0, true, false)
		body.position = Vector3(-1.2 + i * 2.4, 0, 0.4)
		body.rotation.y = PI * 0.5 * (1 if i == 0 else -1)
		var zodog := AssetLib.instantiate_model("res://assets/models/original/zodog.glb")
		zodog.position = Vector3(0, 1.05, 0)
		zodog.scale = Vector3.ONE * 1.3
		body.add_child(zodog)
		var shuudag := AssetLib.instantiate_model("res://assets/models/original/shuudag.glb")
		shuudag.position = Vector3(0, 0.62, 0)
		shuudag.scale = Vector3.ONE * 1.3
		body.add_child(shuudag)
		body.play_state("idle")

func _make_archers() -> void:
	var archer := CharacterView.new()
	add_child(archer)
	archer.setup(2100, 2, [0.2, 0.4, 0.7], 2, true)
	archer.position = Vector3(16.2, 0, -0.4)
	archer.rotation.y = -0.4
	var bow := AssetLib.instantiate_model("res://assets/models/cc0/kenney/mini/weapon-bow.glb")
	bow.position = Vector3(0.35, 1.1, 0.2)
	archer.add_child(bow)

func _find_anim(node: Node) -> AnimationPlayer:
	if node is AnimationPlayer:
		return node
	for child in node.get_children():
		var found := _find_anim(child)
		if found:
			return found
	return null
