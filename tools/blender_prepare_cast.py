# Prepare TRELLIS crowd models for Naadam Secret.
# Projects the approved reference image onto the front, blends baked vertex
# colors on the sides and back, then rigs and animates each character.
# Uses Blender only. No nvdiffrast or diff-gaussian-rasterization.
#
# blender --background --python tools/blender_prepare_cast.py -- --only wrestler
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = "/tmp/naadam-models/naadam_models"
INPUT_DIR = "/tmp/naadam-inputs"
OUT_CHAR = os.path.join(ROOT, "assets", "models", "characters")
OUT_PROP = os.path.join(ROOT, "assets", "models", "props")
PREVIEW = "/tmp/naadam-cast-preview"

CHARACTERS = {
    "wrestler": ("wrestler", 1.52),
    "grandfather_blue": ("visitor_blue_deel", 1.62),
    "woman_green": ("visitor_green_deel", 1.58),
    "police": ("police", 1.82),
    "archer": ("archer", 1.72),
    "horse_trainer": ("horse_trainer", 1.74),
    "khuushuur_seller": ("khuushuur_seller", 1.58),
    "young_man": ("young_man", 1.70),
    "young_woman": ("young_woman", 1.62),
}
PROPS = {
    "ger": ("prop_ger", 3.4),
    "food_stall": ("prop_food_stall", 2.6),
    "banner": ("prop_banner", 4.2),
}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.engine = "CYCLES"
    bpy.context.scene.cycles.samples = 8
    bpy.context.scene.cycles.device = "CPU"


def import_glb(path):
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
    return obj


def cleanup(obj, target_faces):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.0008)
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.mesh.delete_loose()
    bpy.ops.object.mode_set(mode="OBJECT")
    faces = max(1, len(obj.data.polygons))
    if faces > target_faces:
        mod = obj.modifiers.new("decimate", "DECIMATE")
        mod.ratio = target_faces / float(faces)
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.shade_smooth()


def normalize_character(obj, height):
    bpy.context.view_layer.objects.active = obj
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    span = max(zs) - min(zs)
    scale = height / max(span, 0.001)
    obj.scale = (scale, scale, scale)
    bpy.ops.object.transform_apply(scale=True)
    zs = [v.co.z for v in obj.data.vertices]
    obj.location.z -= min(zs)
    bpy.ops.object.transform_apply(location=True)
    # Center on X/Y.
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    obj.location.x -= (min(xs) + max(xs)) * 0.5
    obj.location.y -= (min(ys) + max(ys)) * 0.5
    bpy.ops.object.transform_apply(location=True)


def normalize_prop(obj, width):
    bpy.context.view_layer.objects.active = obj
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    span = max(max(xs) - min(xs), max(ys) - min(ys))
    scale = width / max(span, 0.001)
    obj.scale = (scale, scale, scale)
    bpy.ops.object.transform_apply(scale=True)
    zs = [v.co.z for v in obj.data.vertices]
    obj.location.z -= min(zs)
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    obj.location.x -= (min(xs) + max(xs)) * 0.5
    obj.location.y -= (min(ys) + max(ys)) * 0.5
    bpy.ops.object.transform_apply(location=True)


def image_pixels(path):
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, img.channels)
    return img, px


def content_bbox(px, mode):
    rgb = px[:, :, :3]
    if mode == "black":
        mask = rgb.max(axis=2) > 0.08
    else:
        # Reference sheets use a near-white backdrop. A loose cutoff treated the
        # whole frame as content and pushed the projection into the margins.
        mx = rgb.max(axis=2)
        mn = rgb.min(axis=2)
        mask = np.logical_or(mn < 0.90, (mx - mn) > 0.06)
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return 0, 0, px.shape[1] - 1, px.shape[0] - 1
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def aligned_bbox(pre_px, ref_px):
    """Map the mesh through the preprocessed silhouette onto the reference frame.

    The approved reference and the TRELLIS input share a pose. If their content
    boxes differ, the reference box is still the paint source, scaled so the
    preprocessed silhouette and the reference silhouette occupy the same place.
    """
    pre_mode = "black" if float(pre_px[:, :, :3].mean()) < 0.45 else "white"
    px0, py0, px1, py1 = content_bbox(pre_px, pre_mode)
    rx0, ry0, rx1, ry1 = content_bbox(ref_px, "white")
    print("ALIGN pre", px0, py0, px1, py1, "ref", rx0, ry0, rx1, ry1)
    # Sample coordinates are in reference pixels. Use the reference content box
    # so the painted figure fills the mesh, which was built from the preprocessed view.
    return rx0, ry0, rx1, ry1


def add_lod(obj, arm):
    """Keep a lighter copy for distance. Godot also builds mesh LODs on import."""
    lod = obj.copy()
    lod.data = obj.data.copy()
    lod.name = obj.name + "_lod"
    bpy.context.scene.collection.objects.link(lod)
    bpy.context.view_layer.objects.active = lod
    lod.select_set(True)
    faces = max(1, len(lod.data.polygons))
    if faces > 2800:
        mod = lod.modifiers.new("lod_decimate", "DECIMATE")
        mod.ratio = 2800 / float(faces)
        bpy.ops.object.modifier_apply(modifier=mod.name)
    lod.parent = arm
    # Distance mesh stays in the file; the game shows the full mesh up close.
    lod.hide_render = True
    lod.hide_viewport = True
    print("LOD", lod.name, "faces", len(lod.data.polygons))
    bpy.context.view_layer.objects.active = obj


def bounds(obj):
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    return min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)


def make_camera(obj, front_sign):
    xmin, xmax, ymin, ymax, zmin, zmax = bounds(obj)
    cam_data = bpy.data.cameras.new("projcam")
    cam_data.type = "ORTHO"
    height = zmax - zmin
    width = xmax - xmin
    cam_data.ortho_scale = max(height, width) * 1.08
    cam = bpy.data.objects.new("projcam", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    # Blender camera looks down local -Z. Place it on the chosen front side.
    dist = 4.0
    cam.location = (0.0, front_sign * dist, (zmin + zmax) * 0.5)
    cam.rotation_euler = (math.radians(90.0), 0.0, 0.0 if front_sign < 0 else math.radians(180.0))
    bpy.context.scene.camera = cam
    # matrix_world stays at the origin until the view layer is evaluated.
    # Projection that reads a stale matrix paints the reference onto the wrong place.
    bpy.context.view_layer.update()
    return cam


def choose_front(obj, preprocessed_path):
    # Compare a cheap silhouette: count vertices facing each Y side is not enough.
    # Render small masks from both sides and pick the closer match to the preprocessed alpha.
    _img, px = image_pixels(preprocessed_path)
    x0, y0, x1, y1 = content_bbox(px, "black")
    ref = px[y0:y1 + 1, x0:x1 + 1, :3].max(axis=2) > 0.08
    best_sign = -1
    best_score = -1.0
    scene = bpy.context.scene
    scene.render.resolution_x = 96
    scene.render.resolution_y = 96
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    for sign in (-1, 1):
        cam = make_camera(obj, sign)
        path = os.path.join(PREVIEW, "mask_%d.png" % sign)
        scene.render.filepath = path
        # Workbench is enough for a mask and much faster than Cycles.
        scene.render.engine = "BLENDER_WORKBENCH"
        bpy.ops.render.render(write_still=True)
        scene.render.engine = "CYCLES"
        mask_img = bpy.data.images.load(path)
        mw, mh = mask_img.size
        mp = np.array(mask_img.pixels[:], dtype=np.float32).reshape(mh, mw, mask_img.channels)
        alpha = mp[:, :, 3] > 0.2 if mp.shape[2] == 4 else mp[:, :, :3].max(axis=2) > 0.05
        # Resize reference mask to 96 by nearest sampling.
        ref_small = np.zeros((96, 96), dtype=bool)
        rh, rw = ref.shape
        for y in range(96):
            for x in range(96):
                ref_small[y, x] = ref[min(rh - 1, int(y * rh / 96)), min(rw - 1, int(x * rw / 96))]
        inter = np.logical_and(alpha, ref_small).sum()
        union = np.logical_or(alpha, ref_small).sum()
        score = float(inter) / float(max(1, union))
        print("FRONT", sign, "iou", round(score, 3))
        if score > best_score:
            best_score = score
            best_sign = sign
        bpy.data.objects.remove(cam, do_unlink=True)
    return best_sign


def repair_mesh(obj):
    """Make the mesh exportable. A UV layer shorter than the loop list makes glTF drop the primitive."""
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    me = obj.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv = me.uv_layers.get("UVMap") or me.uv_layers[0]
    if len(uv.data) != len(me.loops):
        print("REPAIR uv", len(uv.data), "loops", len(me.loops))
        me.uv_layers.remove(uv)
        me.uv_layers.new(name="UVMap")
    me.validate(verbose=True)
    me.update()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.delete_loose()
    bpy.ops.mesh.dissolve_degenerate(threshold=0.00005)
    bpy.ops.mesh.quads_convert_to_tris(quad_method="BEAUTY", ngon_method="BEAUTY")
    bpy.ops.object.mode_set(mode="OBJECT")
    me = obj.data
    me.validate(verbose=True)
    if me.uv_layers and len(me.uv_layers.active.data) != len(me.loops):
        print("REPAIR uv still mismatched", len(me.uv_layers.active.data), len(me.loops))
    print("REPAIR", obj.name, "verts", len(me.vertices), "polys", len(me.polygons), "loops", len(me.loops), "valid", not me.validate())


def unwrap(obj):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    if not obj.data.uv_layers:
        obj.data.uv_layers.new(name="UVMap")
    obj.data.uv_layers.active = obj.data.uv_layers["UVMap"]
    if len(obj.data.uv_layers.active.data) != len(obj.data.loops):
        obj.data.uv_layers.remove(obj.data.uv_layers.active)
        obj.data.uv_layers.new(name="UVMap")
        obj.data.uv_layers.active = obj.data.uv_layers["UVMap"]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.012)
    bpy.ops.object.mode_set(mode="OBJECT")
    if len(obj.data.uv_layers.active.data) != len(obj.data.loops):
        print("UNWRAP uv mismatch", len(obj.data.uv_layers.active.data), len(obj.data.loops))
        repair_mesh(obj)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.012)
        bpy.ops.object.mode_set(mode="OBJECT")


def layout_front_uvs(obj, cam):
    """Give front faces a large projected island so the reference stays sharp."""
    mesh = obj.data
    uv = mesh.uv_layers["UVMap"]
    cam_inv = cam.matrix_world.inverted()
    view = (cam.matrix_world.to_quaternion() @ Vector((0.0, 0.0, -1.0))).normalized()
    xs = []
    ys = []
    for vert in mesh.vertices:
        local = cam_inv @ (obj.matrix_world @ vert.co)
        xs.append(local.x)
        ys.append(local.y)
    xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
    rot = obj.matrix_world.to_3x3()
    front_polys = set()
    for poly in mesh.polygons:
        normal = (rot @ poly.normal).normalized()
        if normal.dot(-view) > 0.18:
            front_polys.add(poly.index)
    # Keep side and back islands in the right strip.
    for poly in mesh.polygons:
        if poly.index in front_polys:
            continue
        for li in poly.loop_indices:
            u, v = uv.data[li].uv
            uv.data[li].uv = (0.64 + u * 0.34, 0.02 + v * 0.96)
    for poly in mesh.polygons:
        if poly.index not in front_polys:
            continue
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            local = cam_inv @ (obj.matrix_world @ mesh.vertices[vi].co)
            cu = (local.x - xmin) / max(0.0001, xmax - xmin)
            cv = (local.y - ymin) / max(0.0001, ymax - ymin)
            uv.data[li].uv = (0.02 + cu * 0.58, 0.02 + cv * 0.96)


def ensure_image(name, size=1024):
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    img = bpy.data.images.new(name, width=size, height=size, alpha=False)
    img.generated_color = (0.5, 0.5, 0.5, 1)
    return img


def bake_emit(obj, img, build_material):
    mat = bpy.data.materials.new("bake_mat")
    mat.use_nodes = True
    build_material(mat)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    nodes = mat.node_tree.nodes
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = img
    nodes.active = tex
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.context.scene.render.engine = "CYCLES"
    bpy.context.scene.cycles.samples = 4
    bpy.ops.object.bake(type="EMIT", margin=8, use_clear=True)
    return img


def _corner_colors(obj):
    attr = obj.data.color_attributes.get("Col")
    colors = []
    if attr is None:
        return None
    if attr.domain == "POINT":
        for loop in obj.data.loops:
            colors.append(attr.data[loop.vertex_index].color[:3])
    else:
        for item in attr.data:
            colors.append(item.color[:3])
    return colors


def rasterize_albedo(obj, cam, ref_path, bbox, size=1024):
    """Rasterize UVs in software. Cycles bake writes black in this environment."""
    mesh = obj.data
    uv_layer = mesh.uv_layers["UVMap"]
    colors = _corner_colors(obj)
    _ref_img, ref_px = image_pixels(ref_path)
    rh, rw = ref_px.shape[0], ref_px.shape[1]
    atlas = np.zeros((size, size, 3), dtype=np.float32)
    filled = np.zeros((size, size), dtype=bool)
    cam_inv = cam.matrix_world.inverted()
    view = (cam.matrix_world.to_quaternion() @ Vector((0.0, 0.0, -1.0))).normalized()
    # Align the mesh silhouette to the reference silhouette, using camera-space bounds.
    cam_xs = []
    cam_ys = []
    for vert in mesh.vertices:
        local = cam_inv @ (obj.matrix_world @ vert.co)
        cam_xs.append(local.x)
        cam_ys.append(local.y)
    cam_xmin, cam_xmax = min(cam_xs), max(cam_xs)
    cam_ymin, cam_ymax = min(cam_ys), max(cam_ys)
    x0, y0, x1, y1 = bbox
    # A small margin keeps boots and hats from landing on the silhouette edge.
    pad_x = max(2, int((x1 - x0) * 0.02))
    pad_y = max(2, int((y1 - y0) * 0.02))
    x0 = max(0, x0 - pad_x)
    y0 = max(0, y0 - pad_y)
    x1 = min(rw - 1, x1 + pad_x)
    y1 = min(rh - 1, y1 + pad_y)
    rot = obj.matrix_world.to_3x3()

    def sample_ref(u, v):
        px = int(np.clip(u, 0, 1) * (rw - 1))
        py = int(np.clip(v, 0, 1) * (rh - 1))
        return ref_px[py, px, :3]

    for poly in mesh.polygons:
        loops = list(poly.loop_indices)
        if len(loops) < 3:
            continue
        for fan in range(1, len(loops) - 1):
            tri = (loops[0], loops[fan], loops[fan + 1])
            uvs = [uv_layer.data[li].uv for li in tri]
            pts = []
            norms = []
            cols = []
            for li in tri:
                vi = mesh.loops[li].vertex_index
                pts.append(obj.matrix_world @ mesh.vertices[vi].co)
                norms.append((rot @ mesh.vertices[vi].normal).normalized())
                if colors is None:
                    cols.append((0.6, 0.5, 0.4))
                else:
                    cols.append(colors[li])
            _raster_tri(atlas, filled, size, uvs, pts, norms, cols, cam_inv, view, cam_xmin, cam_xmax, cam_ymin, cam_ymax, x0, y0, x1, y1, rw, rh, sample_ref)

    atlas, filled = _dilate(atlas, filled, 12)
    atlas = _fill_dark(atlas, filled)
    atlas = _flood_empty(atlas, filled)
    img = bpy.data.images.new(obj.name + "_albedo", width=size, height=size, alpha=False)
    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = atlas
    img.pixels = rgba.reshape(-1).tolist()
    return img


def _raster_tri(atlas, filled, size, uvs, pts, norms, cols, cam_inv, view, cam_xmin, cam_xmax, cam_ymin, cam_ymax, x0, y0, x1, y1, rw, rh, sample_ref):
    pix = [(uv[0] * (size - 1), uv[1] * (size - 1)) for uv in uvs]
    minx = max(0, int(min(p[0] for p in pix)))
    maxx = min(size - 1, int(max(p[0] for p in pix)) + 1)
    miny = max(0, int(min(p[1] for p in pix)))
    maxy = min(size - 1, int(max(p[1] for p in pix)) + 1)
    ax, ay = pix[0]
    bx, by = pix[1]
    cx, cy = pix[2]
    denom = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(denom) < 1e-8:
        return
    for y in range(miny, maxy + 1):
        for x in range(minx, maxx + 1):
            w0 = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / denom
            w1 = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / denom
            w2 = 1.0 - w0 - w1
            if w0 < -0.01 or w1 < -0.01 or w2 < -0.01:
                continue
            pos = pts[0] * w0 + pts[1] * w1 + pts[2] * w2
            normal = (norms[0] * w0 + norms[1] * w1 + norms[2] * w2).normalized()
            vc = (
                cols[0][0] * w0 + cols[1][0] * w1 + cols[2][0] * w2,
                cols[0][1] * w0 + cols[1][1] * w1 + cols[2][1] * w2,
                cols[0][2] * w0 + cols[1][2] * w1 + cols[2][2] * w2,
            )
            local = cam_inv @ pos
            cu = (local.x - cam_xmin) / max(0.0001, cam_xmax - cam_xmin)
            cv = (local.y - cam_ymin) / max(0.0001, cam_ymax - cam_ymin)
            ref_u = (x0 + cu * (x1 - x0)) / rw
            ref_v = (y0 + cv * (y1 - y0)) / rh
            ref = sample_ref(ref_u, ref_v)
            facing = max(0.0, normal.dot(-view))
            background = min(float(ref[0]), float(ref[1]), float(ref[2])) > 0.90
            # TRELLIS vertex colors go black in folds and on the inner skirt.
            # Those faces show up as holes as soon as a walk cycle opens the cloth.
            if max(vc) < 0.06:
                if not background:
                    vc = (float(ref[0]), float(ref[1]), float(ref[2]))
                else:
                    vc = (0.42, 0.28, 0.24)
            # Front faces take the reference image. Sides blend, and the back keeps vertex color.
            weight = max(0.0, min(1.0, (facing - 0.02) / 0.28))
            if background or cu < -0.02 or cu > 1.02 or cv < -0.02 or cv > 1.02:
                weight = 0.0
            elif facing > 0.45 and not background:
                weight = 1.0
            atlas[y, x, 0] = vc[0] * (1.0 - weight) + ref[0] * weight
            atlas[y, x, 1] = vc[1] * (1.0 - weight) + ref[1] * weight
            atlas[y, x, 2] = vc[2] * (1.0 - weight) + ref[2] * weight
            # Pure black is a hole, not cloth. Leave it unfilled so dilation paints it.
            if max(atlas[y, x, 0], atlas[y, x, 1], atlas[y, x, 2]) >= 0.03:
                filled[y, x] = True


def _flood_empty(atlas, filled):
    """Push painted color into every empty texel so a revealed fold never samples black."""
    out = atlas.copy()
    mask = filled.copy()
    # One-pixel growth. Jumping by powers of two leaves unfilled gaps.
    for _ in range(out.shape[0]):
        if bool(mask.all()):
            break
        grown = mask.copy()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            shifted_mask = np.zeros_like(mask)
            shifted_src = np.zeros_like(out)
            ys = slice(max(0, dy), mask.shape[0] + min(0, dy))
            xs = slice(max(0, dx), mask.shape[1] + min(0, dx))
            yd = slice(max(0, -dy), mask.shape[0] + min(0, -dy))
            xd = slice(max(0, -dx), mask.shape[1] + min(0, -dx))
            shifted_mask[yd, xd] = mask[ys, xs]
            shifted_src[yd, xd] = out[ys, xs]
            take = np.logical_and(~grown, shifted_mask)
            out[take] = shifted_src[take]
            grown[take] = True
        if np.array_equal(grown, mask):
            break
        mask = grown
    return out


def _fill_dark(atlas, filled):
    """Replace leftover black texels inside the painted islands so seams do not show as holes."""
    dark = np.logical_and(filled, atlas.max(axis=2) < 0.04)
    if not np.any(dark):
        return atlas
    out = atlas.copy()
    mask = np.logical_and(filled, ~dark)
    for _ in range(8):
        grown = mask.copy()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            shifted = np.roll(mask, shift=(dy, dx), axis=(0, 1))
            take = np.logical_and(dark, np.logical_and(~grown, shifted))
            src = np.roll(out, shift=(dy, dx), axis=(0, 1))
            out[take] = src[take]
            grown[take] = True
        mask = grown
        dark = np.logical_and(dark, ~mask)
        if not np.any(dark):
            break
    return out


def _dilate(atlas, filled, steps):
    out = atlas.copy()
    mask = filled.copy()
    for _ in range(steps):
        grown = mask.copy()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            shifted = np.roll(mask, shift=(dy, dx), axis=(0, 1))
            take = np.logical_and(~grown, shifted)
            src = np.roll(out, shift=(dy, dx), axis=(0, 1))
            out[take] = src[take]
            grown[take] = True
        mask = grown
    return out, mask


def bake_projection(obj, img, ref_path, cam, bbox, ref_size):
    # Remap camera-projected coordinates into the reference content box.
    def build(mat):
        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        nodes.clear()
        texcoord = nodes.new("ShaderNodeTexCoord")
        texcoord.object = cam
        mapping = nodes.new("ShaderNodeMapping")
        # Camera coords are roughly -1..1 in the view. Convert later in numpy if bake
        # of window coords is unreliable; here we bake generated camera UVs via UV project.
        uv = nodes.new("ShaderNodeUVMap")
        uv.uv_map = "FrontProj"
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(ref_path)
        tex.extension = "EXTEND"
        emit = nodes.new("ShaderNodeEmission")
        out = nodes.new("ShaderNodeOutputMaterial")
        links.new(uv.outputs["UV"], tex.inputs["Vector"])
        links.new(tex.outputs["Color"], emit.inputs["Color"])
        links.new(emit.outputs["Emission"], out.inputs["Surface"])
    # Build a front projection UV that matches the reference content box.
    if "FrontProj" not in obj.data.uv_layers:
        obj.data.uv_layers.new(name="FrontProj")
    obj.data.uv_layers.active = obj.data.uv_layers["FrontProj"]
    bpy.context.scene.camera = cam
    # Use the 3D view projection operator through the camera.
    for area in bpy.context.screen.areas if bpy.context.screen else []:
        pass
    project_from_camera(obj, cam, bbox, ref_size)
    obj.data.uv_layers.active = obj.data.uv_layers["UVMap"]
    return bake_emit(obj, img, build)


def project_from_camera(obj, cam, bbox, ref_size):
    # Manual orthographic projection into the reference image's content box.
    uv_layer = obj.data.uv_layers["FrontProj"]
    xmin, xmax, ymin, ymax, zmin, zmax = bounds(obj)
    # Camera looks from its location toward the mesh. Use camera matrix.
    cam_inv = cam.matrix_world.inverted()
    ortho = cam.data.ortho_scale
    aspect = 1.0
    x0, y0, x1, y1 = bbox
    rw, rh = ref_size
    # Image pixels in Blender are bottom-up.
    for poly in obj.data.polygons:
        for li in poly.loop_indices:
            vi = obj.data.loops[li].vertex_index
            co = obj.matrix_world @ obj.data.vertices[vi].co
            local = cam_inv @ co
            # Camera local: x right, y up, -z forward.
            u = 0.5 + (local.x / ortho) * aspect
            v = 0.5 + (local.y / ortho)
            # Map the camera frame onto the reference content box.
            px = x0 + u * (x1 - x0)
            py = y0 + v * (y1 - y0)
            uv_layer.data[li].uv = (px / rw, py / rh)


def bake_facing(obj, img, cam):
    view = (cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))).normalized()
    # Store facing in a vertex color, then bake it.
    mesh = obj.data
    if "Facing" in mesh.color_attributes:
        mesh.color_attributes.remove(mesh.color_attributes["Facing"])
    attr = mesh.color_attributes.new("Facing", "FLOAT_COLOR", "POINT")
    for i, vert in enumerate(mesh.vertices):
        n = (obj.matrix_world.to_3x3() @ vert.normal).normalized()
        facing = max(0.0, n.dot(-view))
        attr.data[i].color = (facing, facing, facing, 1)

    def build(mat):
        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        nodes.clear()
        attr_node = nodes.new("ShaderNodeAttribute")
        attr_node.attribute_name = "Facing"
        emit = nodes.new("ShaderNodeEmission")
        out = nodes.new("ShaderNodeOutputMaterial")
        links.new(attr_node.outputs["Color"], emit.inputs["Color"])
        links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return bake_emit(obj, img, build)


def blend_maps(vc_img, pr_img, face_img, out_path):
    w, h = vc_img.size
    vc = np.array(vc_img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    pr = np.array(pr_img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    fc = np.array(face_img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    facing = fc[:, :, 0]
    rgb = pr[:, :, :3]
    # Reference background is near white. Those samples are not usable paint.
    background = rgb.min(axis=2) > 0.90
    weight = np.clip((facing - 0.18) / 0.42, 0.0, 1.0)
    weight = weight * (~background)
    weight = weight[:, :, None]
    out = vc.copy()
    out[:, :, :3] = vc[:, :, :3] * (1.0 - weight) + pr[:, :, :3] * weight
    out[:, :, 3] = 1.0
    img = bpy.data.images.new("baked_albedo", width=w, height=h, alpha=False)
    img.pixels = out.reshape(-1).tolist()
    img.filepath_raw = out_path
    img.file_format = "PNG"
    img.save()
    return img


def assign_albedo(obj, img):
    mat = bpy.data.materials.new(obj.name + "_mat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = img
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.62
    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    obj.data.uv_layers.active = obj.data.uv_layers["UVMap"]
    # Vertex colors are blotchy. The baked albedo replaces them.
    while obj.data.color_attributes:
        obj.data.color_attributes.remove(obj.data.color_attributes[0])


def add_rig(obj):
    xmin, xmax, ymin, ymax, zmin, zmax = bounds(obj)
    h = zmax - zmin
    arm_data = bpy.data.armatures.new("Armature")
    arm = bpy.data.objects.new("Armature", arm_data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")

    def bone(name, head, tail, parent=None):
        b = arm_data.edit_bones.new(name)
        b.head = head
        b.tail = tail
        if parent:
            b.parent = arm_data.edit_bones[parent]
        return b

    bone("root", (0, 0, 0), (0, 0, 0.08 * h))
    bone("hips", (0, 0, 0.46 * h), (0, 0, 0.56 * h), "root")
    bone("spine", (0, 0, 0.56 * h), (0, 0, 0.68 * h), "hips")
    bone("chest", (0, 0, 0.68 * h), (0, 0, 0.78 * h), "spine")
    bone("neck", (0, 0, 0.78 * h), (0, 0, 0.86 * h), "chest")
    bone("head", (0, 0, 0.86 * h), (0, 0, 0.98 * h), "neck")
    # Place limb bones from the mesh so A-pose and T-pose characters both fit.
    arm_l = _limb_point(obj, 1, 0.62 * h, 0.86 * h)
    arm_r = _limb_point(obj, -1, 0.62 * h, 0.86 * h)
    shoulder = 0.14 * h
    # Elbow sits halfway from the shoulder to the hand. Using a fraction of the
    # hand position folded the arm inward whenever the hands were close to the torso.
    elbow_l = shoulder + (arm_l[0] - shoulder) * 0.5
    elbow_r = -shoulder + (arm_r[0] + shoulder) * 0.5
    if arm_l[0] < shoulder + 0.08 * h:
        arm_l = (shoulder + 0.22 * h, arm_l[1], arm_l[2])
        elbow_l = shoulder + 0.11 * h
    if arm_r[0] > -shoulder - 0.08 * h:
        arm_r = (-shoulder - 0.22 * h, arm_r[1], arm_r[2])
        elbow_r = -shoulder - 0.11 * h
    bone("upper_arm.L", (shoulder, arm_l[1] * 0.3, arm_l[2]), (elbow_l, arm_l[1], arm_l[2]), "chest")
    bone("forearm.L", (elbow_l, arm_l[1], arm_l[2]), (arm_l[0], arm_l[1], arm_l[2]), "upper_arm.L")
    bone("upper_arm.R", (-shoulder, arm_r[1] * 0.3, arm_r[2]), (elbow_r, arm_r[1], arm_r[2]), "chest")
    bone("forearm.R", (elbow_r, arm_r[1], arm_r[2]), (arm_r[0], arm_r[1], arm_r[2]), "upper_arm.R")
    leg_l = _leg_point(obj, 1)
    leg_r = _leg_point(obj, -1)
    bone("thigh.L", (leg_l[0], leg_l[1], 0.48 * h), (leg_l[0], leg_l[1], 0.27 * h), "hips")
    bone("shin.L", (leg_l[0], leg_l[1], 0.27 * h), (leg_l[0], leg_l[1], 0.07 * h), "thigh.L")
    bone("foot.L", (leg_l[0], leg_l[1], 0.07 * h), (leg_l[0], leg_l[1] - 0.08 * h, 0.02 * h), "shin.L")
    bone("thigh.R", (leg_r[0], leg_r[1], 0.48 * h), (leg_r[0], leg_r[1], 0.27 * h), "hips")
    bone("shin.R", (leg_r[0], leg_r[1], 0.27 * h), (leg_r[0], leg_r[1], 0.07 * h), "thigh.R")
    bone("foot.R", (leg_r[0], leg_r[1], 0.07 * h), (leg_r[0], leg_r[1] - 0.08 * h, 0.02 * h), "shin.R")
    bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    stabilize_weights(obj)
    return arm


def _group_weight(vert, group_index):
    for item in vert.groups:
        if item.group == group_index:
            return item.weight
    return 0.0


def stabilize_weights(obj):
    """Bind deel hems and skirts to the hips, and keep only the legs on the leg bones."""
    zs = [v.co.z for v in obj.data.vertices]
    zmin = min(zs)
    h = max(zs) - zmin

    def boot_axis(side):
        pts = [v.co for v in obj.data.vertices if v.co.z < zmin + 0.12 * h and v.co.x * side > 0.01]
        if not pts:
            return side * 0.10 * h, 0.0, 0.07 * h
        x = sum(p.x for p in pts) / len(pts)
        y = sum(p.y for p in pts) / len(pts)
        radius = max(0.045 * h, max(((p.x - x) ** 2 + (p.y - y) ** 2) ** 0.5 for p in pts) * 1.05)
        return x, y, radius

    left = boot_axis(1)
    right = boot_axis(-1)
    mid_pts = [v.co for v in obj.data.vertices if zmin + 0.30 * h < v.co.z < zmin + 0.42 * h and abs(v.co.x) < 0.28 * h]
    boot_span = abs(left[0]) + abs(right[0]) + left[2] + right[2]
    body_span = (max(p.x for p in mid_pts) - min(p.x for p in mid_pts)) if mid_pts else boot_span
    skirted = body_span > max(0.42 * h, boot_span * 1.15)
    hips = obj.vertex_groups.get("hips")
    if hips is None:
        return
    leg_names = ("thigh.L", "thigh.R", "shin.L", "shin.R", "foot.L", "foot.R")
    arm_names = ("upper_arm.L", "upper_arm.R", "forearm.L", "forearm.R")

    def arm_weight(vert):
        total = 0.0
        for gname in arm_names:
            vg = obj.vertex_groups.get(gname)
            if vg is not None:
                total += _group_weight(vert, vg.index)
        return total

    for vert in obj.data.vertices:
        z = vert.co.z - zmin
        if z > 0.58 * h or arm_weight(vert) > 0.45:
            continue
        dl = ((vert.co.x - left[0]) ** 2 + (vert.co.y - left[1]) ** 2) ** 0.5
        dr = ((vert.co.x - right[0]) ** 2 + (vert.co.y - right[1]) ** 2) ** 0.5
        in_leg = (dl <= left[2] and vert.co.x >= 0.0) or (dr <= right[2] and vert.co.x <= 0.0)
        if in_leg and z < (0.46 * h if skirted else 0.52 * h):
            continue
        if z > 0.50 * h and not skirted:
            continue
        moved = 0.0
        for gname in leg_names:
            vg = obj.vertex_groups.get(gname)
            if vg is None:
                continue
            weight = _group_weight(vert, vg.index)
            if weight > 0.0:
                moved += weight
                vg.remove([vert.index])
        if moved > 0.0 or (skirted and z < 0.50 * h):
            current = _group_weight(vert, hips.index)
            hips.add([vert.index], min(1.0, current + moved if moved > 0.0 else max(current, 0.85)), "REPLACE")
    # Any vertex the heat map missed still needs a bone.
    for vert in obj.data.vertices:
        if not vert.groups:
            hips.add([vert.index], 1.0, "REPLACE")
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)


def _limb_point(obj, side, z0, z1):
    pts = [v.co for v in obj.data.vertices if z0 <= v.co.z <= z1 and v.co.x * side > 0.02]
    if not pts:
        return (side * 0.45, 0.0, (z0 + z1) * 0.5)
    outer = max(pts, key=lambda p: p.x * side)
    band = [p for p in pts if p.x * side > abs(outer.x) * 0.72]
    y = sum(p.y for p in band) / len(band)
    z = sum(p.z for p in band) / len(band)
    return (outer.x * 0.96, y, z)


def _leg_point(obj, side):
    pts = [v.co for v in obj.data.vertices if 0.08 < v.co.z < 0.42 and v.co.x * side > 0.01]
    if not pts:
        return (side * 0.12, 0.0)
    x = sum(p.x for p in pts) / len(pts)
    y = sum(p.y for p in pts) / len(pts)
    return (x, y)


def key_bone(arm, name, frame, rot):
    pb = arm.pose.bones[name]
    pb.rotation_mode = "XYZ"
    pb.rotation_euler = rot
    pb.keyframe_insert("rotation_euler", frame=frame)


def make_action(arm, name, frames, pose_fn):
    action = bpy.data.actions.new(name)
    arm.animation_data_create()
    arm.animation_data.action = action
    for frame in frames:
        bpy.context.scene.frame_set(frame)
        pose_fn(frame)
        for pb in arm.pose.bones:
            pb.keyframe_insert("rotation_euler", frame=frame)
    action.use_fake_user = True
    return action


def animate(arm):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"

    def reset_pose():
        for pb in arm.pose.bones:
            pb.rotation_euler = (0, 0, 0)

    def idle(frame):
        reset_pose()
        t = math.sin(frame / 20.0 * math.pi)
        key_bone(arm, "chest", frame, (0.03 * t, 0, 0))
        key_bone(arm, "head", frame, (0.02 * t, 0.03 * t, 0))

    def walk(frame):
        reset_pose()
        t = math.sin(frame / 12.0 * math.pi * 2)
        key_bone(arm, "thigh.L", frame, (0.62 * t, 0, 0))
        key_bone(arm, "thigh.R", frame, (-0.62 * t, 0, 0))
        key_bone(arm, "shin.L", frame, (0.38 * max(0.0, -t), 0, 0))
        key_bone(arm, "shin.R", frame, (0.38 * max(0.0, t), 0, 0))
        key_bone(arm, "upper_arm.L", frame, (-0.35 * t, 0, 0))
        key_bone(arm, "upper_arm.R", frame, (0.35 * t, 0, 0))
        key_bone(arm, "hips", frame, (0, 0.04 * t, 0))

    def run(frame):
        reset_pose()
        t = math.sin(frame / 8.0 * math.pi * 2)
        key_bone(arm, "thigh.L", frame, (0.7 * t, 0, 0))
        key_bone(arm, "thigh.R", frame, (-0.7 * t, 0, 0))
        key_bone(arm, "shin.L", frame, (0.4 * max(0, -t), 0, 0))
        key_bone(arm, "shin.R", frame, (0.4 * max(0, t), 0, 0))
        key_bone(arm, "upper_arm.L", frame, (-0.55 * t, 0, 0))
        key_bone(arm, "upper_arm.R", frame, (0.55 * t, 0, 0))
        key_bone(arm, "chest", frame, (0.12, 0, 0))

    def jump(frame):
        reset_pose()
        if frame < 6:
            key_bone(arm, "thigh.L", frame, (0.5, 0, 0))
            key_bone(arm, "thigh.R", frame, (0.5, 0, 0))
            key_bone(arm, "shin.L", frame, (0.6, 0, 0))
            key_bone(arm, "shin.R", frame, (0.6, 0, 0))
        else:
            key_bone(arm, "upper_arm.L", frame, (0, 0, -0.8))
            key_bone(arm, "upper_arm.R", frame, (0, 0, 0.8))

    def carry(frame):
        reset_pose()
        key_bone(arm, "upper_arm.L", frame, (0.7, 0, -0.4))
        key_bone(arm, "upper_arm.R", frame, (0.7, 0, 0.4))
        key_bone(arm, "forearm.L", frame, (0.4, 0, 0))
        key_bone(arm, "forearm.R", frame, (0.4, 0, 0))

    def wave(frame):
        reset_pose()
        t = math.sin(frame / 8.0 * math.pi * 2)
        key_bone(arm, "upper_arm.R", frame, (0, 0, 1.2))
        key_bone(arm, "forearm.R", frame, (0, 0, 0.4 * t))

    def cheer(frame):
        reset_pose()
        key_bone(arm, "upper_arm.L", frame, (0, 0, -1.3))
        key_bone(arm, "upper_arm.R", frame, (0, 0, 1.3))

    def bow(frame):
        reset_pose()
        bend = 0.6 if frame > 4 else 0.1
        key_bone(arm, "spine", frame, (bend, 0, 0))
        key_bone(arm, "head", frame, (0.2, 0, 0))

    clips = {
        "idle": (list(range(1, 41, 5)), idle),
        "walk": (list(range(1, 25, 3)), walk),
        "run": (list(range(1, 17, 2)), run),
        "jump": ([1, 6, 12, 18], jump),
        "carry": ([1, 12], carry),
        "wave": (list(range(1, 25, 4)), wave),
        "cheer": ([1, 16], cheer),
        "bow": ([1, 8, 16], bow),
    }
    actions = []
    for name, (frames, fn) in clips.items():
        actions.append(make_action(arm, name, frames, fn))
    # Leave idle as the active action.
    arm.animation_data.action = actions[0]
    bpy.ops.object.mode_set(mode="OBJECT")
    return actions


def export_glb(path, animated):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_animations=animated,
        export_skins=animated,
        export_nla_strips=False,
        export_all_influences=False,
        use_visible=False,
        export_image_format="JPEG",
        export_jpeg_quality=88,
        export_colors=False,
    )
    print("WROTE", path)


def render_preview(obj, path, cam, frame=1):
    scene = bpy.context.scene
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.film_transparent = False
    scene.render.filepath = path
    # Simple light.
    if "preview_light" not in bpy.data.objects:
        light_data = bpy.data.lights.new("preview_light", "SUN")
        light_data.energy = 3.0
        light = bpy.data.objects.new("preview_light", light_data)
        bpy.context.scene.collection.objects.link(light)
        light.rotation_euler = (math.radians(45), 0, math.radians(30))
    world = bpy.data.worlds.new("preview_world")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.62, 0.74, 0.88, 1)
    scene.world = world
    bpy.ops.render.render(write_still=True)


def prepare_character(game_id, source_name, height):
    reset()
    os.makedirs(PREVIEW, exist_ok=True)
    obj = import_glb(os.path.join(MODEL_DIR, source_name + "_game.glb"))
    obj.name = game_id
    cleanup(obj, 10000)
    repair_mesh(obj)
    normalize_character(obj, height)
    unwrap(obj)
    pre = os.path.join(MODEL_DIR, source_name + "_preprocessed.png")
    ref = os.path.join(INPUT_DIR, source_name + ".png")
    front = choose_front(obj, pre)
    cam = make_camera(obj, front)
    layout_front_uvs(obj, cam)
    _pre_img, pre_px = image_pixels(pre)
    _ref_img, ref_px = image_pixels(ref)
    # Align with the silhouette TRELLIS saw, then sample the approved reference
    # at the same normalized place inside its own content box.
    bbox = aligned_bbox(pre_px, ref_px)
    albedo = rasterize_albedo(obj, cam, ref, bbox, 1024)
    albedo_path = os.path.join(PREVIEW, game_id + "_albedo.png")
    albedo.filepath_raw = albedo_path
    albedo.file_format = "PNG"
    albedo.save()
    assign_albedo(obj, albedo)
    repair_mesh(obj)
    arm = add_rig(obj)
    animate(arm)
    repair_mesh(obj)
    export_glb(os.path.join(OUT_CHAR, game_id + ".glb"), True)
    if arm.animation_data:
        arm.animation_data.action = bpy.data.actions.get("idle")
    render_preview(obj, os.path.join(PREVIEW, game_id + "_render.png"), cam, 1)
    if arm.animation_data:
        arm.animation_data.action = bpy.data.actions.get("walk")
    render_preview(obj, os.path.join(PREVIEW, game_id + "_walk.png"), cam, 7)
    unweighted = sum(1 for v in obj.data.vertices if not v.groups)
    print("WEIGHTS", game_id, "unweighted", unweighted, "of", len(obj.data.vertices))
    print("DONE", game_id)


def prepare_prop(game_id, source_name, width):
    reset()
    os.makedirs(PREVIEW, exist_ok=True)
    obj = import_glb(os.path.join(MODEL_DIR, source_name + "_game.glb"))
    obj.name = game_id
    cleanup(obj, 14000)
    repair_mesh(obj)
    normalize_prop(obj, width)
    unwrap(obj)
    pre = os.path.join(MODEL_DIR, source_name + "_preprocessed.png")
    ref = os.path.join(INPUT_DIR, source_name + ".png")
    front = choose_front(obj, pre)
    cam = make_camera(obj, front)
    layout_front_uvs(obj, cam)
    _pre_img, pre_px = image_pixels(pre)
    _ref_img, ref_px = image_pixels(ref)
    bbox = aligned_bbox(pre_px, ref_px)
    albedo = rasterize_albedo(obj, cam, ref, bbox, 1024)
    albedo.filepath_raw = os.path.join(PREVIEW, game_id + "_albedo.png")
    albedo.file_format = "PNG"
    albedo.save()
    assign_albedo(obj, albedo)
    repair_mesh(obj)
    export_glb(os.path.join(OUT_PROP, game_id + ".glb"), False)
    render_preview(obj, os.path.join(PREVIEW, game_id + "_render.png"), cam, 1)
    print("DONE", game_id)


def main():
    only = None
    if "--" in sys.argv:
        args = sys.argv[sys.argv.index("--") + 1:]
        if "--only" in args:
            only = args[args.index("--only") + 1]
    for game_id, (source, height) in CHARACTERS.items():
        if only and only != game_id:
            continue
        prepare_character(game_id, source, height)
    if only is None or only in PROPS:
        for game_id, (source, width) in PROPS.items():
            if only and only != game_id:
                continue
            prepare_prop(game_id, source, width)


if __name__ == "__main__":
    main()
