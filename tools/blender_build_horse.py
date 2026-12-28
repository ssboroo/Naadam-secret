# Stylized race horse with idle, walk, and gallop clips.
# blender --background --python tools/blender_build_horse.py
import math
import os

import bpy
from mathutils import Euler, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "models", "stylized", "horse.glb")


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, color, rough=0.5):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    bsdf = material.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rough
    return material


def assign(obj, material):
    obj.data.materials.clear()
    obj.data.materials.append(material)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def sphere(loc, scale, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=1, location=loc)
    obj = bpy.context.active_object
    obj.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    return assign(obj, material)


def cyl(loc, radius, depth, material, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=radius, depth=depth, location=loc)
    obj = bpy.context.active_object
    obj.rotation_euler = rot
    bpy.ops.object.transform_apply(rotation=True)
    return assign(obj, material)


def fuse(objs, material):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    obj = bpy.context.active_object
    mod = obj.modifiers.new("Remesh", "REMESH")
    mod.mode = "VOXEL"
    mod.voxel_size = 0.045
    bpy.ops.object.modifier_apply(modifier=mod.name)
    assign(obj, material)
    return obj


def main():
    clear()
    coat = mat("coat", (0.55, 0.32, 0.16), 0.48)
    dark = mat("dark", (0.18, 0.10, 0.06), 0.5)
    white = mat("white", (0.94, 0.90, 0.82), 0.45)
    cloth = mat("cloth", (0.78, 0.18, 0.16), 0.46)
    body_bits = [
        sphere((0, 0, 1.15), (0.42, 0.85, 0.38), coat),
        sphere((0, 0.72, 1.55), (0.22, 0.28, 0.42), coat),
        sphere((0, 1.05, 1.85), (0.18, 0.32, 0.18), coat),
        sphere((0, 1.28, 1.78), (0.12, 0.16, 0.12), coat),
    ]
    legs = []
    for x, y in ((0.22, 0.42), (-0.22, 0.42), (0.22, -0.48), (-0.22, -0.48)):
        legs.append(cyl((x, y, 0.55), 0.08, 1.0, coat))
        legs.append(sphere((x, y, 0.08), (0.09, 0.12, 0.07), dark))
    body = fuse(body_bits + legs, coat)
    body.name = "Horse"
    mane = sphere((0, 0.55, 1.85), (0.06, 0.28, 0.16), dark)
    tail = sphere((0, -0.9, 1.15), (0.07, 0.22, 0.08), dark)
    blaze = sphere((0, 1.22, 1.82), (0.05, 0.08, 0.08), white)
    blanket = sphere((0, -0.05, 1.42), (0.36, 0.42, 0.08), cloth)
    extras = [mane, tail, blaze, blanket]

    arm_data = bpy.data.armatures.new("HorseRig")
    arm = bpy.data.objects.new("HorseRig", arm_data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    bones = arm_data.edit_bones

    def bone(name, head, tail, parent=None):
        item = bones.new(name)
        item.head = Vector(head)
        item.tail = Vector(tail)
        if parent:
            item.parent = bones[parent]

    bone("Root", (0, 0, 0), (0, 0, 0.2))
    bone("Body", (0, -0.2, 1.15), (0, 0.4, 1.2), "Root")
    bone("Neck", (0, 0.55, 1.35), (0, 0.95, 1.8), "Body")
    bone("Head", (0, 0.95, 1.8), (0, 1.35, 1.75), "Neck")
    bone("Tail", (0, -0.7, 1.2), (0, -1.05, 1.05), "Body")
    for name, x, y in (("FL", 0.22, 0.42), ("FR", -0.22, 0.42), ("BL", 0.22, -0.48), ("BR", -0.22, -0.48)):
        bone(name, (x, y, 1.05), (x, y, 0.08), "Body")
    bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    for obj, bone_name in ((mane, "Neck"), (tail, "Tail"), (blaze, "Head"), (blanket, "Body")):
        group = obj.vertex_groups.new(name=bone_name)
        group.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    for obj in extras:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body = bpy.context.active_object
    body.parent = arm
    if not any(mod.type == "ARMATURE" for mod in body.modifiers):
        mod = body.modifiers.new("Armature", "ARMATURE")
        mod.object = arm

    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")

    def key(frame):
        for pb in arm.pose.bones:
            pb.rotation_mode = "XYZ"
            pb.keyframe_insert("rotation_euler", frame=frame)

    def reset():
        for pb in arm.pose.bones:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = Euler((0, 0, 0))

    def clip(name, frames, pose):
        action = bpy.data.actions.new(name)
        arm.animation_data_create()
        arm.animation_data.action = action
        for frame in frames:
            bpy.context.scene.frame_set(frame)
            reset()
            pose(frame)
            key(frame)
        action.use_fake_user = True

    def idle(frame):
        t = math.sin((frame - 1) / 32.0 * math.tau)
        arm.pose.bones["Neck"].rotation_euler = Euler((0.04 * t, 0, 0))
        arm.pose.bones["Tail"].rotation_euler = Euler((0, 0, 0.15 * t))

    def walk(frame):
        t = math.sin((frame - 1) / 20.0 * math.tau)
        arm.pose.bones["FL"].rotation_euler = Euler((0.45 * t, 0, 0))
        arm.pose.bones["BR"].rotation_euler = Euler((0.45 * t, 0, 0))
        arm.pose.bones["FR"].rotation_euler = Euler((-0.45 * t, 0, 0))
        arm.pose.bones["BL"].rotation_euler = Euler((-0.45 * t, 0, 0))
        arm.pose.bones["Body"].rotation_euler = Euler((0.03 * t, 0, 0))

    def gallop(frame):
        t = math.sin((frame - 1) / 12.0 * math.tau)
        arm.pose.bones["FL"].rotation_euler = Euler((0.7 * t, 0, 0))
        arm.pose.bones["FR"].rotation_euler = Euler((0.7 * t, 0, 0))
        arm.pose.bones["BL"].rotation_euler = Euler((-0.7 * t, 0, 0))
        arm.pose.bones["BR"].rotation_euler = Euler((-0.7 * t, 0, 0))
        arm.pose.bones["Neck"].rotation_euler = Euler((0.12, 0, 0))
        arm.pose.bones["Body"].rotation_euler = Euler((0.08 * t, 0, 0))

    clip("idle", list(range(1, 34, 4)), idle)
    clip("walk", list(range(1, 22, 2)), walk)
    clip("gallop", list(range(1, 14, 2)), gallop)
    bpy.ops.object.mode_set(mode="OBJECT")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=OUT,
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_animations=True,
        export_skins=True,
        export_nla_strips=False,
    )
    print("WROTE", OUT)


if __name__ == "__main__":
    main()
