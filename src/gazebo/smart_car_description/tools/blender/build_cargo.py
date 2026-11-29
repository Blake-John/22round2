"""Blender 建模：8 类日用品货物（v3 仓储场景）。

全部尺寸来自 props/spec.py。输出：
  - 每件的网格体检数据（boundary/nonmanifold/loose/normals）
  - 一张总览 iso 渲染图到 outdir
  - 合并导出 GLB

8 类刻意做成不同的基本轮廓，让分类不必依赖颜色：
  圆柱 / 长条箱 / 矮宽箱 / 多圆柱组 / 方壶(侧把手) / 半球(带檐) / 软袋(鼓包) / 横置管束

用法（由 blender_rt_headless script_file 调用）：
    blender -b -P tools/blender/build_cargo.py
"""
import bpy, bmesh, json, math, os, sys
from mathutils import Vector, Matrix

# 【Humble 版】spec.py 从本包 props/ 读取，不硬编码 Jazzy 侧路径。
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "props")))
import spec as S

OUT = "/tmp/cargo_build"
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)


def box(name, size, at, bev=0.003):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]
        v.co.x += at[0]; v.co.y += at[1]; v.co.z += at[2]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    if bev:
        m = ob.modifiers.new("b", "BEVEL"); m.width = bev; m.segments = 2
        m.limit_method = 'ANGLE'; m.angle_limit = 0.7
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=m.name)
    return ob


def cyl(name, radius, depth, at, verts=24, bev=0.003, r_top=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts,
                          radius1=radius, radius2=r_top if r_top else radius,
                          depth=depth)
    for v in bm.verts:
        v.co.x += at[0]; v.co.y += at[1]; v.co.z += at[2]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    if bev:
        m = ob.modifiers.new("b", "BEVEL"); m.width = bev; m.segments = 2
        m.limit_method = 'ANGLE'; m.angle_limit = 0.7
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=m.name)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def merge(parts, name, color):
    for o in bpy.data.objects:
        o.select_set(False)
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active; ob.name = name
    for p in ob.data.polygons:
        p.use_smooth = False
    mat = bpy.data.materials.new("M-" + name); mat.use_nodes = True
    mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*color, 1)
    ob.data.materials.append(mat)
    return ob


def cyl_x(name, radius, length, at, verts=20):
    """沿 x 轴横置的圆柱。

    必须用 bmesh.ops.rotate（det = +1 的真旋转）来转向：
    手工写 `v.co.x, v.co.z = v.co.z, -v.co.x` 看着像绕 y 转 90°，
    实际是**镜像变换**（det = -1），会把法线整体翻反，
    导出的 signed_volume 变负 —— 网格体检的门会拦下它。
    """
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts,
                          radius1=radius, radius2=radius, depth=length)
    bmesh.ops.rotate(bm, cent=(0, 0, 0),
                     matrix=Matrix.Rotation(math.pi / 2, 3, 'Y'), verts=bm.verts)
    bmesh.ops.translate(bm, vec=at, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def dome_ellipse(name, radius, height, lift, segs=32, flat_y=None):
    """上半椭球 + 封底，顶到 z = lift + height。

    做法：建球 → 删下半 → 用 holes_fill 封开口（保证 0 开边）→ 再做
    非等比缩放，把半球拉成"高穹顶"。
    直接 clamp z 会压出退化面（一圈顶点重合），开边体检过不了。

    flat_y：把 y 方向压扁到此半宽，用来生成「贴壳的加强脊」这类窄压条。
    """
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=segs // 2,
                              radius=1.0)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-6],
                     context='VERTS')
    open_edges = [e for e in bm.edges if len(e.link_faces) < 2]
    bmesh.ops.holes_fill(bm, edges=open_edges, sides=segs * 2)
    for v in bm.verts:
        v.co.x *= radius
        v.co.y *= flat_y if flat_y else radius
        v.co.z = v.co.z * height + lift       # 半球 z∈[0,1] → [lift, lift+height]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def frustum(name, r_bottom, r_top, height, at, verts=28, closed=True):
    """圆台（上窄下宽）：用 create_cone 的 radius1/radius2。"""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=closed, segments=verts,
                          radius1=r_bottom, radius2=r_top, depth=height)
    bmesh.ops.translate(bm, vec=at, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def blob(name, L, W, sz, waist=0.18):
    """鼓包袋身：椭球 + 腰部收缩，底部压平到 z=0。

    注意：create_uvsphere 的半径按 0.5 建（坐标范围 ±0.5），
    所以乘 L / W 才能让外形正好是 L × W。
    """
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=26, v_segments=16, radius=0.5)
    for v in bm.verts:
        v.co.x *= L; v.co.y *= W
        v.co.z = max((v.co.z + 0.5) * sz, 0.0)          # 压到底面 z=0
        f = 1.0 - waist * math.cos(min(v.co.z / sz, 1.0) * math.pi)
        v.co.x *= f; v.co.y *= f
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def lathe(name, profile, segs=36, at=(0, 0, 0)):
    """把 (r, z) 闭合折线绕 z 轴旋转成**封闭流形**回转体。

    profile 里有 r=0 的点会被当作轴点（整圈共享一个顶点），
    这样底面/内底面不会退化成重合顶点，开边与非流形边都归零。
    相邻两个点都是轴点时跳过该面（那是轴线本身，不成面）。
    """
    bm = bmesh.new()
    n = len(profile)
    axis = {}
    for j, (r, z) in enumerate(profile):
        if abs(r) < 1e-9:
            axis[j] = bm.verts.new((at[0], at[1], z + at[2]))

    rings = []
    for i in range(segs):
        ang = 2.0 * math.pi * i / segs
        ca, sa = math.cos(ang), math.sin(ang)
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

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def sweep_arc(name, half_span, arc_h, z_base, tube_w, tube_h, segs=16):
    """沿半圆拱心线扫掠矩形截面，生成连续的提梁（封闭流形）。

    box 拼接的提梁每段是孤立实体，看起来像"顶面上一排小凸起"；
    扫掠出来的才是真正连续的提手。
    """
    bm = bmesh.new()
    rings = []
    for i in range(segs + 1):
        th = math.pi * i / segs
        # 拱心线点与切向（xz 平面内）
        px = -half_span * math.cos(th)
        pz = z_base + arc_h * math.sin(th)
        tx = half_span * math.sin(th)
        tz = arc_h * math.cos(th)
        tl = math.hypot(tx, tz) or 1.0
        tx, tz = tx / tl, tz / tl
        nx, nz = -tz, tx                    # 平面内法向
        ring = []
        for (u, v) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            # u 沿 y（管宽），v 沿平面法向（管厚）
            x = px + nx * v * tube_h / 2.0
            y = u * tube_w / 2.0
            z = pz + nz * v * tube_h / 2.0
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    for i in range(segs):
        a, b = rings[i], rings[i + 1]
        for k in range(4):
            k2 = (k + 1) % 4
            bm.faces.new([a[k], a[k2], b[k2], b[k]])
    bm.faces.new(rings[0][::-1])            # 两端封盖
    bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def ellipsoid(name, rx, ry, rz, at, segs=24):
    """实心椭球（封闭流形），用于鸭舌这类需要圆润过渡的部件。"""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=segs // 2,
                              radius=1.0)
    for v in bm.verts:
        v.co.x = v.co.x * rx + at[0]
        v.co.y = v.co.y * ry + at[1]
        v.co.z = v.co.z * rz + at[2]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def audit(ob):
    me = ob.data
    bm = bmesh.new(); bm.from_mesh(me)
    boundary = sum(1 for e in bm.edges if len(e.link_faces) < 2)
    nonman = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    lv = sum(1 for v in bm.verts if len(v.link_edges) == 0)
    le = sum(1 for e in bm.edges if len(e.link_faces) == 0)
    b2 = bmesh.new(); b2.from_mesh(me)
    bmesh.ops.triangulate(b2, faces=b2.faces)
    vol = 0.0
    for f in b2.faces:
        vv = [v.co for v in f.verts]
        if len(vv) == 3:
            vol += vv[0].dot(vv[1].cross(vv[2])) / 6.0
    b2.free()
    seen = set(); shells = 0
    for v in bm.verts:
        if v.index in seen:
            continue
        shells += 1; stack = [v]; seen.add(v.index)
        while stack:
            cur = stack.pop()
            for e in cur.link_edges:
                o = e.other_vert(cur)
                if o.index not in seen:
                    seen.add(o.index); stack.append(o)
    bm.free()
    vs = [ob.matrix_world @ v.co for v in me.vertices]
    return {"obj": ob.name, "verts": len(me.vertices), "faces": len(me.polygons),
            "bbox": [round(min(v[i] for v in vs), 3) for i in range(3)] +
                    [round(max(v[i] for v in vs), 3) for i in range(3)],
            "boundary": boundary, "nonmanifold": nonman,
            "loose_verts": lv, "loose_edges": le,
            "shells": shells, "signed_volume": round(vol, 6)}


# ---------- 1. oil_drum 矮圆柱油桶 Ø0.28 × 0.24 ----------
R, H = 0.14, 0.24
parts = [cyl("body", R, H, (0, 0, H / 2), verts=28)]
parts += [cyl("hoop_lo", R + 0.008, 0.022, (0, 0, 0.045), verts=28),
          cyl("hoop_hi", R + 0.008, 0.022, (0, 0, H - 0.045), verts=28)]
parts += [cyl("lid", R * 0.85, 0.012, (0, 0, H - 0.001), verts=28)]
oil = merge(parts, "GEO-oil_drum", S.CARGO_TYPES[0][2])

# ---------- 2. tool_case 带把手工具箱 ----------
L, W, H = 0.34, 0.24, 0.22   # 箱体高 0.22，提手顶到 0.245（<= spec 0.25）
parts = [box("base", (L, W, H * 0.77), (0, 0, H * 0.385))]
parts += [box("lid", (L * 1.02, W * 1.02, H * 0.20), (0, 0, H * 0.77 + H * 0.10))]
# 提手：两根短柱 + 横杆，总高不超过 0.245
for sx in (-1, 1):
    parts.append(box("handle_post", (0.018, 0.018, 0.016), (sx * 0.05, 0, H + 0.008)))
parts.append(box("handle_bar", (0.12, 0.02, 0.014), (0, 0, H + 0.022)))
for sx in (-1, 1):
    parts.append(box("latch", (0.03, 0.03, 0.018), (sx * 0.10, -W / 2 - 0.005, H * 0.77)))
tool = merge(parts, "GEO-tool_case", S.CARGO_TYPES[1][2])

# ---------- 3. crate_tote 带盖周转箱 ----------
L, W, H = 0.36, 0.28, 0.24
parts = [box("shell", (L, W, H * 0.88), (0, 0, H * 0.44))]
parts += [box("lid", (L * 1.03, W * 1.03, H * 0.14), (0, 0, H * 0.88 + H * 0.07))]
for k in range(3):
    z = 0.045 + k * 0.055
    for sy in (-1, 1):
        parts.append(box("rib", (L * 0.92, 0.008, 0.012), (0, sy * (W / 2 + 0.002), z)))
crate = merge(parts, "GEO-crate_tote", S.CARGO_TYPES[2][2])

# ---------- 4. bottle_pack 瓶装组 ----------
L, W, H = 0.30, 0.22, 0.24
parts = [box("tray", (L, W, 0.025), (0, 0, 0.0125))]
br, bh = 0.030, 0.155
for (dx, dy) in [(-0.07, -0.045), (0.07, -0.045), (-0.07, 0.045), (0.07, 0.045)]:
    parts.append(cyl("bottle_body", br, bh, (dx, dy, 0.025 + bh / 2), verts=18))
    parts.append(cyl("neck", br, 0.045, (dx, dy, 0.025 + bh + 0.0225),
                     verts=18, r_top=br * 0.55))
    parts.append(cyl("cap", br * 0.6, 0.022, (dx, dy, 0.025 + bh + 0.045 + 0.011), verts=18))
bottle = merge(parts, "GEO-bottle_pack", S.CARGO_TYPES[3][2])

# ---------- 5. jerry_can 方油壶（总高 ≤0.25）----------
# 矮方体 + 侧提手（凸出轮廓）+ 顶壶嘴
L, W, H = 0.24, 0.18, 0.25
body_h = 0.196                      # 壶身高度
parts = [box("body", (L, W, body_h), (0, 0, body_h / 2))]
# 侧提手：横杆 + 两根短柱，贴在 +x 侧，顶部不超过 0.238
hb = L / 2 + 0.020
parts.append(box("handle_bar", (0.014, 0.012, 0.062), (hb, 0, 0.168)))
for sy in (-1, 1):
    parts.append(box("handle_post", (0.026, 0.012, 0.014),
                     (L / 2 + 0.009, sy * 0.030, 0.200)))
# 顶壶嘴：矮短圆柱 + 盖，最高 0.232
parts.append(cyl("spout", 0.020, 0.026, (-L / 2 + 0.036, 0, body_h + 0.013), verts=16))
parts.append(cyl("spout_cap", 0.023, 0.010, (-L / 2 + 0.036, 0, body_h + 0.030), verts=16))
jerry = merge(parts, "GEO-jerry_can", S.CARGO_TYPES[4][2])

# ---------- 6. helmet 安全帽（真实安全帽比例，宽 > 高）----------
# 真实安全帽三要素：① 帽壳是**宽大于高的扁穹顶**（不是钟形/礼帽）
# ② 一圈**宽而平的帽檐**在壳底向外伸出 ③ 顶部纵向加强脊压在壳面上、不悬空。
#
# 两次失败的原因：
#   a) 最初 dome 压得太扁（顶只到 0.122），顶脊却放 0.160 —— 悬空 0.044 m，
#      从侧面看像礼帽的窄帽檐；
#   b) 改成高穹顶后 R=0.10 / H=0.15，成了**高窄钟形**。
# 现在：R=0.115（直径 0.23）、壳高 0.112，宽度明显大于高度。
SHELL_R = 0.115
SHELL_H = 0.112
LIFT = 0.012                      # 帽檐底面高度（贴地）
BRIM_R = 0.132                    # 帽檐半径 > 壳半径，形成外伸
BRIM_T = 0.014

# ① 帽壳：扁椭球上半 + 封底
parts = [dome_ellipse("shell", SHELL_R, SHELL_H, lift=LIFT)]

# ② 帽檐：宽而平的外伸盘 + 边缘小立唇（让轮廓不像钟口）
parts.append(cyl("brim", BRIM_R, BRIM_T, (0, 0, LIFT + BRIM_T / 2), verts=36))
parts.append(cyl("brim_lip", BRIM_R + 0.004, 0.008,
                 (0, 0, LIFT + BRIM_T - 0.002), verts=36))
# 前伸檐（鸭舌）：**用扁椭球做出圆润的鸭舌**，不用方块 ——
# 方块边角生硬，从侧面看像"插进去一片板"；椭球与帽檐过渡自然。
parts.append(ellipsoid("peak", 0.078, 0.062, BRIM_T * 0.52,
                       (0, -(BRIM_R - 0.014), LIFT + BRIM_T * 0.55)))

# ③ 纵向加强脊：用**扁椭球压条**贴在壳面上。
#    矩形 box 无论怎么调高度，两端都会脱离曲面（球面是连续弯曲的）；
#    用与壳同曲率的扁椭球，整条自然贴合。
parts.append(dome_ellipse("ridge", SHELL_R * 0.995, SHELL_H * 1.020, lift=LIFT,
                          segs=32, flat_y=0.030))
helmet = merge(parts, "GEO-helmet", S.CARGO_TYPES[5][2])

# ---------- 7. bucket 水桶（空腔锥台 + 连续提梁，高 0.23）----------
# 轮廓特征：全场**唯一上宽下窄的锥台**（油桶是正圆柱，形成明确对比）
#
# 两次失败：
#   a) closed=False 的开口管 → 64 条开边，网格体检不过；
#   b) 实心锥台 + 小凹坑 → 顶面被平封，看起来像"浅盆"，不像桶。
# 现在用 lathe 转出**真正带内腔的封闭回转体**（壁厚 8 mm、内底可见），
# 提梁改用 sweep_arc 扫掠 —— 连续的一根，而不是顶面上一排小凸块。
L, W, H = 0.30, 0.30, 0.23
R_BOT, R_TOP = 0.105, 0.140
body_h = 0.170
WALL = 0.008

# 外壁上升 → 桶沿 → 内壁下降 → 内底 → 回到外底，闭合
profile = [
    (0.0, 0.0),                     # 外底中心
    (R_BOT, 0.0),                   # 外底边缘
    (R_TOP, body_h),                # 外壁上沿（上宽下窄）
    (R_TOP + 0.005, body_h + 0.012),# 桶沿外翻
    (R_TOP - WALL, body_h + 0.012), # 桶沿内边
    (R_BOT - WALL, WALL),           # 内壁下沿
    (0.0, WALL),                    # 内底中心（桶里有空间）
]
parts = [lathe("body", profile, segs=40)]

# 桶底加厚（贴地），让底部看起来更实
parts.append(cyl("base", R_BOT - 0.002, 0.010, (0, 0, 0.005), verts=40))

# 提梁：半圆拱扫掠，拱顶 0.222，两端落在桶沿上
parts.append(sweep_arc("handle", half_span=R_TOP - 0.004, arc_h=0.052,
                       z_base=body_h + 0.010, tube_w=0.013, tube_h=0.011,
                       segs=20))
# 两侧吊耳（把提梁根部与桶沿连成一体）
for sx in (-1, 1):
    parts.append(box("ear", (0.016, 0.024, 0.020),
                     (sx * (R_TOP - 0.006), 0, body_h + 0.010)))
bucket = merge(parts, "GEO-bucket", S.CARGO_TYPES[6][2])

# ---------- 8. pipe_bundle 管束（3 根横置圆管 + 两道捆带，最扁）----------
# 3 管**紧贴**并排（间距 = 2r）才能同时满足宽 0.26 / 高 0.14：
#   深度 = 6r ≤ 0.26 → r ≤ 0.0433；高度 = 2r
L, W, H = 0.38, 0.26, 0.14
pr = 0.042                          # 管半径，3 管紧贴 → 深度 0.252、高 0.084
parts = []
for sy in (-1, 0, 1):
    parts.append(cyl_x("pipe", pr, L, (0, sy * (2 * pr), H / 2)))
# 两道捆带（环抱三管）
for sx in (-1, 1):
    parts.append(box("strap", (0.014, 6 * pr + 0.008, 2 * pr + 0.010),
                     (sx * L * 0.26, 0, H / 2)))
pipes = merge(parts, "GEO-pipe_bundle", S.CARGO_TYPES[7][2])

objs = [oil, tool, crate, bottle, jerry, helmet, bucket, pipes]
print("HEADLESS " + json.dumps([audit(o) for o in objs]))

# ---------- 渲染 iso 图（每件单独摆开）----------
sc = bpy.context.scene
cd = bpy.data.cameras.new("C"); cam = bpy.data.objects.new("C", cd)
sc.collection.objects.link(cam); sc.camera = cam
li = bpy.data.lights.new("L", "SUN"); li.energy = 3.5
lo = bpy.data.objects.new("L", li); sc.collection.objects.link(lo)
lo.rotation_euler = (math.radians(50), 0, math.radians(35))
sc.render.resolution_x = 480; sc.render.resolution_y = 360
sc.render.image_settings.file_format = 'PNG'

def look(obj, t):
    obj.rotation_euler = (Vector(t) - obj.location).to_track_quat('-Z', 'Y').to_euler()

# 把 8 件在 x 上摆开，一次渲染出全部
for i, o in enumerate(objs):
    o.location = Vector((i * 0.52, 0, 0))
cam.location = Vector((1.85, -4.6, 3.4))
look(cam, (1.82, 0, 0.10))
sc.render.resolution_x = 900; sc.render.resolution_y = 340
sc.render.filepath = os.path.join(OUT, "cargo_all.png")
bpy.ops.render.render(write_still=True)

# 逐件特写（造型验收用：安全帽/水桶这类需要看清轮廓）
sc.render.resolution_x = 420; sc.render.resolution_y = 380
for i, o in enumerate(objs):
    for j, other in enumerate(objs):
        other.hide_render = (j != i)
    # 斜前上方俯视，能同时看清顶面和正面轮廓
    cam.location = Vector((o.location.x + 0.42, -0.62, 0.46))
    look(cam, (o.location.x, 0, 0.09))
    sc.render.filepath = os.path.join(OUT, f"item_{i}_{o.name.replace('GEO-', '')}.png")
    bpy.ops.render.render(write_still=True)
for o in objs:
    o.hide_render = False

# 导出合并 GLB
for o in bpy.data.objects:
    o.select_set(False)
for o in objs:
    o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "cargo_types.glb"),
                          use_selection=True, export_format='GLB')
print("GLB_EXPORTED")
