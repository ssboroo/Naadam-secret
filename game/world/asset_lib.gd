class_name AssetLib
extends RefCounted

# Drop-in paths. Replace the GLB and keep the filename.
const CHARACTERS := {
	"wrestler": "res://assets/models/characters/wrestler.glb",
	"grandfather_blue": "res://assets/models/characters/grandfather_blue.glb",
	"woman_green": "res://assets/models/characters/woman_green.glb",
	"archer": "res://assets/models/characters/archer.glb",
	"horse_trainer": "res://assets/models/characters/horse_trainer.glb",
	"khuushuur_seller": "res://assets/models/characters/khuushuur_seller.glb",
	"young_man": "res://assets/models/characters/young_man.glb",
	"young_woman": "res://assets/models/characters/young_woman.glb",
	"police": "res://assets/models/characters/police.glb",
}

static func instantiate_model(path: String) -> Node3D:
	if ResourceLoader.exists(path):
		var packed: Resource = load(path)
		if packed is PackedScene:
			return (packed as PackedScene).instantiate()
	var holder := Node3D.new()
	var mesh := MeshInstance3D.new()
	var capsule := CapsuleMesh.new()
	capsule.radius = 0.28
	capsule.height = 1.4
	mesh.mesh = capsule
	mesh.position.y = 0.7
	holder.add_child(mesh)
	return holder

static func character_path(type_id: String) -> String:
	return str(CHARACTERS.get(type_id, CHARACTERS.young_man))
