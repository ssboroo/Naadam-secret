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
    white = mat("felt", (0.96, 0.95, 0.91), 0.7)
    wood = mat("wood", (0.55, 0.32, 0.16), 0.6)
    red = mat("band", (0.82, 0.18, 0.2), 0.5)
    blue = mat("band2", (0.16, 0.38, 0.78), 0.5)
    gold = mat("gold", (0.92, 0.7, 0.22), 0.45)
    wall = cyl("wall", (0, 0, 1.15), 2.15, 2.3, white, 32)
    bevel(wall, 0.03, 2)
    roof = cyl("roof", (0, 0, 2.42), 2.28, 0.28, white, 32)
    dome = sphere("dome", (0, 0, 2.55), 2.25, white, (1, 1, 0.55))
    band = cyl("band", (0, 0, 1.55), 2.18, 0.28, red, 32)
    band2 = cyl("band2", (0, 0, 1.22), 2.18, 0.12, blue, 32)
    crown = cyl("crown", (0, 0, 3.35), 0.38, 0.16, gold, 16)
    door = cube("door", (0, -2.12, 0.95), (0.42, 0.06, 0.85), wood, 0.03)
    frame = cube("frame", (0, -2.08, 0.98), (0.52, 0.04, 0.95), gold, 0.02)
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
    stone = mat("stone", (0.72, 0.7, 0.66), 0.7)
    blue = mat("cloth", (0.2, 0.45, 0.86), 0.5)
    wood = mat("wood", (0.5, 0.3, 0.16), 0.55)
    mound = sphere("mound", (0, 0, 0.35), 1.3, stone, (1.2, 1.2, 0.45))
    z = 0.7
    for i, r in enumerate((0.55, 0.42, 0.3, 0.2)):
        sphere("rock", (0.05 * (i % 2), 0.04 * i, z), r, stone, (1, 1, 0.7))
        z += r * 0.7
    cyl("pole", (0, 0, 1.7), 0.05, 1.6, wood, 8)
    cube("flag", (0.35, 0, 2.25), (0.32, 0.02, 0.18), blue, 0.01)
    export("ovoo")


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
    concrete = mat("concrete", (0.93, 0.9, 0.82), 0.62)
    colors = [
        mat("red", (0.86, 0.22, 0.24), 0.5),
        mat("blue", (0.18, 0.4, 0.82), 0.5),
        mat("gold", (0.94, 0.72, 0.18), 0.5),
        mat("green", (0.18, 0.62, 0.4), 0.5),
    ]
    white = mat("rail", (0.97, 0.97, 0.95), 0.4)
    # Oval bowl, open at the south entrance.
    segments = 36
    rx, rz = 30.0, 34.0
    for i in range(segments):
        a0 = (i / segments) * math.tau
        # Leave a south gap around -pi/2.
        if abs(((a0 + math.pi / 2 + math.pi) % math.tau) - math.pi) < 0.28:
            continue
        x = math.cos(a0) * rx
        y = math.sin(a0) * rz
        yaw = a0 + math.pi / 2
        for tier in range(6):
            seat = cube(
                "seat",
                (x + math.cos(a0) * tier * 1.05, y + math.sin(a0) * tier * 1.05, 0.55 + tier * 0.85),
                (2.7, 0.62, 0.38),
                colors[(i + tier) % 4],
                0.06,
            )
            seat.rotation_euler = (0, 0, yaw)
        wall = cube(
            "wall",
            (x + math.cos(a0) * 6.2, y + math.sin(a0) * 6.2, 3.3),
            (2.8, 0.32, 3.3),
            concrete,
            0.05,
        )
        wall.rotation_euler = (0, 0, yaw)
        rail = cube(
            "rail",
            (x - math.cos(a0) * 0.7, y - math.sin(a0) * 0.7, 1.15),
            (2.4, 0.05, 0.05),
            white,
            0.01,
        )
        rail.rotation_euler = (0, 0, yaw)
    # Entrance arch at the south gap.
    arch_l = cube("arch_l", (-4.2, -rz + 0.4, 2.2), (0.35, 0.35, 2.2), white, 0.05)
    arch_r = cube("arch_r", (4.2, -rz + 0.4, 2.2), (0.35, 0.35, 2.2), white, 0.05)
    cube("arch_top", (0, -rz + 0.4, 4.4), (4.6, 0.35, 0.28), colors[0], 0.05)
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
