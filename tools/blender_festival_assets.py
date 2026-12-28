# Blender 4 script: original festival meshes for Naadam Secret.
# Run: blender --background --python tools/blender_festival_assets.py
import math
import os

import bpy

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "models", "original")


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name, color, rough=0.62):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    return mat


def assign(obj, mat):
    obj.data.materials.append(mat)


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
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, location=loc, rotation=rot, major_segments=20, minor_segments=8)
    obj = bpy.context.active_object
    obj.name = name
    return obj


def build_deel():
    reset()
    cloth = material("deel_cloth", (0.92, 0.92, 0.92))
    trim = material("deel_trim", (0.95, 0.78, 0.22))
    sash = material("deel_sash", (0.75, 0.16, 0.18))
    # Skirt and torso, open enough that the coat reads as a deel rather than a cone.
    skirt = add_cone("skirt", 0.46, 0.34, 0.72, (0, 0, 0.38), 18)
    assign(skirt, cloth)
    torso = add_cyl("torso", 0.30, 0.46, (0, 0, 0.92), verts=16)
    assign(torso, cloth)
    collar = add_torus("collar", 0.20, 0.045, (0, 0, 1.14), (math.radians(90), 0, 0))
    assign(collar, trim)
    front = add_cube("front_trim", (0.05, 0.03, 0.55), (0.0, -0.30, 0.78))
    assign(front, trim)
    hem = add_torus("hem", 0.45, 0.03, (0, 0, 0.04))
    assign(hem, trim)
    belt = add_torus("sash", 0.33, 0.045, (0, 0, 0.70))
    assign(belt, sash)
    knot = add_cube("sash_knot", (0.08, 0.06, 0.10), (0.0, -0.34, 0.68))
    assign(knot, sash)
    export(os.path.join(OUT, "deel.glb"))


def build_sleeve():
    reset()
    cloth = material("sleeve_cloth", (0.92, 0.92, 0.92))
    trim = material("sleeve_trim", (0.95, 0.78, 0.22))
    sleeve = add_cyl("sleeve", 0.11, 0.42, (0.18, 0, 0), rot=(0, math.radians(90), 0), verts=12)
    assign(sleeve, cloth)
    cuff = add_cyl("cuff", 0.125, 0.06, (0.40, 0, 0), rot=(0, math.radians(90), 0), verts=12)
    assign(cuff, trim)
    export(os.path.join(OUT, "deel_sleeve.glb"))


def build_hat():
    reset()
    crown_mat = material("hat_crown", (0.18, 0.32, 0.62))
    brim_mat = material("hat_brim", (0.12, 0.10, 0.10))
    band_mat = material("hat_band", (0.92, 0.74, 0.18))
    brim = add_cyl("brim", 0.28, 0.035, (0, 0, 0.02), verts=20)
    assign(brim, brim_mat)
    crown = add_cone("crown", 0.20, 0.07, 0.22, (0, 0, 0.14), 16)
    assign(crown, crown_mat)
    band = add_torus("band", 0.19, 0.025, (0, 0, 0.08))
    assign(band, band_mat)
    knob = add_uvsphere("knob", 0.045, (0, 0, 0.28), 12)
    assign(knob, band_mat)
    export(os.path.join(OUT, "hat.glb"))


def build_ger():
    reset()
    wall = material("ger_wall", (0.93, 0.88, 0.74))
    roof = material("ger_roof", (0.86, 0.78, 0.58))
    band = material("ger_band", (0.78, 0.22, 0.16))
    blue = material("ger_blue", (0.16, 0.36, 0.70))
    wood = material("ger_wood", (0.42, 0.26, 0.12))
    body = add_cyl("wall", 2.3, 1.7, (0, 0, 0.85), verts=24)
    assign(body, wall)
    stripe = add_cyl("stripe", 2.36, 0.16, (0, 0, 1.25), verts=24)
    assign(stripe, band)
    stripe2 = add_cyl("stripe2", 2.36, 0.10, (0, 0, 0.55), verts=24)
    assign(stripe2, blue)
    top = add_cone("roof", 2.65, 0.35, 1.25, (0, 0, 2.25), 24)
    assign(top, roof)
    ring = add_cyl("toono", 0.38, 0.12, (0, 0, 2.85), verts=12)
    assign(ring, wood)
    door = add_cube("door", (0.85, 0.08, 1.45), (0, -2.28, 0.75))
    assign(door, wood)
    panel = add_cube("door_panel", (0.62, 0.04, 1.2), (0, -2.34, 0.72))
    assign(panel, band)
    export(os.path.join(OUT, "ger.glb"))


def build_tent():
    reset()
    cloth = material("tent_cloth", (0.82, 0.14, 0.16))
    cream = material("tent_cream", (0.95, 0.90, 0.78))
    gold = material("tent_gold", (0.92, 0.74, 0.18))
    pole = material("tent_pole", (0.40, 0.26, 0.14))
    base = add_cyl("base", 2.0, 0.85, (0, 0, 0.42), verts=8)
    assign(base, cream)
    roof = add_cone("roof", 2.25, 0.08, 1.7, (0, 0, 1.65), 8)
    assign(roof, cloth)
    trim = add_cyl("trim", 2.05, 0.08, (0, 0, 0.88), verts=8)
    assign(trim, gold)
    stick = add_cyl("pole", 0.07, 2.6, (0, 0, 1.3), verts=8)
    assign(stick, pole)
    export(os.path.join(OUT, "festival_tent.glb"))


def build_stall():
    reset()
    wood = material("stall_wood", (0.48, 0.30, 0.14))
    cloth = material("stall_cloth", (0.12, 0.48, 0.40))
    gold = material("stall_gold", (0.90, 0.70, 0.18))
    food_a = material("food_a", (0.78, 0.38, 0.16))
    food_b = material("food_b", (0.86, 0.74, 0.28))
    counter = add_cube("counter", (2.6, 1.2, 1.0), (0, 0, 0.5))
    assign(counter, wood)
    top = add_cube("top", (2.8, 1.35, 0.08), (0, 0, 1.04))
    assign(top, gold)
    awning = add_cube("awning", (3.0, 1.6, 0.08), (0, 0, 2.15))
    assign(awning, cloth)
    for x in (-1.25, 1.25):
        for y in (-0.65, 0.65):
            post = add_cube("post", (0.08, 0.08, 1.15), (x, y, 1.55))
            assign(post, wood)
    bun = add_uvsphere("bun", 0.16, (-0.6, 0.1, 1.22), 10)
    assign(bun, food_a)
    cake = add_cube("cake", (0.28, 0.28, 0.12), (0.35, -0.15, 1.16))
    assign(cake, food_b)
    export(os.path.join(OUT, "food_stall.glb"))


def build_hill():
    reset()
    grass = material("hill", (0.34, 0.52, 0.24), 0.9)
    hill = add_uvsphere("hill", 1.0, (0, 0, 0), 18)
    hill.scale = (8.0, 5.5, 2.2)
    bpy.ops.object.transform_apply(scale=True)
    assign(hill, grass)
    export(os.path.join(OUT, "hill.glb"))


def build_banner():
    reset()
    pole = material("banner_pole", (0.45, 0.32, 0.16))
    cloth = material("banner_cloth", (0.12, 0.34, 0.72))
    red = material("banner_red", (0.78, 0.14, 0.16))
    stick = add_cyl("pole", 0.05, 3.4, (0, 0, 1.7), verts=8)
    assign(stick, pole)
    flag = add_cube("cloth", (1.15, 0.04, 0.7), (0.62, 0, 2.85))
    assign(flag, cloth)
    stripe = add_cube("stripe", (0.22, 0.05, 0.7), (0.18, 0, 2.85))
    assign(stripe, red)
    export(os.path.join(OUT, "banner.glb"))


def build_rock():
    reset()
    stone = material("rock", (0.48, 0.46, 0.42), 0.85)
    rock = add_uvsphere("rock", 0.7, (0, 0, 0.28), 10)
    rock.scale = (1.1, 0.8, 0.55)
    bpy.ops.object.transform_apply(scale=True)
    assign(rock, stone)
    export(os.path.join(OUT, "steppe_rock.glb"))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    build_deel()
    build_sleeve()
    build_hat()
    build_ger()
    build_tent()
    build_stall()
    build_hill()
    build_banner()
    build_rock()
    print("exported festival meshes to", OUT)
