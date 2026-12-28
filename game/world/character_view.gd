class_name CharacterView
extends Node3D

var actor_id: int = 0
var type_id: String = ""
var _model: Node3D
var _anim: AnimationPlayer
var _speech: Label3D
var _emote: Label3D
var _ally_marker: MeshInstance3D
var _puff: MeshInstance3D
var _carry: MeshInstance3D
var _state: String = ""
var _bob: float = 0.0

func setup(id: int, crowd_type: String) -> void:
	actor_id = id
	type_id = crowd_type
	_model = AssetLib.instantiate_model(AssetLib.character_path(crowd_type))
	add_child(_model)
	_anim = _find_anim(_model)
	_speech = _label3d(2.15, Color(1, 1, 1))
	_emote = _label3d(2.45, Color(1.0, 0.9, 0.4))
	add_child(_speech)
	add_child(_emote)
	_ally_marker = MeshInstance3D.new()
	var sphere := SphereMesh.new()
	sphere.radius = 0.1
	sphere.height = 0.2
	_ally_marker.mesh = sphere
	_ally_marker.position = Vector3(0, 2.05, 0)
	_ally_marker.visible = false
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.95, 0.82, 0.2)
	mat.emission_enabled = true
	mat.emission = Color(0.95, 0.75, 0.15)
	_ally_marker.material_override = mat
	add_child(_ally_marker)
	_puff = MeshInstance3D.new()
	var puff_mesh := SphereMesh.new()
	puff_mesh.radius = 0.55
	puff_mesh.height = 1.1
	_puff.mesh = puff_mesh
	_puff.position = Vector3(0, 0.8, 0)
	_puff.visible = false
	var puff_mat := StandardMaterial3D.new()
	puff_mat.albedo_color = Color(0.85, 0.78, 0.62, 0.55)
	puff_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_puff.material_override = puff_mat
	add_child(_puff)
	_carry = MeshInstance3D.new()
	var box := BoxMesh.new()
	box.size = Vector3(0.28, 0.18, 0.38)
	_carry.mesh = box
	_carry.position = Vector3(0.28, 0.95, 0.28)
	_carry.visible = false
	var carry_mat := StandardMaterial3D.new()
	carry_mat.albedo_color = Color(0.82, 0.68, 0.28)
	_carry.material_override = carry_mat
	add_child(_carry)
	play_state("idle")

func set_ally(on: bool) -> void:
	if _ally_marker:
		_ally_marker.visible = on

func apply_pose(x: float, y: float, z: float, yaw: float, anim: String, carried: bool, puff: bool, carry: String, bundle: bool, emote: String, speech: String) -> void:
	global_position = Vector3(x, y, z)
	rotation.y = yaw
	rotation.x = 0.35 if carried else 0.0
	_puff.visible = puff
	_carry.visible = carry != "" or bundle
	if bundle:
		(_carry.mesh as BoxMesh).size = Vector3(0.34, 0.22, 0.28)
	_emote.text = _emote_text(emote)
	_speech.text = speech
	if anim == "walk" or anim == "run":
		_bob += 0.18 if anim == "walk" else 0.28
		if _anim == null:
			_model.position.y = absf(sin(_bob)) * 0.04
	else:
		_model.position.y = 0.0
	play_state(anim)

func play_state(state: String) -> void:
	if state == _state:
		return
	_state = state
	if _anim == null:
		return
	var candidates: Array = ["Idle"]
	if state == "walk":
		candidates = ["Walking_A", "Walk", "Idle"]
	elif state == "run" or state == "jump":
		candidates = ["Running_A", "Run", "Idle"]
	for anim_name in _anim.get_animation_list():
		for want in candidates:
			if str(anim_name).contains(str(want)):
				_anim.play(anim_name)
				return

func _emote_text(emote: String) -> String:
	match emote:
		"wave":
			return "✦"
		"cheer":
			return "✪"
		"bow":
			return "↓"
		_:
			return ""

func _label3d(height: float, color: Color) -> Label3D:
	var label := Label3D.new()
	label.position = Vector3(0, height, 0)
	label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	label.font_size = 36
	label.modulate = color
	label.outline_size = 8
	label.text = ""
	return label

func _find_anim(node: Node) -> AnimationPlayer:
	if node is AnimationPlayer:
		return node
	for child in node.get_children():
		var found := _find_anim(child)
		if found:
			return found
	return null
