# Re-pose and re-animate the textured Naadam cast.
# Bind pose stays as imported; every clip hangs the arms and moves the legs.
# blender --background --python tools/blender_animate_cast.py
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "models", "characters")
PREVIEW = "/tmp/naadam-anim-preview"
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


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def character_mesh():
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and "ico" not in o.name.lower()]
    meshes.sort(key=lambda o: len(o.data.vertices), reverse=True)
    return meshes[0]


def remove_foot_shards(obj):
    """Drop tiny loose islands sitting under the boots."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    seen = set()
    kill = []
    for vert in bm.verts:
        if vert.index in seen:
            continue
        stack = [vert]
        island = []
        seen.add(vert.index)
        while stack:
            cur = stack.pop()
            island.append(cur)
            for edge in cur.link_edges:
                other = edge.other_vert(cur)
                if other.index not in seen:
                    seen.add(other.index)
                    stack.append(other)
        if len(island) > 90:
            continue
        zmax = max(v.co.z for v in island)
        if zmax < 0.09:
            kill.extend(island)
    if kill:
        bmesh.ops.delete(bm, geom=kill, context="VERTS")
        bm.to_mesh(obj.data)
        obj.data.update()
    bm.free()
    print("SHARDS", obj.name, "removed", len(kill), "verts", len(obj.data.vertices))


def set_rot(arm, name, xyz):
    pb = arm.pose.bones[name]
    pb.rotation_mode = "XYZ"
    pb.rotation_euler = Euler(xyz)


def reset_pose(arm):
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = Euler((0.0, 0.0, 0.0))
        pb.location = Vector((0.0, 0.0, 0.0))


def bone_tail(arm, name):
    bpy.context.view_layer.update()
    pb = arm.pose.bones[name]
    return (arm.matrix_world @ pb.tail).copy()


def bone_head(arm, name):
    bpy.context.view_layer.update()
    pb = arm.pose.bones[name]
    return (arm.matrix_world @ pb.head).copy()


def choose_hang(arm, upper_name, fore_name):
    """Pick the local-X angle that drops the hand beside the hip."""
    reset_pose(arm)
    head = bone_head(arm, upper_name)
    side = 1.0 if head.x >= 0.0 else -1.0
    best = None
    for deg in range(-125, 126, 3):
        set_rot(arm, upper_name, (math.radians(deg), 0.0, 0.0))
        set_rot(arm, fore_name, (math.radians(deg * 0.08), 0.0, 0.0))
        tail = bone_tail(arm, fore_name)
        # Hand should hang below the shoulder, stay on its own side, and not fly backward.
        if tail.z > head.z - 0.16:
            continue
        if tail.x * side < 0.10:
            continue
        if abs(tail.y) > 0.28:
            continue
        score = tail.z + abs(tail.y) * 0.4 + abs(abs(tail.x) - 0.22) * 0.15
        if best is None or score < best[0]:
            best = (score, deg, tail.copy())
    reset_pose(arm)
    if best is None:
        raise RuntimeError("no hang pose for " + upper_name)
    print("HANG", upper_name, "deg", best[1], "hand", tuple(round(v, 3) for v in best[2]))
    return best[1]


def key_all(arm, frame):
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.keyframe_insert("rotation_euler", frame=frame)
        pb.keyframe_insert("location", frame=frame)


def hang_arms(arm, hang, swing_l=0.0, swing_r=0.0, lift_l=0.0, lift_r=0.0):
    # swing is forward/back around local Z; lift raises the arm back toward the A-pose.
    set_rot(arm, "upper_arm.L", (math.radians(hang["L"] + lift_l), 0.0, swing_l))
    set_rot(arm, "upper_arm.R", (math.radians(hang["R"] + lift_r), 0.0, swing_r))
    set_rot(arm, "forearm.L", (math.radians(hang["L"] * 0.08), 0.0, 0.0))
    set_rot(arm, "forearm.R", (math.radians(hang["R"] * 0.08), 0.0, 0.0))


def make_action(arm, name, frames, pose_fn):
    action = bpy.data.actions.new(name)
    arm.animation_data_create()
    arm.animation_data.action = action
    for frame in frames:
        bpy.context.scene.frame_set(frame)
        reset_pose(arm)
        pose_fn(frame)
        key_all(arm, frame)
    action.use_fake_user = True
    return action


def animate(arm, hang):
    def idle(frame):
        t = math.sin((frame - 1) / 40.0 * math.pi * 2.0)
        hang_arms(arm, hang, swing_l=0.04 * t, swing_r=-0.04 * t)
        set_rot(arm, "chest", (0.025 * t, 0.0, 0.0))
        set_rot(arm, "head", (0.02 * t, 0.05 * t, 0.0))
        set_rot(arm, "hips", (0.0, 0.0, 0.015 * t))

    def walk(frame):
        t = math.sin((frame - 1) / 24.0 * math.pi * 2.0)
        hang_arms(arm, hang, swing_l=0.38 * t, swing_r=-0.38 * t)
        set_rot(arm, "thigh.L", (0.55 * t, 0.0, 0.0))
        set_rot(arm, "thigh.R", (-0.55 * t, 0.0, 0.0))
        set_rot(arm, "shin.L", (0.42 * max(0.0, -t), 0.0, 0.0))
        set_rot(arm, "shin.R", (0.42 * max(0.0, t), 0.0, 0.0))
        set_rot(arm, "hips", (0.0, 0.05 * t, 0.0))
        set_rot(arm, "chest", (0.04, 0.0, -0.04 * t))

    def run(frame):
        t = math.sin((frame - 1) / 16.0 * math.pi * 2.0)
        hang_arms(arm, hang, swing_l=0.62 * t, swing_r=-0.62 * t, lift_l=8.0, lift_r=8.0)
        set_rot(arm, "forearm.L", (math.radians(hang["L"] * 0.08) - 0.45, 0.0, 0.0))
        set_rot(arm, "forearm.R", (math.radians(hang["R"] * 0.08) - 0.45, 0.0, 0.0))
        set_rot(arm, "thigh.L", (0.78 * t, 0.0, 0.0))
        set_rot(arm, "thigh.R", (-0.78 * t, 0.0, 0.0))
        set_rot(arm, "shin.L", (0.55 * max(0.0, -t), 0.0, 0.0))
        set_rot(arm, "shin.R", (0.55 * max(0.0, t), 0.0, 0.0))
        set_rot(arm, "chest", (0.16, 0.0, -0.06 * t))
        set_rot(arm, "hips", (0.04, 0.0, 0.0))

    def jump(frame):
        if frame < 8:
            hang_arms(arm, hang, swing_l=-0.25, swing_r=0.25)
            set_rot(arm, "thigh.L", (0.55, 0.0, 0.0))
            set_rot(arm, "thigh.R", (0.55, 0.0, 0.0))
            set_rot(arm, "shin.L", (0.7, 0.0, 0.0))
            set_rot(arm, "shin.R", (0.7, 0.0, 0.0))
            set_rot(arm, "hips", (0.12, 0.0, 0.0))
        else:
            hang_arms(arm, hang, lift_l=28.0, lift_r=28.0, swing_l=-0.15, swing_r=0.15)
            set_rot(arm, "thigh.L", (-0.15, 0.0, 0.0))
            set_rot(arm, "thigh.R", (-0.15, 0.0, 0.0))
            set_rot(arm, "chest", (-0.06, 0.0, 0.0))

    def carry(frame):
        # Arms forward, still bent, holding a bundle at the chest.
        hang_arms(arm, hang, lift_l=42.0, lift_r=42.0, swing_l=-0.55, swing_r=0.55)
        set_rot(arm, "forearm.L", (math.radians(-35), 0.0, 0.25))
        set_rot(arm, "forearm.R", (math.radians(-35), 0.0, -0.25))
        bob = 0.03 * math.sin(frame / 12.0 * math.pi)
        set_rot(arm, "chest", (0.06 + bob, 0.0, 0.0))

    def wave(frame):
        t = math.sin((frame - 1) / 16.0 * math.pi * 2.0)
        hang_arms(arm, hang, swing_l=0.05)
        # Raise the right arm and wave the forearm.
        set_rot(arm, "upper_arm.R", (math.radians(hang["R"] + 78.0), 0.0, 0.35))
        set_rot(arm, "forearm.R", (math.radians(-20), 0.0, 0.45 * t))
        set_rot(arm, "head", (0.0, -0.08, 0.0))

    def cheer(frame):
        t = math.sin((frame - 1) / 20.0 * math.pi * 2.0)
        set_rot(arm, "upper_arm.L", (math.radians(hang["L"] + 86.0), 0.0, -0.25))
        set_rot(arm, "upper_arm.R", (math.radians(hang["R"] + 86.0), 0.0, 0.25))
        set_rot(arm, "forearm.L", (math.radians(-18), 0.0, 0.15 * t))
        set_rot(arm, "forearm.R", (math.radians(-18), 0.0, -0.15 * t))
        set_rot(arm, "chest", (-0.04, 0.0, 0.0))
        set_rot(arm, "head", (-0.08, 0.0, 0.0))

    def bow(frame):
        bend = 0.55 if frame >= 8 else 0.12
        hang_arms(arm, hang, swing_l=-0.12, swing_r=0.12)
        set_rot(arm, "spine", (bend * 0.45, 0.0, 0.0))
        set_rot(arm, "chest", (bend * 0.55, 0.0, 0.0))
        set_rot(arm, "head", (0.18, 0.0, 0.0))

    clips = {
        "idle": (list(range(1, 42, 5)), idle),
        "walk": (list(range(1, 26, 2)), walk),
        "run": (list(range(1, 18, 2)), run),
        "jump": ([1, 6, 12, 18], jump),
        "carry": ([1, 8, 16], carry),
        "wave": (list(range(1, 18, 2)), wave),
        "cheer": (list(range(1, 22, 4)), cheer),
        "bow": ([1, 8, 16], bow),
    }
    made = []
    for clip_name, (frames, pose_fn) in clips.items():
        made.append(make_action(arm, clip_name, frames, pose_fn))
    arm.animation_data.action = made[0]
    return made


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


def render(arm, path, action_name, frame):
    action = bpy.data.actions.get(action_name)
    arm.animation_data.action = action
    scene = bpy.context.scene
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    cam_data = bpy.data.cameras.new("preview_cam")
    cam = bpy.data.objects.new("preview_cam", cam_data)
    scene.collection.objects.link(cam)
    cam.location = (0.0, -3.3, 1.05)
    direction = Vector((0.0, 0.0, 0.9)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 420
    scene.render.resolution_y = 560
    scene.render.filepath = path
    if "preview_light" not in bpy.data.objects:
        light_data = bpy.data.lights.new("preview_light", "SUN")
        light_data.energy = 3.0
        light = bpy.data.objects.new("preview_light", light_data)
        scene.collection.objects.link(light)
        light.rotation_euler = (math.radians(50), 0.0, math.radians(25))
    if scene.world is None:
        world = bpy.data.worlds.new("preview_world")
        world.use_nodes = True
        world.node_tree.nodes["Background"].inputs[0].default_value = (0.62, 0.78, 0.95, 1)
        scene.world = world
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.data.cameras.remove(cam_data)


def process(name):
    clear_scene()
    path = os.path.join(OUT, name + ".glb")
    bpy.ops.import_scene.gltf(filepath=path)
    arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    obj = character_mesh()
    print("PROCESS", name, "verts", len(obj.data.vertices))
    if arm.animation_data:
        arm.animation_data_clear()
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    remove_foot_shards(obj)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    hang = {
        "L": choose_hang(arm, "upper_arm.L", "forearm.L"),
        "R": choose_hang(arm, "upper_arm.R", "forearm.R"),
    }
    animate(arm, hang)
    bpy.ops.object.mode_set(mode="OBJECT")
    export_glb(path)
    os.makedirs(PREVIEW, exist_ok=True)
    render(arm, os.path.join(PREVIEW, name + "_idle.png"), "idle", 8)
    render(arm, os.path.join(PREVIEW, name + "_walk.png"), "walk", 7)
    print("DONE", name)


def main():
    only = None
    if "--" in sys.argv:
        args = sys.argv[sys.argv.index("--") + 1 :]
        if "--only" in args:
            only = args[args.index("--only") + 1]
    for name in NAMES:
        if only and only != name:
            continue
        process(name)


if __name__ == "__main__":
    main()
