# Clean stylized Naadam props. No TRELLIS meshes.
# blender --background --python tools/blender_stylized_props.py
import math
import os

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "models", "stylized")
os.makedirs(OUT, exist_ok=True)


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, color, rough=0.55):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    bsdf = material.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    return material


def assign(obj, material):
    obj.data.materials.clear()
    obj.data.materials.append(material)
    if hasattr(obj.data, "use_auto_smooth"):
        obj.data.use_auto_smooth = True
    for poly in obj.data.polygons:
        poly.use_smooth = True


def bevel(obj, width=0.04, segments=3):
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)


def cube(name, loc, scale, material, bevel_w=0.04):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    assign(obj, material)
    if bevel_w > 0:
        bevel(obj, bevel_w)
    return obj


def cyl(name, loc, radius, depth, material, verts=24):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    assign(obj, material)
    return obj


def sphere(name, loc, radius, material, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=radius, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    assign(obj, material)
    return obj


def export(name):
    path = os.path.join(OUT, name + ".glb")
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_animations=False,
        use_visible=False,
    )
    print("WROTE", path)


def build_ger():
    clear()
    felt = mat("felt", (0.93, 0.88, 0.76), 0.68)
    felt_shade = mat("panel", (0.86, 0.80, 0.66), 0.7)
    wood = mat("wood", (0.62, 0.28, 0.12), 0.52)
    door_red = mat("door", (0.78, 0.18, 0.12), 0.46)
    red = mat("band", (0.78, 0.16, 0.18), 0.48)
    blue = mat("band2", (0.16, 0.36, 0.74), 0.48)
    gold = mat("gold", (0.90, 0.68, 0.22), 0.4)
    rope = mat("rope", (0.55, 0.38, 0.20), 0.62)
    wall = cyl("wall", (0, 0, 1.12), 2.15, 2.24, felt, 36)
    # Felt panel seams.
    for i in range(12):
        ang = i / 12.0 * math.tau
        seam = cube("seam", (math.sin(ang) * 2.14, math.cos(ang) * 2.14, 1.12), (0.025, 0.02, 1.05), felt_shade, 0.004)
        seam.rotation_euler = (0, 0, ang)
    roof = bpy.ops.mesh.primitive_cone_add(vertices=36, radius1=2.42, radius2=0.42, depth=1.35, location=(0, 0, 2.85))
    roof_obj = bpy.context.active_object
    roof_obj.name = "roof"
    assign(roof_obj, felt)
    # Raised toono crown.
    cyl("toono", (0, 0, 3.58), 0.48, 0.16, gold, 18)
    cyl("toono_hole", (0, 0, 3.66), 0.28, 0.08, blue, 16)
    for i in range(8):
        ang = i / 8.0 * math.tau
        spoke = cube("spoke", (math.sin(ang) * 0.22, math.cos(ang) * 0.22, 3.62), (0.03, 0.18, 0.025), wood, 0.004)
        spoke.rotation_euler = (0, 0, ang)
    cyl("band", (0, 0, 1.72), 2.18, 0.22, red, 36)
    cyl("band2", (0, 0, 1.42), 2.18, 0.10, blue, 36)
    cyl("band3", (0, 0, 1.22), 2.18, 0.08, gold, 36)
    bpy.ops.mesh.primitive_torus_add(major_radius=2.18, minor_radius=0.035, location=(0, 0, 0.55), major_segments=28, minor_segments=8)
    assign(bpy.context.active_object, rope)
    bpy.ops.mesh.primitive_torus_add(major_radius=2.18, minor_radius=0.035, location=(0, 0, 1.95), major_segments=28, minor_segments=8)
    assign(bpy.context.active_object, rope)
    # Painted haalga facing -Y.
    cube("frame", (0, -2.16, 0.98), (0.58, 0.06, 1.02), gold, 0.02)
    cube("door", (0, -2.20, 0.92), (0.46, 0.05, 0.88), door_red, 0.02)
    cube("door_panel", (0, -2.24, 1.05), (0.28, 0.02, 0.28), wood, 0.01)
    cube("lintel", (0, -2.18, 1.92), (0.7, 0.05, 0.08), blue, 0.015)
    export("ger")


def build_tent():
    clear()
    cloth = mat("cloth", (0.95, 0.93, 0.86), 0.65)
    stripe = mat("stripe", (0.86, 0.22, 0.24), 0.55)
    wood = mat("pole", (0.5, 0.3, 0.16), 0.6)
    # Canopy from two sloped boxes.
    left = cube("left", (-0.7, 0, 1.7), (0.85, 1.3, 0.08), cloth, 0.03)
    left.rotation_euler = (0, math.radians(28), 0)
    right = cube("right", (0.7, 0, 1.7), (0.85, 1.3, 0.08), stripe, 0.03)
    right.rotation_euler = (0, math.radians(-28), 0)
    for x in (-1.35, 1.35):
        for y in (-1.15, 1.15):
            cyl("pole", (x, y, 0.85), 0.06, 1.7, wood, 10)
    counter = cube("counter", (0, 0, 0.55), (1.15, 0.45, 0.08), wood, 0.03)
    export("tent")


def build_cart(hay=False):
    clear()
    wood = mat("wood", (0.62, 0.38, 0.18), 0.58)
    dark = mat("dark", (0.32, 0.2, 0.1), 0.6)
    hay_m = mat("hay", (0.9, 0.74, 0.28), 0.75)
    bed = cube("bed", (0, 0, 0.62), (0.95, 0.55, 0.08), wood, 0.03)
    side_l = cube("sl", (0, 0.52, 0.86), (0.95, 0.05, 0.22), wood, 0.02)
    side_r = cube("sr", (0, -0.52, 0.86), (0.95, 0.05, 0.22), wood, 0.02)
    for x in (-0.62, 0.62):
        for y in (-0.62, 0.62):
            wheel = cyl("wheel", (x, y, 0.32), 0.32, 0.1, dark, 16)
            wheel.rotation_euler = (math.radians(90), 0, 0)
    if hay:
        bale = cube("hay", (0, 0, 1.15), (0.7, 0.4, 0.32), hay_m, 0.08)
    export("hay_cart" if hay else "cart")


def build_crate():
    clear()
    wood = mat("wood", (0.78, 0.52, 0.26), 0.6)
    band = mat("band", (0.45, 0.28, 0.14), 0.55)
    box = cube("crate", (0, 0, 0.38), (0.38, 0.38, 0.38), wood, 0.04)
    cube("band", (0, 0, 0.38), (0.4, 0.4, 0.05), band, 0.01)
    export("crate")


def build_fence():
    clear()
    wood = mat("wood", (0.72, 0.48, 0.24), 0.58)
    for x in (-1.1, 1.1):
        cyl("post", (x, 0, 0.55), 0.07, 1.1, wood, 10)
    cube("rail_hi", (0, 0, 0.82), (1.15, 0.05, 0.05), wood, 0.015)
    cube("rail_lo", (0, 0, 0.42), (1.15, 0.05, 0.05), wood, 0.015)
    export("fence")


def build_ovoo():
    clear()
    stone = mat("stone", (0.62, 0.60, 0.56), 0.72)
    blue = mat("cloth", (0.22, 0.48, 0.88), 0.48)
    wood = mat("wood", (0.5, 0.3, 0.16), 0.55)
    sphere("mound", (0, 0, 0.32), 1.35, stone, (1.25, 1.25, 0.42))
    z = 0.68
    for i, r in enumerate((0.58, 0.46, 0.34, 0.24, 0.16)):
        sphere("rock", (0.06 * (i % 2), 0.03 * i, z), r, stone, (1, 1, 0.72))
        z += r * 0.62
    cyl("pole", (0, 0, 1.85), 0.045, 1.7, wood, 8)
    for i, ang in enumerate((0.2, 1.1, 2.2, 3.4, 4.5, 5.4)):
        scarf = cube("khadag", (math.sin(ang) * 0.28, math.cos(ang) * 0.28, 2.15 - (i % 3) * 0.12), (0.08, 0.015, 0.42), blue, 0.004)
        scarf.rotation_euler = (0.15, 0, ang)
    export("ovoo")


def build_pine():
    clear()
    bark = mat("bark", (0.38, 0.24, 0.14), 0.7)
    leaf = mat("leaf", (0.22, 0.46, 0.28), 0.62)
    leaf2 = mat("leaf2", (0.28, 0.54, 0.32), 0.6)
    cyl("trunk", (0, 0, 0.7), 0.12, 1.4, bark, 8)
    bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.85, radius2=0.05, depth=1.3, location=(0, 0, 1.7))
    assign(bpy.context.active_object, leaf)
    bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.62, radius2=0.04, depth=1.05, location=(0, 0, 2.35))
    assign(bpy.context.active_object, leaf2)
    export("pine")


def build_arch():
    clear()
    red = mat("red", (0.78, 0.18, 0.16), 0.45)
    gold = mat("gold", (0.92, 0.70, 0.22), 0.4)
    white = mat("white", (0.96, 0.94, 0.88), 0.45)
    blue = mat("blue", (0.16, 0.38, 0.76), 0.45)
    for x in (-3.2, 3.2):
        cube("post", (x, 0, 1.7), (0.22, 0.22, 1.7), white, 0.04)
        cube("base", (x, 0, 0.18), (0.38, 0.38, 0.18), gold, 0.03)
    cube("beam", (0, 0, 3.45), (3.5, 0.22, 0.22), red, 0.04)
    cube("beam2", (0, 0, 3.85), (3.7, 0.16, 0.12), gold, 0.03)
    cube("sign", (0, -0.18, 3.45), (1.3, 0.04, 0.28), blue, 0.02)
    export("arch")


def build_bunting():
    clear()
    rope = mat("rope", (0.95, 0.93, 0.86), 0.5)
    colors = [
        (0.86, 0.2, 0.22),
        (0.18, 0.42, 0.84),
        (0.95, 0.74, 0.18),
        (0.18, 0.64, 0.4),
        (0.95, 0.95, 0.92),
    ]
    cube("rope", (0, 0, 2.4), (2.4, 0.02, 0.02), rope, 0.005)
    for i, x in enumerate((-1.8, -0.9, 0.0, 0.9, 1.8)):
        flag = cube("flag", (x, 0, 2.05), (0.22, 0.02, 0.28), mat("f%d" % i, colors[i], 0.5), 0.01)
    export("bunting")


def build_mountain():
    clear()
    near = mat("near", (0.42, 0.68, 0.4), 0.8)
    far = mat("far", (0.55, 0.72, 0.86), 0.85)
    hill = sphere("hill", (0, 0, 0), 1.0, near, (8.5, 5.2, 2.4))
    hill.location.z = 0.2
    ridge = sphere("ridge", (2.2, 1.4, 0.4), 1.0, far, (5.5, 3.4, 2.8))
    export("mountain")


def build_cloud():
    clear()
    white = mat("cloud", (0.98, 0.99, 1.0), 1.0)
    bsdf = white.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Emission Color"].default_value = (1, 1, 1, 1)
    bsdf.inputs["Emission Strength"].default_value = 0.35
    sphere("a", (0, 0, 0), 1.4, white, (1.6, 1.0, 0.7))
    sphere("b", (1.5, 0.2, 0.1), 1.1, white, (1.3, 0.9, 0.65))
    sphere("c", (-1.4, -0.1, 0.05), 1.0, white, (1.2, 0.85, 0.6))
    export("cloud")


def build_bench():
    clear()
    wood = mat("wood", (0.7, 0.42, 0.2), 0.55)
    cube("seat", (0, 0, 0.42), (0.7, 0.22, 0.05), wood, 0.02)
    cube("back", (0, 0.2, 0.7), (0.7, 0.04, 0.22), wood, 0.02)
    for x in (-0.55, 0.55):
        cube("leg", (x, 0, 0.2), (0.05, 0.18, 0.2), wood, 0.015)
    export("bench")


def build_rail():
    clear()
    white = mat("rail", (0.96, 0.96, 0.94), 0.45)
    blue = mat("post", (0.2, 0.42, 0.82), 0.45)
    for x in (-1.2, 1.2):
        cyl("post", (x, 0, 0.55), 0.06, 1.1, blue, 10)
    cube("bar", (0, 0, 0.95), (1.25, 0.04, 0.04), white, 0.012)
    cube("bar2", (0, 0, 0.55), (1.25, 0.035, 0.035), white, 0.01)
    export("rail")


def build_stadium():
    clear()
    import bmesh
    concrete = mat("concrete", (0.90, 0.84, 0.72), 0.62)
    seat_colors = [
        (0.78, 0.28, 0.24),
        (0.90, 0.62, 0.22),
        (0.22, 0.42, 0.70),
        (0.86, 0.78, 0.58),
    ]
    white = mat("rail", (0.96, 0.94, 0.88), 0.4)
    gold = mat("gold", (0.90, 0.68, 0.22), 0.4)
    red = mat("arch", (0.76, 0.18, 0.16), 0.45)
    # Continuous oval bowl. South entrance stays open.
    segments = 72
    rx, rz = 28.0, 32.0
    tiers = 8
    mesh = bpy.data.meshes.new("bowl")
    obj = bpy.data.objects.new("bowl", mesh)
    bpy.context.scene.collection.objects.link(obj)
    bm = bmesh.new()
    rings = []
    for tier in range(tiers + 1):
        ring = []
        radius_x = rx + tier * 1.15
        radius_z = rz + tier * 1.15
        height = 0.45 + tier * 0.86
        for i in range(segments):
            ang = i / segments * math.tau
            # South gap.
            if abs(((ang + math.pi / 2 + math.pi) % math.tau) - math.pi) < 0.22 and tier < 2:
                ring.append(None)
                continue
            ring.append(bm.verts.new((math.cos(ang) * radius_x, math.sin(ang) * radius_z, height)))
        rings.append(ring)
    bm.verts.ensure_lookup_table()
    for tier in range(tiers):
        for i in range(segments):
            j = (i + 1) % segments
            a, b = rings[tier][i], rings[tier][j]
            c, d = rings[tier + 1][j], rings[tier + 1][i]
            if None in (a, b, c, d):
                continue
            face = bm.faces.new((a, b, c, d))
            face.material_index = tier % 4
    # Outer wall.
    wall_ring = []
    for i in range(segments):
        ang = i / segments * math.tau
        wall_ring.append(bm.verts.new((math.cos(ang) * (rx + tiers * 1.15), math.sin(ang) * (rz + tiers * 1.15), 0.45 + tiers * 0.86 + 1.2)))
    for i in range(segments):
        j = (i + 1) % segments
        a, b = rings[tiers][i], rings[tiers][j]
        if a is None or b is None:
            continue
        wall_face = bm.faces.new((a, b, wall_ring[j], wall_ring[i]))
        wall_face.material_index = 4
    bm.to_mesh(mesh)
    bm.free()
    for color in seat_colors:
        mesh.materials.append(mat("seat", color, 0.5))
    mesh.materials.append(concrete)
    for poly in mesh.polygons:
        poly.use_smooth = True
    # Inner rail and south arch.
    for i in range(0, segments, 2):
        ang = i / segments * math.tau
        if abs(((ang + math.pi / 2 + math.pi) % math.tau) - math.pi) < 0.24:
            continue
        rail = cube("rail", (math.cos(ang) * (rx - 0.6), math.sin(ang) * (rz - 0.6), 1.05), (1.5, 0.05, 0.05), white, 0.01)
        rail.rotation_euler = (0, 0, ang + math.pi / 2)
    cube("arch_l", (-5.0, -rz + 0.4, 2.6), (0.38, 0.38, 2.6), white, 0.04)
    cube("arch_r", (5.0, -rz + 0.4, 2.6), (0.38, 0.38, 2.6), white, 0.04)
    cube("arch_top", (0, -rz + 0.4, 5.3), (5.5, 0.32, 0.32), red, 0.04)
    cube("arch_gold", (0, -rz + 0.4, 5.7), (5.8, 0.20, 0.12), gold, 0.02)
    cube("arch_sign", (0, -rz + 0.15, 5.3), (1.6, 0.05, 0.34), mat("sign", (0.16, 0.36, 0.72), 0.4), 0.02)
    export("stadium")


def build_ring():
    clear()
    sand = mat("sand", (0.86, 0.68, 0.38), 0.7)
    rim = mat("rim", (0.78, 0.22, 0.2), 0.5)
    cyl("sand", (0, 0, 0.04), 4.2, 0.08, sand, 40)
    bpy.ops.mesh.primitive_torus_add(major_radius=4.3, minor_radius=0.12, location=(0, 0, 0.1))
    torus = bpy.context.active_object
    assign(torus, rim)
    export("ring")


def main():
    build_ger()
    build_tent()
    build_cart(False)
    build_cart(True)
    build_crate()
    build_fence()
    build_ovoo()
    build_pine()
    build_arch()
    build_bunting()
    build_mountain()
    build_cloud()
    build_bench()
    build_rail()
    build_stadium()
    build_ring()
    print("PROPS DONE")


if __name__ == "__main__":
    main()
