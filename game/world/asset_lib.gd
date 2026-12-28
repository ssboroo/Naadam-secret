class_name AssetLib
extends RefCounted

# Same KayKit bases for players and NPC visitors so thieves cannot be spotted by silhouette.
const BODIES := [
	"res://assets/models/cc0/kaykit/Knight.glb",
	"res://assets/models/cc0/kaykit/Mage.glb",
	"res://assets/models/cc0/kaykit/Rogue.glb",
	"res://assets/models/cc0/kaykit/Barbarian.glb",
]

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

static func body_path(index: int) -> String:
	return BODIES[index % BODIES.size()]
