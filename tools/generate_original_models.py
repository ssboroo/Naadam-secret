#!/usr/bin/env python3
"""Generate original low-poly GLB props for Naadam Secret.

These meshes are original festival art (gers, stalls, deels, treasures).
They are intentionally swappable: drop a better GLB at the same path.
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "assets" / "models" / "original"


def _align4(n: int) -> int:
    return (n + 3) & ~3


class Mesh:
    def __init__(self) -> None:
        self.positions: list[tuple[float, float, float]] = []
        self.normals: list[tuple[float, float, float]] = []
        self.colors: list[tuple[float, float, float, float]] = []
        self.indices: list[int] = []

    def add_tri(self, a, b, c, color) -> None:
        ax, ay, az = a
        bx, by, bz = b
        cx, cy, cz = c
        ux, uy, uz = bx - ax, by - ay, bz - az
        vx, vy, vz = cx - ax, cy - ay, cz - az
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        n = (nx / length, ny / length, nz / length)
        base = len(self.positions)
        for p in (a, b, c):
            self.positions.append(p)
            self.normals.append(n)
            self.colors.append(color)
        self.indices.extend((base, base + 1, base + 2))

    def add_quad(self, a, b, c, d, color) -> None:
        self.add_tri(a, b, c, color)
        self.add_tri(a, c, d, color)


def cylinder(mesh: Mesh, radius: float, height: float, y0: float, color, segments: int = 16, radius_top: float | None = None) -> None:
    rt = radius if radius_top is None else radius_top
    for i in range(segments):
        a0 = (i / segments) * math.tau
        a1 = ((i + 1) / segments) * math.tau
        x0, z0 = math.cos(a0) * radius, math.sin(a0) * radius
        x1, z1 = math.cos(a1) * radius, math.sin(a1) * radius
        xt0, zt0 = math.cos(a0) * rt, math.sin(a0) * rt
        xt1, zt1 = math.cos(a1) * rt, math.sin(a1) * rt
        mesh.add_quad((x0, y0, z0), (x1, y0, z1), (xt1, y0 + height, zt1), (xt0, y0 + height, zt0), color)
        mesh.add_tri((0, y0 + height, 0), (xt0, y0 + height, zt0), (xt1, y0 + height, zt1), color)
        mesh.add_tri((0, y0, 0), (x1, y0, z1), (x0, y0, z0), color)


def cone(mesh: Mesh, radius: float, height: float, y0: float, color, segments: int = 16) -> None:
    for i in range(segments):
        a0 = (i / segments) * math.tau
        a1 = ((i + 1) / segments) * math.tau
        x0, z0 = math.cos(a0) * radius, math.sin(a0) * radius
        x1, z1 = math.cos(a1) * radius, math.sin(a1) * radius
        mesh.add_tri((0, y0 + height, 0), (x0, y0, z0), (x1, y0, z1), color)
        mesh.add_tri((0, y0, 0), (x1, y0, z1), (x0, y0, z0), color)


def box(mesh: Mesh, cx, cy, cz, sx, sy, sz, color) -> None:
    hx, hy, hz = sx / 2, sy / 2, sz / 2
    p = [
        (cx - hx, cy - hy, cz - hz),
        (cx + hx, cy - hy, cz - hz),
        (cx + hx, cy + hy, cz - hz),
        (cx - hx, cy + hy, cz - hz),
        (cx - hx, cy - hy, cz + hz),
        (cx + hx, cy - hy, cz + hz),
        (cx + hx, cy + hy, cz + hz),
        (cx - hx, cy + hy, cz + hz),
    ]
    faces = [(0, 1, 2, 3), (5, 4, 7, 6), (4, 0, 3, 7), (1, 5, 6, 2), (3, 2, 6, 7), (4, 5, 1, 0)]
    for a, b, c, d in faces:
        mesh.add_quad(p[a], p[b], p[c], p[d], color)


def torus(mesh: Mesh, radius: float, tube: float, y: float, color, seg=18, tseg=8) -> None:
    for i in range(seg):
        for j in range(tseg):
            def pt(ii, jj):
                a = (ii / seg) * math.tau
                b = (jj / tseg) * math.tau
                cx = math.cos(a) * radius
                cz = math.sin(a) * radius
                x = cx + math.cos(a) * math.cos(b) * tube
                z = cz + math.sin(a) * math.cos(b) * tube
                yy = y + math.sin(b) * tube
                return (x, yy, z)
            mesh.add_quad(pt(i, j), pt(i + 1, j), pt(i + 1, j + 1), pt(i, j + 1), color)


def lathe(mesh: Mesh, profile: list[tuple[float, float]], color, segments: int = 16) -> None:
    for i in range(len(profile) - 1):
        r0, y0 = profile[i]
        r1, y1 = profile[i + 1]
        for s in range(segments):
            a0 = (s / segments) * math.tau
            a1 = ((s + 1) / segments) * math.tau
            p00 = (math.cos(a0) * r0, y0, math.sin(a0) * r0)
            p10 = (math.cos(a1) * r0, y0, math.sin(a1) * r0)
            p11 = (math.cos(a1) * r1, y1, math.sin(a1) * r1)
            p01 = (math.cos(a0) * r1, y1, math.sin(a0) * r1)
            mesh.add_quad(p00, p10, p11, p01, color)


def write_glb(path: Path, mesh: Mesh) -> None:
    pos = b"".join(struct.pack("<fff", *p) for p in mesh.positions)
    nrm = b"".join(struct.pack("<fff", *n) for n in mesh.normals)
    col = b"".join(struct.pack("<ffff", *c) for c in mesh.colors)
    idx = b"".join(struct.pack("<I", i) for i in mesh.indices)
    blobs = [pos, nrm, col, idx]
    offsets = []
    raw = b""
    for blob in blobs:
        offsets.append(len(raw))
        raw += blob
        raw += b"\x00" * (_align4(len(raw)) - len(raw))
    xs = [p[0] for p in mesh.positions]
    ys = [p[1] for p in mesh.positions]
    zs = [p[2] for p in mesh.positions]
    accessors = [
        {"bufferView": 0, "componentType": 5126, "count": len(mesh.positions), "type": "VEC3",
         "min": [min(xs), min(ys), min(zs)], "max": [max(xs), max(ys), max(zs)]},
        {"bufferView": 1, "componentType": 5126, "count": len(mesh.normals), "type": "VEC3"},
        {"bufferView": 2, "componentType": 5126, "count": len(mesh.colors), "type": "VEC4"},
        {"bufferView": 3, "componentType": 5125, "count": len(mesh.indices), "type": "SCALAR"},
    ]
    views = []
    lengths = [len(pos), len(nrm), len(col), len(idx)]
    for off, ln in zip(offsets, lengths):
        views.append({"buffer": 0, "byteOffset": off, "byteLength": ln})
    gltf = {
        "asset": {"version": "2.0", "generator": "Naadam Secret original modeler"},
        "buffers": [{"byteLength": len(raw)}],
        "bufferViews": views,
        "accessors": accessors,
        "materials": [{
            "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0, "roughnessFactor": 0.72},
            "doubleSided": True,
        }],
        "meshes": [{
            "primitives": [{
                "attributes": {"POSITION": 0, "NORMAL": 1, "COLOR_0": 2},
                "indices": 3,
                "material": 0,
            }]
        }],
        "nodes": [{"mesh": 0, "name": path.stem}],
        "scenes": [{"nodes": [0]}],
        "scene": 0,
    }
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_bytes += b" " * (_align4(len(json_bytes)) - len(json_bytes))
    bin_bytes = raw
    total = 12 + 8 + len(json_bytes) + 8 + len(bin_bytes)
    out = bytearray()
    out += struct.pack("<III", 0x46546C67, 2, total)
    out += struct.pack("<II", len(json_bytes), 0x4E4F534A)
    out += json_bytes
    out += struct.pack("<II", len(bin_bytes), 0x004E4942)
    out += bin_bytes
    path.write_bytes(out)


def ger() -> Mesh:
    m = Mesh()
    cream = (0.93, 0.86, 0.70, 1)
    orange = (0.86, 0.38, 0.16, 1)
    blue = (0.18, 0.38, 0.72, 1)
    wood = (0.45, 0.28, 0.14, 1)
    roof = (0.90, 0.82, 0.64, 1)
    cylinder(m, 2.4, 1.7, 0.0, cream, 20)
    cylinder(m, 2.46, 0.18, 1.15, orange, 20)
    cylinder(m, 2.46, 0.12, 0.55, blue, 20)
    cone(m, 2.7, 1.35, 1.7, roof, 20)
    cylinder(m, 0.38, 0.16, 2.95, wood, 12)
    box(m, 0, 0.85, 2.35, 0.9, 1.7, 0.12, wood)
    box(m, 0, 0.85, 2.42, 0.7, 1.5, 0.06, (0.55, 0.22, 0.12, 1))
    return m


def festival_tent() -> Mesh:
    m = Mesh()
    cloth = (0.82, 0.16, 0.18, 1)
    trim = (0.95, 0.78, 0.22, 1)
    pole = (0.42, 0.28, 0.16, 1)
    cone(m, 2.2, 2.4, 0.9, cloth, 8)
    cylinder(m, 2.15, 0.9, 0.0, (0.95, 0.92, 0.84, 1), 8)
    cylinder(m, 0.08, 3.3, 0.0, pole, 8)
    cylinder(m, 2.2, 0.1, 0.9, trim, 8)
    return m


def food_stall() -> Mesh:
    m = Mesh()
    wood = (0.50, 0.32, 0.16, 1)
    cloth = (0.15, 0.48, 0.38, 1)
    gold = (0.90, 0.72, 0.22, 1)
    food = (0.78, 0.42, 0.18, 1)
    box(m, 0, 0.55, 0, 2.6, 1.1, 1.3, wood)
    box(m, 0, 1.15, 0, 2.8, 0.12, 1.5, gold)
    box(m, 0, 2.15, 0, 2.9, 0.08, 1.7, cloth)
    for x in (-1.2, 1.2):
        box(m, x, 1.6, 0.7, 0.1, 1.1, 0.1, wood)
        box(m, x, 1.6, -0.7, 0.1, 1.1, 0.1, wood)
    box(m, -0.6, 1.28, 0.1, 0.45, 0.18, 0.45, food)
    box(m, 0.2, 1.28, -0.15, 0.4, 0.16, 0.4, (0.85, 0.75, 0.35, 1))
    box(m, 0.8, 1.30, 0.2, 0.35, 0.22, 0.35, (0.72, 0.18, 0.16, 1))
    return m


def flag() -> Mesh:
    m = Mesh()
    pole = (0.55, 0.55, 0.58, 1)
    blue = (0.10, 0.32, 0.72, 1)
    red = (0.78, 0.12, 0.16, 1)
    gold = (0.92, 0.76, 0.18, 1)
    cylinder(m, 0.06, 4.2, 0.0, pole, 8)
    box(m, 0.7, 3.5, 0, 1.3, 0.85, 0.04, blue)
    box(m, 0.7, 3.5, 0.01, 0.28, 0.85, 0.05, red)
    box(m, 0.55, 3.5, 0.03, 0.16, 0.28, 0.04, gold)
    return m


def wrestling_ring() -> Mesh:
    m = Mesh()
    sand = (0.76, 0.62, 0.34, 1)
    rope = (0.72, 0.16, 0.14, 1)
    cylinder(m, 6.5, 0.08, 0.0, sand, 28)
    torus(m, 6.5, 0.08, 0.12, rope, 28, 6)
    return m


def archery_target() -> Mesh:
    m = Mesh()
    wood = (0.42, 0.28, 0.14, 1)
    box(m, 0, 0.7, 0, 0.12, 1.4, 0.12, wood)
    colors = [(0.85, 0.15, 0.12, 1), (0.95, 0.95, 0.92, 1), (0.15, 0.35, 0.75, 1), (0.95, 0.82, 0.15, 1)]
    radii = [0.7, 0.52, 0.34, 0.16]
    for r, c in zip(radii, colors):
        cylinder(m, r, 0.08, 1.35, c, 18)
    return m


def pedestal() -> Mesh:
    m = Mesh()
    stone = (0.55, 0.50, 0.46, 1)
    gold = (0.86, 0.68, 0.22, 1)
    cylinder(m, 0.55, 0.9, 0.0, stone, 12)
    cylinder(m, 0.7, 0.12, 0.9, gold, 12)
    return m


def treasure_belt() -> Mesh:
    m = Mesh()
    leather = (0.42, 0.22, 0.10, 1)
    silver = (0.78, 0.80, 0.84, 1)
    gold = (0.90, 0.72, 0.18, 1)
    torus(m, 0.38, 0.08, 0.2, leather, 20, 8)
    for i in range(8):
        a = i / 8 * math.tau
        box(m, math.cos(a) * 0.38, 0.2, math.sin(a) * 0.38, 0.12, 0.12, 0.12, silver if i % 2 == 0 else gold)
    return m


def treasure_bridle() -> Mesh:
    m = Mesh()
    leather = (0.28, 0.16, 0.08, 1)
    metal = (0.82, 0.74, 0.32, 1)
    torus(m, 0.28, 0.035, 0.35, leather, 16, 6)
    torus(m, 0.18, 0.03, 0.18, leather, 16, 6)
    box(m, 0, 0.28, 0.28, 0.04, 0.28, 0.04, leather)
    box(m, 0.12, 0.42, 0, 0.08, 0.08, 0.08, metal)
    box(m, -0.12, 0.42, 0, 0.08, 0.08, 0.08, metal)
    return m


def treasure_cup() -> Mesh:
    m = Mesh()
    gold = (0.90, 0.74, 0.22, 1)
    lathe(m, [(0.02, 0.0), (0.16, 0.04), (0.12, 0.10), (0.18, 0.28), (0.22, 0.42), (0.08, 0.46), (0.0, 0.46)], gold, 16)
    torus(m, 0.24, 0.025, 0.40, (0.95, 0.82, 0.35, 1), 16, 6)
    return m


def deel() -> Mesh:
    m = Mesh()
    # Neutral white so the client can tint per visitor.
    cloth = (1, 1, 1, 1)
    trim = (0.95, 0.82, 0.28, 1)
    lathe(m, [(0.28, 0.95), (0.34, 0.70), (0.42, 0.15), (0.46, 0.02)], cloth, 14)
    cylinder(m, 0.30, 0.08, 0.92, trim, 14)
    box(m, 0.0, 0.55, 0.30, 0.08, 0.7, 0.04, trim)
    return m


def hat() -> Mesh:
    m = Mesh()
    crown = (0.18, 0.28, 0.55, 1)
    brim = (0.12, 0.12, 0.14, 1)
    gold = (0.90, 0.74, 0.22, 1)
    cylinder(m, 0.28, 0.04, 0.0, brim, 14)
    lathe(m, [(0.20, 0.04), (0.18, 0.16), (0.10, 0.28), (0.0, 0.34)], crown, 14)
    cylinder(m, 0.06, 0.08, 0.32, gold, 8)
    return m


def zodog() -> Mesh:
    m = Mesh()
    red = (0.75, 0.12, 0.14, 1)
    blue = (0.12, 0.28, 0.70, 1)
    box(m, 0, 0.15, 0.12, 0.42, 0.18, 0.08, red)
    box(m, 0, 0.15, -0.12, 0.42, 0.18, 0.08, blue)
    box(m, 0.18, 0.28, 0, 0.08, 0.28, 0.28, red)
    box(m, -0.18, 0.28, 0, 0.08, 0.28, 0.28, blue)
    return m


def shuudag() -> Mesh:
    m = Mesh()
    cloth = (0.15, 0.22, 0.55, 1)
    lathe(m, [(0.22, 0.22), (0.26, 0.08), (0.24, 0.0)], cloth, 12)
    return m


def escape_gate() -> Mesh:
    m = Mesh()
    wood = (0.40, 0.24, 0.12, 1)
    cloth = (0.18, 0.55, 0.32, 1)
    box(m, -1.3, 1.4, 0, 0.18, 2.8, 0.18, wood)
    box(m, 1.3, 1.4, 0, 0.18, 2.8, 0.18, wood)
    box(m, 0, 2.7, 0, 2.9, 0.18, 0.22, wood)
    box(m, 0, 2.35, 0, 2.4, 0.45, 0.06, cloth)
    return m


def craft_table() -> Mesh:
    m = Mesh()
    wood = (0.48, 0.30, 0.16, 1)
    cloth = (0.70, 0.18, 0.22, 1)
    box(m, 0, 0.45, 0, 1.6, 0.9, 0.9, wood)
    box(m, 0, 0.95, 0, 1.7, 0.08, 1.0, cloth)
    box(m, -0.3, 1.05, 0.1, 0.3, 0.08, 0.3, (0.9, 0.8, 0.3, 1))
    box(m, 0.25, 1.05, -0.1, 0.25, 0.08, 0.25, (0.2, 0.4, 0.8, 1))
    return m


def horse_pen() -> Mesh:
    m = Mesh()
    wood = (0.46, 0.30, 0.16, 1)
    for x in (-2.2, 2.2):
        box(m, x, 0.6, -2.2, 0.12, 1.2, 0.12, wood)
        box(m, x, 0.6, 2.2, 0.12, 1.2, 0.12, wood)
    box(m, 0, 0.9, -2.2, 4.5, 0.1, 0.1, wood)
    box(m, 0, 0.5, -2.2, 4.5, 0.1, 0.1, wood)
    box(m, -2.2, 0.9, 0, 0.1, 0.1, 4.5, wood)
    box(m, 2.2, 0.9, 0, 0.1, 0.1, 4.5, wood)
    return m


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    models = {
        "ger.glb": ger(),
        "festival_tent.glb": festival_tent(),
        "food_stall.glb": food_stall(),
        "flag.glb": flag(),
        "wrestling_ring.glb": wrestling_ring(),
        "archery_target.glb": archery_target(),
        "pedestal.glb": pedestal(),
        "treasure_belt.glb": treasure_belt(),
        "treasure_bridle.glb": treasure_bridle(),
        "treasure_cup.glb": treasure_cup(),
        "deel.glb": deel(),
        "hat.glb": hat(),
        "zodog.glb": zodog(),
        "shuudag.glb": shuudag(),
        "escape_gate.glb": escape_gate(),
        "craft_table.glb": craft_table(),
        "horse_pen.glb": horse_pen(),
    }
    for name, mesh in models.items():
        write_glb(OUT / name, mesh)
        print("wrote", OUT / name, "tris", len(mesh.indices) // 3)


if __name__ == "__main__":
    main()
