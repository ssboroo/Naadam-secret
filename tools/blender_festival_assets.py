# Blender 4 script: original festival meshes for Naadam Secret.
# Run: blender --background --python tools/blender_festival_assets.py
import math
import os

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "models", "original")
TEX = os.path.join(ROOT, "assets", "textures")


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name, color, rough=0.62, texture=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    if texture and os.path.exists(texture):
        img = bpy.data.images.load(texture)
        node = mat.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = img
        mat.node_tree.links.new(node.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def assign(obj, mat):
    obj.data.materials.append(mat)


def unwrap(obj):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")
    obj.select_set(False)


def export(path):
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_apply=True, export_yup=True)


def add_cyl(name, radius, depth, loc, rot=(0, 0, 0), verts=20):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    return obj


def add_cone(name, r1, r2, depth, loc, verts=20):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=depth, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    return obj


def add_cube(name, scale, loc):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    return obj


def add_uvsphere(name, radius, loc, segments=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=10, radius=radius, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    return obj


def add_torus(name, major, minor, loc, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, location=loc, rotation=rot, major_segments=24, minor_segments=8)
    obj = bpy.context.active_object
    obj.name = name
    return obj


def build_deel():
    reset()
    cloth = material("deel_cloth", (1, 1, 1), 0.7, os.path.join(TEX, "deel_pattern.png"))
    trim = material("deel_trim", (0.95, 0.78, 0.22))
    sash = material("deel_sash", (0.72, 0.12, 0.16))
    collar_mat = material("deel_collar", (0.18, 0.32, 0.62))
    skirt = add_cone("skirt", 0.48, 0.33, 0.78, (0, 0, 0.40), 20)
    unwrap(skirt)
    assign(skirt, cloth)
    torso = add_cyl("torso", 0.31, 0.50, (0, 0, 0.96), verts=18)
    unwrap(torso)
    assign(torso, cloth)
    # Overlapping collar panels.
    left = add_cube("collar_l", (0.16, 0.04, 0.22), (-0.08, -0.28, 1.12))
    left.rotation_euler[2] = math.radians(18)
    assign(left, collar_mat)
    right = add_cube("collar_r", (0.16, 0.04, 0.22), (0.10, -0.27, 1.10))
    right.rotation_euler[2] = math.radians(-22)
    assign(right, collar_mat)
    front = add_cube("front_trim", (0.045, 0.03, 0.62), (0.02, -0.31, 0.78))
    assign(front, trim)
    hem = add_torus("hem", 0.47, 0.028, (0, 0, 0.03))
    assign(hem, trim)
    belt = add_torus("sash", 0.34, 0.05, (0, 0, 0.72))
    assign(belt, sash)
    knot = add_cube("sash_knot", (0.09, 0.07, 0.12), (0.0, -0.35, 0.70))
    assign(knot, sash)
    tail = add_cube("sash_tail", (0.05, 0.03, 0.22), (0.06, -0.34, 0.54))
    assign(tail, sash)
    export(os.path.join(OUT, "deel.glb"))


def build_sleeve():
    reset()
    cloth = material("sleeve_cloth", (1, 1, 1), 0.7, os.path.join(TEX, "deel_pattern.png"))
    trim = material("sleeve_trim", (0.95, 0.78, 0.22))
    sleeve = add_cyl("sleeve", 0.115, 0.46, (0.20, 0, 0), rot=(0, math.radians(90), 0), verts=12)
    unwrap(sleeve)
    assign(sleeve, cloth)
    cuff = add_cyl("cuff", 0.13, 0.07, (0.44, 0, 0), rot=(0, math.radians(90), 0), verts=12)
    assign(cuff, trim)
    export(os.path.join(OUT, "deel_sleeve.glb"))


def build_hat():
    reset()
    crown_mat = material("hat_crown", (0.55, 0.16, 0.14))
    brim_mat = material("hat_brim", (0.18, 0.12, 0.10))
    band_mat = material("hat_band", (0.92, 0.74, 0.18))
    # Recognizable festival hat: wide brim, tall crown, gold band, red finial.
    brim = add_cyl("brim", 0.34, 0.04, (0, 0, 0.03), verts=24)
    brim.scale = (1.0, 1.0, 1.0)
    assign(brim, brim_mat)
    upturn = add_torus("upturn", 0.32, 0.025, (0, 0, 0.05))
    assign(upturn, brim_mat)
    crown = add_cone("crown", 0.20, 0.08, 0.28, (0, 0, 0.20), 18)
    assign(crown, crown_mat)
    band = add_torus("band", 0.19, 0.028, (0, 0, 0.10))
    assign(band, band_mat)
    finial = add_cone("finial", 0.045, 0.0, 0.12, (0, 0, 0.38), 10)
    assign(finial, band_mat)
    export(os.path.join(OUT, "hat.glb"))


def build_boot():
    reset()
    leather = material("boot", (0.28, 0.16, 0.10), 0.55)
    sole = material("sole", (0.12, 0.10, 0.08))
    shaft = add_cyl("shaft", 0.09, 0.28, (0, 0, 0.16), verts=12)
    assign(shaft, leather)
    foot = add_cube("foot", (0.12, 0.22, 0.08), (0, -0.06, 0.04))
    assign(foot, leather)
    bottom = add_cube("sole", (0.13, 0.24, 0.03), (0, -0.06, 0.015))
    assign(bottom, sole)
    export(os.path.join(OUT, "boot.glb"))


def build_ger():
    reset()
    wall = material("ger_wall", (1, 1, 1), 0.75, os.path.join(TEX, "ger_pattern.png"))
    roof = material("ger_roof", (0.86, 0.78, 0.58))
    wood = material("ger_wood", (0.42, 0.26, 0.12))
    band = material("ger_band", (0.78, 0.22, 0.16))
    body = add_cyl("wall", 2.3, 1.7, (0, 0, 0.85), verts=24)
    unwrap(body)
    assign(body, wall)
    top = add_cone("roof", 2.65, 0.35, 1.25, (0, 0, 2.25), 24)
    assign(top, roof)
    ring = add_cyl("toono", 0.38, 0.12, (0, 0, 2.85), verts=12)
    assign(ring, wood)
    door = add_cube("door", (0.85, 0.08, 1.45), (0, -2.28, 0.75))
    assign(door, wood)
    panel = add_cube("door_panel", (0.62, 0.04, 1.2), (0, -2.34, 0.72))
    assign(panel, band)
    export(os.path.join(OUT, "ger.glb"))


def build_mountain():
    reset()
    rock = material("mountain", (0.42, 0.48, 0.58), 0.9)
    peak = add_cone("peak", 1.0, 0.02, 1.6, (0, 0, 0.8), 7)
    peak.scale = (7.5, 5.2, 3.4)
    bpy.ops.object.transform_apply(scale=True)
    assign(peak, rock)
    export(os.path.join(OUT, "mountain.glb"))


def build_bush():
    reset()
    leaf = material("bush", (0.22, 0.46, 0.20), 0.8)
    bush = add_uvsphere("bush", 0.7, (0, 0, 0.45), 12)
    bush.scale = (1.15, 1.0, 0.75)
    bpy.ops.object.transform_apply(scale=True)
    assign(bush, leaf)
    export(os.path.join(OUT, "steppe_bush.glb"))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    build_deel()
    build_sleeve()
    build_hat()
    build_boot()
    build_ger()
    build_mountain()
    build_bush()
    print("exported polished festival meshes")
