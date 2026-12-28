# Stylized Naadam cast: smooth cartoon meshes, 360-degree materials, arms-down rest pose.
# blender --background --python tools/blender_build_cast.py -- [--only name] [--no-preview]
import math
import os
import sys

import bpy
from mathutils import Euler, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "models", "characters")
PREVIEW = "/tmp/naadam-cast-v4"

SKIN = (0.96, 0.74, 0.56)
SKIN_DEEP = (0.86, 0.58, 0.40)
HAIR = (0.10, 0.07, 0.05)
WHITE = (0.98, 0.97, 0.94)
GOLD = (0.93, 0.72, 0.22)
BOOT = (0.30, 0.17, 0.10)

CAST = {
    "wrestler": dict(skin=SKIN_DEEP, h=1.52, w=1.42, head=1.12, deel=None, trim=GOLD,
                     sash=(0.72, 0.08, 0.08), hat="wrestler", face="smile", hair="short", boots="wrestler"),
    "grandfather_blue": dict(skin=SKIN, h=1.46, w=1.28, head=1.20, deel=(0.08, 0.28, 0.72), trim=GOLD,
                             sash=(0.94, 0.42, 0.08), hat="fur", face="laugh", hair="white", boots="plain", beard=True),
    "woman_green": dict(skin=SKIN, h=1.50, w=1.18, head=1.18, deel=(0.08, 0.42, 0.24), trim=GOLD,
                        sash=(0.92, 0.74, 0.12), hat="ornate", face="wink", hair="braid", boots="plain"),
    "archer": dict(skin=SKIN, h=1.64, w=1.08, head=1.10, deel=(0.38, 0.14, 0.58), trim=GOLD,
                   sash=(0.42, 0.14, 0.52), hat="archer", face="confident", hair="short", boots="plain", quiver=True),
    "horse_trainer": dict(skin=SKIN_DEEP, h=1.60, w=1.16, head=1.10, deel=(0.46, 0.26, 0.12), trim=(0.24, 0.12, 0.06),
                          sash=(0.32, 0.16, 0.08), hat="round", face="smile", hair="short", boots="plain", mustache=True),
    "khuushuur_seller": dict(skin=SKIN, h=1.46, w=1.30, head=1.18, deel=(0.90, 0.42, 0.10), trim=(0.70, 0.26, 0.08),
                             sash=(0.86, 0.36, 0.10), hat="scarf", face="smile", hair="hidden", boots="plain", apron=True),
    "young_man": dict(skin=SKIN, h=1.66, w=1.02, head=1.08, deel=(0.08, 0.58, 0.58), trim=(0.78, 0.84, 0.90),
                      sash=(0.06, 0.38, 0.42), hat="cap", face="grin", hair="tousled", boots="plain"),
    "young_woman": dict(skin=SKIN, h=1.54, w=1.04, head=1.14, deel=(0.86, 0.22, 0.48), trim=GOLD,
                        sash=(0.70, 0.14, 0.36), hat="point", face="surprise", hair="braid", boots="plain"),
    "police": dict(skin=SKIN, h=1.82, w=0.90, head=1.02, deel=(0.10, 0.18, 0.40), trim=(0.78, 0.82, 0.88),
                   sash=(0.06, 0.06, 0.08), hat="police", face="suspicious", hair="short", boots="police",
                   uniform=True, mustache=True),
}


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 24
    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.62, 0.74, 0.86, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.7
    scene.world = world


def material(name, color, rough=0.42):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.28
    return mat


def assign(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def sphere(loc, scale, mat, seg=28):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=max(14, seg // 2), radius=1.0, location=loc)
    obj = bpy.context.active_object
    obj.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    return assign(obj, mat)


def cube(loc, scale, mat, rot=(0, 0, 0), bevel=0.016):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    obj = bpy.context.active_object
    obj.scale = scale
    obj.rotation_euler = rot
    bpy.ops.object.transform_apply(scale=True, rotation=True)
    if bevel > 0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        obj.select_set(False)
    return assign(obj, mat)


def torus(loc, major, minor, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, location=loc, rotation=rot,
                                    major_segments=28, minor_segments=12)
    return assign(bpy.context.active_object, mat)


def cone(loc, radius, depth, mat, verts=24):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=radius, radius2=0.012, depth=depth, location=loc)
    return assign(bpy.context.active_object, mat)


def capsule(a, b, radius, mat, seg=18):
    a, b = Vector(a), Vector(b)
    direction = b - a
    length = max(direction.length, 0.001)
    mid = (a + b) * 0.5
    bpy.ops.mesh.primitive_cylinder_add(vertices=seg, radius=radius, depth=length, location=mid)
    shaft = bpy.context.active_object
    shaft.rotation_mode = "QUATERNION"
    shaft.rotation_quaternion = direction.to_track_quat("Z", "Y")
    bpy.ops.object.transform_apply(rotation=True)
    assign(shaft, mat)
    ends = [sphere(tuple(a), (radius, radius, radius), mat, seg), sphere(tuple(b), (radius, radius, radius), mat, seg)]
    bpy.ops.object.select_all(action="DESELECT")
    for obj in [shaft] + ends:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = shaft
    bpy.ops.object.join()
    return assign(bpy.context.active_object, mat)


def lathe(profile, mat, segments=28):
    mesh = bpy.data.meshes.new("lathe")
    obj = bpy.data.objects.new("lathe", mesh)
    bpy.context.scene.collection.objects.link(obj)
    verts = []
    faces = []
    for radius, z in profile:
        for i in range(segments):
            ang = i / segments * math.tau
            verts.append((math.cos(ang) * radius, math.sin(ang) * radius, z))
    for row in range(len(profile) - 1):
        for i in range(segments):
            j = (i + 1) % segments
            a = row * segments + i
            b = row * segments + j
            c = (row + 1) * segments + j
            d = (row + 1) * segments + i
            faces.append((a, b, c, d))
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    return assign(obj, mat)


def select_only(objs):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


class Character:
    def __init__(self, spec):
        self.s = spec
        self.h = spec["h"]
        self.w = spec["w"]
        self.hs = spec["head"]
        self.parts = []
        self.rigid = []
        self.skin = material("skin", spec["skin"], 0.46)
        self.cloth = material("cloth", spec["deel"] or (0.76, 0.12, 0.12), 0.44)
        self.trim = material("trim", spec["trim"], 0.32)
        self.sash = material("sash", spec["sash"], 0.42)
        self.hair = material("hair", (0.92, 0.90, 0.86) if spec.get("hair") == "white" else HAIR, 0.5)
        self.boot = material("boot", (0.07, 0.07, 0.08) if spec["boots"] == "police" else BOOT, 0.36)
        self.white = material("white", WHITE, 0.24)
        self.dark = material("dark", (0.06, 0.04, 0.03), 0.26)
        self.iris = material("iris", (0.28, 0.16, 0.08), 0.26)
        self.mouth = material("mouth", (0.72, 0.26, 0.28), 0.38)
        self.blush = material("blush", (0.94, 0.52, 0.48), 0.5)
        self.pattern = material("pattern", (0.55, 0.06, 0.06), 0.4)

    def keep(self, obj, bone=None):
        self.parts.append(obj)
        if bone:
            self.rigid.append((obj, bone))
        return obj

    def z(self, t):
        return self.h * t

    def head_z(self):
        return self.z(0.78)

    def head_r(self):
        return 0.30 * self.hs

    def build(self):
        self.body()
        self.face()
        self.hat()
        if self.s.get("quiver"):
            leather = material("quiver", (0.40, 0.22, 0.10), 0.46)
            shaft = material("shaft", (0.76, 0.58, 0.30), 0.4)
            fletch = material("fletch", (0.84, 0.18, 0.16), 0.4)
            self.keep(capsule((0.12, 0.16, self.z(0.52)), (0.16, 0.20, self.z(0.78)), 0.05, leather), "Chest")
            for i in range(4):
                x = 0.10 + i * 0.03
                self.keep(capsule((x, 0.20, self.z(0.74)), (x, 0.22, self.z(0.90)), 0.008, shaft, 8), "Chest")
                self.keep(cone((x, 0.23, self.z(0.93)), 0.016, 0.05, fletch, 8), "Chest")

    def body(self):
        h, w = self.h, self.w
        hr = self.head_r()
        self.keep(sphere((0, 0.0, self.head_z()), (hr, hr * 0.94, hr * 1.02), self.skin, 32), "Head")
        self.keep(capsule((0, 0, self.z(0.68)), (0, 0, self.z(0.74)), 0.07 * w, self.skin), "Neck")
        if self.s["deel"] is None:
            self._wrestler_body()
        elif self.s.get("uniform"):
            self._police_body()
        else:
            self._deel_body()
        for side in (1.0, -1.0):
            x = side * 0.10 * w
            foot = "Foot.L" if side > 0 else "Foot.R"
            tall = 0.26 if self.s["boots"] == "wrestler" else 0.13
            self.keep(cube((x, -0.03, tall * 0.52), (0.07 * w, 0.12, tall * 0.52), self.boot, bevel=0.024), foot)
            self.keep(sphere((x, -0.10, 0.045), (0.07 * w, 0.05, 0.035), self.boot, 12), foot)
            if self.s["boots"] == "wrestler":
                self.keep(torus((x, 0.0, 0.20), 0.078 * w, 0.014, self.trim), foot)
                self.keep(cube((x, -0.12, 0.06), (0.055 * w, 0.03, 0.025), self.trim, bevel=0.008), foot)

    def _arms(self, sleeve_mat, radius, cuff=True):
        h, w = self.h, self.w
        for side in (1.0, -1.0):
            shoulder = (side * 0.20 * w, 0.0, self.z(0.66))
            elbow = (side * 0.27 * w, -0.02, self.z(0.52))
            wrist = (side * 0.28 * w, -0.04, self.z(0.40))
            hand = (side * 0.28 * w, -0.05, self.z(0.36))
            bone_u = "UpperArm.L" if side > 0 else "UpperArm.R"
            bone_l = "LowerArm.L" if side > 0 else "LowerArm.R"
            bone_h = "Hand.L" if side > 0 else "Hand.R"
            self.keep(sphere(shoulder, (radius * 1.15, radius * 1.05, radius * 1.1), sleeve_mat, 16), bone_u)
            self.keep(capsule(shoulder, elbow, radius, sleeve_mat), bone_u)
            self.keep(capsule(elbow, wrist, radius * 0.88, sleeve_mat), bone_l)
            if cuff:
                self.keep(torus((wrist[0], wrist[1], wrist[2] + 0.02), radius * 0.95, 0.012, self.trim), bone_h)
            self.keep(sphere(hand, (radius * 0.72, radius * 0.62, radius * 0.82), self.skin, 14), bone_h)

    def _legs_under_robe(self, mat):
        h, w = self.h, self.w
        for side in (1.0, -1.0):
            x = side * 0.09 * w
            self.keep(capsule((x, 0, self.z(0.40)), (x, 0, self.z(0.24)), 0.065 * w, mat),
                      "UpperLeg.L" if side > 0 else "UpperLeg.R")
            self.keep(capsule((x, 0, self.z(0.24)), (x, 0, self.z(0.12)), 0.055 * w, mat),
                      "LowerLeg.L" if side > 0 else "LowerLeg.R")

    def _wrestler_body(self):
        h, w = self.h, self.w
        # Bare chest and belly. Zodog covers shoulders, back, and arms only.
        self.keep(sphere((0, -0.06, self.z(0.52)), (0.24 * w, 0.17 * w, 0.15 * h), self.skin, 24))
        self.keep(sphere((0, -0.08, self.z(0.63)), (0.18 * w, 0.14 * w, 0.10 * h), self.skin, 22))
        self.keep(sphere((0, 0.10 * w, self.z(0.60)), (0.24 * w, 0.11 * w, 0.13 * h), self.cloth, 22), "Chest")
        self.keep(sphere((0, 0.06, self.z(0.69)), (0.27 * w, 0.12 * w, 0.05 * h), self.cloth, 20), "Chest")
        for side in (1.0, -1.0):
            self.keep(capsule((side * 0.07 * w, -0.12 * w, self.z(0.70)),
                              (side * 0.10 * w, -0.14 * w, self.z(0.60)), 0.028 * w, self.cloth, 12), "Chest")
        # Shuudag.
        self.keep(lathe([
            (0.16 * w, self.z(0.36)),
            (0.24 * w, self.z(0.40)),
            (0.23 * w, self.z(0.48)),
            (0.18 * w, self.z(0.52)),
        ], self.cloth), "Hips")
        self.keep(cube((0, -0.18 * w, self.z(0.43)), (0.09 * w, 0.018, 0.06 * h), self.pattern, bevel=0.008), "Hips")
        self.keep(torus((0, 0, self.z(0.50)), 0.21 * w, 0.026, self.sash), "Hips")
        for side in (1.0, -1.0):
            x = side * 0.10 * w
            self.keep(capsule((x, 0, self.z(0.38)), (x, 0, self.z(0.24)), 0.08 * w, self.cloth),
                      "UpperLeg.L" if side > 0 else "UpperLeg.R")
            self.keep(capsule((x, 0, self.z(0.24)), (x, 0, self.z(0.16)), 0.065 * w, self.skin),
                      "LowerLeg.L" if side > 0 else "LowerLeg.R")
        self._arms(self.cloth, 0.078 * w, cuff=False)
        for side in (1.0, -1.0):
            self.keep(torus((side * 0.28 * w, -0.04, self.z(0.40)), 0.07 * w, 0.012, self.trim),
                      "Hand.L" if side > 0 else "Hand.R")

    def _deel_body(self):
        h, w = self.h, self.w
        robe = lathe([
            (0.20 * w, self.z(0.30)),
            (0.28 * w, self.z(0.34)),
            (0.26 * w, self.z(0.46)),
            (0.22 * w, self.z(0.56)),
            (0.24 * w, self.z(0.64)),
            (0.16 * w, self.z(0.70)),
            (0.10 * w, self.z(0.73)),
        ], self.cloth)
        self.keep(robe)
        self.keep(cube((0.03 * w, -0.20 * w, self.z(0.56)), (0.09 * w, 0.02, 0.13 * h), self.cloth,
                       rot=(0, 0, 0.22), bevel=0.01), "Chest")
        self.keep(torus((0, -0.01, self.z(0.71)), 0.11 * w, 0.022, self.trim), "Chest")
        self.keep(torus((0, 0, self.z(0.33)), 0.27 * w, 0.014, self.trim), "Hips")
        self.keep(torus((0, 0, self.z(0.52)), 0.23 * w, 0.026, self.sash), "Hips")
        self.keep(cube((0.13 * w, -0.20 * w, self.z(0.46)), (0.035, 0.024, 0.09), self.sash, bevel=0.008), "Hips")
        self._legs_under_robe(self.cloth)
        self._arms(self.cloth, 0.068 * w, cuff=True)
        if self.s.get("apron"):
            apron = material("apron", WHITE, 0.5)
            self.keep(cube((0, -0.22 * w, self.z(0.44)), (0.13 * w, 0.016, 0.15 * h), apron, bevel=0.012), "Hips")
            self.keep(cube((0, -0.18 * w, self.z(0.58)), (0.07 * w, 0.014, 0.04 * h), apron, bevel=0.008), "Chest")

    def _police_body(self):
        h, w = self.h, self.w
        jacket = lathe([
            (0.16 * w, self.z(0.46)),
            (0.20 * w, self.z(0.52)),
            (0.19 * w, self.z(0.62)),
            (0.18 * w, self.z(0.68)),
            (0.10 * w, self.z(0.73)),
        ], self.cloth)
        self.keep(jacket)
        self.keep(torus((0, 0, self.z(0.52)), 0.19 * w, 0.02, self.sash), "Hips")
        self.keep(cube((0.07 * w, -0.16 * w, self.z(0.64)), (0.03, 0.01, 0.038), material("badge", GOLD, 0.24), bevel=0.004), "Chest")
        self.keep(cube((0, -0.17 * w, self.z(0.52)), (0.034, 0.01, 0.024), material("buckle", GOLD, 0.24), bevel=0.004), "Hips")
        self.keep(cube((-0.12 * w, -0.14 * w, self.z(0.50)), (0.036, 0.026, 0.046), material("pouch", (0.08, 0.08, 0.10), 0.38), bevel=0.006), "Hips")
        self._legs_under_robe(self.cloth)
        self._arms(self.cloth, 0.055 * w, cuff=True)

    def face(self):
        hs = self.hs
        z = self.head_z()
        hr = self.head_r()
        face = self.s["face"]
        eye_y = -hr * 0.86
        for side, x in ((1.0, 0.10 * hs), (-1.0, -0.10 * hs)):
            if face == "wink" and side > 0:
                self.keep(cube((x, eye_y, z + 0.02), (0.05, 0.012, 0.01), self.skin, bevel=0.003), "Head")
                self.keep(cube((x, eye_y - 0.002, z + 0.05), (0.055, 0.01, 0.01), self.hair, bevel=0.003), "Head")
            else:
                self.keep(sphere((x, eye_y, z + 0.025), (0.058, 0.028, 0.066), self.white, 16), "Head")
                look = -0.008 if face == "suspicious" else 0.0
                self.keep(sphere((x, eye_y - 0.018, z + 0.018 + look), (0.032, 0.016, 0.036), self.iris, 12), "Head")
                self.keep(sphere((x, eye_y - 0.028, z + 0.016 + look), (0.016, 0.01, 0.018), self.dark, 10), "Head")
                self.keep(sphere((x + 0.012, eye_y - 0.032, z + 0.042), (0.009, 0.006, 0.009), self.white, 8), "Head")
                brow_z = z + 0.10
                tilt = 0.42 if face == "suspicious" else (-0.16 if face == "confident" else 0.06)
                self.keep(cube((x, eye_y - 0.006, brow_z), (0.055, 0.01, 0.012), self.hair,
                               rot=(0, 0, tilt * side), bevel=0.003), "Head")
        self.keep(sphere((0, -hr * 0.98, z - 0.01), (0.034, 0.04, 0.03), self.skin, 12), "Head")
        self.keep(sphere((0.13 * hs, -hr * 0.78, z - 0.035), (0.038, 0.014, 0.024), self.blush, 10), "Head")
        self.keep(sphere((-0.13 * hs, -hr * 0.78, z - 0.035), (0.038, 0.014, 0.024), self.blush, 10), "Head")
        mouth_y = -hr * 0.92
        if face == "laugh":
            self.keep(sphere((0, mouth_y, z - 0.10), (0.064, 0.022, 0.042), self.mouth, 12), "Head")
            self.keep(sphere((0, mouth_y - 0.006, z - 0.082), (0.044, 0.01, 0.014), self.white, 10), "Head")
        elif face == "surprise":
            self.keep(sphere((0, mouth_y, z - 0.10), (0.034, 0.02, 0.042), self.mouth, 12), "Head")
        elif face == "suspicious":
            self.keep(cube((0, mouth_y, z - 0.09), (0.048, 0.01, 0.009), self.mouth, bevel=0.003), "Head")
        else:
            self.keep(sphere((0, mouth_y, z - 0.095), (0.054, 0.014, 0.018), self.mouth, 12), "Head")
            self.keep(sphere((0, mouth_y - 0.005, z - 0.086), (0.036, 0.008, 0.007), self.white, 8), "Head")
        if self.s.get("mustache") or self.s.get("beard"):
            self.keep(sphere((0, -hr * 0.96, z - 0.05), (0.085, 0.026, 0.02), self.hair, 12), "Head")
        if self.s.get("beard"):
            self.keep(sphere((0, -hr * 0.55, z - 0.20), (0.13, 0.07, 0.08), self.hair, 16), "Head")
        hair = self.s.get("hair")
        if hair == "braid":
            self.keep(sphere((0, 0.06, z + hr * 0.42), (hr * 1.02, hr * 0.78, hr * 0.48), self.hair, 18), "Head")
            self.keep(capsule((0.28 * hs, 0.02, z - 0.02), (0.30 * hs, 0.0, z - 0.36), 0.042, self.hair, 12), "Head")
            self.keep(capsule((-0.28 * hs, 0.02, z - 0.02), (-0.30 * hs, 0.0, z - 0.36), 0.042, self.hair, 12), "Head")
            self.keep(sphere((0.30 * hs, 0.0, z - 0.40), (0.04, 0.04, 0.04), self.trim, 10), "Head")
            self.keep(sphere((-0.30 * hs, 0.0, z - 0.40), (0.04, 0.04, 0.04), self.trim, 10), "Head")
        elif hair == "tousled":
            self.keep(sphere((0, 0.05, z + hr * 0.48), (hr * 0.98, hr * 0.72, hr * 0.42), self.hair, 18), "Head")
            self.keep(sphere((0.05, -0.04, z + hr * 0.78), (0.08, 0.06, 0.06), self.hair, 12), "Head")
            self.keep(sphere((-0.06, 0.0, z + hr * 0.74), (0.07, 0.055, 0.055), self.hair, 12), "Head")
        elif hair in ("short", "white"):
            self.keep(sphere((0, 0.07, z + hr * 0.38), (hr * 1.02, hr * 0.82, hr * 0.52), self.hair, 18), "Head")
            self.keep(sphere((hr * 0.78, 0.02, z + hr * 0.02), (hr * 0.28, hr * 0.34, hr * 0.42), self.hair, 12), "Head")
            self.keep(sphere((-hr * 0.78, 0.02, z + hr * 0.02), (hr * 0.28, hr * 0.34, hr * 0.42), self.hair, 12), "Head")

    def hat(self):
        hs = self.hs
        z = self.head_z()
        hr = self.head_r()
        kind = self.s["hat"]
        if kind == "wrestler":
            self.keep(sphere((0, 0.02, z + hr * 0.92), (0.20, 0.20, 0.08), material("what", (0.12, 0.20, 0.44), 0.38)), "Head")
            self.keep(cone((0, 0.02, z + hr * 0.92 + 0.16), 0.07, 0.22, material("wtip", (0.78, 0.14, 0.12), 0.36)), "Head")
            self.keep(torus((0, 0.02, z + hr * 0.82), 0.19, 0.016, self.trim), "Head")
        elif kind == "police":
            navy = material("cap", (0.08, 0.14, 0.32), 0.34)
            self.keep(sphere((0, 0.01, z + hr * 0.78), (0.22 * hs, 0.21 * hs, 0.08), navy, 18), "Head")
            self.keep(cube((0, -0.22, z + hr * 0.62), (0.20, 0.12, 0.016), material("brim", (0.04, 0.05, 0.08), 0.28), bevel=0.006), "Head")
            self.keep(sphere((0, -0.23, z + hr * 0.74), (0.038, 0.012, 0.038), material("capbadge", GOLD, 0.24), 10), "Head")
        elif kind == "fur":
            fur = material("fur", (0.94, 0.92, 0.86), 0.68)
            self.keep(sphere((0, 0.01, z + hr * 0.55), (hr * 1.08, hr * 1.02, 0.11), fur, 18), "Head")
            self.keep(sphere((0, 0.01, z + hr * 0.95), (0.18 * hs, 0.17 * hs, 0.11), material("furblue", (0.12, 0.32, 0.74), 0.38)), "Head")
            self.keep(torus((0, 0.01, z + hr * 0.62), 0.18 * hs, 0.022, material("furorange", (0.92, 0.44, 0.10), 0.36)), "Head")
        elif kind == "ornate":
            self.keep(sphere((0, 0.01, z + hr * 0.62), (hr * 0.95, hr * 0.88, 0.11), material("ohat", (0.70, 0.12, 0.14), 0.36)), "Head")
            self.keep(torus((0, 0.01, z + hr * 0.48), hr * 0.86, 0.026, material("oband", (0.14, 0.32, 0.72), 0.34)), "Head")
            self.keep(cone((0, 0.01, z + hr * 0.62 + 0.18), 0.048, 0.16, material("opeak", GOLD, 0.28)), "Head")
        elif kind == "archer":
            self.keep(cone((0, 0.01, z + hr * 0.55 + 0.16), 0.19 * hs, 0.32, material("ahat", (0.36, 0.14, 0.56), 0.36)), "Head")
            self.keep(torus((0, 0.01, z + hr * 0.52), 0.18 * hs, 0.02, self.trim), "Head")
        elif kind == "round":
            self.keep(sphere((0, 0.01, z + hr * 0.62), (hr * 1.02, hr * 0.96, 0.11), material("rhat", (0.38, 0.22, 0.10), 0.42)), "Head")
            self.keep(sphere((0, 0.01, z + hr * 0.62 + 0.12), (0.036, 0.036, 0.036), self.trim, 10), "Head")
        elif kind == "scarf":
            scarf = material("scarf", (0.90, 0.36, 0.12), 0.44)
            self.keep(sphere((0, 0.02, z + hr * 0.28), (hr * 1.12, hr * 1.06, hr * 0.78), scarf, 20), "Head")
            self.keep(cube((0.18, 0.02, z - 0.06), (0.055, 0.026, 0.14), material("scarftail", (0.94, 0.56, 0.16), 0.44), bevel=0.01), "Head")
        elif kind == "cap":
            self.keep(sphere((0, 0.01, z + hr * 0.78), (0.20 * hs, 0.19 * hs, 0.10), material("scap", (0.06, 0.48, 0.50), 0.38)), "Head")
            self.keep(cone((0, 0.01, z + hr * 0.78 + 0.12), 0.05, 0.13, self.trim), "Head")
        elif kind == "point":
            self.keep(cone((0, 0.01, z + hr * 0.55 + 0.16), 0.18 * hs, 0.32, material("phat", (0.82, 0.20, 0.46), 0.36)), "Head")
            self.keep(torus((0, 0.01, z + hr * 0.50), 0.17 * hs, 0.02, self.trim), "Head")
            self.keep(sphere((0, 0.01, z + hr * 0.55 + 0.32), (0.03, 0.03, 0.03), material("pknob", GOLD, 0.24), 10), "Head")

    def split(self):
        rigid_objs = [obj for obj, _bone in self.rigid]
        soft = [obj for obj in self.parts if obj not in rigid_objs]
        if not soft:
            raise RuntimeError("character body has no skinned parts")
        select_only(soft)
        bpy.ops.object.join()
        body = bpy.context.active_object
        body.name = "Body"
        return body, self.rigid


def make_armature(spec):
    h, w = spec["h"], spec["w"]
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
        if parent:
            item.parent = bones[parent]
        return item

    bone("Root", (0, 0, 0), (0, 0, 0.1))
    bone("Hips", (0, 0, h * 0.44), (0, 0, h * 0.52), "Root")
    bone("Spine", (0, 0, h * 0.52), (0, 0, h * 0.62), "Hips")
    bone("Chest", (0, 0, h * 0.62), (0, 0, h * 0.70), "Spine")
    bone("Neck", (0, 0, h * 0.70), (0, 0, h * 0.76), "Chest")
    bone("Head", (0, 0, h * 0.76), (0, 0, h * 0.96), "Neck")
    for side, s in (("L", 1.0), ("R", -1.0)):
        bone("Shoulder." + side, (s * 0.05 * w, 0, h * 0.68), (s * 0.18 * w, 0, h * 0.67), "Chest")
        bone("UpperArm." + side, (s * 0.20 * w, 0, h * 0.66), (s * 0.27 * w, -0.02, h * 0.52), "Shoulder." + side)
        bone("LowerArm." + side, (s * 0.27 * w, -0.02, h * 0.52), (s * 0.28 * w, -0.04, h * 0.40), "UpperArm." + side)
        bone("Hand." + side, (s * 0.28 * w, -0.04, h * 0.40), (s * 0.28 * w, -0.05, h * 0.34), "LowerArm." + side)
        bone("UpperLeg." + side, (s * 0.10 * w, 0, h * 0.44), (s * 0.10 * w, 0, h * 0.26), "Hips")
        bone("LowerLeg." + side, (s * 0.10 * w, 0, h * 0.26), (s * 0.10 * w, 0, h * 0.10), "UpperLeg." + side)
        bone("Foot." + side, (s * 0.10 * w, 0, h * 0.10), (s * 0.10 * w, -0.12, 0.03), "LowerLeg." + side)
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def rigid_weights(obj, bone_name):
    obj.vertex_groups.clear()
    group = obj.vertex_groups.new(name=bone_name)
    group.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")


def bind(body, arm, accessories):
    select_only([body, arm])
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    missing = sum(1 for v in body.data.vertices if not v.groups)
    print("WEIGHTS missing", missing, "of", len(body.data.vertices))
    if missing > len(body.data.vertices) * 0.02:
        paint_distance(body, arm)
    select_only([body] + accessories)
    bpy.ops.object.join()
    joined = bpy.context.active_object
    joined.name = "Body"
    if not any(mod.type == "ARMATURE" for mod in joined.modifiers):
        mod = joined.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
    joined.parent = arm
    select_only([joined])
    bpy.ops.object.vertex_group_limit_total(limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    return joined


def paint_distance(body, arm):
    print("FALLBACK distance weights")
    body.vertex_groups.clear()
    deform = [b for b in arm.data.bones if b.use_deform and b.name != "Root"]
    groups = {b.name: body.vertex_groups.new(name=b.name) for b in deform}
    for vert in body.data.vertices:
        ranked = []
        for bone in deform:
            head, tail = bone.head_local, bone.tail_local
            span = tail - head
            denom = max(span.length_squared, 1e-6)
            t = max(0.0, min(1.0, (vert.co - head).dot(span) / denom))
            ranked.append(((vert.co - (head + span * t)).length, bone.name))
        ranked.sort()
        chosen = ranked[:3]
        weights = [(name, 1.0 / max(dist, 0.015) ** 2) for dist, name in chosen]
        total = sum(weight for _name, weight in weights)
        for name, weight in weights:
            groups[name].add([vert.index], weight / total, "REPLACE")
    if not any(mod.type == "ARMATURE" for mod in body.modifiers):
        mod = body.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
    body.parent = arm


def reset_pose(arm):
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = Euler((0, 0, 0))
        pb.location = Vector((0, 0, 0))


def key_all(arm, frame):
    for pb in arm.pose.bones:
        pb.keyframe_insert("rotation_euler", frame=frame)
        pb.keyframe_insert("location", frame=frame)


def rot(arm, name, xyz):
    pb = arm.pose.bones[name]
    pb.rotation_mode = "XYZ"
    pb.rotation_euler = Euler(xyz)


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


def animate(arm):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")

    def idle(frame):
        t = math.sin((frame - 1) / 40.0 * math.tau)
        rot(arm, "Chest", (0.03 * t, 0, 0.018 * t))
        rot(arm, "Head", (0.02 * t, 0.07 * t, 0))
        rot(arm, "UpperArm.L", (0.05 * t, 0, 0.04))
        rot(arm, "UpperArm.R", (-0.05 * t, 0, -0.04))
        arm.pose.bones["Hips"].location = Vector((0, 0, 0.012 * t))

    def walk(frame):
        t = math.sin((frame - 1) / 24.0 * math.tau)
        rot(arm, "UpperLeg.L", (0.58 * t, 0, 0))
        rot(arm, "UpperLeg.R", (-0.58 * t, 0, 0))
        rot(arm, "LowerLeg.L", (0.42 * max(0.0, -t), 0, 0))
        rot(arm, "LowerLeg.R", (0.42 * max(0.0, t), 0, 0))
        rot(arm, "UpperArm.L", (-0.46 * t, 0, 0.06))
        rot(arm, "UpperArm.R", (0.46 * t, 0, -0.06))
        rot(arm, "LowerArm.L", (-0.22, 0, 0))
        rot(arm, "LowerArm.R", (-0.22, 0, 0))
        rot(arm, "Chest", (0.04, 0, -0.05 * t))
        arm.pose.bones["Hips"].location = Vector((0, 0, 0.024 * abs(t)))

    def run(frame):
        t = math.sin((frame - 1) / 16.0 * math.tau)
        rot(arm, "UpperLeg.L", (0.82 * t, 0, 0))
        rot(arm, "UpperLeg.R", (-0.82 * t, 0, 0))
        rot(arm, "LowerLeg.L", (0.58 * max(0.0, -t), 0, 0))
        rot(arm, "LowerLeg.R", (0.58 * max(0.0, t), 0, 0))
        rot(arm, "UpperArm.L", (-0.70 * t, 0, 0.06))
        rot(arm, "UpperArm.R", (0.70 * t, 0, -0.06))
        rot(arm, "LowerArm.L", (-0.62, 0, 0))
        rot(arm, "LowerArm.R", (-0.62, 0, 0))
        rot(arm, "Chest", (0.18, 0, -0.06 * t))
        rot(arm, "Spine", (0.07, 0, 0))
        arm.pose.bones["Hips"].location = Vector((0, 0, 0.04 * abs(t)))

    def jump(frame):
        if frame < 8:
            rot(arm, "UpperLeg.L", (0.55, 0, 0))
            rot(arm, "UpperLeg.R", (0.55, 0, 0))
            rot(arm, "LowerLeg.L", (0.7, 0, 0))
            rot(arm, "LowerLeg.R", (0.7, 0, 0))
        else:
            rot(arm, "UpperArm.L", (-0.2, 0, 0.35))
            rot(arm, "UpperArm.R", (-0.2, 0, -0.35))

    def carry(_frame):
        rot(arm, "UpperArm.L", (-0.85, 0, 0.18))
        rot(arm, "UpperArm.R", (-0.85, 0, -0.18))
        rot(arm, "LowerArm.L", (-0.55, 0, 0.15))
        rot(arm, "LowerArm.R", (-0.55, 0, -0.15))
        rot(arm, "Chest", (0.06, 0, 0))

    def wave(frame):
        t = math.sin((frame - 1) / 16.0 * math.tau)
        rot(arm, "UpperArm.R", (-0.15, 0, -1.15))
        rot(arm, "LowerArm.R", (0, 0, -0.35 + 0.3 * t))
        rot(arm, "Head", (0, -0.08, 0))

    def cheer(frame):
        t = math.sin((frame - 1) / 20.0 * math.tau)
        rot(arm, "UpperArm.L", (-0.15, 0, 1.2))
        rot(arm, "UpperArm.R", (-0.15, 0, -1.2))
        rot(arm, "LowerArm.L", (0, 0, 0.15 * t))
        rot(arm, "LowerArm.R", (0, 0, -0.15 * t))
        rot(arm, "Head", (-0.08, 0, 0))

    def bow(frame):
        bend = 0.42 if frame > 4 else 0.08
        rot(arm, "Spine", (bend, 0, 0))
        rot(arm, "Head", (0.16, 0, 0))

    clips = {
        "idle": (list(range(1, 42, 4)), idle),
        "walk": (list(range(1, 26, 2)), walk),
        "run": (list(range(1, 18, 2)), run),
        "jump": ([1, 6, 12, 18], jump),
        "carry": ([1, 10], carry),
        "emote_wave": (list(range(1, 18, 2)), wave),
        "emote_cheer": (list(range(1, 22, 4)), cheer),
        "wave": (list(range(1, 18, 2)), wave),
        "cheer": (list(range(1, 22, 4)), cheer),
        "bow": ([1, 8, 16], bow),
    }
    for clip_name, (frames, pose_fn) in clips.items():
        make_action(arm, clip_name, frames, pose_fn)
    arm.animation_data.action = bpy.data.actions["idle"]
    bpy.ops.object.mode_set(mode="OBJECT")


def export_glb(path):
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_animations=True,
        export_skins=True,
        export_nla_strips=False,
        use_visible=False,
    )
    print("WROTE", path)


def setup_preview():
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 480
    scene.render.resolution_y = 640
    scene.render.film_transparent = False
    scene.eevee.taa_render_samples = 32
    if "key" not in bpy.data.objects:
        sun = bpy.data.lights.new("key", "SUN")
        sun.energy = 2.6
        sun.color = (1.0, 0.95, 0.88)
        obj = bpy.data.objects.new("key", sun)
        scene.collection.objects.link(obj)
        obj.rotation_euler = (math.radians(50), 0, math.radians(28))
        fill = bpy.data.lights.new("fill", "SUN")
        fill.energy = 0.7
        fill.color = (0.72, 0.82, 1.0)
        fobj = bpy.data.objects.new("fill", fill)
        scene.collection.objects.link(fobj)
        fobj.rotation_euler = (math.radians(16), 0, math.radians(-140))


def render_views(arm, name, action="idle", frame=8, suffix=""):
    os.makedirs(PREVIEW, exist_ok=True)
    setup_preview()
    arm.animation_data.action = bpy.data.actions[action]
    bpy.context.scene.frame_set(frame)
    scene = bpy.context.scene
    views = {
        "front": ((0, -3.4, 1.05), (math.radians(86), 0, 0)),
        "side": ((3.4, 0, 1.05), (math.radians(86), 0, math.radians(90))),
        "back": ((0, 3.4, 1.05), (math.radians(86), 0, math.radians(180))),
    }
    for view, (loc, rotation) in views.items():
        cam_data = bpy.data.cameras.new("cam")
        cam = bpy.data.objects.new("cam", cam_data)
        scene.collection.objects.link(cam)
        cam.location = loc
        cam.rotation_euler = rotation
        scene.camera = cam
        scene.render.filepath = os.path.join(PREVIEW, "%s_%s%s.png" % (name, view, suffix))
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(cam, do_unlink=True)
        bpy.data.cameras.remove(cam_data)


def build_one(name, preview=True):
    clear()
    spec = CAST[name]
    character = Character(spec)
    character.build()
    body, rigid = character.split()
    arm = make_armature(spec)
    for obj, bone in rigid:
        rigid_weights(obj, bone)
    bind(body, arm, [obj for obj, _bone in rigid])
    animate(arm)
    export_glb(os.path.join(OUT, name + ".glb"))
    if preview:
        render_views(arm, name)
        render_views(arm, name, "walk", 7, "_walk")
    print("DONE", name)


def main():
    only = None
    preview = True
    if "--" in sys.argv:
        args = sys.argv[sys.argv.index("--") + 1:]
        if "--only" in args:
            only = args[args.index("--only") + 1]
        if "--no-preview" in args:
            preview = False
    names = [only] if only else list(CAST)
    for name in names:
        build_one(name, preview)


if __name__ == "__main__":
    main()
