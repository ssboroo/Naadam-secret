class_name HorseView
extends Node3D

var gait: String = "idle"
var _anim: AnimationPlayer
var _phase: float = 0.0
var _origin: Vector3 = Vector3.ZERO
var _yaw: float = 0.0
var wander: bool = false

func setup(start_gait: String, can_wander: bool) -> void:
	gait = start_gait
	wander = can_wander
	_origin = position
	_yaw = rotation.y
	_anim = _find_anim(self)
	_play(gait)

func _process(delta: float) -> void:
	_phase += delta
	if wander and gait == "gallop":
		var ang := _phase * 0.16 + atan2(_origin.z, _origin.x)
		position = Vector3(cos(ang) * 16.0, 0.0, sin(ang) * 26.0)
		rotation.y = ang + PI * 0.5
	elif wander:
		position = _origin + Vector3(sin(_phase * 0.35) * 2.4, 0.0, cos(_phase * 0.22) * 3.2)
		rotation.y = _yaw + sin(_phase * 0.35) * 0.35
		if _phase > 0.4 and gait == "idle":
			gait = "walk"
			_play("walk")
	elif _anim and not _anim.is_playing():
		_play(gait)

func _play(kind: String) -> void:
	if _anim == null:
		return
	var want := "idle"
	if kind == "walk":
		want = "walk"
	elif kind == "gallop":
		want = "gallop"
	for anim_name in _anim.get_animation_list():
		var key := str(anim_name).to_lower()
		if key.contains(want):
			var clip := _anim.get_animation(anim_name)
			if clip:
				clip.loop_mode = Animation.LOOP_LINEAR
			_anim.play(anim_name)
			return

func _find_anim(node: Node) -> AnimationPlayer:
	if node is AnimationPlayer:
		return node
	for child in node.get_children():
		var found := _find_anim(child)
		if found:
			return found
	return null
