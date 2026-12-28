# Re-rig already textured character GLBs.
# Fixes inward arm bones and binds skirts to the hips so walk cycles do not tear.
# blender --background --python tools/blender_repair_rig.py
import math
import os
import sys

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "models", "characters")
PREVIEW = "/tmp/naadam-cast-preview"
NAMES = [
    "wrestler",
    "grandfather_blue",
    "woman_green",
    "police",
    "archer",
    "horse_trainer",
    "khuushuur_seller",
    "young_man",
    "young_woman",
]


def bounds(obj):
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    return min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)


def hand_point(obj, side, z0, z1):
    pts = [v.co.copy() for v in obj.data.vertices if z0 <= v.co.z <= z1 and v.co.x * side > 0.02]
    if not pts:
        return Vector((side * 0.42, 0.0, (z0 + z1) * 0.5))
    outer = max(pts, key=lambda p: p.x * side)
    band = [p for p in pts if p.x * side > abs(outer.x) * 0.78]
    y = sum(p.y for p in band) / len(band)
    z = sum(p.z for p in band) / len(band)
    return Vector((outer.x, y, z))


def fix_arms(arm, obj):
    xmin, xmax, ymin, ymax, zmin, zmax = bounds(obj)
    h = zmax - zmin
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    for side, suffix in ((1, "L"), (-1, "R")):
        upper = eb["upper_arm." + suffix]
        fore = eb["forearm." + suffix]
        shoulder = 0.14 * h
        hand = hand_point(obj, side, zmin + 0.52 * h, zmin + 0.78 * h)
        if hand.x * side < shoulder + 0.06 * h:
            hand.x = side * (shoulder + 0.18 * h)
        elbow_x = side * shoulder + (hand.x - side * shoulder) * 0.5
        z = hand.z
        upper.head = Vector((side * shoulder, hand.y * 0.25, z))
        upper.tail = Vector((elbow_x, hand.y, z))
        fore.head = Vector((elbow_x, hand.y, z))
        fore.tail = Vector((hand.x, hand.y, z))
        print("ARM", suffix, "shoulder", round(side * shoulder, 3), "elbow", round(elbow_x, 3), "hand", round(hand.x, 3))
    bpy.ops.object.mode_set(mode="OBJECT")


def group_weight(vert, index):
    for item in vert.groups:
        if item.group == index:
            return item.weight
    return 0.0


def stabilize(obj):
    zs = [v.co.z for v in obj.data.vertices]
    zmin = min(zs)
    h = max(zs) - zmin

    def boot_axis(side):
        pts = [v.co for v in obj.data.vertices if v.co.z < zmin + 0.12 * h and v.co.x * side > 0.01]
        if not pts:
            return side * 0.10 * h, 0.0, 0.07 * h
        x = sum(p.x for p in pts) / len(pts)
        y = sum(p.y for p in pts) / len(pts)
        radius = max(0.045 * h, max(((p.x - x) ** 2 + (p.y - y) ** 2) ** 0.5 for p in pts) * 1.08)
        return x, y, radius

    left = boot_axis(1)
    right = boot_axis(-1)
    # Measure the torso, not the outstretched arms, or trousers look like a skirt.
    mid = [v.co for v in obj.data.vertices if zmin + 0.30 * h < v.co.z < zmin + 0.42 * h and abs(v.co.x) < 0.28 * h]
    boot_span = abs(left[0]) + abs(right[0]) + left[2] + right[2]
    body_span = (max(p.x for p in mid) - min(p.x for p in mid)) if mid else boot_span
    skirted = body_span > max(0.42 * h, boot_span * 1.15)
    print("SKIRT", skirted, "body", round(body_span, 3), "boots", round(boot_span, 3))
    hips = obj.vertex_groups.get("hips")
    leg_names = ("thigh.L", "thigh.R", "shin.L", "shin.R", "foot.L", "foot.R")
    arm_names = ("upper_arm.L", "upper_arm.R", "forearm.L", "forearm.R")

    def arm_weight(vert):
        total = 0.0
        for name in arm_names:
            vg = obj.vertex_groups.get(name)
            if vg:
                total += group_weight(vert, vg.index)
        return total

    rebound = 0
    for vert in obj.data.vertices:
        z = vert.co.z - zmin
        if z > 0.56 * h or arm_weight(vert) > 0.40:
            continue
        dl = ((vert.co.x - left[0]) ** 2 + (vert.co.y - left[1]) ** 2) ** 0.5
        dr = ((vert.co.x - right[0]) ** 2 + (vert.co.y - right[1]) ** 2) ** 0.5
        in_leg = (vert.co.x >= -0.01 and dl <= left[2]) or (vert.co.x <= 0.01 and dr <= right[2])
        if in_leg and z < (0.48 * h if skirted else 0.54 * h):
            continue
        if not skirted and z > 0.46 * h:
            continue
        for name in leg_names:
            vg = obj.vertex_groups.get(name)
            if vg and group_weight(vert, vg.index) > 0.0:
                vg.remove([vert.index])
        hips.add([vert.index], 1.0, "REPLACE")
        rebound += 1
    for vert in obj.data.vertices:
        if not vert.groups:
            hips.add([vert.index], 1.0, "REPLACE")
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    print("REBOUND", rebound)


def _segment_distance(point, head, tail):
    span = tail - head
    denom = span.length_squared
    if denom < 1e-8:
        return (point - head).length
    t = max(0.0, min(1.0, (point - head).dot(span) / denom))
    return (point - (head + span * t)).length


def paint_distance_weights(obj, arm):
    """Heat weighting fails on these TRELLIS meshes, so bind by distance to each bone."""
    deform = [b for b in arm.data.bones if b.name != "root"]
    obj.vertex_groups.clear()
    groups = {bone.name: obj.vertex_groups.new(name=bone.name) for bone in deform}
    for vert in obj.data.vertices:
        ranked = []
        for bone in deform:
            dist = _segment_distance(vert.co, bone.head_local, bone.tail_local)
            ranked.append((dist, bone.name))
        ranked.sort()
        nearest = ranked[:3]
        # Sharper falloff keeps a sleeve from stealing the chest, and a boot from stealing the hem.
        weights = []
        for dist, name in nearest:
            weights.append((name, 1.0 / max(dist, 0.012) ** 2))
        total = sum(w for _n, w in weights)
        for name, weight in weights:
            groups[name].add([vert.index], weight / total, "REPLACE")
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    obj.parent = arm


def reweight(obj, arm):
    for mod in list(obj.modifiers):
        if mod.type == "ARMATURE":
            obj.modifiers.remove(mod)
    obj.parent = None
    paint_distance_weights(obj, arm)
    stabilize(obj)


def export_glb(path):
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_animations=True,
        export_skins=True,
        export_nla_strips=False,
        export_all_influences=False,
        use_visible=False,
        export_image_format="JPEG",
        export_jpeg_quality=88,
        export_colors=False,
    )
    print("WROTE", path)


def render(obj, arm, path, action_prefix, frame):
    action = None
    for item in bpy.data.actions:
        if item.name == action_prefix or item.name.startswith(action_prefix + "_"):
            action = item
            break
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = action
    scene = bpy.context.scene
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    xmin, xmax, ymin, ymax, zmin, zmax = bounds(obj)
    cam_data = bpy.data.cameras.new("preview_cam")
    cam = bpy.data.objects.new("preview_cam", cam_data)
    scene.collection.objects.link(cam)
    cam.location = (0.0, ymin - max(2.4, (zmax - zmin) * 1.7), (zmin + zmax) * 0.52)
    cam.rotation_euler = (math.radians(90), 0, 0)
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.filepath = path
    if "preview_light" not in bpy.data.objects:
        light_data = bpy.data.lights.new("preview_light", "SUN")
        light_data.energy = 3.0
        light = bpy.data.objects.new("preview_light", light_data)
        scene.collection.objects.link(light)
        light.rotation_euler = (math.radians(50), 0, math.radians(25))
    world = bpy.data.worlds.new("preview_world")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.62, 0.74, 0.88, 1)
    scene.world = world
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.data.cameras.remove(cam_data)


def repair(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path = os.path.join(OUT, name + ".glb")
    bpy.ops.import_scene.gltf(filepath=path)
    arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    obj = meshes[0]
    print("REPAIR", name, "verts", len(obj.data.vertices))
    fix_arms(arm, obj)
    reweight(obj, arm)
    export_glb(path)
    os.makedirs(PREVIEW, exist_ok=True)
    render(obj, arm, os.path.join(PREVIEW, name + "_render.png"), "idle", 1)
    render(obj, arm, os.path.join(PREVIEW, name + "_walk.png"), "walk", 7)
    print("DONE", name)


def main():
    only = None
    if "--" in sys.argv:
        args = sys.argv[sys.argv.index("--") + 1:]
        if "--only" in args:
            only = args[args.index("--only") + 1]
    for name in NAMES:
        if only and only != name:
            continue
        repair(name)


if __name__ == "__main__":
    main()
