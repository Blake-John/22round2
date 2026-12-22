#!/usr/bin/env python3
"""用 Blender 4.0 无头生成 P0 校园环境家具的 OBJ 网格。

用法（在包根目录执行）：
    blender -b --factory-startup -P tools/blender/build_campus_meshes.py

输出：worlds/campus_*/meshes/{material}.obj (+ .mtl)。每个模型按材质拆分网格，
SDF 中一个视觉件对应一个 OBJ，材质色仍由 props/spec.py 的 CAMPUS_COLORS 统一给出。
几何风格：低多边形、平直/平滑着色混合、真实轮廓与结构细节（树枝/树冠簇、
板条长椅、铸铁园灯、带肋垃圾桶、盆栽叶片、带搁板打包台、四脚凳、托盘+纸箱）。
"""
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(os.path.dirname(HERE))
WORLDS = os.path.join(PKG, "worlds")
sys.path.insert(0, os.path.join(PKG, "props"))
import spec as S  # noqa: E402

GROUPS = {}


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    GROUPS.clear()


def get_material(key):
    m = bpy.data.materials.get(key)
    if m is None:
        c = S.CAMPUS_COLORS[key]
        m = bpy.data.materials.new(key)
        m.diffuse_color = (c[0], c[1], c[2], 1.0)
        m.use_nodes = False
    return m


def xform(loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    return (Matrix.Translation(loc)
            @ Euler(rot, "XYZ").to_matrix().to_4x4()
            @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0)))


def register(name, bm, mat, smooth=False):
    for f in bm.faces:
        f.smooth = bool(smooth)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(get_material(mat))
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    GROUPS.setdefault(mat, []).append(obj)
    return obj


def box(name, mat, size, loc=(0, 0, 0), rot=(0, 0, 0),
        bevel=0.0, seg=2, smooth=False):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel,
                        segments=seg, profile=0.5, affect="EDGES")
    bm.transform(xform(loc, rot))
    return register(name, bm, mat, smooth)


def lathe(name, mat, profile, segments=16, loc=(0, 0, 0), rot=(0, 0, 0),
          scale=(1, 1, 1), smooth=True, caps=True):
    """profile: [(z, radius), ...] 从下到上。"""
    bm = bmesh.new()
    rings = []
    for z, radius in profile:
        ring = []
        for i in range(segments):
            a = 2.0 * math.pi * i / segments
            ring.append(bm.verts.new((radius * math.cos(a),
                                      radius * math.sin(a), z)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for j in range(segments):
            k = (j + 1) % segments
            bm.faces.new((a[j], a[k], b[k], b[j]))
    if caps:
        bm.faces.new(tuple(reversed(rings[0])))
        bm.faces.new(tuple(rings[-1]))
    bm.transform(xform(loc, rot, scale))
    return register(name, bm, mat, smooth)


def cyl(name, mat, radius, height, loc=(0, 0, 0), rot=(0, 0, 0),
        segments=12, r_top=None, smooth=True, caps=True):
    rt = radius if r_top is None else r_top
    return lathe(name, mat, [(-height / 2.0, radius),
                             (height / 2.0, rt)],
                 segments=segments, loc=loc, rot=rot, smooth=smooth, caps=caps)


def ico(name, mat, center, radius, scale=(1, 1, 1), rot=(0, 0, 0),
        subdiv=2, jitter=0.0, seed=0, smooth=False):
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    for v in bm.verts:
        f = 1.0 + rng.uniform(-jitter, jitter)
        v.co.x *= radius * scale[0] * f
        v.co.y *= radius * scale[1] * f
        v.co.z *= radius * scale[2] * f
    bm.transform(xform(center, rot))
    return register(name, bm, mat, smooth)


def tube(name, mat, pts, radii, sides=6, smooth=True):
    pts = [Vector(p) for p in pts]
    radii = [radii] * len(pts) if isinstance(radii, (int, float)) else list(radii)
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(pts):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == len(pts) - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        if t.length < 1e-9:
            t = Vector((0, 0, 1))
        t.normalize()
        ref = Vector((0, 1, 0)) if abs(t.dot(Vector((0, 1, 0)))) < 0.9 else Vector((1, 0, 0))
        u = t.cross(ref).normalized()
        v = t.cross(u).normalized()
        ring = []
        for j in range(sides):
            a = 2.0 * math.pi * j / sides
            ring.append(bm.verts.new(p + radii[i] * (math.cos(a) * u + math.sin(a) * v)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for j in range(sides):
            k = (j + 1) % sides
            bm.faces.new((a[j], a[k], b[k], b[j]))
    bm.faces.new(tuple(reversed(rings[0])))
    bm.faces.new(tuple(rings[-1]))
    return register(name, bm, mat, smooth)


def canopy_lobes(prefix, lobes, mat_key_index=1, smooth=True):
    rng = random.Random(500 + len(lobes))
    for i, (x, y, z, r, sx, sy, sz, mat) in enumerate(lobes):
        ico(f"{prefix}_{i}", mat, (x, y, z), r,
            scale=(sx, sy, sz),
            rot=(rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35),
                 rng.uniform(0, 6.28)),
            subdiv=2, jitter=0.10, seed=700 + i, smooth=smooth)


def tree_round():
    tube("trunk", "trunk",
         [(0, 0, 0), (0.012, 0, 0.12), (0.028, 0.006, 0.42),
          (0.020, 0.015, 0.72), (0.014, 0.010, 0.92)],
         [0.100, 0.076, 0.058, 0.050, 0.042], sides=12, smooth=True)
    for i, (dx, dy) in enumerate(((0.075, 0.04), (-0.07, 0.05), (0.01, -0.08))):
        tube(f"root_{i}", "trunk",
             [(0.02 * (1 if dx > 0 else -1), 0.01, 0.11),
              (dx * 0.65, dy * 0.65, 0.035), (dx * 1.2, dy * 1.2, 0.0)],
             [0.034, 0.023, 0.009], sides=6, smooth=False)
    tube("root_3", "trunk",
         [(0.0, -0.02, 0.10), (-0.04, -0.06, 0.03), (-0.08, -0.10, 0.0)],
         [0.030, 0.021, 0.008], sides=6, smooth=False)
    for i, pts in enumerate((
        [(0.02, 0.01, 0.68), (0.12, 0.06, 0.92), (0.22, 0.08, 1.08)],
        [(0.02, 0.01, 0.72), (-0.10, 0.08, 0.94), (-0.19, 0.12, 1.07)],
        [(0.02, 0.01, 0.76), (0.02, -0.10, 0.96), (0.05, -0.21, 1.06)],
        [(0.015, 0.01, 0.80), (0.0, 0.06, 1.00), (0.02, 0.08, 1.20)],
        [(0.01, 0.01, 0.86), (0.08, -0.05, 1.06), (0.14, -0.09, 1.20)],
        [(0.01, 0.01, 0.82), (-0.07, -0.06, 1.02), (-0.13, -0.10, 1.18)],
    )):
        tube(f"branch_{i}", "trunk", pts, [0.032, 0.022, 0.011],
             sides=6, smooth=False)
    canopy_lobes("canopy", (
        (0.00, 0.00, 1.17, 0.33, 1.00, 0.95, 0.85, "leaf_mid"),
        (0.23, 0.04, 1.11, 0.24, 1.05, 0.95, 0.82, "leaf_light"),
        (-0.21, 0.06, 1.12, 0.25, 1.00, 1.00, 0.82, "leaf_mid"),
        (0.04, -0.22, 1.10, 0.24, 1.00, 0.95, 0.85, "leaf_light"),
        (-0.10, 0.19, 1.27, 0.22, 1.00, 0.95, 0.85, "leaf_light"),
        (0.12, 0.12, 1.33, 0.24, 1.00, 0.95, 0.88, "leaf_mid"),
        (0.00, -0.03, 1.43, 0.20, 1.00, 1.00, 0.88, "leaf_light"),
    ))


def tree_tall():
    tube("trunk", "trunk",
         [(0, 0, 0), (0.010, 0, 0.14), (0.022, 0.004, 0.48),
          (0.024, 0.012, 0.84), (0.014, 0.010, 1.06)],
         [0.090, 0.067, 0.052, 0.045, 0.038], sides=12, smooth=True)
    for i, (dx, dy) in enumerate(((0.065, 0.03), (-0.06, 0.04), (0.015, -0.07))):
        tube(f"root_{i}", "trunk",
             [(0.018 * (1 if dx > 0 else -1), 0.01, 0.11),
              (dx * 0.65, dy * 0.65, 0.035), (dx * 1.2, dy * 1.2, 0.0)],
             [0.030, 0.020, 0.008], sides=6, smooth=False)
    tube("root_3", "trunk",
         [(0.0, -0.02, 0.10), (-0.035, -0.055, 0.03), (-0.07, -0.09, 0.0)],
         [0.026, 0.018, 0.007], sides=6, smooth=False)
    for i, pts in enumerate((
        [(0.02, 0.01, 0.84), (0.10, 0.04, 1.04), (0.17, 0.05, 1.20)],
        [(0.01, 0.01, 0.86), (-0.09, 0.05, 1.05), (-0.16, 0.08, 1.20)],
        [(0.01, 0.01, 0.90), (0.02, -0.09, 1.09), (0.05, -0.17, 1.24)],
        [(0.01, 0.01, 0.94), (0.02, 0.07, 1.15), (0.04, 0.08, 1.36)],
        [(0.01, 0.01, 0.96), (0.08, -0.04, 1.14), (0.13, -0.08, 1.28)],
        [(0.01, 0.01, 0.94), (-0.07, -0.05, 1.12), (-0.12, -0.09, 1.27)],
    )):
        tube(f"branch_{i}", "trunk", pts, [0.028, 0.019, 0.010],
             sides=6, smooth=False)
    canopy_lobes("canopy", (
        (0.00, 0.00, 1.25, 0.27, 0.95, 0.95, 0.95, "leaf_dark"),
        (0.15, 0.03, 1.20, 0.20, 1.00, 0.95, 0.88, "leaf_mid"),
        (-0.15, 0.04, 1.21, 0.21, 1.00, 1.00, 0.88, "leaf_dark"),
        (0.04, -0.15, 1.24, 0.19, 1.00, 0.95, 0.90, "leaf_mid"),
        (-0.03, 0.14, 1.29, 0.19, 1.00, 0.95, 0.90, "leaf_dark"),
        (0.02, 0.00, 1.45, 0.20, 1.00, 1.00, 0.92, "leaf_mid"),
        (0.05, -0.02, 1.55, 0.15, 1.00, 1.00, 0.92, "leaf_mid"),
    ))


def shrub():
    canopy_lobes("shrub", (
        (0.00, 0.00, 0.16, 0.18, 1.00, 1.00, 0.82, "leaf_mid"),
        (0.13, 0.04, 0.14, 0.145, 1.00, 1.00, 0.82, "leaf_light"),
        (-0.13, 0.04, 0.15, 0.15, 1.00, 1.00, 0.82, "leaf_mid"),
        (0.03, -0.12, 0.14, 0.135, 1.00, 1.00, 0.82, "leaf_light"),
        (0.04, 0.12, 0.22, 0.14, 1.00, 1.00, 0.82, "leaf_mid"),
        (0.03, 0.00, 0.28, 0.12, 1.00, 1.00, 0.85, "leaf_light"),
    ))


def bench():
    L = S.CAMPUS_BENCH_SIZE[0]
    for i, y in enumerate((-0.108, -0.054, 0.0, 0.054, 0.108)):
        box(f"seat_slat_{i}", "wood", (L, 0.044, 0.024),
            (0, y, 0.228), bevel=0.003, seg=1)
    for i, z in enumerate((0.305, 0.368, 0.431)):
        box(f"back_slat_{i}", "wood", (L, 0.024, 0.052),
            (0, 0.134, z), bevel=0.003, seg=1)
    for tag, x in (("L", -0.300), ("R", 0.300)):
        tube(f"leg_front_{tag}", "metal",
             [(x, -0.112, 0.018), (x, -0.105, 0.12),
              (x, -0.095, 0.23), (x, -0.115, 0.34),
              (x, -0.125, 0.36)], [0.012, 0.011, 0.012, 0.011, 0.010],
             sides=6, smooth=True)
        tube(f"leg_back_{tag}", "metal",
             [(x, 0.118, 0.018), (x, 0.112, 0.12),
              (x, 0.108, 0.23), (x, 0.122, 0.34),
              (x, 0.134, 0.462)], [0.012, 0.011, 0.012, 0.011, 0.010],
             sides=6, smooth=True)
        tube(f"seat_rail_{tag}", "metal",
             [(x, -0.10, 0.202), (x, 0.105, 0.202)], 0.010,
             sides=6, smooth=True)
        tube(f"armrest_{tag}", "metal",
             [(x, -0.135, 0.342), (x, -0.120, 0.38),
              (x, -0.04, 0.39), (x, 0.08, 0.39),
              (x, 0.12, 0.362)], [0.0125, 0.012, 0.012, 0.012, 0.011],
             sides=6, smooth=True)
        for fy in (-0.112, 0.118):
            cyl(f"foot_{tag}_{fy}", "metal", 0.017, 0.016,
                (x, fy, 0.008), segments=8)
        for by, bz in ((-0.08, 0.21), (0.10, 0.21)):
            cyl(f"bolt_{tag}_{by}", "metal", 0.012, 0.012,
                (x + (-0.013 if x < 0 else 0.013), by, bz),
                rot=(0, math.pi / 2, 0), segments=8)
        for by in (-0.12, 0.12):
            cyl(f"slat_bolt_{tag}_{by}", "metal", 0.009, 0.010,
                (x * 0.55, by, 0.242), rot=(0, 0, 0), segments=6)
    tube("stretcher_front", "metal",
         [(-0.30, -0.07, 0.16), (0.30, -0.07, 0.16)], 0.009,
         sides=6, smooth=True)
    tube("stretcher_back", "metal",
         [(-0.30, 0.08, 0.16), (0.30, 0.08, 0.16)], 0.009,
         sides=6, smooth=True)


def trash_bin():
    lathe("bin_body", "bin",
          [(0.015, 0.085), (0.022, 0.095), (0.05, 0.098),
           (0.205, 0.102), (0.245, 0.104), (0.262, 0.108)],
          segments=18, smooth=True)
    lathe("bin_rim", "bin_lid",
          [(0.255, 0.108), (0.270, 0.116), (0.292, 0.116),
           (0.302, 0.104), (0.304, 0.085)],
          segments=18, smooth=True)
    cyl("bin_opening", "bin_lid", 0.078, 0.006,
        (0, 0, 0.304), segments=18)
    for i in range(12):
        a = 2.0 * math.pi * i / 12.0
        r = 0.103
        box(f"rib_{i}", "bin_lid", (0.012, 0.014, 0.205),
            (r * math.cos(a), r * math.sin(a), 0.14),
            rot=(0, 0, a), bevel=0.002, seg=1)
    for z in (0.075, 0.21):
        lathe(f"band_{z}", "bin_lid",
              [(z, 0.104), (z + 0.006, 0.106), (z + 0.012, 0.104)],
              segments=18, smooth=True, caps=False)
    for i in range(8):
        a = 2.0 * math.pi * i / 8.0 + 0.2
        cyl(f"rivet_{i}", "bin_lid", 0.009, 0.006,
            (0.104 * math.cos(a), 0.104 * math.sin(a), 0.21),
            rot=(0, 0, a), segments=6)
    lathe("base_ring", "bin_lid",
          [(0.0, 0.095), (0.012, 0.100), (0.022, 0.096)],
          segments=18, smooth=True, caps=False)


def street_lamp():
    lathe("post", "metal",
          [(0.0, 0.088), (0.018, 0.088), (0.03, 0.070),
           (0.05, 0.055), (0.08, 0.045), (0.10, 0.038),
           (0.13, 0.032), (0.18, 0.030), (0.55, 0.026),
           (0.60, 0.033), (0.64, 0.026), (0.92, 0.022),
           (0.96, 0.029), (1.00, 0.022), (1.17, 0.020),
           (1.20, 0.025), (1.22, 0.022)],
          segments=12, smooth=True)
    for i in range(4):
        a = 2.0 * math.pi * i / 4.0 + 0.4
        cyl(f"base_bolt_{i}", "metal", 0.010, 0.014,
            (0.074 * math.cos(a), 0.074 * math.sin(a), 0.010),
            segments=6)
    tube("arm", "metal",
         [(0, 0, 1.20), (0, 0, 1.25), (0.04, 0, 1.30),
          (0.10, 0, 1.31), (0.15, 0, 1.28), (0.18, 0, 1.22)],
         [0.014, 0.014, 0.013, 0.012, 0.011, 0.011],
         sides=8, smooth=True)
    cx = 0.18
    lathe("lantern_roof", "metal",
          [(1.12, 0.075), (1.15, 0.070), (1.19, 0.035),
           (1.215, 0.026)],
          segments=8, loc=(cx, 0, 0), smooth=False, caps=True)
    lathe("lantern_glass", "lamp_glow",
          [(1.035, 0.055), (1.12, 0.062)],
          segments=8, loc=(cx, 0, 0), smooth=False, caps=True)
    lathe("lantern_base", "metal",
          [(1.010, 0.058), (1.035, 0.064)],
          segments=8, loc=(cx, 0, 0), smooth=False, caps=True)
    lathe("lantern_finial", "metal",
          [(0.985, 0.012), (1.005, 0.020), (1.020, 0.026)],
          segments=8, loc=(cx, 0, 0), smooth=True, caps=True)
    tube("arm_brace", "metal",
         [(0.0, 0, 1.12), (0.06, 0, 1.18), (0.15, 0, 1.24)],
         [0.008, 0.007, 0.007], sides=6, smooth=True)


def potted_plant():
    lathe("pot", "pot",
          [(0.0, 0.075), (0.010, 0.085), (0.018, 0.082),
           (0.030, 0.080), (0.160, 0.105), (0.185, 0.110),
           (0.190, 0.122), (0.210, 0.124), (0.225, 0.124),
           (0.230, 0.118)],
          segments=16, smooth=True)
    cyl("soil", "soil", 0.100, 0.014, (0, 0, 0.232), segments=16)
    stems = (
        ([(0, 0, 0.23), (0.01, 0.01, 0.35), (0.02, 0.02, 0.50)],
         [0.008, 0.006, 0.003], "leaf_mid"),
        ([(0, 0, 0.24), (-0.05, 0.02, 0.34), (-0.11, 0.04, 0.45)],
         [0.007, 0.005, 0.003], "leaf_mid"),
        ([(0, 0, 0.24), (0.04, -0.04, 0.32), (0.10, -0.08, 0.43)],
         [0.007, 0.005, 0.003], "leaf_light"),
        ([(0, 0, 0.24), (-0.02, -0.05, 0.32), (-0.07, -0.10, 0.40)],
         [0.006, 0.005, 0.003], "leaf_mid"),
        ([(0, 0, 0.24), (0.02, 0.06, 0.34), (0.03, 0.12, 0.46)],
         [0.007, 0.005, 0.003], "leaf_light"),
        ([(0, 0, 0.25), (-0.02, 0.03, 0.40), (-0.03, 0.07, 0.56)],
         [0.006, 0.004, 0.003], "leaf_mid"),
    )
    for i, (pts, radii, mat) in enumerate(stems):
        tube(f"stem_{i}", mat, pts, radii, sides=5, smooth=True)
    leaves = (
        (0.03, 0.03, 0.515, 0.155, 0.065, 25, -0.35, "leaf_light"),
        (-0.12, 0.05, 0.465, 0.145, 0.062, 165, -0.30, "leaf_mid"),
        (0.11, -0.09, 0.445, 0.145, 0.060, -35, -0.32, "leaf_light"),
        (-0.08, -0.11, 0.415, 0.135, 0.058, 220, -0.35, "leaf_mid"),
        (0.04, 0.13, 0.475, 0.140, 0.060, 72, -0.38, "leaf_light"),
        (0.00, 0.12, 0.335, 0.125, 0.055, 105, -0.25, "leaf_mid"),
        (-0.07, 0.02, 0.355, 0.120, 0.050, 175, -0.20, "leaf_light"),
        (0.06, -0.03, 0.34, 0.120, 0.050, -25, -0.20, "leaf_mid"),
        (-0.03, 0.07, 0.585, 0.125, 0.055, 90, -0.95, "leaf_light"),
        (0.07, 0.01, 0.45, 0.11, 0.05, 10, -0.45, "leaf_light"),
        (-0.05, -0.06, 0.52, 0.115, 0.05, 250, -0.50, "leaf_mid"),
        (0.08, 0.07, 0.54, 0.110, 0.05, 55, -0.55, "leaf_light"),
        (-0.02, 0.09, 0.44, 0.110, 0.05, 130, -0.30, "leaf_mid"),
        (0.04, -0.10, 0.55, 0.105, 0.048, -80, -0.55, "leaf_light"),
    )
    for i, (x, y, z, length, width, yaw_deg, pitch, mat) in enumerate(leaves):
        ico(f"leaf_{i}", mat, (x, y, z), 1.0,
            scale=(length / 2.0, width / 2.0, 0.007),
            rot=(0, pitch, math.radians(yaw_deg)),
            subdiv=1, jitter=0.05, seed=900 + i, smooth=False)


def packing_table():
    L, D, H = S.CAMPUS_PACKING_TABLE_SIZE
    for i, y in enumerate((-0.150, 0.0, 0.150)):
        box(f"top_plank_{i}", "table_top", (L, 0.145, 0.035),
            (0, y, H - 0.0175), bevel=0.005, seg=2)
    for i, y in enumerate((-0.130, 0.0, 0.130)):
        box(f"shelf_plank_{i}", "table_top", (0.72, 0.120, 0.022),
            (0, y, 0.158), bevel=0.004, seg=2)
    for ix, x in ((-0.365, -0.365), (0.365, 0.365)):
        for iy, y in enumerate((-0.195, 0.195)):
            box(f"leg_{ix > 0}_{iy}", "metal", (0.040, 0.040, 0.387),
                (x, y, 0.2115), bevel=0.004, seg=1)
            box(f"foot_{ix > 0}_{iy}", "metal", (0.060, 0.060, 0.020),
                (x, y, 0.010), bevel=0.003, seg=1)
    for i, y in enumerate((-0.203, 0.203)):
        box(f"apron_x_{i}", "metal", (0.74, 0.025, 0.040),
            (0, y, 0.385), bevel=0.003, seg=1)
        box(f"shelf_rail_x_{i}", "metal", (0.74, 0.025, 0.025),
            (0, y, 0.145), bevel=0.002, seg=1)
    for i, x in enumerate((-0.388, 0.388)):
        box(f"apron_y_{i}", "metal", (0.025, 0.38, 0.040),
            (x, 0, 0.385), bevel=0.003, seg=1)
        box(f"shelf_rail_y_{i}", "metal", (0.025, 0.36, 0.025),
            (x, 0, 0.145), bevel=0.002, seg=1)
    box("box_a", "cardboard", (0.26, 0.20, 0.12),
        (-0.16, 0.035, 0.50), bevel=0.006, seg=2)
    box("box_b", "cardboard", (0.17, 0.13, 0.10),
        (0.17, -0.045, 0.49), bevel=0.005, seg=2)
    box("tape_a_top", "tape", (0.045, 0.20, 0.004),
        (-0.16, 0.035, 0.562), bevel=0.001, seg=1)
    box("tape_a_front", "tape", (0.045, 0.004, 0.062),
        (-0.16, -0.066, 0.530), bevel=0.001, seg=1)
    box("tape_b_top", "tape", (0.040, 0.13, 0.004),
        (0.17, -0.045, 0.542), bevel=0.001, seg=1)
    box("tape_b_front", "tape", (0.040, 0.004, 0.052),
        (0.17, -0.111, 0.516), bevel=0.001, seg=1)
    box("label_a", "paper", (0.070, 0.003, 0.040),
        (-0.085, -0.067, 0.522), bevel=0.001, seg=1)
    box("label_b", "paper", (0.050, 0.003, 0.030),
        (0.205, -0.112, 0.512), bevel=0.001, seg=1)
    for x in (-0.365, 0.365):
        for y in (-0.195, 0.195):
            cyl("leg_bolt", "metal", 0.010, 0.010,
                (x, y, 0.397), segments=6)


def stool():
    lathe("seat", "wood",
          [(0.224, 0.104), (0.230, 0.115), (0.242, 0.120),
           (0.252, 0.120), (0.260, 0.110)],
          segments=24, smooth=True)
    corners = ((-0.065, -0.065, 0.225), (0.065, -0.065, 0.225),
               (0.065, 0.065, 0.225), (-0.065, 0.065, 0.225))
    feet = ((-0.098, -0.098, 0.020), (0.098, -0.098, 0.020),
            (0.098, 0.098, 0.020), (-0.098, 0.098, 0.020))
    for i, (top, foot) in enumerate(zip(corners, feet)):
        tube(f"leg_{i}", "metal",
             [top, ((top[0] + foot[0]) / 2.0,
                    (top[1] + foot[1]) / 2.0, 0.12), foot],
             [0.010, 0.009, 0.010], sides=8, smooth=True)
        cyl(f"pad_{i}", "metal", 0.018, 0.016,
            (foot[0], foot[1], 0.008), segments=8)
    ring = [(-0.0875, -0.0875, 0.085), (0.0875, -0.0875, 0.085),
            (0.0875, 0.0875, 0.085), (-0.0875, 0.0875, 0.085)]
    for i in range(4):
        tube(f"footrest_{i}", "metal",
             [ring[i], ring[(i + 1) % 4]], 0.0075,
             sides=8, smooth=True)


def pallet_stack():
    for i, y in enumerate((-0.16, 0.0, 0.16)):
        box(f"pallet_bottom_{i}", "pallet_wood", (0.50, 0.08, 0.020),
            (0, y, 0.010), bevel=0.003, seg=1)
    for i, x in enumerate((-0.22, 0.0, 0.22)):
        box(f"pallet_runner_{i}", "pallet_wood", (0.06, 0.40, 0.055),
            (x, 0, 0.0475), bevel=0.003, seg=1)
    for i, y in enumerate((-0.16, -0.08, 0.0, 0.08, 0.16)):
        box(f"pallet_top_{i}", "pallet_wood", (0.50, 0.066, 0.015),
            (0, y, 0.0825), bevel=0.003, seg=2)
    box("carton_a", "cardboard", (0.34, 0.28, 0.20),
        (0, 0, 0.19), bevel=0.006, seg=2)
    box("carton_b", "cardboard", (0.24, 0.20, 0.14),
        (0.02, -0.01, 0.36), bevel=0.005, seg=2)
    box("tape_a_top", "tape", (0.050, 0.28, 0.004),
        (0, 0, 0.292), bevel=0.001, seg=1)
    box("tape_a_front", "tape", (0.050, 0.004, 0.10),
        (0, -0.141, 0.24), bevel=0.001, seg=1)
    box("tape_a_back", "tape", (0.050, 0.004, 0.08),
        (0, 0.141, 0.25), bevel=0.001, seg=1)
    box("tape_b_top", "tape", (0.040, 0.20, 0.004),
        (0.02, -0.01, 0.432), bevel=0.001, seg=1)
    box("tape_b_front", "tape", (0.040, 0.004, 0.07),
        (0.02, -0.111, 0.365), bevel=0.001, seg=1)
    box("label_a", "paper", (0.075, 0.003, 0.050),
        (-0.10, -0.142, 0.205), bevel=0.001, seg=1)
    box("label_b", "paper", (0.055, 0.003, 0.038),
        (0.08, -0.112, 0.365), bevel=0.001, seg=1)
    for i, y in enumerate((-0.16, 0.0, 0.16)):
        for x in (-0.20, 0.20):
            cyl(f"pallet_nail_{i}_{x}", "metal", 0.008, 0.008,
                (x, y, 0.092), segments=6)
    box("carton_flap_a", "cardboard", (0.34, 0.010, 0.040),
        (0, 0.145, 0.20), rot=(0.35, 0, 0), bevel=0.002, seg=1)
    box("carton_flap_b", "cardboard", (0.34, 0.010, 0.040),
        (0, -0.145, 0.20), rot=(-0.35, 0, 0), bevel=0.002, seg=1)


BUILDERS = {
    "campus_tree_round": tree_round,
    "campus_tree_tall": tree_tall,
    "campus_shrub": shrub,
    "campus_bench": bench,
    "campus_trash_bin": trash_bin,
    "campus_street_lamp": street_lamp,
    "campus_potted_plant": potted_plant,
    "campus_packing_table": packing_table,
    "campus_stool": stool,
    "campus_pallet_stack": pallet_stack,
}


def export_model(model):
    out = os.path.join(WORLDS, model, "meshes")
    os.makedirs(out, exist_ok=True)
    for fn in os.listdir(out):
        if fn.endswith((".obj", ".mtl")):
            os.remove(os.path.join(out, fn))
    for mat in sorted(GROUPS):
        objs = GROUPS[mat]
        bpy.ops.object.select_all(action="DESELECT")
        for obj in objs:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        if len(objs) > 1:
            bpy.ops.object.join()
        obj = objs[0]
        path = os.path.join(out, f"{mat}.obj")
        bpy.ops.wm.obj_export(
            filepath=path, export_selected_objects=True,
            forward_axis="Y", up_axis="Z",
            apply_modifiers=True, export_uv=False, export_normals=True,
            export_colors=False, export_materials=True,
            export_pbr_extensions=False, export_triangulated_mesh=False,
            path_mode="AUTO",
        )
        tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
        print(f"[campus_mesh] {model}/{mat}.obj  tris={tris}")


def main():
    for model, builder in BUILDERS.items():
        reset_scene()
        builder()
        export_model(model)
    print(f"[campus_mesh] done: {len(BUILDERS)} models -> {WORLDS}")


if __name__ == "__main__":
    main()
