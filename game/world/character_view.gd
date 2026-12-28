class_name CharacterView
extends Node3D

var actor_id: int = 0
var is_npc: bool = false
var _model: Node3D
var _anim: AnimationPlayer
var _label: Label3D
var _state: String = "idle"
var _ally_marker: MeshInstance3D
var _hat: Node3D
var _skel: Skeleton3D

func setup(id: int, body: int, deel: Array, hat_index: int, npc: bool, visitor_clothes: bool = true) -> void:
	actor_id = id
	is_npc = npc
	_model = AssetLib.instantiate_model(AssetLib.body_path(body))
	_model.scale = Vector3.ONE
	add_child(_model)
	_hide_fantasy_gear(_model)
	_recolor_body(_model, deel)
	_keep_face_visible(_model)
	_skel = _find_skel(_model)
	_anim = _find_anim(_model)
	if visitor_clothes:
		_attach_clothing(deel, hat_index)
	_label = Label3D.new()
	_label.position = Vector3(0, 2.15, 0)
	_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_label.font_size = 42
	_label.modulate = Color(1, 1, 1)
	_label.outline_size = 8
	add_child(_label)
	_ally_marker = MeshInstance3D.new()
	var sphere := SphereMesh.new()
	sphere.radius = 0.12
	sphere.height = 0.24
	_ally_marker.mesh = sphere
	_ally_marker.position = Vector3(0, 2.35, 0)
	_ally_marker.visible = false
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.95, 0.82, 0.2)
	mat.emission_enabled = true
	mat.emission = Color(0.95, 0.75, 0.15)
	_ally_marker.material_override = mat
	add_child(_ally_marker)
	play_state("idle")

func _place_hat() -> void:
	if _hat == null or _skel == null:
		return
	var bone := _skel.find_bone("head")
	if bone < 0:
		bone = _skel.find_bone("Head")
	if bone < 0:
		_hat.position = Vector3(0, 1.85, 0)
		return
	var pose := _skel.transform * _skel.get_bone_global_pose(bone)
	# Skeleton is under the model, and the model is a child of this view.
	_hat.position = _model.position + pose.origin + Vector3(0, 0.18, 0)
	_hat.rotation = Vector3.ZERO

func set_display_name(text: String) -> void:
	if _label:
		_label.text = text

func set_ally(on: bool) -> void:
	if _ally_marker:
		_ally_marker.visible = on

func apply_pose(x: float, z: float, yaw: float, moving: bool, sprint: bool, arrested: bool) -> void:
	global_position = Vector3(x, 0, z)
	rotation.y = yaw
	_place_hat()
	if arrested:
		play_state("idle")
		rotation.x = 0.4
	else:
		rotation.x = 0.0
		if moving and sprint:
			play_state("run")
		elif moving:
			play_state("walk")
		else:
			play_state("idle")

func play_state(state: String) -> void:
	if _anim == null or state == _state:
		return
	_state = state
	var candidates: Array = []
	match state:
		"walk":
			candidates = ["Walking_A", "Walking_B", "Walk"]
		"run":
			candidates = ["Running_A", "Running_B", "Run"]
		_:
			candidates = ["Idle", "Unarmed_Idle"]
	for name in candidates:
		if _anim.has_animation(name):
			_anim.play(name)
			return
	# Some imports prefix the armature name.
	for anim_name in _anim.get_animation_list():
		for name in candidates:
			if str(anim_name).ends_with(name) or str(anim_name).contains(name):
				_anim.play(anim_name)
				return

func _attach_clothing(deel: Array, hat_index: int) -> void:
	var skel := _find_skel(_model)
	var color := Color(float(deel[0]), float(deel[1]), float(deel[2]))
	var deel_node := AssetLib.instantiate_model("res://assets/models/original/deel.glb")
	_dress(deel_node, color)
	var hat_node := AssetLib.instantiate_model("res://assets/models/original/hat.glb")
	if skel:
		var chest := BoneAttachment3D.new()
		chest.bone_name = "chest" if skel.find_bone("chest") >= 0 else "Hips"
		skel.add_child(chest)
		deel_node.scale = Vector3.ONE * 1.02
		deel_node.position = Vector3(0, -0.74, 0)
		chest.add_child(deel_node)
		_attach_sleeve(skel, "upperarm.l", color, true)
		_attach_sleeve(skel, "upperarm.r", color, false)
		_attach_boot(skel, "foot.l")
		_attach_boot(skel, "foot.r")
		# Keep the hat in character space and follow the head bone each frame.
		# BoneAttachment3D stayed at the origin on this rig, which hid the hats.
		hat_node.scale = Vector3.ONE * 1.35
		var hat_colors := [Color(0.62, 0.16, 0.14), Color(0.14, 0.28, 0.58), Color(0.16, 0.42, 0.24), Color(0.42, 0.24, 0.12)]
		_tint(hat_node, hat_colors[hat_index % hat_colors.size()])
		add_child(hat_node)
		_hat = hat_node
		_place_hat()
	else:
		deel_node.position = Vector3(0, 0.7, 0)
		hat_node.position = Vector3(0, 1.7, 0)
		add_child(deel_node)
		add_child(hat_node)

func _hide_fantasy_gear(node: Node) -> void:
	var label := str(node.name).to_lower()
	var gear := ["sword", "shield", "axe", "cape", "helmet", "hat", "wand", "staff", "spellbook", "knife", "crossbow", "mug", "throwable", "badge", "quiver", "arrow"]
	for token in gear:
		if label.contains(token):
			if node is Node3D:
				(node as Node3D).visible = false
			return
	for child in node.get_children():
		_hide_fantasy_gear(child)

func _recolor_body(node: Node, deel: Array) -> void:
	var tint := Color(float(deel[0]), float(deel[1]), float(deel[2]))
	var label := str(node.name).to_lower()
	if node is MeshInstance3D and (node as MeshInstance3D).visible and not label.contains("head"):
		var mesh := node as MeshInstance3D
		var src: Material = mesh.get_active_material(0)
		var mat: StandardMaterial3D
		if src is StandardMaterial3D:
			mat = (src as StandardMaterial3D).duplicate()
		else:
			mat = StandardMaterial3D.new()
		mat.albedo_color = tint.lerp(Color(1, 1, 1), 0.42)
		mesh.material_override = mat
	for child in node.get_children():
		if child is Node3D and not (child as Node3D).visible:
			continue
		_recolor_body(child, deel)

func _keep_face_visible(node: Node) -> void:
	if node is MeshInstance3D and str(node.name).to_lower().contains("head"):
		var mesh := node as MeshInstance3D
		mesh.material_override = null
	for child in node.get_children():
		_keep_face_visible(child)

func _attach_sleeve(skel: Skeleton3D, bone: String, color: Color, left: bool) -> void:
	if skel.find_bone(bone) < 0:
		return
	var attach := BoneAttachment3D.new()
	attach.bone_name = bone
	skel.add_child(attach)
	var sleeve := AssetLib.instantiate_model("res://assets/models/original/deel_sleeve.glb")
	_dress(sleeve, color)
	sleeve.scale = Vector3.ONE * 1.05
	sleeve.rotation_degrees = Vector3(0, 0, 180 if left else 0)
	sleeve.position = Vector3(-0.02 if left else 0.02, 0, 0)
	attach.add_child(sleeve)

func _tint_named(node: Node, color: Color, names: Array) -> void:
	var label := str(node.name).to_lower()
	var match_name := false
	for n in names:
		if label.contains(str(n)):
			match_name = true
	if match_name:
		_tint(node, color)
		return
	for child in node.get_children():
		_tint_named(child, color, names)

func _attach_boot(skel: Skeleton3D, bone: String) -> void:
	if skel.find_bone(bone) < 0:
		return
	var attach := BoneAttachment3D.new()
	attach.bone_name = bone
	skel.add_child(attach)
	var boot := AssetLib.instantiate_model("res://assets/models/original/boot.glb")
	boot.scale = Vector3.ONE * 1.05
	attach.add_child(boot)

func _dress(node: Node, color: Color) -> void:
	if node is MeshInstance3D:
		var mesh := node as MeshInstance3D
		var src: Material = mesh.get_active_material(0)
		var mat: StandardMaterial3D
		if src is StandardMaterial3D:
			mat = (src as StandardMaterial3D).duplicate()
		else:
			mat = StandardMaterial3D.new()
		# Keep the woven pattern, then shift it toward this visitor's deel color.
		mat.albedo_color = color.lerp(Color(1, 1, 1), 0.28)
		mat.roughness = 0.68
		mesh.material_override = mat
	for child in node.get_children():
		_dress(child, color)

func _tint(node: Node, color: Color) -> void:
	if node is MeshInstance3D:
		var mat := StandardMaterial3D.new()
		mat.albedo_color = color
		mat.vertex_color_use_as_albedo = true
		mat.roughness = 0.7
		(node as MeshInstance3D).material_override = mat
	for child in node.get_children():
		_tint(child, color)

func _find_anim(node: Node) -> AnimationPlayer:
	if node is AnimationPlayer:
		return node
	for child in node.get_children():
		var found := _find_anim(child)
		if found:
			return found
	return null

func _find_skel(node: Node) -> Skeleton3D:
	if node is Skeleton3D:
		return node
	for child in node.get_children():
		var found := _find_skel(child)
		if found:
			return found
	return null
