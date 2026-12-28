# Placeholder crowd and police figures for Naadam Secret.
# Final models can replace these files at the same paths.
# Run: blender --background --python tools/blender_placeholder_cast.py
import math
import os

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "models", "characters")


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, color, rough=0.62):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    return m


def add(obj, material):
    obj.data.materials.append(material)
    return obj


def sphere(name, loc, scale, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    return add(obj, material)


def cube(name, loc, scale, material, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = rot
    return add(obj, material)


def cyl(name, loc, radius, depth, material, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=radius, depth=depth, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.rotation_euler = rot
    return add(obj, material)


def cone(name, loc, r1, depth, material):
    bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=r1, radius2=0.02, depth=depth, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    return add(obj, material)


SKIN = (0.86, 0.64, 0.46)
BOOT = (0.28, 0.16, 0.10)


def body_base(skin, cloth, wide=0.34, tall=0.72):
    sphere("head", (0, 0, 1.52), (0.16, 0.15, 0.18), skin)
    cube("torso", (0, 0, 1.05), (wide, 0.22, tall * 0.42), cloth)
    cube("leg_l", (-0.10, 0, 0.38), (0.09, 0.10, 0.38), cloth)
    cube("leg_r", (0.10, 0, 0.38), (0.09, 0.10, 0.38), cloth)
    cube("arm_l", (-wide - 0.08, 0, 1.08), (0.08, 0.08, 0.36), cloth)
    cube("arm_r", (wide + 0.08, 0, 1.08), (0.08, 0.08, 0.36), cloth)
    cube("boot_l", (-0.10, 0.04, 0.08), (0.10, 0.16, 0.08), mat("boot", BOOT))
    cube("boot_r", (0.10, 0.04, 0.08), (0.10, 0.16, 0.08), mat("boot2", BOOT))


def deel(color, sash, hat_color, wide=0.38, skirt=0.55):
    skin = mat("skin", SKIN)
    cloth = mat("deel", color)
    body_base(skin, cloth, wide=wide * 0.7, tall=0.7)
    # Long deel skirt and sleeves read as the crowd silhouette.
    cube("skirt", (0, 0, 0.62), (wide, 0.26, skirt), cloth)
    cube("sleeve_l", (-wide - 0.12, 0, 1.02), (0.16, 0.12, 0.42), cloth)
    cube("sleeve_r", (wide + 0.12, 0, 1.02), (0.16, 0.12, 0.42), cloth)
    cube("sash", (0, 0.02, 0.92), (wide + 0.02, 0.28, 0.08), mat("sash", sash))
    cube("collar", (0.08, 0.12, 1.28), (0.16, 0.06, 0.16), mat("collar", sash), rot=(0, 0, 0.4))
    return hat_color


def hat_pointed(color):
    cone("hat", (0, 0, 1.78), 0.20, 0.28, mat("hat", color))
    sphere("hat_knob", (0, 0, 1.94), (0.04, 0.04, 0.04), mat("knob", (0.85, 0.2, 0.15)))


def hat_wide(color):
    cyl("brim", (0, 0, 1.70), 0.28, 0.04, mat("brim", color))
    cyl("crown", (0, 0, 1.80), 0.14, 0.16, mat("crown", color))


def build_wrestler():
    skin = mat("skin", SKIN)
    red = mat("zodog", (0.72, 0.12, 0.12))
    blue = mat("shuudag", (0.12, 0.22, 0.62))
    sphere("head", (0, 0, 1.58), (0.18, 0.17, 0.18), skin)
    cube("chest", (0, 0, 1.18), (0.42, 0.26, 0.28), skin)
    cube("belly", (0, 0.02, 0.92), (0.38, 0.28, 0.22), skin)
    cube("zodog", (0, 0.08, 1.22), (0.44, 0.08, 0.16), red)
    cube("strap_l", (-0.16, 0.02, 1.28), (0.06, 0.22, 0.28), red)
    cube("strap_r", (0.16, 0.02, 1.28), (0.06, 0.22, 0.28), red)
    cube("shorts", (0, 0, 0.62), (0.36, 0.24, 0.18), blue)
    cube("leg_l", (-0.12, 0, 0.36), (0.12, 0.12, 0.28), skin)
    cube("leg_r", (0.12, 0, 0.36), (0.12, 0.12, 0.28), skin)
    cube("arm_l", (-0.48, 0, 1.16), (0.12, 0.12, 0.34), skin)
    cube("arm_r", (0.48, 0, 1.16), (0.12, 0.12, 0.34), skin)
    cube("boot_l", (-0.12, 0.05, 0.10), (0.13, 0.18, 0.10), mat("boot", BOOT))
    cube("boot_r", (0.12, 0.05, 0.10), (0.13, 0.18, 0.10), mat("boot2", BOOT))
    # Topknot.
    sphere("hair", (0, -0.02, 1.74), (0.08, 0.08, 0.06), mat("hair", (0.08, 0.06, 0.05)))


def build_police():
    skin = mat("skin", SKIN)
    navy = mat("uniform", (0.10, 0.16, 0.38))
    body_base(skin, navy, wide=0.28, tall=0.78)
    cube("jacket", (0, 0, 1.08), (0.32, 0.22, 0.36), navy)
    cube("belt", (0, 0.02, 0.86), (0.32, 0.24, 0.06), mat("belt", (0.08, 0.08, 0.08)))
    cube("badge", (0.10, 0.12, 1.18), (0.05, 0.02, 0.06), mat("badge", (0.85, 0.72, 0.22)))
    cyl("cap", (0, 0, 1.72), 0.17, 0.08, mat("cap", (0.08, 0.12, 0.28)))
    cube("visor", (0, 0.14, 1.68), (0.16, 0.08, 0.02), mat("visor", (0.05, 0.05, 0.06)))
    cube("stripe", (0, 0.0, 1.74), (0.18, 0.18, 0.02), mat("stripe", (0.75, 0.15, 0.12)))


def build_grandfather():
    deel((0.16, 0.34, 0.72), (0.85, 0.7, 0.25), (0.55, 0.42, 0.28), wide=0.40, skirt=0.62)
    hat_wide((0.42, 0.28, 0.16))
    sphere("beard", (0, 0.10, 1.38), (0.10, 0.08, 0.12), mat("beard", (0.85, 0.84, 0.80)))
    cube("brow", (0, 0.12, 1.58), (0.12, 0.03, 0.03), mat("brow", (0.8, 0.78, 0.74)))


def build_woman_green():
    deel((0.14, 0.48, 0.28), (0.90, 0.72, 0.22), (0.12, 0.36, 0.22), wide=0.36, skirt=0.66)
    hat_pointed((0.10, 0.32, 0.20))
    cube("braid_l", (-0.16, -0.02, 1.28), (0.05, 0.05, 0.28), mat("hair", (0.08, 0.05, 0.04)))
    cube("braid_r", (0.16, -0.02, 1.28), (0.05, 0.05, 0.28), mat("hair2", (0.08, 0.05, 0.04)))


def build_archer():
    deel((0.42, 0.18, 0.58), (0.82, 0.62, 0.18), (0.28, 0.12, 0.38), wide=0.34, skirt=0.58)
    hat_pointed((0.32, 0.14, 0.42))
    cube("quiver", (0.16, -0.16, 1.15), (0.06, 0.06, 0.28), mat("quiver", (0.35, 0.2, 0.1)))
    cyl("bow", (0.42, 0.08, 1.05), 0.02, 0.7, mat("bow", (0.4, 0.22, 0.1)), rot=(0.4, 0, 0.2))


def build_horse_trainer():
    deel((0.46, 0.28, 0.14), (0.25, 0.16, 0.08), (0.32, 0.2, 0.1), wide=0.38, skirt=0.60)
    hat_wide((0.28, 0.18, 0.10))
    cube("rope", (0.28, 0.1, 0.85), (0.04, 0.04, 0.35), mat("rope", (0.55, 0.4, 0.2)))


def build_seller():
    deel((0.86, 0.42, 0.12), (0.55, 0.22, 0.08), (0.7, 0.3, 0.1), wide=0.40, skirt=0.58)
    cube("apron", (0, 0.16, 0.78), (0.28, 0.04, 0.42), mat("apron", (0.92, 0.88, 0.78)))
    sphere("scarf", (0, 0.0, 1.68), (0.18, 0.17, 0.10), mat("scarf", (0.75, 0.22, 0.16)))
    cube("tray", (0.0, 0.28, 0.95), (0.28, 0.16, 0.04), mat("tray", (0.45, 0.28, 0.12)))


def build_young_man():
    deel((0.12, 0.52, 0.58), (0.9, 0.75, 0.2), (0.1, 0.3, 0.35), wide=0.32, skirt=0.48)
    hat_pointed((0.12, 0.38, 0.42))
    cube("phone", (0.28, 0.12, 1.05), (0.04, 0.02, 0.08), mat("phone", (0.1, 0.1, 0.12)))


def build_young_woman():
    deel((0.82, 0.28, 0.52), (0.95, 0.78, 0.3), (0.7, 0.2, 0.4), wide=0.32, skirt=0.55)
    hat_pointed((0.72, 0.22, 0.42))
    cube("braid_l", (-0.15, -0.04, 1.22), (0.045, 0.045, 0.32), mat("hair", (0.1, 0.06, 0.04)))
    cube("braid_r", (0.15, -0.04, 1.22), (0.045, 0.045, 0.32), mat("hair2", (0.1, 0.06, 0.04)))


BUILDERS = {
    "wrestler": build_wrestler,
    "police": build_police,
    "grandfather_blue": build_grandfather,
    "woman_green": build_woman_green,
    "archer": build_archer,
    "horse_trainer": build_horse_trainer,
    "khuushuur_seller": build_seller,
    "young_man": build_young_man,
    "young_woman": build_young_woman,
}


def export_one(name, builder):
    reset()
    builder()
    # Join into one object so the drop-in file stays a single mesh root.
    bpy.ops.object.select_all(action="SELECT")
    bpy.context.view_layer.objects.active = bpy.context.selected_objects[0]
    bpy.ops.object.join()
    obj = bpy.context.active_object
    obj.name = name
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    # Origin at the feet.
    bpy.context.scene.cursor.location = (0, 0, 0)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    path = os.path.join(OUT, name + ".glb")
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        export_apply=True,
        export_yup=True,
        export_animations=False,
    )
    print("WROTE", path)


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, builder in BUILDERS.items():
        export_one(name, builder)


if __name__ == "__main__":
    main()
