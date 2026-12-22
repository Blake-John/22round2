"""Blender 建模：导出 8 类货物与双层货架的分角色 OBJ 视觉网格。

用法：
    blender -b -P tools/blender/export_cargo_meshes.py -- <输出根目录>

输出结构：
    <out>/<cargo_type>/body.obj|secondary.obj|trim.obj
    <out>/shelf_2tier/board.obj|frame.obj|trim.obj
SDF 只负责引用网格与上色；碰撞/惯性/static 由 export_sdf.py 原样生成。
"""
import json
import math
import os
import sys

import bpy
import bmesh
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "props")))
import spec as S  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/cargo_mesh_build"
os.makedirs(OUT, exist_ok=True)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def to_obj(name, bm, smooth=False):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = smooth
    return ob


def box(name, size, at, bev=0.0, seg=1):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
        v.co.x += at[0]
        v.co.y += at[1]
        v.co.z += at[2]
    ob = to_obj(name, bm, smooth=False)
    if bev > 0.0:
        m = ob.modifiers.new("bev", "BEVEL")
        m.width = min(bev, min(size) * 0.24)
        m.segments = seg
        m.limit_method = "ANGLE"
        m.angle_limit = 0.7
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=m.name)
        for p in ob.data.polygons:
            p.use_smooth = False
    return ob


def cyl(name, radius, depth, at, segs=16, smooth=True, r_top=None, bev=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=segs, radius1=radius,
        radius2=r_top if r_top is not None else radius, depth=depth)
    for v in bm.verts:
        v.co.x += at[0]
        v.co.y += at[1]
        v.co.z += at[2]
    ob = to_obj(name, bm, smooth=smooth)
    if bev > 0.0:
        m = ob.modifiers.new("bev", "BEVEL")
        m.width = min(bev, radius * 0.25, depth * 0.24)
        m.segments = 1
        m.limit_method = "ANGLE"
        m.angle_limit = 0.7
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=m.name)
        for p in ob.data.polygons:
            p.use_smooth = smooth
    return ob


def cyl_x(name, radius, length, at, segs=12):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=segs, radius1=radius,
        radius2=radius, depth=length)
    bmesh.ops.rotate(bm, cent=(0, 0, 0),
                     matrix=Matrix.Rotation(math.pi / 2, 3, "Y"),
                     verts=bm.verts)
    for v in bm.verts:
        v.co.x += at[0]
        v.co.y += at[1]
        v.co.z += at[2]
    return to_obj(name, bm, smooth=True)


def ellipsoid(name, rx, ry, rz, at, u=12, v=6):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=1.0)
    for vert in bm.verts:
        vert.co.x = vert.co.x * rx + at[0]
        vert.co.y = vert.co.y * ry + at[1]
        vert.co.z = vert.co.z * rz + at[2]
    return to_obj(name, bm, smooth=True)


def dome_ellipse(name, radius, height, lift, segs=16, flat_y=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=max(4, segs // 2),
                              radius=1.0)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-6],
                     context="VERTS")
    open_edges = [e for e in bm.edges if len(e.link_faces) < 2]
    ring = sorted({v for e in open_edges for v in e.verts},
                  key=lambda v: math.atan2(v.co.y, v.co.x))
    center = bm.verts.new((0.0, 0.0, 0.0))
    for i, v0 in enumerate(ring):
        v1 = ring[(i + 1) % len(ring)]
        bm.faces.new((center, v1, v0))
    for vert in bm.verts:
        vert.co.x *= radius
        vert.co.y *= flat_y if flat_y else radius
        vert.co.z = vert.co.z * height + lift
    return to_obj(name, bm, smooth=True)


def lathe(name, profile, segs=16, at=(0, 0, 0)):
    bm = bmesh.new()
    n = len(profile)
    axis = {}
    for j, (r, z) in enumerate(profile):
        if abs(r) < 1e-9:
            axis[j] = bm.verts.new((at[0], at[1], z + at[2]))
    rings = []
    for i in range(segs):
        ca, sa = math.cos(2.0 * math.pi * i / segs), math.sin(2.0 * math.pi * i / segs)
        ring = []
        for j, (r, z) in enumerate(profile):
            if j in axis:
                ring.append(axis[j])
            else:
                ring.append(bm.verts.new((r * ca + at[0], r * sa + at[1], z + at[2])))
        rings.append(ring)
    for i in range(segs):
        a, b = rings[i], rings[(i + 1) % segs]
        for j in range(n):
            j2 = (j + 1) % n
            quad = []
            for v in (a[j], a[j2], b[j2], b[j]):
                if v not in quad:
                    quad.append(v)
            if len(quad) >= 3:
                try:
                    bm.faces.new(quad)
                except ValueError:
                    pass
    return to_obj(name, bm, smooth=True)


def sweep_arc(name, half_span, arc_h, z_base, tube_w, tube_h, segs=12):
    bm = bmesh.new()
    rings = []
    for i in range(segs + 1):
        th = math.pi * i / segs
        px = -half_span * math.cos(th)
        pz = z_base + arc_h * math.sin(th)
        tx = half_span * math.sin(th)
        tz = arc_h * math.cos(th)
        tl = math.hypot(tx, tz) or 1.0
        tx, tz = tx / tl, tz / tl
        nx, nz = -tz, tx
        ring = []
        for (u, v) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            ring.append(bm.verts.new((
                px + nx * v * tube_h / 2.0,
                u * tube_w / 2.0,
                pz + nz * v * tube_h / 2.0)))
        rings.append(ring)
    for i in range(segs):
        a, b = rings[i], rings[i + 1]
        for k in range(4):
            k2 = (k + 1) % 4
            bm.faces.new([a[k], a[k2], b[k2], b[k]])
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    return to_obj(name, bm, smooth=True)


def build_oil_drum():
    R, H = 0.14, 0.24
    return {
        "body": [cyl("body", R, 0.232, (0, 0, 0.116), segs=12)],
        "secondary": [
            cyl("lid", R * 0.85, 0.012, (0, 0, 0.238), segs=12),
            cyl("rim_lo", R + 0.004, 0.012, (0, 0, 0.006), segs=12),
            cyl("rim_hi", R + 0.004, 0.012, (0, 0, 0.226), segs=12),
        ],
        "trim": [
            cyl("hoop_lo", R + 0.008, 0.020, (0, 0, 0.055), segs=12),
            cyl("hoop_hi", R + 0.008, 0.020, (0, 0, 0.175), segs=12),
            cyl("bung", 0.024, 0.004, (0.070, 0.0, 0.243), segs=8),
        ],
    }


def build_tool_case():
    L, W, H = 0.34, 0.24, 0.20
    return {
        "body": [box("base", (L, W, H * 0.77), (0, 0, H * 0.385), bev=0.006)],
        "secondary": [box("lid", (L * 1.02, W * 1.02, 0.046),
                          (0, 0, 0.177), bev=0.005)],
        "trim": [
            box("seam", (L * 1.012, W * 1.012, 0.008), (0, 0, 0.153)),
            box("handle_bar", (0.12, 0.02, 0.014), (0, 0, H + 0.022)),
            box("handle_post_0", (0.018, 0.018, 0.016), (-0.05, 0, H + 0.008)),
            box("handle_post_1", (0.018, 0.018, 0.016), (0.05, 0, H + 0.008)),
            box("latch_0", (0.03, 0.03, 0.018), (-0.10, -W / 2 - 0.005, H * 0.77)),
            box("latch_1", (0.03, 0.03, 0.018), (0.10, -W / 2 - 0.005, H * 0.77)),
            box("lid_rib_0", (0.028, W * 0.82, 0.004), (-0.08, 0, 0.202)),
            box("lid_rib_1", (0.028, W * 0.82, 0.004), (0.08, 0, 0.202)),
        ],
    }


def build_crate_tote():
    L, W, H = 0.36, 0.28, 0.24
    trim = []
    for z in (0.045, 0.105, 0.165):
        for sy in (-1, 1):
            trim.append(box("rib", (L * 0.92, 0.008, 0.012),
                            (0, sy * (W / 2 + 0.002), z)))
    for sx in (-1, 1):
        trim.append(box("handle", (0.012, 0.10, 0.022),
                        (sx * (L / 2 - 0.002), 0, 0.170)))
    for sx in (-1, 1):
        trim.append(box("lid_latch", (0.05, 0.004, 0.018),
                        (sx * 0.11, -(W * 1.03 / 2 + 0.001), 0.218)))
    return {
        "body": [box("shell", (L, W, H * 0.88), (0, 0, H * 0.44), bev=0.008)],
        "secondary": [box("lid", (L * 1.03, W * 1.03, H * 0.14),
                          (0, 0, H * 0.88 + H * 0.07), bev=0.006)],
        "trim": trim,
    }


def build_bottle_pack():
    L, W, H = 0.30, 0.22, 0.24
    body, secondary, trim = [], [], []
    for sx in (-1, 1):
        for sy in (-1, 1):
            dx, dy = sx * 0.085, sy * 0.052
            body.append(cyl("bottle", 0.032, 0.155, (dx, dy, 0.1025), segs=10))
            secondary.append(cyl("label", 0.0335, 0.030, (dx, dy, 0.100), segs=6))
            trim.append(cyl("neck", 0.017, 0.045, (dx, dy, 0.2025), segs=6,
                            r_top=0.011))
            trim.append(cyl("cap", 0.020, 0.022, (dx, dy, 0.236), segs=6))
    secondary.append(box("tray", (L, W, 0.025), (0, 0, 0.0125), bev=0.004))
    return {"body": body, "secondary": secondary, "trim": trim}


def build_jerry_can():
    L, W, H = 0.24, 0.18, 0.25
    body_h = 0.196
    return {
        "body": [box("body", (L, W, body_h), (0, 0, body_h / 2), bev=0.008)],
        "secondary": [
            box("panel_front", (0.15, 0.003, 0.10), (0, -(W / 2 + 0.0005), 0.110)),
            box("panel_back", (0.15, 0.003, 0.10), (0, (W / 2 + 0.0005), 0.110)),
        ],
        "trim": [
            box("handle_bar", (0.014, 0.012, 0.062), (L / 2 + 0.020, 0, 0.168)),
            box("handle_post_0", (0.026, 0.012, 0.014),
                (L / 2 + 0.009, -0.030, 0.200)),
            box("handle_post_1", (0.026, 0.012, 0.014),
                (L / 2 + 0.009, 0.030, 0.200)),
            cyl("spout", 0.020, 0.026, (-L / 2 + 0.036, 0, body_h + 0.013), segs=10),
            cyl("spout_cap", 0.023, 0.010,
                (-L / 2 + 0.036, 0, body_h + 0.030), segs=10),
        ],
    }


def build_helmet():
    SHELL_R, SHELL_H = 0.115, 0.118
    LIFT = 0.002
    BRIM_R, BRIM_T = 0.132, 0.014
    return {
        "body": [dome_ellipse("shell", SHELL_R, SHELL_H, lift=LIFT, segs=16)],
        "secondary": [
            cyl("brim", BRIM_R, BRIM_T, (0, 0, LIFT + BRIM_T / 2), segs=12),
            ellipsoid("peak", 0.078, 0.062, BRIM_T * 0.52,
                      (0, -(BRIM_R - 0.014), LIFT + BRIM_T * 0.55), u=12, v=6),
            dome_ellipse("ridge", SHELL_R * 0.995, SHELL_H * 1.02, lift=LIFT,
                         segs=12, flat_y=0.030),
        ],
        "trim": [
            lathe("brim_lip",
                  [(BRIM_R, LIFT), (BRIM_R + 0.004, LIFT),
                   (BRIM_R + 0.004, LIFT + 0.004),
                   (BRIM_R, LIFT + 0.004)], segs=12),
            box("lug_0", (0.030, 0.034, 0.012), (-0.055, 0, 0.008)),
            box("lug_1", (0.030, 0.034, 0.012), (0.055, 0, 0.008)),
        ],
    }


def build_bucket():
    R_BOT, R_TOP, body_h, WALL = 0.105, 0.140, 0.170, 0.008
    body_profile = [
        (0.0, 0.0), (R_BOT, 0.0), (R_TOP, body_h),
        (R_TOP - WALL, body_h), (R_BOT - WALL, WALL), (0.0, WALL),
    ]
    rim_profile = [
        (R_TOP, body_h), (R_TOP + 0.005, body_h + 0.012),
        (R_TOP - WALL, body_h + 0.012), (R_TOP - WALL, body_h),
    ]
    sec = [
        lathe("rim", rim_profile, segs=12),
        cyl("base", R_BOT - 0.002, 0.010, (0, 0, 0.005), segs=12),
    ]
    for sx in (-1, 1):
        sec.append(box("ear", (0.016, 0.024, 0.020),
                       (sx * (R_TOP - 0.006), 0, body_h + 0.010)))
    return {
        "body": [lathe("bucket_body", body_profile, segs=12)],
        "secondary": sec,
        "trim": [sweep_arc("handle", half_span=R_TOP - 0.004, arc_h=0.048,
                           z_base=body_h + 0.010, tube_w=0.012, tube_h=0.010,
                           segs=10)],
    }


def build_pipe_bundle():
    L, W, H = 0.38, 0.26, 0.14
    pr = 0.042
    body, secondary, trim = [], [], []
    for sy in (-1, 0, 1):
        y = sy * 2 * pr
        body.append(cyl_x("pipe", pr, L - 0.008, (0, y, pr), segs=10))
        for sx in (-1, 1):
            secondary.append(cyl_x("end_cap", pr + 0.001, 0.004,
                                   (sx * (L / 2 - 0.002), y, pr), segs=8))
    for sx in (-1, 1):
        trim.append(box("strap", (0.014, 6 * pr + 0.008, 2 * pr + 0.010),
                        (sx * L * 0.26, 0, (2 * pr + 0.010) / 2)))
        trim.append(box("buckle", (0.020, 0.030, 0.020),
                        (sx * L * 0.26, 0, 2 * pr + 0.010 + 0.006)))
    return {"body": body, "secondary": secondary, "trim": trim}


BUILDERS = {
    "oil_drum": build_oil_drum,
    "tool_case": build_tool_case,
    "crate_tote": build_crate_tote,
    "bottle_pack": build_bottle_pack,
    "jerry_can": build_jerry_can,
    "helmet": build_helmet,
    "bucket": build_bucket,
    "pipe_bundle": build_pipe_bundle,
}


def build_shelf():
    L, P, T, B = S.SHELF_L, S.SHELF_POST, S.SHELF_BOARD_T, S.SHELF_BOARD_SIZE
    z2, zt = S.SHELF_TIER2_Z, S.SHELF_TOP_Z
    off = (L - P) / 2
    board, frame, trim = [], [], []
    for name, zc in (("board_tier1", T / 2.0), ("board_tier2", z2 + T / 2.0)):
        board.append(box(name, (B, B, T), (0, 0, zc), bev=0.004))
        z0 = 0.0 if name == "board_tier1" else z2
        lip_z = z0 + (T + 0.004) / 2.0
        for sx in (-1, 1):
            frame.append(box("lip_x", (0.018, B + 0.020, T + 0.004),
                             (sx * B / 2.0, 0, lip_z)))
        for sy in (-1, 1):
            frame.append(box("lip_y", (B + 0.020, 0.018, T + 0.004),
                             (0, sy * B / 2.0, lip_z)))
        for lx in (-0.42, 0.42):
            for sy in (-1, 1):
                trim.append(box("edge_label", (0.18, 0.006, 0.018),
                                (lx, sy * (B / 2.0 + 0.010), zc + 0.006)))
    for sx in (-1, 1):
        for sy in (-1, 1):
            tag = f'{"e" if sx > 0 else "w"}{"n" if sy > 0 else "s"}'
            frame.append(box(f"post_{tag}", (P, P, zt),
                             (sx * off, sy * off, zt / 2.0), bev=0.004))
            trim.append(box(f"cap_{tag}", (P + 0.002, P + 0.002, 0.012),
                            (sx * off, sy * off, zt - 0.006)))
            trim.append(box(f"foot_{tag}", (P + 0.002, P + 0.002, 0.015),
                            (sx * off, sy * off, 0.0075)))
    return {"board": board, "frame": frame, "trim": trim}


def export_roles(model_key, roles):
    out_dir = os.path.join(OUT, model_key)
    os.makedirs(out_dir, exist_ok=True)
    for fn in os.listdir(out_dir):
        if fn.endswith((".obj", ".mtl")):
            os.remove(os.path.join(out_dir, fn))
    stats = {}
    for role, parts in roles.items():
        for o in bpy.data.objects:
            o.select_set(False)
        for o in parts:
            o.select_set(True)
        bpy.context.view_layer.objects.active = parts[0]
        if len(parts) > 1:
            bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        ob.name = f"{model_key}_{role}"
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        path = os.path.join(out_dir, f"{role}.obj")
        bpy.ops.wm.obj_export(
            filepath=path, export_selected_objects=True,
            forward_axis="Y", up_axis="Z",
            apply_modifiers=True, export_uv=False, export_normals=True,
            export_colors=False, export_materials=False,
            export_pbr_extensions=False, export_triangulated_mesh=False,
            path_mode="AUTO",
        )
        canonicalize_obj(path)
        me = ob.data
        tris = sum(max(0, len(p.vertices) - 2) for p in me.polygons)
        vs = [v.co for v in me.vertices]
        bbox = [round(min(v[i] for v in vs), 4) for i in range(3)] + \
               [round(max(v[i] for v in vs), 4) for i in range(3)]
        stats[role] = {"tris": tris, "verts": len(me.vertices), "bbox": bbox}
    return stats


def canonicalize_obj(path):
    """消除 Blender OBJ 导出中面/法线枚举顺序的不确定性，保证双包字节一致。"""
    header, v_lines, vn_lines, faces = [], [], [], []
    for line in open(path, encoding="utf-8").read().splitlines():
        if line.startswith("v "):
            v_lines.append(line)
        elif line.startswith("vn "):
            vn_lines.append(line)
        elif line.startswith("f "):
            toks = []
            for tok in line.split()[1:]:
                parts = tok.split("/")
                toks.append((int(parts[0]), int(parts[2]) if len(parts) > 2 and parts[2] else 0))
            # 旋转顶点环，使最小顶点索引在最前（保持绕向）
            k = min(range(len(toks)), key=lambda i: toks[i][0])
            toks = toks[k:] + toks[:k]
            faces.append(toks)
        elif line.startswith("#") or line.startswith("o ") or line.startswith("s "):
            header.append(line)
    faces.sort(key=lambda toks: [t[0] for t in toks])
    new_normals = []
    normal_map = {}
    out_faces = []
    for toks in faces:
        out = []
        for vi, ni in toks:
            n = vn_lines[ni - 1] if ni > 0 else ""
            if n not in normal_map:
                normal_map[n] = len(new_normals) + 1
                new_normals.append(n)
            out.append(f"{vi}//{normal_map[n]}")
        out_faces.append("f " + " ".join(out))
    lines = ["# canonicalized cargo mesh"] + v_lines + new_normals + out_faces
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    all_stats = {}
    reset()
    roles = build_shelf()
    all_stats["shelf_2tier"] = export_roles("shelf_2tier", roles)
    for tname, builder in BUILDERS.items():
        reset()
        roles = builder()
        all_stats[tname] = export_roles(tname, roles)
    with open(os.path.join(OUT, "stats.json"), "w", encoding="utf-8") as f:
        json.dump(all_stats, f, ensure_ascii=False, indent=2)
    print("[cargo_mesh] " + json.dumps(all_stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
