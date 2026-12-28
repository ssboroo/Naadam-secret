# Polish, rig, and animate the true-360 TRELLIS cast.
# Keeps the original xatlas UVs and the full 2048 albedo. Never reprojects a photo.
# blender --background --python tools/integrate_360_cast.py -- [--only name] [--no-preview]
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Euler, Quaternion, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "assets", "source", "characters")
OUT = os.path.join(ROOT, "assets", "models", "characters")
TEX = os.path.join(ROOT, "assets", "textures", "characters")
PREVIEW = "/tmp/naadam-cast-360"

CAST = {
    "wrestler": ("wrestler_textured.glb", 1.52),
    "grandfather_blue": ("visitor_blue_deel_textured.glb", 1.50),
    "woman_green": ("visitor_green_deel_textured.glb", 1.54),
    "archer": ("archer_textured.glb", 1.66),
    "horse_trainer": ("horse_trainer_textured.glb", 1.62),
    "khuushuur_seller": ("khuushuur_seller_textured.glb", 1.50),
    "young_man": ("young_man_textured.glb", 1.68),
    "young_woman": ("young_woman_textured.glb", 1.58),
    "police": ("police_textured.glb", 1.82),
}


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 24


def import_mesh(path):
    bpy.ops.import_scene.gltf(filepath=path)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.name = "Body"
    return obj


def mesh_coords(obj):
    flat = np.empty(len(obj.data.vertices) * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", flat)
    return flat.reshape(-1, 3)


def set_coords(obj, coords):
    obj.data.vertices.foreach_set("co", np.asarray(coords, dtype=np.float64).reshape(-1))
    obj.data.update()


def smooth_normals(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.shade_smooth()
    for poly in obj.data.polygons:
        poly.use_smooth = True


def normalize(obj, height):
    coords = mesh_coords(obj)
    span = float(coords[:, 2].max() - coords[:, 2].min())
    coords *= height / max(span, 1e-5)
    coords[:, 0] -= (coords[:, 0].min() + coords[:, 0].max()) * 0.5
    coords[:, 1] -= (coords[:, 1].min() + coords[:, 1].max()) * 0.5
    coords[:, 2] -= coords[:, 2].min()
    set_coords(obj, coords)


def _smoothstep(edge0, edge1, values):
    edge0 = np.asarray(edge0, dtype=np.float64)
    edge1 = np.asarray(edge1, dtype=np.float64)
    span = np.maximum(edge1 - edge0, 1e-6)
    t = np.clip((np.asarray(values, dtype=np.float64) - edge0) / span, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _shell_radius(coords, z_frac):
    """Torso half-width at this height. Front-facing verts sit near x=0, so the
    histogram peak is the midline. The outer torso is the high quantile of the
    inner band, with outstretched hands excluded."""
    z0 = float(coords[:, 2].min())
    height = float(coords[:, 2].max() - z0)
    reach = float(np.max(np.abs(coords[:, 0])))
    band = np.abs(coords[:, 0])[np.abs((coords[:, 2] - z0) / max(height, 1e-5) - z_frac) < 0.06]
    if band.size < 30:
        return max(reach * 0.28, height * 0.12)
    cutoff = max(reach * 0.48, height * 0.15)
    inner = band[band < cutoff]
    if inner.size < 20:
        inner = band
    return float(np.quantile(inner, 0.90))


def _hand_point(coords, side, z0, height, chest):
    """Lowest outer point beside the hip. Boots sit lower and are ignored."""
    band = (
        (coords[:, 0] * side > chest * 0.40)
        & (coords[:, 2] > z0 + height * 0.28)
        & (coords[:, 2] < z0 + height * 0.56)
        & (coords[:, 1] < height * 0.10)
        & (coords[:, 1] > -height * 0.42)
    )
    if int(band.sum()) < 12:
        return None
    pts = coords[band]
    score = pts[:, 0] * side - (pts[:, 2] - z0) * 0.35 - np.abs(pts[:, 1]) * 0.15
    return pts[int(np.argmax(score))]


def _forward_arm_reach(coords, z0, height, chest):
    """How far the more forward hand sits in front of the body."""
    worst = 0.0
    for side in (1.0, -1.0):
        hand = _hand_point(coords, side, z0, height, chest)
        if hand is None:
            continue
        worst = max(worst, float(-hand[1]))
    return worst


def _arm_band_reach(coords, z0, height):
    """How far the silhouette sticks out between the waist and the shoulder."""
    # A quiver or bow sits behind the shoulder. Measure the arms in front of
    # that, or a back prop reads as an arm that is still stuck out.
    band = (
        (coords[:, 2] > z0 + height * 0.46)
        & (coords[:, 2] < z0 + height * 0.80)
        & (coords[:, 1] < height * 0.02)
        & (coords[:, 1] > -height * 0.24)
    )
    if not band.any():
        return 0.0
    return float(np.max(np.abs(coords[band, 0])))


def _relax_arm_frame(coords, side, height, z0, chest):
    band = (
        (coords[:, 0] * side > chest * 0.40)
        & (coords[:, 2] > z0 + height * 0.32)
        & (coords[:, 2] < z0 + height * 0.84)
        & (np.abs(coords[:, 1]) < height * 0.28)
    )
    pts = coords[band]
    if len(pts) < 20:
        raise RuntimeError("could not find an arm on side %s" % side)
    score = pts[:, 0] * side - np.maximum(pts[:, 2] - (z0 + height * 0.78), 0.0) * 1.6
    hand = pts[int(np.argmax(score))]
    # Shoulder height is a body landmark. A hat brim or a raised sleeve must not
    # pull one side's bone up, or that arm never receives the hang rotation.
    shoulder_z = z0 + height * 0.735
    near = coords[
        (coords[:, 0] * side > chest * 0.45)
        & (np.abs(coords[:, 2] - shoulder_z) < height * 0.045)
        & (np.abs(coords[:, 1]) < height * 0.18)
        & (coords[:, 0] * side < chest * 1.55)
    ]
    if len(near) < 8:
        near = pts[np.abs(pts[:, 2] - shoulder_z) < height * 0.06]
    shoulder_x = float(np.quantile(np.abs(near[:, 0]), 0.82)) if len(near) else chest
    shoulder_y = float(np.median(near[:, 1])) if len(near) else 0.0
    shoulder = np.array([side * max(shoulder_x, chest * 0.92), shoulder_y, shoulder_z])
    elbow = shoulder * 0.42 + hand * 0.58
    return shoulder, elbow, hand


def _relax_rig(body):
    coords = mesh_coords(body)
    z0 = float(coords[:, 2].min())
    height = float(coords[:, 2].max() - z0)
    width = float(coords[:, 0].max() - coords[:, 0].min())
    chest = _shell_radius(coords, 0.70)
    data = bpy.data.armatures.new("RelaxArmature")
    arm = bpy.data.objects.new("RelaxArmature", data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    bones = data.edit_bones

    def bone(name, head, tail, parent=None):
        item = bones.new(name)
        item.head = Vector(head)
        item.tail = Vector(tail)
        item.use_deform = True
        if parent:
            item.parent = bones[parent]
        return item

    bone("Root", (0, 0, 0), (0, 0, height * 0.08))
    bone("Hips", (0, 0, height * 0.46), (0, 0, height * 0.54), "Root")
    bone("Spine", (0, 0, height * 0.54), (0, 0, height * 0.62), "Hips")
    bone("Chest", (0, 0, height * 0.62), (0, 0, height * 0.72), "Spine")
    bone("Neck", (0, 0, height * 0.74), (0, 0, height * 0.80), "Chest")
    bone("Head", (0, 0, height * 0.80), (0, 0, min(height * 0.96, z0 + height * 0.96)), "Neck")
    for side_name, sign in (("L", 1.0), ("R", -1.0)):
        shoulder, elbow, hand = _relax_arm_frame(coords, sign, height, z0, chest)
        bone("Shoulder." + side_name, (sign * width * 0.04, 0, height * 0.70), tuple(shoulder), "Chest")
        bone("UpperArm." + side_name, tuple(shoulder), tuple(elbow), "Shoulder." + side_name)
        bone("LowerArm." + side_name, tuple(elbow), tuple(hand), "UpperArm." + side_name)
        tip = hand + (hand - elbow) * 0.25
        bone("Hand." + side_name, tuple(hand), tuple(tip), "LowerArm." + side_name)
        print("FRAME", side_name, "shoulder", tuple(round(float(v), 3) for v in shoulder), "hand", tuple(round(float(v), 3) for v in hand))
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def _sleeve_back_limit(coords, side, height, z0, chest):
    """How far back this side's A-pose sleeve reaches. A quiver sits behind that."""
    band = coords[
        (coords[:, 0] * side > chest + height * 0.06)
        & (coords[:, 2] > z0 + height * 0.40)
        & (coords[:, 2] < z0 + height * 0.64)
    ]
    if len(band) < 20:
        return height * 0.12
    # The sleeve's own back edge. A quiver sits behind this.
    return float(np.quantile(band[:, 1], 0.96))


def _relax_paint(body, arm):
    body.vertex_groups.clear()
    coords = mesh_coords(body)
    z0 = float(coords[:, 2].min())
    height = float(coords[:, 2].max() - z0)
    chest = _shell_radius(coords, 0.70)
    groups = {b.name: body.vertex_groups.new(name=b.name) for b in arm.data.bones if b.use_deform and b.name != "Root"}
    heads = {b.name: np.array(b.head_local) for b in arm.data.bones}
    tails = {b.name: np.array(b.tail_local) for b in arm.data.bones}
    back_limit = {
        "L": _sleeve_back_limit(coords, 1.0, height, z0, chest),
        "R": _sleeve_back_limit(coords, -1.0, height, z0, chest),
    }
    prop = (
        (coords[:, 2] > z0 + height * 0.66)
        & (coords[:, 2] < z0 + height * 0.90)
        & (coords[:, 1] > max(back_limit["L"], back_limit["R"]) + height * 0.02)
        & (np.abs(coords[:, 0]) > chest * 0.70)
    )
    hold_prop = int(prop.sum()) > 180
    print("BACK LIMIT", round(back_limit["L"], 3), round(back_limit["R"], 3), "PROP", int(prop.sum()), hold_prop)

    def seg_dist(point, name):
        head = heads[name]
        span = tails[name] - head
        denom = max(float(span.dot(span)), 1e-6)
        t = max(0.0, min(1.0, float((point - head).dot(span)) / denom))
        return float(np.linalg.norm(point - (head + span * t)))

    arm_n = 0
    for index, point in enumerate(coords):
        x, y, z = float(point[0]), float(point[1]), float(point[2])
        side = "L" if x >= 0.0 else "R"
        # Hat and head stay on the head bone. The brim is wide but it is not an arm.
        # A quiver tip can rise beside the hat; that cloth stays on the chest.
        if z > z0 + height * 0.82:
            if hold_prop and abs(x) > chest * 0.72 and y > back_limit[side] + height * 0.012:
                groups["Chest"].add([index], 1.0, "REPLACE")
            else:
                groups["Head"].add([index], 1.0, "REPLACE")
            continue
        arm_dist = min(seg_dist(point, "UpperArm." + side), seg_dist(point, "LowerArm." + side), seg_dist(point, "Hand." + side))
        spine_dist = min(seg_dist(point, "Chest"), seg_dist(point, "Spine"), seg_dist(point, "Hips"))
        # Wide deel sleeves sit well outside the chest. The whole sleeve has to
        # follow the arm, or the upper cloth stays stuck out in the A-pose.
        # The back of that sleeve sits behind the forearm. A quiver or bow is
        # farther from the arm bones than the sleeve cloth, and stays on the chest.
        sleeve = height * 0.34
        behind_prop = (
            hold_prop
            and y > back_limit[side] + height * 0.02
            and arm_dist > height * 0.09
        )
        on_arm = (
            abs(x) > chest * 0.42
            and arm_dist < sleeve
            and (arm_dist + height * 0.02 < spine_dist or abs(x) > chest * 0.78)
            and (z0 + height * 0.28) < z < (z0 + height * 0.84)
            and y < height * 0.36
            and y > -height * 0.34
            and not behind_prop
        )
        if on_arm:
            arm_n += 1
            names = ["UpperArm." + side, "LowerArm." + side, "Hand." + side]
            ranked = sorted((seg_dist(point, name), name) for name in names)
            # Full weight on the sleeve. A partial chest weight left the back of
            # the wrestler, khuushuur, and archer sleeves stuck in the A-pose
            # while horse_trainer, whose sleeves were fully weighted, dropped.
            shoulder = heads["UpperArm." + side]
            near_shoulder = float(np.linalg.norm(point - shoulder)) < height * 0.055 and abs(x) < chest * 0.92
            arm_w = 0.62 if near_shoulder else 1.0
            groups[ranked[0][1]].add([index], arm_w, "REPLACE")
            if ranked[1][0] < sleeve * 0.55:
                groups[ranked[1][1]].add([index], arm_w * 0.28, "REPLACE")
            if arm_w < 0.999:
                groups["Chest"].add([index], 1.0 - arm_w, "REPLACE")
        elif z > z0 + height * 0.68:
            groups["Chest"].add([index], 0.65, "REPLACE")
            groups["Neck"].add([index], 0.35, "REPLACE")
        elif z > z0 + height * 0.50:
            groups["Spine"].add([index], 0.5, "REPLACE")
            groups["Chest"].add([index], 0.5, "REPLACE")
        else:
            # Legs stay put during the hang bake. The temporary rig has no leg bones.
            groups["Hips"].add([index], 1.0, "REPLACE")
    print("ARMN", arm_n)


def _relax_hang(arm, side, target):
    """Swing the A-pose arm straight down beside the hip.

    A single Euler axis pitches the hand forward in front of the belly. From
    the front that still reads as arms stuck out. The hang is the shortest
    swing that drops the hand beside the hip, in the frontal plane.
    """
    upper = "UpperArm." + side
    hand = "Hand." + side
    sign = 1.0 if side == "L" else -1.0
    reset_pose(arm)
    shoulder = bone_head(arm, upper)
    tip = bone_tail(arm, hand)
    current = (tip - shoulder).normalized()
    desired = (target - shoulder).normalized()
    swing = current.rotation_difference(desired)
    pose = arm.pose.bones[upper]
    basis = (arm.matrix_world @ pose.bone.matrix_local).to_quaternion()
    local = basis.inverted() @ swing @ basis
    pose.rotation_mode = "QUATERNION"
    pose.rotation_quaternion = local
    landed = bone_tail(arm, hand)
    reset_pose(arm)
    if landed.x * sign < 0.08 or landed.z > target.z + height_slack(target):
        raise RuntimeError("hang missed %s at %s" % (side, tuple(round(v, 3) for v in landed)))
    if landed.y < target.y - 0.16:
        raise RuntimeError("hang swung %s forward to %s" % (side, tuple(round(v, 3) for v in landed)))
    print("HANG", side, "hand", tuple(round(v, 3) for v in landed), "target", tuple(round(v, 3) for v in target))
    return local


def height_slack(target):
    return max(0.22, abs(target.z) * 0.35)


def _back_prop_mask(obj):
    """Verts of a one-sided back prop, such as the archer's quiver and bow.

    A deel back is deep on both sides. A quiver is deep on one shoulder only.
    Those verts must stay put when the sleeve swings down, or the bow folds
    onto the shoulder and then walks with the arm.
    """
    coords = mesh_coords(obj)
    z0 = float(coords[:, 2].min())
    height = float(coords[:, 2].max() - z0)
    torso = coords[
        (np.abs(coords[:, 0]) < height * 0.12)
        & (coords[:, 2] > z0 + height * 0.55)
        & (coords[:, 2] < z0 + height * 0.75)
    ]
    mask = np.zeros(len(coords), dtype=bool)
    if len(torso) < 20:
        return mask
    torso_back = float(np.quantile(torso[:, 1], 0.90))
    cut = torso_back * 0.82
    counts = {}
    for side in (1.0, -1.0):
        counts[side] = int(
            (
                (coords[:, 0] * side > height * 0.08)
                & (coords[:, 1] > cut)
                & (coords[:, 2] > z0 + height * 0.58)
                & (coords[:, 2] < z0 + height * 0.92)
            ).sum()
        )
    heavy = 1.0 if counts[1.0] >= counts[-1.0] else -1.0
    light = -heavy
    print("PROP SIDE", "L" if heavy > 0 else "R", counts[heavy], "vs", counts[light], "cut", round(cut, 3))
    if counts[heavy] < 180 or counts[heavy] < max(counts[light], 1) * 5:
        return mask
    adj = [[] for _ in range(len(coords))]
    for edge in obj.data.edges:
        a, b = int(edge.vertices[0]), int(edge.vertices[1])
        adj[a].append(b)
        adj[b].append(a)
    grow_y = torso_back * 0.55
    seeds = np.where(
        (coords[:, 0] * heavy > height * 0.04)
        & (coords[:, 1] > cut)
        & (coords[:, 2] > z0 + height * 0.55)
        & (coords[:, 2] < z0 + height * 0.94)
    )[0]
    stack = [int(i) for i in seeds]
    for i in stack:
        mask[i] = True
    while stack:
        i = stack.pop()
        for j in adj[i]:
            if mask[j]:
                continue
            point = coords[j]
            if point[1] < grow_y or point[2] < z0 + height * 0.48 or point[2] > z0 + height * 0.96:
                continue
            if point[0] * heavy < -height * 0.04:
                continue
            mask[j] = True
            stack.append(j)
    # The flood can walk onto the sleeve behind the shoulder. Those sleeve
    # verts still have to swing down, or that arm keeps an A-pose wing.
    # The quiver itself sits farther back than the sleeve cut.
    chest = _shell_radius(coords, 0.70)
    for side in (1.0, -1.0):
        shoulder, _elbow, hand = _relax_arm_frame(coords, side, height, z0, chest)
        radius, dist, along, axis_len = _sleeve_radius(coords, shoulder, hand, side, chest, height)
        sleeve = (
            mask
            & (coords[:, 1] < cut)
            & (coords[:, 0] * side > chest * 0.42)
            & (dist < radius * 1.08)
            & (along > -radius * 0.25)
            & (along < axis_len + radius * 0.40)
        )
        mask[sleeve] = False
        # The flood also freezes the sleeve behind the shoulder, where the
        # cloth sits farther back than the cut. That wing is still the arm:
        # it lies inside the sleeve tube and below the quiver. Leave it free
        # so the hang can drop it. The bow itself stays farther from the arm.
        wing = (
            mask
            & (dist < radius * 0.92)
            & (along > -radius * 0.15)
            & (along < axis_len * 0.55)
            & (coords[:, 2] < shoulder[2] + height * 0.06)
            & (coords[:, 0] * side > chest * 0.42)
        )
        mask[wing] = False
    print("PROP VERTS", int(mask.sum()))
    return mask


def _sleeve_radius(coords, shoulder, hand, side, chest, height):
    axis = hand - shoulder
    axis_len = max(float(np.linalg.norm(axis)), 1e-6)
    direction = axis / axis_len
    rel = coords - shoulder
    along = rel @ direction
    closest = shoulder + along[:, None] * direction
    dist = np.linalg.norm(coords - closest, axis=1)
    near = (
        (coords[:, 0] * side > chest * 0.55)
        & (along > axis_len * 0.12)
        & (along < axis_len * 0.92)
        & (dist < height * 0.20)
    )
    if int(near.sum()) < 30:
        return height * 0.12, dist, along, axis_len
    radius = float(np.quantile(dist[near], 0.94))
    radius = min(max(radius * 1.18, height * 0.09), height * 0.20)
    return radius, dist, along, axis_len


def _hang_sleeves(obj):
    """Rotate each A-pose sleeve down beside the hip.

    An armature hang can drop the hand while the wide deel sleeve stays
    weighted to the chest. Horse trainer looked fixed only because those
    sleeves are narrow enough to follow the arm. This pass moves the sleeve
    cloth itself, and leaves the collar, hat, quiver, and bow in place.
    """
    coords = mesh_coords(obj)
    z0 = float(coords[:, 2].min())
    height = float(coords[:, 2].max() - z0)
    chest = _shell_radius(coords, 0.70)
    hip = _shell_radius(coords, 0.38)
    back = {
        1.0: _sleeve_back_limit(coords, 1.0, height, z0, chest),
        -1.0: _sleeve_back_limit(coords, -1.0, height, z0, chest),
    }
    new = coords.copy()
    claimed = np.zeros(len(coords), dtype=np.float64)
    prop = _back_prop_mask(obj)
    for side in (1.0, -1.0):
        shoulder, _elbow, hand = _relax_arm_frame(coords, side, height, z0, chest)
        radius, dist, along, axis_len = _sleeve_radius(coords, shoulder, hand, side, chest, height)
        target = np.array([side * (max(hip, chest * 0.92) + height * 0.025), -0.02, z0 + height * 0.42])
        current = Vector((hand - shoulder).tolist()).normalized()
        desired = Vector((target - shoulder).tolist()).normalized()
        swing = current.rotation_difference(desired)
        print(
            "RIGID",
            "L" if side > 0 else "R",
            "radius",
            round(radius, 3),
            "hand",
            tuple(round(float(v), 3) for v in hand),
            "angle",
            round(math.degrees(current.angle(desired)), 1),
        )
        moved = 0
        for i, point in enumerate(coords):
            lateral = point[0] * side
            if prop[i]:
                continue
            if lateral < chest * 0.42:
                continue
            if point[2] > z0 + height * 0.84:
                continue
            if point[2] < z0 + height * 0.30:
                continue
            # Collar, hat, quiver, and bow sit above the shoulder or behind it.
            if point[2] > shoulder[2] + height * 0.02 and lateral < abs(float(hand[0])) * 0.72:
                continue
            if point[1] > back[side] + height * 0.01 and point[2] > shoulder[2] - height * 0.03 and dist[i] > radius * 0.55:
                continue
            if dist[i] > radius * 1.08 or along[i] < -radius * 0.25 or along[i] > axis_len + radius * 0.40:
                continue
            spine_dist = math.hypot(float(point[0]), float(point[1]) * 0.65)
            if lateral < chest * 0.92 and dist[i] > spine_dist * 0.78:
                continue
            outward = (lateral - chest * 0.48) / max(height * 0.05, 1e-4)
            along_w = (along[i] + radius * 0.20) / max(radius * 0.45, 1e-4)
            weight = max(0.0, min(1.0, outward)) * max(0.0, min(1.0, along_w))
            if lateral > chest * 0.78 and dist[i] < radius * 0.95:
                weight = 1.0
            if weight < 0.06 or weight < claimed[i]:
                continue
            rel = Vector((point - shoulder).tolist())
            spun = swing @ rel
            rotated = shoulder + np.array([spun.x, spun.y, spun.z])
            placed = point * (1.0 - weight) + rotated * weight
            if placed[0] * side < chest * 0.50:
                placed[0] = side * chest * 0.72
            new[i] = placed
            claimed[i] = weight
            moved += 1
        print("  moved", moved)
        if moved < 80:
            raise RuntimeError("sleeve hang moved too few verts on side %s" % side)
    set_coords(obj, new)


def relax_arms_mesh(obj):
    """Bake every A-pose arm down beside the hips before the gameplay rig is built.

    The armature hang dropped the hands and still left the wide sleeves stuck
    out, which is why every character except horse trainer kept the A-pose.
    This pass rotates the sleeve cloth itself so idle starts with the arms
    hanging. A failure raises instead of exporting the sculpt A-pose.
    """
    coords = mesh_coords(obj)
    z0 = float(coords[:, 2].min())
    height = float(coords[:, 2].max() - z0)
    chest = _shell_radius(coords, 0.70)
    hip = _shell_radius(coords, 0.38)
    reach = _arm_band_reach(coords, z0, height)
    forward_reach = _forward_arm_reach(coords, z0, height, chest)
    print("SHELL chest", round(chest, 3), "hip", round(hip, 3), "reach", round(reach, 3), "forward", round(forward_reach, 3))
    # A forward hang can sit inside the torso width and still point straight
    # ahead. Only skip when the hands are already beside the hips.
    if reach < max(chest, hip) + height * 0.10 and forward_reach < height * 0.14:
        print("ARMS already down")
        return
    prop_before = _back_prop_mask(obj)
    _hang_sleeves(obj)
    posed = mesh_coords(obj)
    reach = _arm_band_reach(posed, z0, height)
    limit = max(chest, hip) + height * 0.12
    print("REACH after", round(reach, 3), "limit", round(limit, 3))
    for side in (1.0, -1.0):
        drop = shoulder_drop(posed, side, z0, height, chest)
        print("ARM", "L" if side > 0 else "R", "now", round(drop, 1), "deg")
        if drop > 24.0:
            raise RuntimeError("arm still raised %.1f deg on side %s" % (drop, side))
    # Wide deel sleeves still sit outside the hip after the arm hangs. An
    # A-pose reach is far past that, around the old outstretched hand.
    hang_limit = max(chest, hip) + height * 0.12
    if reach > hang_limit:
        raise RuntimeError("arms still stick out: reach %.3f > %.3f" % (reach, hang_limit))
    # The old reach check looked only at the front midline, so a sleeve that
    # stayed out at the shoulder still passed. Measure the shoulder band too.
    shoulder_band = (
        (posed[:, 2] > z0 + height * 0.56)
        & (posed[:, 2] < z0 + height * 0.76)
        & (posed[:, 1] < height * 0.16)
        & (posed[:, 1] > -height * 0.22)
    )
    shoulder_reach = float(np.max(np.abs(posed[shoulder_band, 0]))) if shoulder_band.any() else 0.0
    shoulder_limit = chest + height * 0.12
    print("SHOULDER after", round(shoulder_reach, 3), "limit", round(shoulder_limit, 3))
    if shoulder_reach > shoulder_limit:
        raise RuntimeError("sleeve still stuck out at the shoulder: %.3f > %.3f" % (shoulder_reach, shoulder_limit))
    # A hand in the old A-pose sits near half height and far out in front.
    # A quiver that swung forward ends up beside the head. Either one fails.
    # Only a hand that is both far out and well in front of the belly is the
    # old forward hang. A wide sleeve beside the shoulder is not that.
    forward = (
        (posed[:, 1] < -height * 0.16)
        & (posed[:, 2] > z0 + height * 0.42)
        & (posed[:, 2] < z0 + height * 0.80)
        & (np.abs(posed[:, 0]) > chest + height * 0.10)
    )
    if forward.any():
        stuck = posed[forward]
        far = stuck[int(np.argmax(np.abs(stuck[:, 0])))]
        raise RuntimeError("arm still forward at %s" % (tuple(round(float(v), 3) for v in far),))
    forward_reach = _forward_arm_reach(posed, z0, height, chest)
    print("FORWARD after", round(forward_reach, 3))
    if forward_reach > height * 0.14:
        raise RuntimeError("arms still reach forward %.3f" % forward_reach)
    beside_head = (
        (posed[:, 1] < height * 0.04)
        & (posed[:, 2] > z0 + height * 0.70)
        & (posed[:, 2] < z0 + height * 0.84)
        & (np.abs(posed[:, 0]) > chest + height * 0.08)
    )
    if int(beside_head.sum()) > 12:
        raise RuntimeError("something still sticks up beside the head")
    if prop_before.any():
        shift = float(np.linalg.norm(posed[prop_before].mean(axis=0) - coords[prop_before].mean(axis=0)))
        print("PROP SHIFT", round(shift, 4))
        if shift > height * 0.02:
            raise RuntimeError("back prop moved %.3f while the arms hung" % shift)


def shoulder_drop(coords, side, z0, height, chest):
    # Look beside the hip. A quiver, bow, or hat brim sits higher and farther
    # back, and must not be mistaken for a hand that is still raised.
    # Prefer the lowest outer point, so a sleeve that stayed flared cannot
    # score as a hanging hand.
    band = (
        (coords[:, 0] * side > chest * 0.40)
        & (coords[:, 2] > z0 + height * 0.28)
        & (coords[:, 2] < z0 + height * 0.52)
        & (coords[:, 1] < height * 0.08)
        & (coords[:, 1] > -height * 0.28)
    )
    if int(band.sum()) < 15:
        return 90.0
    pts = coords[band]
    score = pts[:, 0] * side - (pts[:, 2] - z0) * 0.35 - np.abs(pts[:, 1]) * 0.25
    hand = pts[int(np.argmax(score))]
    print("DROP hand", "L" if side > 0 else "R", tuple(round(float(v), 3) for v in hand))
    shoulder_z = z0 + height * 0.72
    vector = hand - np.array([side * chest, 0.0, shoulder_z])
    length = float(np.linalg.norm(vector))
    if length < 1e-4:
        return 90.0
    down = np.array([0.0, 0.0, -1.0])
    return math.degrees(math.acos(float(np.clip(np.dot(vector / length, down), -1.0, 1.0))))


def source_albedo(obj):
    for mat in obj.data.materials:
        if not mat or not mat.use_nodes:
            continue
        for node in mat.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image:
                return node.image
    raise RuntimeError("character has no albedo image")


def image_rgb(image):
    width, height = image.size
    pixels = np.array(image.pixels[:], dtype=np.float32).reshape(height, width, image.channels)
    return np.flipud(pixels[:, :, :3]).copy(), width, height


def save_rgb(path, rgb, non_color=False):
    height, width = rgb.shape[:2]
    image = bpy.data.images.new(os.path.basename(path), width, height, alpha=False)
    if non_color:
        image.colorspace_settings.name = "Non-Color"
    rgba = np.ones((height, width, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(np.flipud(rgb), 0.0, 1.0)
    image.pixels = rgba.reshape(-1)
    image.filepath_raw = path
    image.file_format = "PNG"
    image.save()
    return image


def upsample(field, size):
    if field.shape[0] == size:
        return field
    ys = np.linspace(0, field.shape[0] - 1, size)
    xs = np.linspace(0, field.shape[1] - 1, size)
    y0 = np.floor(ys).astype(np.int32)
    x0 = np.floor(xs).astype(np.int32)
    y1 = np.clip(y0 + 1, 0, field.shape[0] - 1)
    x1 = np.clip(x0 + 1, 0, field.shape[1] - 1)
    ty = (ys - y0).astype(np.float32)[:, None]
    tx = (xs - x0).astype(np.float32)[None, :]
    top = field[y0][:, x0] * (1.0 - tx) + field[y0][:, x1] * tx
    bot = field[y1][:, x0] * (1.0 - tx) + field[y1][:, x1] * tx
    return top * (1.0 - ty) + bot * ty


def raster_fields(obj, size):
    """Rasterize front/back and height into UV space. 1024 is enough for the shadow mask."""
    mask_size = 1024 if size > 1024 else size
    mesh = obj.data
    mesh.calc_loop_triangles()
    uv_flat = np.empty(len(mesh.uv_layers.active.data) * 2, dtype=np.float32)
    mesh.uv_layers.active.data.foreach_get("uv", uv_flat)
    uvs = uv_flat.reshape(-1, 2)
    coords = mesh_coords(obj).astype(np.float32)
    ymin, ymax = float(coords[:, 1].min()), float(coords[:, 1].max())
    zmin, zmax = float(coords[:, 2].min()), float(coords[:, 2].max())
    yspan = max(ymax - ymin, 1e-5)
    zspan = max(zmax - zmin, 1e-5)
    back = np.zeros((mask_size, mask_size), dtype=np.float32)
    height = np.zeros((mask_size, mask_size), dtype=np.float32)
    valid = np.zeros((mask_size, mask_size), dtype=bool)
    for tri in mesh.loop_triangles:
        pts = []
        bvals = []
        hvals = []
        for loop, vert in zip(tri.loops, tri.vertices):
            uv = uvs[loop]
            pts.append((uv[0] * (mask_size - 1), (1.0 - uv[1]) * (mask_size - 1)))
            bvals.append((coords[vert, 1] - ymin) / yspan)
            hvals.append((coords[vert, 2] - zmin) / zspan)
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        minx = max(0, int(math.floor(min(xs))))
        maxx = min(mask_size - 1, int(math.ceil(max(xs))))
        miny = max(0, int(math.floor(min(ys))))
        maxy = min(mask_size - 1, int(math.ceil(max(ys))))
        if maxx < minx or maxy < miny:
            continue
        x0, y0 = pts[0]
        x1, y1 = pts[1]
        x2, y2 = pts[2]
        denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(denom) < 1e-8:
            continue
        grid_y, grid_x = np.mgrid[miny:maxy + 1, minx:maxx + 1]
        w0 = ((y1 - y2) * (grid_x - x2) + (x2 - x1) * (grid_y - y2)) / denom
        w1 = ((y2 - y0) * (grid_x - x2) + (x0 - x2) * (grid_y - y2)) / denom
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
        if not inside.any():
            continue
        valid[grid_y[inside], grid_x[inside]] = True
        back[grid_y[inside], grid_x[inside]] = w0[inside] * bvals[0] + w1[inside] * bvals[1] + w2[inside] * bvals[2]
        height[grid_y[inside], grid_x[inside]] = w0[inside] * hvals[0] + w1[inside] * hvals[1] + w2[inside] * hvals[2]
    if mask_size != size:
        back = upsample(back, size)
        height = upsample(height, size)
        valid = upsample(valid.astype(np.float32), size) > 0.2
    return back, height, valid


def srgb_to_linear(channel):
    return np.where(channel <= 0.04045, channel / 12.92, ((channel + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(channel):
    channel = np.clip(channel, 0.0, 1.0)
    return np.where(channel <= 0.0031308, channel * 12.92, 1.055 * np.power(channel, 1.0 / 2.4) - 0.055)


def rgb_to_lab(rgb):
    linear = srgb_to_linear(np.clip(rgb, 0.0, 1.0))
    red, green, blue = linear[:, :, 0], linear[:, :, 1], linear[:, :, 2]
    x = red * 0.4124564 + green * 0.3575761 + blue * 0.1804375
    y = red * 0.2126729 + green * 0.7151522 + blue * 0.0721750
    z = red * 0.0193339 + green * 0.1191920 + blue * 0.9503041
    x, y, z = x / 0.95047, y, z / 1.08883

    def f(t):
        return np.where(t > 0.008856, np.cbrt(t), 7.787 * t + 16.0 / 116.0)

    fx, fy, fz = f(x), f(y), f(z)
    return np.stack((116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz)), axis=2)


def lab_to_rgb(lab):
    fy = (lab[:, :, 0] + 16.0) / 116.0
    fx = fy + lab[:, :, 1] / 500.0
    fz = fy - lab[:, :, 2] / 200.0

    def inv(t):
        cubed = t ** 3
        return np.where(cubed > 0.008856, cubed, (t - 16.0 / 116.0) / 7.787)

    x = inv(fx) * 0.95047
    y = inv(fy)
    z = inv(fz) * 1.08883
    red = x * 3.2404542 + y * -1.5371385 + z * -0.4985314
    green = x * -0.9692660 + y * 1.8760108 + z * 0.0415560
    blue = x * 0.0556434 + y * -0.2040259 + z * 1.0572252
    return linear_to_srgb(np.stack((red, green, blue), axis=2))


def box_blur(channel, radius):
    if radius <= 0:
        return channel
    pad = np.pad(channel, radius, mode="edge")
    integral = np.pad(pad, ((1, 0), (1, 0)), mode="constant").cumsum(0).cumsum(1)
    window = radius * 2 + 1
    total = (
        integral[window:, window:]
        - integral[:-window, window:]
        - integral[window:, :-window]
        + integral[:-window, :-window]
    )
    return total / float(window * window)


def dilate_mask(mask, radius=2):
    out = mask.copy()
    height, width = mask.shape
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            if dx == 0 and dy == 0:
                continue
            shifted = np.zeros_like(mask)
            ys = slice(max(0, dy), height + min(0, dy))
            xs = slice(max(0, dx), width + min(0, dx))
            yd = slice(max(0, -dy), height - max(0, dy))
            xd = slice(max(0, -dx), width - max(0, dx))
            shifted[yd, xd] = mask[ys, xs]
            out |= shifted
    return out


def median_color(rgb, mask):
    if int(mask.sum()) < 32:
        return np.array([0.35, 0.24, 0.16], dtype=np.float32)
    sample = rgb[mask]
    if sample.shape[0] > 8000:
        sample = sample[:: sample.shape[0] // 8000]
    return np.median(sample, axis=0).astype(np.float32)


def readable(color, min_lum):
    color = np.asarray(color, dtype=np.float32).copy()
    lum = float(color[0] * 0.2126 + color[1] * 0.7152 + color[2] * 0.0722)
    if lum < min_lum:
        color *= min_lum / max(lum, 1e-4)
    return np.clip(color, 0.0, 0.92)


def delight(rgb, back, height, valid):
    """Lift the baked shadow on the sides and back toward the lit front color, keeping weave."""
    red, green, blue = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    sat_max = np.maximum(np.maximum(red, green), blue)
    sat_min = np.minimum(np.minimum(red, green), blue)
    sat = np.where(sat_max > 1e-4, (sat_max - sat_min) / np.maximum(sat_max, 1e-4), 0.0)
    skin_color = valid & (red > 0.28) & (red > green * 1.12) & (blue > 0.16) & (blue > green * 0.55) & (sat > 0.12) & (sat < 0.58)
    front = valid & (back < 0.36)
    cloth_front = front & ~skin_color & (height > 0.16) & (height < 0.78)
    skin_front = front & skin_color
    hat_front = front & (height >= 0.78) & ~skin_color
    boot_front = front & (height <= 0.16)
    cloth_ref = readable(median_color(rgb, cloth_front), 0.24)
    skin_ref = readable(median_color(rgb, skin_front), 0.28)
    hat_ref = readable(median_color(rgb, hat_front), 0.16)
    boot_ref = readable(median_color(rgb, boot_front), 0.08)
    # Baked specular dots on the dark side become pale holes if we keep them.
    lum0 = rgb.mean(axis=2)
    local = box_blur(lum0, 5)
    spike = valid & (back > 0.4) & (lum0 > local + 0.12)
    if spike.any():
        blurred = np.stack([box_blur(rgb[:, :, c], 3) for c in range(3)], axis=2)
        rgb = rgb.copy()
        rgb[spike] = blurred[spike]
    detail = rgb - np.stack([box_blur(rgb[:, :, c], 2) for c in range(3)], axis=2)
    detail = np.clip(detail, -0.08, 0.08)
    strength = np.clip((back - 0.30) / 0.42, 0.0, 1.0).astype(np.float32)
    # Dark side texels that the directional bake crushed, even if they sit near the front edge.
    lum = rgb.mean(axis=2)
    front_lum = float(np.median(lum[cloth_front])) if cloth_front.any() else 0.35
    crushed = valid & (lum + 1e-4 < front_lum * 0.62) & (back > 0.22)
    strength = np.maximum(strength, np.where(crushed, 0.72, 0.0).astype(np.float32))
    strength = np.where(valid, strength, 0.0).astype(np.float32)

    target = np.broadcast_to(cloth_ref, rgb.shape).copy()
    hat = valid & (height >= 0.80)
    boots = valid & (height <= 0.15)
    skin = skin_color & (height > 0.28)
    target[hat] = hat_ref
    target[boots] = boot_ref
    target[skin] = skin_ref
    lifted = rgb * (1.0 - strength[:, :, None]) + target * strength[:, :, None]
    # Put the embroidery, weave, and stitching back on top of the lifted base.
    lifted = lifted + detail * (0.55 + 0.45 * (1.0 - strength[:, :, None]))
    lifted = np.clip(lifted, 0.0, 1.0)
    # A very small warm lift on skin so faces read alive without changing the cloth.
    skin_zone = dilate_mask(skin_front, 1) | (skin & (strength > 0.2))
    lifted[skin_zone, 0] = np.clip(lifted[skin_zone, 0] * 1.05, 0.0, 1.0)
    lifted[skin_zone, 1] = np.clip(lifted[skin_zone, 1] * 1.015, 0.0, 1.0)
    before = float(np.median(lum[valid & (back > 0.62)])) if (valid & (back > 0.62)).any() else 0.0
    after_lum = lifted.mean(axis=2)
    after = float(np.median(after_lum[valid & (back > 0.62)])) if (valid & (back > 0.62)).any() else 0.0
    print("DELIGHT front", round(front_lum, 3), "back", round(before, 3), "->", round(after, 3), "cloth", [round(float(v), 3) for v in cloth_ref])
    return lifted


def enhance(rgb, valid, height, back):
    out = rgb.copy()
    for channel in range(3):
        blur = box_blur(out[:, :, channel], 1)
        out[:, :, channel] = out[:, :, channel] + (out[:, :, channel] - blur) * 0.32
    lum = out.mean(axis=2)
    local = lum - box_blur(lum, 3)
    face = valid & (height > 0.74) & (height < 0.94) & (back < 0.5)
    belt = valid & (height > 0.36) & (height < 0.52)
    boots = valid & (height < 0.18)
    hat = valid & (height > 0.86)
    ornament = valid & (height > 0.7) & (back < 0.55)
    amount = np.full(lum.shape, 0.10, dtype=np.float32)
    amount[face | belt | boots | hat | ornament] = 0.24
    amount[face] = 0.32
    for channel in range(3):
        out[:, :, channel] = out[:, :, channel] + local * amount
    out = np.clip(out, 0.0, 1.0)
    keep = dilate_mask(valid, 2)
    out[~keep] = rgb[~keep]
    return out


def luminance(rgb):
    return rgb[:, :, 0] * 0.2126 + rgb[:, :, 1] * 0.7152 + rgb[:, :, 2] * 0.0722


def normal_map(rgb, valid):
    lum = luminance(rgb)
    height = lum - box_blur(lum, 2)
    dx = np.zeros_like(height)
    dy = np.zeros_like(height)
    dx[:, 1:-1] = height[:, 2:] - height[:, :-2]
    dy[1:-1, :] = height[2:, :] - height[:-2, :]
    strength = 2.1
    nx = -dx * strength
    ny = dy * strength
    nz = np.ones_like(height)
    norm = np.sqrt(nx * nx + ny * ny + nz * nz)
    normal = np.stack((nx / norm, ny / norm, nz / norm), axis=2)
    encoded = normal * 0.5 + 0.5
    encoded[~dilate_mask(valid, 1)] = (0.5, 0.5, 1.0)
    return encoded


def material_maps(rgb, valid, height, back):
    red, green, blue = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    peak = np.maximum(np.maximum(red, green), blue)
    floor = np.minimum(np.minimum(red, green), blue)
    sat = np.where(peak > 1e-4, (peak - floor) / np.maximum(peak, 1e-4), 0.0)
    lum = luminance(rgb)
    rough = np.full(lum.shape, 0.84, dtype=np.float32)
    metal = np.zeros(lum.shape, dtype=np.float32)

    skin = valid & (red > 0.30) & (red > green * 1.12) & (blue > 0.16) & (blue > green * 0.55) & (sat > 0.14) & (sat < 0.55) & (lum > 0.24) & (lum < 0.86)
    gold = valid & (red > 0.46) & (green > red * 0.74) & (blue < green * 0.42) & (sat > 0.40) & (lum > 0.38)
    silver = valid & (sat < 0.12) & (lum > 0.62) & (lum < 0.90) & ~skin
    boots = valid & (height < 0.17) & (lum < 0.42) & ~skin
    belt = valid & (height > 0.36) & (height < 0.52) & (lum < 0.38) & (sat < 0.5) & ~gold
    sash = valid & (sat > 0.42) & (lum > 0.20) & (lum < 0.75) & ~skin & ~gold
    eyes = valid & (height > 0.78) & (height < 0.91) & (back < 0.42) & (sat < 0.28) & ((lum > 0.70) | (lum < 0.16))

    rough[skin] = 0.74
    rough[boots] = 0.42
    rough[belt] = 0.44
    rough[sash] = 0.50
    rough[gold] = 0.32
    rough[silver] = 0.30
    rough[eyes] = 0.16
    metal[gold] = 0.68
    metal[silver] = 0.58
    metal[eyes] = 0.0
    weave = (box_blur(lum, 1) - lum) * 0.07
    rough = np.clip(rough + weave, 0.14, 0.94)
    rough[~valid] = 0.84
    metal[~valid] = 0.0
    packed = np.zeros(rgb.shape, dtype=np.float32)
    packed[:, :, 1] = rough
    packed[:, :, 2] = metal
    print("PBR metal", round(float((metal > 0.2).mean()), 4), "skin", round(float(skin.mean()), 4), "gold", round(float(gold.mean()), 4))
    return packed


def assign_pbr(obj, albedo_path, normal_path, orm_path):
    albedo = bpy.data.images.load(albedo_path)
    normal = bpy.data.images.load(normal_path)
    orm = bpy.data.images.load(orm_path)
    albedo.colorspace_settings.name = "sRGB"
    normal.colorspace_settings.name = "Non-Color"
    orm.colorspace_settings.name = "Non-Color"
    mat = bpy.data.materials.new("CharacterPBR")
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    bsdf = tree.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Specular IOR Level"].default_value = 0.18
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = albedo
    ntex = tree.nodes.new("ShaderNodeTexImage")
    ntex.image = normal
    nmap = tree.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 0.34
    otex = tree.nodes.new("ShaderNodeTexImage")
    otex.image = orm
    sep = tree.nodes.new("ShaderNodeSeparateColor")
    tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    tree.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
    tree.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    tree.links.new(otex.outputs["Color"], sep.inputs["Color"])
    tree.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    tree.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    tree.links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def bounds(obj):
    coords = mesh_coords(obj)
    return (
        float(coords[:, 0].min()), float(coords[:, 0].max()),
        float(coords[:, 1].min()), float(coords[:, 1].max()),
        float(coords[:, 2].min()), float(coords[:, 2].max()),
    )


def make_armature(obj):
    xmin, xmax, ymin, ymax, zmin, zmax = bounds(obj)
    height = zmax - zmin
    width = xmax - xmin
    coords = mesh_coords(obj)

    def arm_points(side):
        # After the hang bake the hand sits beside the hip, so look down the
        # hanging sleeve instead of searching the old A-pose height.
        arm = coords[(coords[:, 0] * side > width * 0.08) & (coords[:, 2] > height * 0.24) & (coords[:, 2] < height * 0.80)]
        if len(arm) < 10:
            arm = coords[coords[:, 0] * side > 0.0]
        lower = arm[arm[:, 2] < height * 0.58]
        pool = lower if len(lower) > 12 else arm
        hand = pool[int(np.argmax(pool[:, 0] * side - pool[:, 2] * 0.04))]
        shoulder_z = height * 0.72
        upper = arm[np.abs(arm[:, 2] - shoulder_z) < height * 0.06]
        if len(upper) < 8:
            upper = arm[arm[:, 2] > height * 0.62]
        if len(upper) < 4:
            upper = arm
        shoulder_x = float(np.quantile(np.abs(upper[:, 0]), 0.80))
        shoulder = np.array([side * shoulder_x, float(np.median(upper[:, 1])), shoulder_z])
        elbow = shoulder * 0.45 + hand * 0.55
        return Vector(shoulder), Vector(elbow), Vector(hand)

    data = bpy.data.armatures.new("Armature")
    arm = bpy.data.objects.new("Armature", data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    bones = data.edit_bones

    def bone(name, head, tail, parent=None):
        item = bones.new(name)
        item.head = Vector(head)
        item.tail = Vector(tail)
        item.use_deform = True
        if parent:
            item.parent = bones[parent]
        return item

    bone("Root", (0, 0, 0), (0, 0, height * 0.08))
    bone("Hips", (0, 0, height * 0.46), (0, 0, height * 0.54), "Root")
    bone("Spine", (0, 0, height * 0.54), (0, 0, height * 0.62), "Hips")
    bone("Chest", (0, 0, height * 0.62), (0, 0, height * 0.72), "Spine")
    bone("Neck", (0, 0, height * 0.74), (0, 0, height * 0.80), "Chest")
    bone("Head", (0, 0, height * 0.80), (0, 0, height * 0.96), "Neck")
    for side, sign in (("L", 1.0), ("R", -1.0)):
        shoulder, elbow, hand = arm_points(sign)
        bone("Shoulder." + side, (sign * width * 0.05, 0, height * 0.70), tuple(shoulder), "Chest")
        bone("UpperArm." + side, tuple(shoulder), tuple(elbow), "Shoulder." + side)
        bone("LowerArm." + side, tuple(elbow), tuple(hand), "UpperArm." + side)
        tip = hand + Vector((sign * 0.05, -0.02, -height * 0.04))
        bone("Hand." + side, tuple(hand), tuple(tip), "LowerArm." + side)
        bone("UpperLeg." + side, (sign * width * 0.09, 0, height * 0.46), (sign * width * 0.09, 0, height * 0.24), "Hips")
        bone("LowerLeg." + side, (sign * width * 0.09, 0, height * 0.24), (sign * width * 0.10, 0.01, height * 0.06), "UpperLeg." + side)
        bone("Foot." + side, (sign * width * 0.10, 0.01, height * 0.06), (sign * width * 0.10, -height * 0.07, height * 0.02), "LowerLeg." + side)
        # Downward arms share the leg convention: local X swings forward and back.
        for part in ("UpperArm.", "LowerArm.", "Hand."):
            bones[part + side].align_roll(Vector((0.0, 1.0, 0.0)))
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def paint_distance(body, arm):
    body.vertex_groups.clear()
    deform = [b for b in arm.data.bones if b.use_deform and b.name != "Root"]
    groups = {b.name: body.vertex_groups.new(name=b.name) for b in deform}
    coords = mesh_coords(body)
    height = float(coords[:, 2].max() - coords[:, 2].min())
    reach = float(np.max(np.abs(coords[:, 0])))
    bins = 32
    radius = np.full(bins, reach * 0.34, dtype=np.float64)
    abs_x = np.abs(coords[:, 0])
    zvals = coords[:, 2]
    for i in range(bins):
        z0 = height * i / bins
        z1 = height * (i + 1) / bins
        band = abs_x[(zvals >= z0) & (zvals < z1) & (abs_x < reach * 0.46)]
        if band.size > 16:
            radius[i] = float(np.quantile(band, 0.92))
    bin_index = np.clip((zvals / max(height, 1e-5) * bins).astype(np.int32), 0, bins - 1)
    # Outer reach catches sleeves; the torso radius keeps wide hips and the belly still.
    # After the hang the sleeve sits beside the hip, so a reach fraction tuned
    # for the old A-pose would leave that cloth on the torso and walk would not
    # swing it. Anything outside the local torso radius stays on the arm.
    heads = {b.name: np.array(b.head_local) for b in deform}
    tails = {b.name: np.array(b.tail_local) for b in deform}

    def bone_dist(point, name):
        head = heads[name]
        span = tails[name] - head
        denom = max(float(span.dot(span)), 1e-6)
        t = max(0.0, min(1.0, float((point - head).dot(span)) / denom))
        return float(np.linalg.norm(point - (head + span * t)))

    # After the hang the hands sit beside the hips. A plain distance weight
    # then paints the skirt onto the hand bones, and walk tears the deel.
    # A sleeve is the cloth wrapped around an arm bone. The skirt is not.
    chest = _shell_radius(coords, 0.70)
    arm_dist = np.full(len(coords), 1e3, dtype=np.float64)
    for index, point in enumerate(coords):
        side = "L" if point[0] >= 0.0 else "R"
        arm_dist[index] = min(
            bone_dist(point, "UpperArm." + side),
            bone_dist(point, "LowerArm." + side),
            bone_dist(point, "Hand." + side),
            bone_dist(point, "Shoulder." + side),
        )
    on_arm_vert = (
        (arm_dist < height * 0.105)
        & (abs_x > chest * 0.38)
        & (zvals > height * 0.30)
        & (zvals < height * 0.84)
    )
    # Quiver, bow, and the back of a wide shoulder stay on the torso. The
    # hanging sleeve is in front of the body, so walk can still swing it.
    back_prop = (coords[:, 1] > height * 0.07) & (zvals > height * 0.58) & (abs_x > radius[bin_index] * 0.85)
    back_prop = back_prop | _back_prop_mask(body)
    on_arm_vert = on_arm_vert & ~back_prop
    boot = zvals < height * 0.16
    # A robe or a wrestler's briefs are solid across the midline. Fitted
    # trousers leave a gap between the legs. Only the solid garment has to
    # stay on the hips, or the walk cycle pulls the left and right halves apart.
    crotch = (np.abs(coords[:, 0]) < height * 0.035) & (zvals > height * 0.30) & (zvals < height * 0.44)
    solid_garment = int(crotch.sum()) > 40
    skirt = (
        solid_garment
        & ~on_arm_vert
        & ~boot
        & (zvals < height * 0.50)
        & (zvals > height * 0.14)
    )
    print("ARMVERTS", int(on_arm_vert.sum()), "of", len(coords), "SKIRT", int(skirt.sum()), "solid", solid_garment, "crotch", int(crotch.sum()))

    def affinity(index, name):
        x, _y, z = coords[index]
        if name.endswith(".L") and x < -0.03:
            return 0.04
        if name.endswith(".R") and x > 0.03:
            return 0.04
        arm_bone = "Arm" in name or name.startswith("Hand") or name.startswith("Shoulder")
        leg_bone = "Leg" in name or name.startswith("Foot")
        on_arm = bool(on_arm_vert[index])
        if arm_bone and on_arm:
            return 4.0
        if arm_bone and not on_arm:
            return 0.001
        if on_arm and not arm_bone:
            return 0.02
        if skirt[index] and leg_bone:
            return 0.02
        if skirt[index] and name == "Hips":
            return 6.0
        if leg_bone and z > height * 0.52:
            return 0.03
        if name in ("Head", "Neck") and z < height * 0.68:
            return 0.05
        return 1.0

    for index, point in enumerate(coords):
        ranked = []
        for bone in deform:
            head = heads[bone.name]
            span = tails[bone.name] - head
            denom = max(float(span.dot(span)), 1e-6)
            t = max(0.0, min(1.0, float((point - head).dot(span)) / denom))
            dist = float(np.linalg.norm(point - (head + span * t)))
            weight = affinity(index, bone.name) / max(dist, 0.025) ** 2
            ranked.append((weight, bone.name))
        ranked.sort(reverse=True)
        chosen = ranked[:4]
        total = sum(weight for weight, _name in chosen) or 1.0
        for weight, name in chosen:
            groups[name].add([index], weight / total, "REPLACE")


def bind(body, arm):
    paint_distance(body, arm)
    mod = body.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    body.parent = arm
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.vertex_group_limit_total(limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    missing = sum(1 for v in body.data.vertices if not v.groups)
    print("WEIGHTS missing", missing, "of", len(body.data.vertices))


def reset_pose(arm):
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = Euler((0, 0, 0))
        pb.location = Vector((0, 0, 0))


def set_rot(arm, name, xyz):
    pb = arm.pose.bones[name]
    pb.rotation_mode = "XYZ"
    pb.rotation_euler = Euler(xyz)


def key_all(arm, frame):
    for pb in arm.pose.bones:
        pb.keyframe_insert("rotation_euler", frame=frame)
        pb.keyframe_insert("location", frame=frame)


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


def bone_tail(arm, name):
    bpy.context.view_layer.update()
    return (arm.matrix_world @ arm.pose.bones[name].tail).copy()


def bone_head(arm, name):
    bpy.context.view_layer.update()
    return (arm.matrix_world @ arm.pose.bones[name].head).copy()


def _euler(axis, degrees):
    rot = [0.0, 0.0, 0.0]
    rot[axis] = math.radians(degrees)
    return rot


def choose_hang(arm, upper, lower):
    """Find the local rotation that hangs this arm beside the thigh."""
    bpy.context.view_layer.objects.active = arm
    if bpy.context.object.mode != "POSE":
        bpy.ops.object.mode_set(mode="POSE")
    reset_pose(arm)
    head = bone_head(arm, upper)
    side = 1.0 if head.x >= 0.0 else -1.0
    target = Vector((side * 0.24, -0.06, 0.50))
    best = None
    for axis in range(3):
        for deg in range(-168, 169, 4):
            reset_pose(arm)
            set_rot(arm, upper, _euler(axis, deg))
            tail = bone_tail(arm, lower)
            if tail.x * side < 0.06 or tail.z > 0.92 or abs(tail.y) > 0.32:
                continue
            score = (tail - target).length + abs(tail.y + 0.04) * 0.25
            if best is None or score < best[0]:
                best = (score, axis, deg, tail.copy())
    if best is None:
        raise RuntimeError("no hang pose for " + upper)
    elbow_best = (best[0], 0, 0)
    for axis in range(3):
        for deg in range(-30, 11, 5):
            reset_pose(arm)
            set_rot(arm, upper, _euler(best[1], best[2]))
            set_rot(arm, lower, _euler(axis, deg))
            tail = bone_tail(arm, lower)
            if tail.x * side < 0.05 or abs(tail.y) > 0.34:
                continue
            score = (tail - target).length + abs(tail.y + 0.04) * 0.25
            if score < elbow_best[0]:
                elbow_best = (score, axis, deg, tail.copy())
    reset_pose(arm)
    upper_rot = _euler(best[1], best[2])
    lower_rot = _euler(elbow_best[1], elbow_best[2]) if len(elbow_best) > 3 else (0.0, 0.0, 0.0)
    print("HANG", upper, "upper", [round(math.degrees(v), 1) for v in upper_rot], "lower", [round(math.degrees(v), 1) for v in lower_rot])
    return upper_rot, lower_rot


def torso_shift(body):
    before = mesh_coords(body)
    deps = bpy.context.evaluated_depsgraph_get()
    evaluated = body.evaluated_get(deps)
    after = np.empty(before.size, dtype=np.float64)
    evaluated.data.vertices.foreach_get("co", after)
    after = after.reshape(-1, 3)
    delta = np.linalg.norm(after - before, axis=1)
    reach = float(np.max(np.abs(before[:, 0])))
    height = float(before[:, 2].max() - before[:, 2].min())
    torso = (np.abs(before[:, 0]) < reach * 0.42) & (before[:, 2] > height * 0.18) & (before[:, 2] < height * 0.82)
    if not torso.any():
        return 0.0
    return float(delta[torso].max())


def apply_arms_down(body, arm, hang):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    reset_pose(arm)
    set_rot(arm, "UpperArm.L", hang["L"][0])
    set_rot(arm, "LowerArm.L", hang["L"][1])
    set_rot(arm, "UpperArm.R", hang["R"][0])
    set_rot(arm, "LowerArm.R", hang["R"][1])
    bpy.context.view_layer.update()
    shift = torso_shift(body)
    print("TORSO SHIFT", round(shift, 4))
    if shift > 0.07:
        print("SKIP HANG torso would tear")
        reset_pose(arm)
        bpy.ops.object.mode_set(mode="OBJECT")
        return False
    for side in ("L", "R"):
        tail = bone_tail(arm, "LowerArm." + side)
        print("HANG hand", side, tuple(round(v, 3) for v in tail))
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    for mod in list(body.modifiers):
        if mod.type == "ARMATURE":
            bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    mod = body.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    body.parent = arm
    reset_pose(arm)
    coords = mesh_coords(body)
    side = coords[int(np.argmax(coords[:, 0]))]
    print("MESH hand", tuple(round(float(v), 3) for v in side))
    return True


def motion_axes(arm, bone, effector):
    """Which local euler axis swings the hand forward (-Y) and which lifts it (+Z)."""
    rest = bone_tail(arm, effector).copy()
    deltas = []
    for axis in range(3):
        reset_pose(arm)
        set_rot(arm, bone, _euler(axis, 22))
        deltas.append(bone_tail(arm, effector) - rest)
    reset_pose(arm)

    def pick(score_fn, avoid=None):
        best = None
        for axis, delta in enumerate(deltas):
            if axis == avoid:
                continue
            for sign in (1.0, -1.0):
                value = score_fn(delta * sign)
                if best is None or value > best[0]:
                    best = (value, axis, sign)
        return (best[1], best[2])

    swing = pick(lambda delta: -delta.y - 0.5 * abs(delta.z) - 0.25 * abs(delta.x))
    lift = pick(lambda delta: delta.z - 0.45 * abs(delta.y) - 0.2 * abs(delta.x))
    if lift[0] == swing[0]:
        lift = pick(lambda delta: delta.z, avoid=swing[0])
    print("AXES", bone, "swing", swing, "lift", lift)
    return {"swing": swing, "lift": lift}


def apply_motion(arm, bone, axes, swing=0.0, lift=0.0):
    rot = [0.0, 0.0, 0.0]
    swing_axis, swing_sign = axes["swing"]
    lift_axis, lift_sign = axes["lift"]
    rot[swing_axis] += swing_sign * swing
    rot[lift_axis] += lift_sign * lift
    set_rot(arm, bone, rot)


def animate(arm):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    axes = {
        "UL": motion_axes(arm, "UpperArm.L", "Hand.L"),
        "UR": motion_axes(arm, "UpperArm.R", "Hand.R"),
        "LL": motion_axes(arm, "LowerArm.L", "Hand.L"),
        "LR": motion_axes(arm, "LowerArm.R", "Hand.R"),
    }

    def idle(frame):
        t = math.sin((frame - 1) / 40.0 * math.tau)
        set_rot(arm, "Chest", (0.02 * t, 0, 0.012 * t))
        set_rot(arm, "Head", (0.02 * t, 0.05 * t, 0))
        apply_motion(arm, "UpperArm.L", axes["UL"], swing=0.05 * t, lift=0.02)
        apply_motion(arm, "UpperArm.R", axes["UR"], swing=-0.05 * t, lift=0.02)
        arm.pose.bones["Hips"].location = Vector((0, 0, 0.008 * t))

    def walk(frame):
        t = math.sin((frame - 1) / 24.0 * math.tau)
        set_rot(arm, "UpperLeg.L", (0.55 * t, 0, 0))
        set_rot(arm, "UpperLeg.R", (-0.55 * t, 0, 0))
        set_rot(arm, "LowerLeg.L", (0.42 * max(0.0, -t), 0, 0))
        set_rot(arm, "LowerLeg.R", (0.42 * max(0.0, t), 0, 0))
        apply_motion(arm, "UpperArm.L", axes["UL"], swing=-0.48 * t, lift=0.04)
        apply_motion(arm, "UpperArm.R", axes["UR"], swing=0.48 * t, lift=0.04)
        apply_motion(arm, "LowerArm.L", axes["LL"], swing=0.18)
        apply_motion(arm, "LowerArm.R", axes["LR"], swing=0.18)
        set_rot(arm, "Chest", (0.04, 0, -0.035 * t))
        arm.pose.bones["Hips"].location = Vector((0, 0, 0.018 * abs(t)))

    def run(frame):
        t = math.sin((frame - 1) / 16.0 * math.tau)
        set_rot(arm, "UpperLeg.L", (0.78 * t, 0, 0))
        set_rot(arm, "UpperLeg.R", (-0.78 * t, 0, 0))
        set_rot(arm, "LowerLeg.L", (0.58 * max(0.0, -t), 0, 0))
        set_rot(arm, "LowerLeg.R", (0.58 * max(0.0, t), 0, 0))
        apply_motion(arm, "UpperArm.L", axes["UL"], swing=-0.72 * t, lift=0.08)
        apply_motion(arm, "UpperArm.R", axes["UR"], swing=0.72 * t, lift=0.08)
        apply_motion(arm, "LowerArm.L", axes["LL"], swing=0.42)
        apply_motion(arm, "LowerArm.R", axes["LR"], swing=0.42)
        set_rot(arm, "Chest", (0.14, 0, -0.05 * t))
        arm.pose.bones["Hips"].location = Vector((0, 0, 0.03 * abs(t)))

    def jump(frame):
        if frame < 8:
            set_rot(arm, "UpperLeg.L", (0.5, 0, 0))
            set_rot(arm, "UpperLeg.R", (0.5, 0, 0))
            set_rot(arm, "LowerLeg.L", (0.7, 0, 0))
            set_rot(arm, "LowerLeg.R", (0.7, 0, 0))
            apply_motion(arm, "UpperArm.L", axes["UL"], swing=0.15, lift=0.15)
            apply_motion(arm, "UpperArm.R", axes["UR"], swing=0.15, lift=0.15)
        else:
            apply_motion(arm, "UpperArm.L", axes["UL"], swing=-0.15, lift=0.85)
            apply_motion(arm, "UpperArm.R", axes["UR"], swing=-0.15, lift=0.85)
            set_rot(arm, "UpperLeg.L", (-0.15, 0, 0))
            set_rot(arm, "UpperLeg.R", (-0.15, 0, 0))

    def carry(_frame):
        apply_motion(arm, "UpperArm.L", axes["UL"], swing=-1.05, lift=0.35)
        apply_motion(arm, "UpperArm.R", axes["UR"], swing=-1.05, lift=0.35)
        apply_motion(arm, "LowerArm.L", axes["LL"], swing=0.75)
        apply_motion(arm, "LowerArm.R", axes["LR"], swing=0.75)
        set_rot(arm, "Chest", (0.06, 0, 0))

    def wave(frame):
        t = math.sin((frame - 1) / 16.0 * math.tau)
        apply_motion(arm, "UpperArm.R", axes["UR"], swing=-0.2, lift=2.05)
        apply_motion(arm, "LowerArm.R", axes["LR"], swing=0.45 + 0.28 * t)
        set_rot(arm, "Head", (0, -0.08, 0))

    def cheer(frame):
        t = math.sin((frame - 1) / 20.0 * math.tau)
        apply_motion(arm, "UpperArm.L", axes["UL"], swing=-0.15, lift=2.15)
        apply_motion(arm, "UpperArm.R", axes["UR"], swing=-0.15, lift=2.15)
        apply_motion(arm, "LowerArm.L", axes["LL"], swing=0.2 + 0.12 * t)
        apply_motion(arm, "LowerArm.R", axes["LR"], swing=0.2 + 0.12 * t)
        set_rot(arm, "Head", (-0.08, 0, 0))

    def bow(frame):
        bend = 0.45 if frame > 4 else 0.08
        set_rot(arm, "Spine", (bend * 0.45, 0, 0))
        set_rot(arm, "Chest", (bend, 0, 0))
        set_rot(arm, "Head", (0.18, 0, 0))
        apply_motion(arm, "UpperArm.L", axes["UL"], swing=0.22, lift=0.04)
        apply_motion(arm, "UpperArm.R", axes["UR"], swing=0.22, lift=0.04)

    clips = {
        "idle": (list(range(1, 42, 4)), idle),
        "walk": (list(range(1, 26, 2)), walk),
        "run": (list(range(1, 18, 2)), run),
        "jump": ([1, 6, 12, 18], jump),
        "carry": ([1, 10], carry),
        "wave": (list(range(1, 18, 2)), wave),
        "cheer": (list(range(1, 22, 4)), cheer),
        "bow": ([1, 8, 16], bow),
        "emote_wave": (list(range(1, 18, 2)), wave),
        "emote_cheer": (list(range(1, 22, 4)), cheer),
    }
    for clip_name, (frames, pose_fn) in clips.items():
        make_action(arm, clip_name, frames, pose_fn)
    arm.animation_data.action = bpy.data.actions["idle"]
    bpy.context.scene.frame_set(8)
    bpy.ops.object.mode_set(mode="OBJECT")


def export_glb(path, body, arm):
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_animations=True,
        export_skins=True,
        export_nla_strips=False,
        export_image_format="AUTO",
    )
    print("WROTE", path, os.path.getsize(path))


def setup_preview():
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 480
    scene.render.resolution_y = 640
    scene.render.film_transparent = False
    scene.eevee.taa_render_samples = 16
    if scene.world is None:
        world = bpy.data.worlds.new("world")
        scene.world = world
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.62, 0.70, 0.78, 1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.45
    if "key" not in bpy.data.objects:
        sun = bpy.data.lights.new("key", "SUN")
        sun.energy = 2.4
        sun.color = (1.0, 0.93, 0.82)
        obj = bpy.data.objects.new("key", sun)
        scene.collection.objects.link(obj)
        obj.rotation_euler = (math.radians(52), 0, math.radians(32))
        fill = bpy.data.lights.new("fill", "SUN")
        fill.energy = 0.85
        fill.color = (0.68, 0.78, 0.96)
        fobj = bpy.data.objects.new("fill", fill)
        scene.collection.objects.link(fobj)
        fobj.rotation_euler = (math.radians(28), 0, math.radians(200))


def render_views(arm, name):
    os.makedirs(PREVIEW, exist_ok=True)
    setup_preview()
    arm.animation_data.action = bpy.data.actions["idle"]
    bpy.context.scene.frame_set(8)
    scene = bpy.context.scene
    views = {
        "front": ((0, -3.15, 0.92), (math.radians(86), 0, 0), (480, 640)),
        "side": ((3.15, 0, 0.92), (math.radians(86), 0, math.radians(90)), (480, 640)),
        "back": ((0, 3.15, 0.92), (math.radians(86), 0, math.radians(180)), (480, 640)),
        "front_close": ((0, -1.35, 1.32), (math.radians(82), 0, 0), (640, 640)),
    }
    for view, (loc, rotation, res) in views.items():
        scene.render.resolution_x, scene.render.resolution_y = res
        cam_data = bpy.data.cameras.new("cam")
        cam_data.lens = 52 if "close" in view else 42
        cam = bpy.data.objects.new("cam", cam_data)
        scene.collection.objects.link(cam)
        cam.location = loc
        cam.rotation_euler = rotation
        scene.camera = cam
        scene.render.filepath = os.path.join(PREVIEW, "%s_%s.png" % (name, view))
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(cam, do_unlink=True)
        bpy.data.cameras.remove(cam_data)
    arm.animation_data.action = bpy.data.actions["walk"]
    bpy.context.scene.frame_set(7)
    scene.render.resolution_x, scene.render.resolution_y = 480, 640
    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = 42
    cam = bpy.data.objects.new("cam", cam_data)
    scene.collection.objects.link(cam)
    cam.location = (0, -3.15, 0.92)
    cam.rotation_euler = (math.radians(86), 0, 0)
    scene.camera = cam
    scene.render.filepath = os.path.join(PREVIEW, "%s_walk.png" % name)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.data.cameras.remove(cam_data)
    arm.animation_data.action = bpy.data.actions["idle"]
    bpy.context.scene.frame_set(8)


def polish_textures(obj, name):
    os.makedirs(TEX, exist_ok=True)
    image = source_albedo(obj)
    rgb, width, height = image_rgb(image)
    if width != 2048 or height != 2048:
        raise RuntimeError("%s albedo is %dx%d, expected 2048x2048" % (name, width, height))
    print("RASTER", name)
    back, height_map, valid = raster_fields(obj, width)
    print("VALID", int(valid.sum()))
    lifted = delight(rgb, back, height_map, valid)
    sharp = enhance(lifted, valid, height_map, back)
    normal = normal_map(sharp, valid)
    orm = material_maps(sharp, valid, height_map, back)
    albedo_path = os.path.join(TEX, name + "_albedo.png")
    normal_path = os.path.join(TEX, name + "_normal.png")
    orm_path = os.path.join(TEX, name + "_orm.png")
    save_rgb(albedo_path, sharp)
    save_rgb(normal_path, normal, non_color=True)
    save_rgb(orm_path, orm, non_color=True)
    assign_pbr(obj, albedo_path, normal_path, orm_path)
    print("TEXTURES", name, "faces", len(obj.data.polygons))


def build_one(name, preview=True):
    clear()
    filename, height = CAST[name]
    obj = import_mesh(os.path.join(SRC, filename))
    print("FACES", name, len(obj.data.polygons))
    smooth_normals(obj)
    normalize(obj, height)
    relax_arms_mesh(obj)
    smooth_normals(obj)
    polish_textures(obj, name)
    arm = make_armature(obj)
    bind(obj, arm)
    animate(arm)
    export_glb(os.path.join(OUT, name + ".glb"), obj, arm)
    if preview:
        render_views(arm, name)
    print("DONE", name, "faces", len(obj.data.polygons))


def import_body(path):
    bpy.ops.import_scene.gltf(filepath=path)
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if not meshes:
        raise RuntimeError("no mesh in " + path)
    for arm in [obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"]:
        if arm.animation_data:
            arm.animation_data.action = None
        for bone in arm.pose.bones:
            bone.rotation_mode = "XYZ"
            bone.rotation_euler = (0.0, 0.0, 0.0)
            bone.location = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    for obj in meshes:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        for mod in list(obj.modifiers):
            if mod.type == "ARMATURE":
                bpy.ops.object.modifier_apply(modifier=mod.name)
        if obj.parent:
            bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    for obj in list(bpy.context.scene.objects):
        if obj.type != "MESH":
            bpy.data.objects.remove(obj, do_unlink=True)
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.name = "Body"
    return obj


def repose_one(name, preview=True):
    clear()
    obj = import_body(os.path.join(OUT, name + ".glb"))
    print("FACES", name, len(obj.data.polygons))
    relax_arms_mesh(obj)
    smooth_normals(obj)
    arm = make_armature(obj)
    bind(obj, arm)
    animate(arm)
    export_glb(os.path.join(OUT, name + ".glb"), obj, arm)
    if preview:
        render_views(arm, name)
    print("DONE", name, "faces", len(obj.data.polygons))


def rebind_one(name, preview=True):
    """Keep the hung mesh and repaint weights so walk cannot tear the skirt."""
    clear()
    obj = import_body(os.path.join(OUT, name + ".glb"))
    print("FACES", name, len(obj.data.polygons))
    arm = make_armature(obj)
    bind(obj, arm)
    animate(arm)
    export_glb(os.path.join(OUT, name + ".glb"), obj, arm)
    if preview:
        render_views(arm, name)
    print("DONE", name, "faces", len(obj.data.polygons))


def main():
    only = None
    preview = True
    repose = False
    rebind = False
    if "--" in sys.argv:
        args = sys.argv[sys.argv.index("--") + 1:]
        if "--only" in args:
            only = args[args.index("--only") + 1]
        if "--no-preview" in args:
            preview = False
        if "--repose" in args:
            repose = True
        if "--rebind" in args:
            rebind = True
    names = [only] if only else list(CAST)
    for name in names:
        if rebind:
            rebind_one(name, preview)
        elif repose:
            repose_one(name, preview)
        else:
            build_one(name, preview)


if __name__ == "__main__":
    main()
