#!/usr/bin/env python3
"""生成智能小车精细化视觉网格（OBJ + MTL，单位 m，base_link 坐标系）。

坐标约定：+X 车头、+Y 左、+Z 上，原点为 base_link。
保持原车体/车轮碰撞包络与运动学位置：
  - 车身视觉包络 0.45 x 0.22 x 0.12 m（x ±0.225 / y ±0.11 / z ±0.06），
    碰撞盒、惯性参数不变；
  - 车轮视觉半径 0.05 m、宽度 0.03 m，与碰撞圆柱一致，轮心仍在原 wheel link 原点；
  - 激光雷达低矮化并直接贴合车顶（无垫高基座/雷达塔），摄像头集成到前机盖中央：
    lidar_joint origin=(-0.025, 0, 0.074)（离地 0.184 m，车顶平面 z=0.060 直接安装），
    camera_joint origin=(0.185, 0, 0.034)（离地 0.144 m，前机盖前端中央，上仰 3.0°）；
    sensor 话题、frame_id、内参、噪声与碰撞几何均不改动。

用法（在包根目录执行）：
    blender -b --python props/build_smart_car_model.py
可选预览（输出 6 视角 PNG）：
    CAR_RENDER=1 CAR_PREVIEW_DIR=log/verify/car_model blender -b --python props/build_smart_car_model.py
"""
import bpy, bmesh, math, os, sys, json
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
OUT = os.environ.get('CAR_OUT', os.path.join(PKG, 'meshes', 'smart_car'))
RENDER = os.environ.get('CAR_RENDER', '0') == '1'
PREVIEW_DIR = os.environ.get('CAR_PREVIEW_DIR', OUT)
os.makedirs(OUT, exist_ok=True)
if RENDER:
    os.makedirs(PREVIEW_DIR, exist_ok=True)
for fn in os.listdir(OUT):
    if fn.endswith(('.obj', '.mtl')):
        os.remove(os.path.join(OUT, fn))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

PALETTE = {
    'body_blue':    ((0.080, 0.260, 0.720), 0.30, 0.18),
    'body_blue_dk': ((0.025, 0.095, 0.300), 0.38, 0.12),
    'trim_dark':    ((0.035, 0.040, 0.050), 0.55, 0.05),
    'trim_grey':    ((0.135, 0.155, 0.185), 0.45, 0.25),
    'glass_dark':   ((0.030, 0.070, 0.120), 0.10, 0.40),
    'wheel_rubber': ((0.015, 0.015, 0.018), 0.86, 0.00),
    'wheel_rim':    ((0.600, 0.630, 0.680), 0.30, 0.70),
    'wheel_hub':    ((0.050, 0.060, 0.075), 0.40, 0.45),
    'wheel_cap':    ((0.060, 0.580, 0.820), 0.28, 0.15),
    'accent_white': ((0.840, 0.875, 0.910), 0.34, 0.10),
    'accent_cyan':  ((0.060, 0.580, 0.820), 0.28, 0.15),
    'light_white':  ((0.960, 0.970, 0.920), 0.16, 0.05),
    'light_red':    ((0.780, 0.035, 0.025), 0.22, 0.05),
    'steer_red':    ((0.680, 0.060, 0.055), 0.38, 0.20),
}
MATS = {}
for name, (col, rough, metal) in PALETTE.items():
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = (*col, 1.0)
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Metallic'].default_value = metal
    if name in ('light_white', 'light_red'):
        bs.inputs['Emission Color'].default_value = (*col, 1.0)
        bs.inputs['Emission Strength'].default_value = 0.8
    m.diffuse_color = (*col, 1.0)
    m.metallic = metal
    m.roughness = rough
    MATS[name] = m

GROUPS = {k: [] for k in PALETTE}
TEMP_LIST = None

def register(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(MATS[mat])
    if TEMP_LIST is not None:
        TEMP_LIST.append(obj)
    else:
        GROUPS[mat].append(obj)
    return obj

def finish(obj, smooth=False, auto_smooth=None, bevel=0.0, seg=2):
    # apply transform so mesh data is in base_link coords
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if bevel > 0:
        mod = obj.modifiers.new('bev', 'BEVEL')
        mod.width = bevel
        mod.segments = seg
        mod.limit_method = 'ANGLE'
        mod.angle_limit = math.radians(32)
        # apply modifier headless via evaluated mesh
        dg = bpy.context.evaluated_depsgraph_get()
        oe = obj.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(oe)
        obj.modifiers.clear()
        obj.data = me
    for p in obj.data.polygons:
        p.use_smooth = smooth
    if auto_smooth is not None:
        try:
            obj.data.use_auto_smooth = True
            obj.data.auto_smooth_angle = math.radians(auto_smooth)
        except Exception:
            pass
    obj.select_set(False)
    return obj

def mesh_obj(name, verts, faces, mat, smooth=False, auto_smooth=None, bevel=0.0, seg=2):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new(name, me)
    sc.collection.objects.link(obj)
    return finish(register(obj, mat), smooth=smooth, auto_smooth=auto_smooth, bevel=bevel, seg=seg)

def box_uv(name, loc, size, mat, bevel=0.0, seg=2, smooth=False, rot=(0,0,0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.object; obj.name = name
    obj.dimensions = size
    return finish(register(obj, mat), smooth=smooth, bevel=bevel, seg=seg)

def cyl_axis(name, center, axis, radius, length, mat, sides=32, bevel=0.0, smooth=True):
    # axis 'X','Y','Z'
    rot = {'X': (0, math.pi/2, 0), 'Y': (math.pi/2, 0, 0), 'Z': (0, 0, 0)}[axis]
    bpy.ops.mesh.primitive_cylinder_add(vertices=sides, radius=radius, depth=length,
                                        location=center, rotation=rot)
    obj = bpy.context.object; obj.name = name
    return finish(register(obj, mat), smooth=smooth, bevel=bevel, seg=2)

def frustum_z(name, cx, cy, z0, z1, r0, r1, mat, sides=40, smooth=True):
    bpy.ops.mesh.primitive_cone_add(vertices=sides, radius1=r0, radius2=r1,
                                    depth=z1 - z0,
                                    location=(cx, cy, (z0 + z1) * 0.5))
    obj = bpy.context.object; obj.name = name
    return finish(register(obj, mat), smooth=smooth, auto_smooth=40)

def super_section(w, zb, zt, n=24, p=0.38):
    zc = (zb + zt) * 0.5; h = (zt - zb) * 0.5
    pts = []
    for i in range(n):
        a = 2.0 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        y = w * (abs(c) ** p) * (1 if c >= 0 else -1)
        z = zc + h * (abs(s) ** p) * (1 if s >= 0 else -1)
        pts.append((y, z))
    return pts

def loft_x(name, sections, mat, smooth=True, n=24, p=0.38, bevel=0.0):
    # sections: [(x, w, zb, zt)]
    verts = []; faces = []
    rings = []
    for (x, w, zb, zt) in sections:
        ring = []
        for (y, z) in super_section(w, zb, zt, n=n, p=p):
            ring.append(len(verts)); verts.append((x, y, z))
        rings.append(ring)
    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            faces.append((a[i], a[j], b[j], b[i]))
    # caps
    faces.append(tuple(reversed(rings[0])))
    faces.append(tuple(rings[-1]))
    return mesh_obj(name, verts, faces, mat, smooth=smooth, auto_smooth=38, bevel=bevel)

def prism_panel(name, pts_xz, y0, y1, mat, smooth=False):
    # extrude XZ polygon along Y from y0 to y1
    n = len(pts_xz)
    verts = []
    for y in (y0, y1):
        for (x, z) in pts_xz:
            verts.append((x, y, z))
    faces = []
    faces.append(tuple(range(n)))  # y0 side
    faces.append(tuple(reversed(range(n, 2*n))))  # y1 side
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, n+i, n+j, j))
    return mesh_obj(name, verts, faces, mat, smooth=smooth)

def prism_quad3d(name, pts, offset_vec, mat, smooth=False):
    # extrude planar 3D polygon along offset_vec
    n = len(pts)
    off = Vector(offset_vec)
    verts = [tuple(p) for p in pts] + [tuple(Vector(p) + off) for p in pts]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2*n)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, n+i, n+j, j))
    return mesh_obj(name, verts, faces, mat, smooth=smooth)

def arc_band_xz(name, cx, cz, r_in, r_out, y0, y1, a0, a1, seg, mat):
    verts = []; faces = []
    for y in (y0, y1):
        for i in range(seg + 1):
            a = math.radians(a0 + (a1 - a0) * i / seg)
            c, s = math.cos(a), math.sin(a)
            verts.append((cx + r_in * c, y, cz + r_in * s))
            verts.append((cx + r_out * c, y, cz + r_out * s))
    # each ring has 2*(seg+1) verts: order i: inner,outer
    stride = 2 * (seg + 1)
    for i in range(seg):
        a = i * 2; b = (i + 1) * 2
        # inner face, outer face, side faces
        faces.append((a, b, b+1, a+1))              # y0 side cap (inner/outer)
        faces.append((stride+a, stride+a+1, stride+b+1, stride+b)) # y1 cap
        faces.append((a, a+1, stride+a+1, stride+a)) # start? inner/outer wrong; fix via normals recalc
        faces.append((a+1, b+1, stride+b+1, stride+a+1))
        faces.append((a, stride+a, stride+b, b))
    return mesh_obj(name, verts, faces, mat, smooth=False)

def revolve_y(name, profile, mat, seg=40, smooth=True, caps=True):
    # profile: list of (radius, y)
    verts = []; faces = []
    rings = []
    for (r, y) in profile:
        ring = []
        for i in range(seg):
            a = 2.0 * math.pi * i / seg
            ring.append(len(verts)); verts.append((r * math.cos(a), y, r * math.sin(a)))
        rings.append(ring)
    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            faces.append((a[i], a[j], b[j], b[i]))
    # cap first/last only if radius>0? leave open or fan
    if caps and profile[0][0] > 1e-6:
        faces.append(tuple(reversed(rings[0])))
    if caps and profile[-1][0] > 1e-6:
        faces.append(tuple(rings[-1]))
    return mesh_obj(name, verts, faces, mat, smooth=smooth)

def spoke_y(name, r0, r1, width, y, thickness, angle, mat):
    # radial box in XZ plane at y, rotated around Y axis angle
    a = math.radians(angle)
    L = r1 - r0; rm = (r0 + r1) * 0.5
    cx, cz = rm * math.cos(a), rm * math.sin(a)
    # box local along X radial, width along Z tangent, thickness along Y
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, y, cz), rotation=(0, -a, 0))
    obj = bpy.context.object; obj.name = name
    obj.dimensions = (L, thickness, width)
    return finish(register(obj, mat), smooth=False, bevel=min(0.002, thickness*0.32), seg=2)

# ============================================================
# BODY SHELL
# ============================================================
# Lower tub (below beltline); bottom at z=-0.010 so wheels show below
lower_sections = [
    (-0.212, 0.070, -0.004, 0.017),
    (-0.202, 0.091, -0.008, 0.022),
    (-0.187, 0.100, -0.010, 0.025),
    (-0.175, 0.101, -0.011, 0.026),
    (-0.120, 0.103, -0.011, 0.028),
    (-0.094, 0.103, -0.025, 0.028),
    (-0.088, 0.103, -0.034, 0.028),
    (-0.040, 0.103, -0.036, 0.028),
    ( 0.040, 0.103, -0.036, 0.028),
    ( 0.088, 0.103, -0.034, 0.028),
    ( 0.094, 0.103, -0.025, 0.028),
    ( 0.105, 0.102, -0.010, 0.028),
    ( 0.155, 0.099, -0.010, 0.027),
    ( 0.192, 0.092, -0.008, 0.023),
    ( 0.212, 0.072, -0.004, 0.017),
]
loft_x('body_tub', lower_sections, 'body_blue', smooth=True, n=28, p=0.36)

# Cabin / greenhouse (roof top exactly z=+0.060)
cabin_sections = [
    (-0.158, 0.066, 0.022, 0.0280),
    (-0.146, 0.077, 0.019, 0.0335),
    (-0.128, 0.083, 0.018, 0.0435),
    (-0.104, 0.084, 0.018, 0.0560),
    (-0.060, 0.084, 0.018, 0.0600),
    ( 0.000, 0.084, 0.018, 0.0600),
    ( 0.030, 0.084, 0.018, 0.0600),
    ( 0.050, 0.082, 0.019, 0.0525),
    ( 0.078, 0.078, 0.020, 0.0415),
    ( 0.104, 0.072, 0.022, 0.0305),
]
loft_x('body_cabin', cabin_sections, 'body_blue', smooth=True, n=24, p=0.34)

# Hood sensor blister + subtle hood character creases / trunk panel
hood_fairing_sections = [
    (0.108, 0.056, 0.018, 0.032),
    (0.120, 0.060, 0.018, 0.039),
    (0.132, 0.060, 0.019, 0.044),
    (0.143, 0.056, 0.020, 0.046),
    (0.151, 0.044, 0.021, 0.043),
]
loft_x('hood_sensor_fairing', hood_fairing_sections, 'body_blue', smooth=True, n=24, p=0.40)
for sy in (1, -1):
    box_uv(f'hood_crease_{sy}', (0.142, sy*0.074, 0.0264), (0.074, 0.006, 0.003),
           'body_blue', bevel=0.0012, seg=2, smooth=True, rot=(0, 0.057, 0))
box_uv('rear_hatch_panel', (-0.176, 0.0, 0.0252), (0.040, 0.130, 0.007), 'body_blue', bevel=0.006, seg=3, smooth=True)
# Rear roof spoiler sculpted into roof trailing edge
loft_x('roof_spoiler', [
    (-0.143, 0.062, 0.0470, 0.0525),
    (-0.132, 0.070, 0.0510, 0.0580),
    (-0.119, 0.072, 0.0550, 0.0605),
], 'body_blue', smooth=True, n=20, p=0.40)

# ============================================================
# DARK TRIM / BUMPERS / SILLS / ARCHES / MAST
# ============================================================
# underbody + integrated dark rocker skirt (tapered into both wheel arches)
box_uv('underbody_pan', (0.0, 0.0, -0.0525), (0.175, 0.120, 0.014), 'trim_dark', bevel=0.004, seg=2)
loft_x('rocker_skirt', [
    (-0.095, 0.090, -0.041, -0.029),
    (-0.084, 0.102, -0.046, -0.031),
    (-0.040, 0.104, -0.049, -0.033),
    ( 0.040, 0.104, -0.049, -0.033),
    ( 0.084, 0.102, -0.046, -0.031),
    ( 0.095, 0.090, -0.041, -0.029),
], 'trim_dark', smooth=True, n=28, p=0.34)
# body-colour front/rear fascia shells (continuous with body tub, no slab-like bumper blocks)
loft_x('front_fascia', [
    (0.176, 0.101, -0.034, 0.0240),
    (0.194, 0.102, -0.039, 0.0240),
    (0.210, 0.101, -0.040, 0.0220),
    (0.221, 0.098, -0.039, 0.0180),
    (0.2245, 0.090, -0.035, 0.0060),
], 'body_blue', smooth=True, n=32, p=0.36)
loft_x('rear_fascia', [
    (-0.176, 0.101, -0.033, 0.0240),
    (-0.194, 0.102, -0.037, 0.0230),
    (-0.210, 0.101, -0.038, 0.0210),
    (-0.221, 0.098, -0.037, 0.0180),
    (-0.2245, 0.090, -0.033, 0.0070),
], 'body_blue', smooth=True, n=32, p=0.36)
# dark lower chin lips / valances under the colour-keyed fascias
box_uv('front_lip', (0.213, 0.0, -0.0435), (0.020, 0.176, 0.013), 'trim_dark', bevel=0.0045, seg=3, smooth=True)
box_uv('rear_lip', (-0.213, 0.0, -0.0435), (0.020, 0.174, 0.013), 'trim_dark', bevel=0.0045, seg=3, smooth=True)
# wheel arches: recessed dark inner arch + proud body-colour fender lip wrapping it
for cx in (0.14, -0.14):
    for sy in (1, -1):
        y0 = sy * 0.0970; y1 = sy * 0.1040
        arc_band_xz(f'arch_{cx}_{sy}', cx, -0.06, 0.0525, 0.0595, min(y0,y1), max(y0,y1), 10, 170, 28, 'trim_dark')
        yb0 = sy * 0.1000; yb1 = sy * 0.1085
        arc_band_xz(f'fender_{cx}_{sy}', cx, -0.06, 0.0590, 0.0645, min(yb0,yb1), max(yb0,yb1), 10, 170, 28, 'body_blue')
# front grille / intake
box_uv('front_grille', (0.2220, 0.0, -0.013), (0.006, 0.112, 0.026), 'trim_dark', bevel=0.004, seg=2, smooth=True)
# grille slats
for i, zz in enumerate((-0.021, -0.013, -0.005)):
    box_uv(f'grille_slat_{i}', (0.2235, 0.0, zz), (0.003, 0.092, 0.0035), 'trim_grey', bevel=0.001, seg=1)
# rear diffuser
box_uv('rear_diffuser', (-0.2230, 0.0, -0.041), (0.004, 0.118, 0.020), 'trim_dark', bevel=0.002, seg=2)
for i, yy in enumerate((-0.048, -0.024, 0.0, 0.024, 0.048)):
    box_uv(f'diff_fin_{i}', (-0.2230, yy, -0.040), (0.004, 0.006, 0.020), 'trim_grey', bevel=0.001, seg=1)
# 车顶雷达低矮安装：仅一圈与车顶齐平的密封胶圈，无任何抬升基座
cyl_axis('lidar_gasket', (-0.025, 0.0, 0.0600), 'Z', 0.0405, 0.0040, 'trim_dark', sides=48, bevel=0.0008)
# rear hatch handle / trim strip
box_uv('rear_trim_strip', (-0.205, 0.0, 0.014), (0.010, 0.104, 0.008), 'trim_dark', bevel=0.003, seg=2, smooth=True)

# side mirrors (pods) + mirror glass
for sy in (1, -1):
    box_uv(f'mirror_arm_{sy}', (0.062, sy*0.1005, 0.034), (0.010, 0.008, 0.006), 'trim_dark', bevel=0.002, seg=2)
    box_uv(f'mirror_pod_{sy}', (0.061, sy*0.1035, 0.037), (0.024, 0.011, 0.014), 'body_blue', bevel=0.004, seg=3, smooth=True)
    box_uv(f'mirror_glass_{sy}', (0.0495, sy*0.1035, 0.037), (0.0025, 0.008, 0.0095), 'glass_dark', bevel=0.001, seg=1)

# ============================================================
# GLASS / WINDOWS
# ============================================================
for sy in (1, -1):
    yy = sy * 0.0837
    # rear door window
    base = [(-0.105, 0.0295), (-0.028, 0.0295), (-0.028, 0.0520), (-0.082, 0.0520), (-0.105, 0.0455)]
    frame = [(-0.109, 0.0278), (-0.025, 0.0278), (-0.025, 0.0538), (-0.080, 0.0538), (-0.109, 0.0470)]
    yf0, yf1 = (sy*0.0835, sy*0.0855) if sy>0 else (sy*0.0855, sy*0.0835)
    prism_panel(f'win_frame_r_{sy}', frame, yf0, sy*0.0847, 'trim_dark')
    prism_panel(f'win_glass_r_{sy}', base, sy*0.0843, yf1, 'glass_dark')
    # front door window
    base2 = [(-0.017, 0.0295), (0.047, 0.0295), (0.040, 0.0520), (-0.017, 0.0520)]
    frame2 = [(-0.021, 0.0278), (0.052, 0.0278), (0.043, 0.0538), (-0.021, 0.0538)]
    prism_panel(f'win_frame_f_{sy}', frame2, yf0, sy*0.0847, 'trim_dark')
    prism_panel(f'win_glass_f_{sy}', base2, sy*0.0843, yf1, 'glass_dark')
    # B pillar trim strip (thin)
    box_uv(f'bpillar_{sy}', (-0.0225, sy*0.0850, 0.0405), (0.006, 0.003, 0.026), 'trim_dark', bevel=0.001, seg=1)

# Windshield on front cabin slope
ws_frame = [(0.030, 0.0570), (0.049, 0.0570), (0.108, 0.0340), (0.098, 0.0282), (0.030, 0.0282)]
# better simple sloped quad strips on cabin front
# approximate plane through (0.030,0.0565) and (0.101,0.0315)
def slope_panel(name, x0, z0, x1, z1, w0, w1, mat, out=0.0015):
    # panel lying on slope x-z, y across; offset along normal upward/outward
    dx, dz = x1-x0, z1-z0
    L = math.hypot(dx, dz)
    nx, nz = -dz/L, dx/L  # normal pointing +x/up? check: slope down toward +x -> dz<0 -> nx>0,nz>0
    off = Vector((nx*out, 0, nz*out))
    pts = [
        Vector((x0, w0, z0)) + off,
        Vector((x0, -w0, z0)) + off,
        Vector((x1, -w1, z1)) + off,
        Vector((x1, w1, z1)) + off,
    ]
    # extrude inward 2mm
    return prism_quad3d(name, pts, -off*1.7, mat)

# conformal front windshield following straightened cabin slope
slope_panel('windshield_frame', 0.029, 0.0603, 0.104, 0.0312, 0.070, 0.073, 'trim_dark', out=0.0008)
slope_panel('windshield_glass', 0.034, 0.0588, 0.099, 0.0346, 0.064, 0.067, 'glass_dark', out=0.0018)
# conformal rear window following straightened cabin slope
slope_panel('rearwin_frame', -0.101, 0.0565, -0.155, 0.0305, 0.070, 0.073, 'trim_dark', out=0.0008)
slope_panel('rearwin_glass', -0.106, 0.0532, -0.150, 0.0320, 0.063, 0.066, 'glass_dark', out=0.0018)
# front windshield wipers resting flush on lower glass
for sy in (1, -1):
    box_uv(f'wiper_{sy}', (0.0860, sy*0.0235, 0.0430), (0.0040, 0.038, 0.0022),
           'trim_dark', bevel=0.0006, seg=2, smooth=True, rot=(0, 0.356, 0))
    cyl_axis(f'wiper_pivot_{sy}', (0.0960, sy*0.0420, 0.0370), 'Z', 0.0022, 0.0028,
             'trim_dark', sides=16, bevel=0.0004)

# ============================================================
# LIGHTS / ACCENT STRIPS / PLATES / HANDLES
# ============================================================
# headlights (front x near 0.225, above bumper)
for sy in (1, -1):
    box_uv(f'headlight_{sy}', (0.2225, sy*0.066, 0.0045), (0.005, 0.052, 0.012), 'light_white', bevel=0.003, seg=2, smooth=True)
    box_uv(f'headlight_trim_{sy}', (0.2215, sy*0.066, 0.0045), (0.004, 0.058, 0.018), 'trim_dark', bevel=0.003, seg=2, smooth=True)
# front light bar / DRL
box_uv('front_lightbar', (0.2230, 0.0, 0.0020), (0.004, 0.090, 0.0042), 'light_white', bevel=0.0015, seg=2)
# tail light full-width + side blocks
box_uv('tail_lightbar', (-0.2230, 0.0, 0.0055), (0.004, 0.142, 0.0075), 'light_red', bevel=0.002, seg=2, smooth=True)
for sy in (1, -1):
    box_uv(f'tail_corner_{sy}', (-0.2230, sy*0.089, 0.0045), (0.004, 0.020, 0.015), 'light_red', bevel=0.002, seg=2, smooth=True)
# front / rear license plates
box_uv('plate_front', (0.2237, 0.0, -0.0315), (0.0026, 0.050, 0.014), 'accent_white', bevel=0.001, seg=1)
box_uv('plate_rear', (-0.2237, 0.0, -0.0285), (0.0026, 0.050, 0.014), 'accent_white', bevel=0.001, seg=1)
# side beltline accent stripe (between wheel arches)
for sy in (1, -1):
    box_uv(f'side_stripe_{sy}', (0.0, sy*0.1035, 0.0075), (0.140, 0.004, 0.0055), 'accent_white', bevel=0.001, seg=1)
    # door handle
    box_uv(f'door_handle_{sy}', (-0.018, sy*0.1040, 0.0155), (0.022, 0.004, 0.0045), 'trim_grey', bevel=0.0015, seg=2, smooth=True)
# small cyan EV badge on front/side? subtle
box_uv('front_badge', (0.2240, 0.0, 0.0105), (0.002, 0.022, 0.005), 'accent_cyan', bevel=0.0008, seg=1)
for sy in (1, -1):
    box_uv(f'side_badge_{sy}', (-0.062, sy*0.1036, 0.018), (0.014, 0.0025, 0.004), 'accent_cyan', bevel=0.0006, seg=1)
    # subtle door shut lines (front / B-pillar / rear)
    for i, (sx, zlen, zc) in enumerate(((0.057, 0.044, 0.0055), (-0.023, 0.048, 0.0045), (-0.098, 0.040, 0.0085))):
        box_uv(f'door_seam_{sy}_{i}', (sx, sy*0.1032, zc), (0.0014, 0.0018, zlen),
               'trim_dark', bevel=0.00035, seg=1)
# left rear quarter charge port (EV detail)
cyl_axis('charge_port_ring', (-0.088, 0.1028, 0.019), 'Y', 0.0108, 0.0020, 'trim_dark', sides=28, bevel=0.0005)
cyl_axis('charge_port_cap', (-0.088, 0.1033, 0.019), 'Y', 0.0086, 0.0022, 'body_blue', sides=28, bevel=0.0006)
# front bumper corner air vents
for sy in (1, -1):
    box_uv(f'corner_vent_{sy}', (0.2228, sy*0.080, -0.028), (0.0040, 0.022, 0.010),
           'trim_grey', bevel=0.0012, seg=2, smooth=True)

# ============================================================
# WHEELS (tire + rim detail; local coords at wheel link origin, axis Y)
# ============================================================
def build_wheel(prefix):
    # Tire profile: rounded shoulders, outer radius 0.05, width 0.03
    prof = [
        (0.0315, -0.0148), (0.0375, -0.0150), (0.0435, -0.0140),
        (0.0478, -0.0124), (0.0496, -0.0100), (0.0500, -0.0070),
        (0.0496, -0.0035), (0.0500, 0.0000), (0.0496, 0.0035),
        (0.0500, 0.0070), (0.0496, 0.0100), (0.0478, 0.0124),
        (0.0435, 0.0140), (0.0375, 0.0150), (0.0315, 0.0148),
    ]
    revolve_y(prefix + '_tire', prof, 'wheel_rubber', seg=48, smooth=True, caps=False)
    # rim barrel + lips (open tube; faces visible through tire opening)
    rim_prof = [
        (0.0318, -0.0144), (0.0318, -0.0118), (0.0296, -0.0090),
        (0.0296, 0.0090), (0.0318, 0.0118), (0.0318, 0.0144),
    ]
    revolve_y(prefix + '_rimbarrel', rim_prof, 'wheel_rim', seg=44, smooth=True, caps=False)
    # dark inner barrel
    revolve_y(prefix + '_riminner', [(0.0288, -0.0115), (0.0288, 0.0115)], 'wheel_hub', seg=32, smooth=True, caps=False)
    # spokes both sides (6 spokes, staggered look)
    for side_y in (-0.0120, 0.0120):
        for k in range(6):
            ang = math.radians(k * 60 + (0 if side_y > 0 else 30))
            spoke_y(prefix + f'_spoke_{side_y:.3f}_{k}', 0.0075, 0.0306, 0.0064, side_y, 0.0032, math.degrees(ang), 'wheel_rim')
        # hub ring
        cyl_axis(prefix + f'_hub_{side_y:.3f}', (0.0, side_y, 0.0), 'Y', 0.0108, 0.0048, 'wheel_rim', sides=24, bevel=0.0015)
        cyl_axis(prefix + f'_hubcap_{side_y:.3f}', (0.0, side_y + (0.0015 if side_y>0 else -0.0015), 0.0), 'Y', 0.0054, 0.0030, 'wheel_cap', sides=20, bevel=0.0008)
        # 6 lug bolts around hub cap
        for k in range(6):
            la = math.radians(k * 60)
            cyl_axis(prefix + f'_lug_{side_y:.3f}_{k}',
                     (0.0082*math.cos(la), side_y + (0.0024 if side_y>0 else -0.0024), 0.0082*math.sin(la)),
                     'Y', 0.0011, 0.0018, 'wheel_hub', sides=10, bevel=0.0002)
    # brake disc behind spokes (visible through gaps)
    cyl_axis(prefix + '_disc', (0.0, 0.0, 0.0), 'Y', 0.0245, 0.010, 'trim_grey', sides=32, bevel=0.001)

# ============================================================
# STEERING KNUCKLE (front links only; original red box envelope kept approx)
# ============================================================
def build_steer(prefix):
    # red anodized hub cap + dark bracket, within old 0.04 x 0.02 x 0.04 visual envelope
    cyl_axis(prefix + '_hub', (0.0, 0.0, 0.0), 'Y', 0.0165, 0.017, 'steer_red', sides=24, bevel=0.002)
    cyl_axis(prefix + '_bolt', (0.0, 0.0, 0.0), 'Y', 0.0050, 0.0195, 'trim_grey', sides=18, bevel=0.001)
    # small caliper block on inner side
    box_uv(prefix + '_caliper', (-0.003, 0.0, 0.012), (0.012, 0.016, 0.008), 'trim_dark', bevel=0.002, seg=2, smooth=True)

# Build wheel objects once per wheel link: front rotates/stears via link; mesh centered at origin
# We need separate objects for each link so URDF can reference same mesh file repeatedly (same mesh is fine!).
# For export we generate one wheel mesh set (wheel_tire.obj, wheel_rim.obj, etc.) and reuse in all 4 links.
WHEEL_OBJS = []
TEMP_LIST = WHEEL_OBJS
build_wheel('wheel')
STEER_OBJS = []
TEMP_LIST = STEER_OBJS
build_steer('steer')

def build_camera_pod():
    # camera_link local frame; slim low-profile housing within old 0.03 x 0.06 x 0.03 box
    box_uv('cam_body', (0.0, 0.0, 0.0), (0.030, 0.052, 0.012), 'trim_dark', bevel=0.0035, seg=4, smooth=True)
    box_uv('cam_visor', (0.006, 0.0, 0.0050), (0.016, 0.047, 0.0024), 'trim_dark', bevel=0.0008, seg=2, smooth=True)
    cyl_axis('cam_bezel', (0.0105, 0.0, 0.0), 'X', 0.0088, 0.009, 'trim_grey', sides=36, bevel=0.0012)
    cyl_axis('cam_lens', (0.0132, 0.0, 0.0), 'X', 0.0068, 0.0036, 'glass_dark', sides=36, bevel=0.0005)
    cyl_axis('cam_lens_ring', (0.0125, 0.0, 0.0), 'X', 0.0080, 0.0022, 'trim_dark', sides=36, bevel=0.0004)
    box_uv('cam_led', (0.0132, 0.0185, 0.0028), (0.003, 0.0040, 0.0022), 'accent_cyan', bevel=0.0005, seg=1)
    box_uv('cam_connector', (-0.0130, 0.0, -0.0020), (0.004, 0.018, 0.007), 'trim_grey', bevel=0.0010, seg=2, smooth=True)

def build_lidar_unit():
    # lidar_link local frame; low-profile 24 mm puck, r<=0.04, local z in [-0.014,+0.0103]
    cyl_axis('lidar_base', (0.0, 0.0, -0.0105), 'Z', 0.0375, 0.0070, 'trim_dark', sides=48, bevel=0.0018)
    cyl_axis('lidar_glass', (0.0, 0.0, -0.0010), 'Z', 0.0400, 0.0120, 'glass_dark', sides=48, bevel=0.0008)
    cyl_axis('lidar_band', (0.0, 0.0, -0.0045), 'Z', 0.0398, 0.0020, 'accent_cyan', sides=48)
    cyl_axis('lidar_top', (0.0, 0.0, 0.0075), 'Z', 0.0355, 0.0050, 'trim_dark', sides=48, bevel=0.0016)
    cyl_axis('lidar_cap_ring', (0.0, 0.0, 0.0099), 'Z', 0.0300, 0.0008, 'trim_grey', sides=48)

CAMERA_OBJS = []
TEMP_LIST = CAMERA_OBJS
build_camera_pod()
LIDAR_OBJS = []
TEMP_LIST = LIDAR_OBJS
build_lidar_unit()
TEMP_LIST = None

# ============================================================
# JOIN BY MATERIAL / EXPORT OBJ+MTL / PREVIEW RENDER
# ============================================================
def join_objs(objs, name):
    if len(objs) == 1:
        obj = objs[0]
    else:
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.join()
        obj = bpy.context.object
    obj.name = name
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.select_set(False)
    return obj

def group_by_material(objs):
    out = {}
    for o in objs:
        mname = o.data.materials[0].name
        out.setdefault(mname, []).append(o)
    return out

EXPORT = []  # (filename, obj, material_name)
body_joined = {}
for mat, objs in GROUPS.items():
    if not objs:
        continue
    obj = join_objs(objs, 'car_' + mat)
    body_joined[mat] = obj
    EXPORT.append((mat, obj, mat))

WHEEL_NAMES = {'wheel_rubber': 'wheel_tire', 'wheel_rim': 'wheel_rim',
               'wheel_hub': 'wheel_hub', 'wheel_cap': 'wheel_cap',
               'trim_grey': 'wheel_disc'}
STEER_NAMES = {'steer_red': 'steering_hub', 'trim_grey': 'steering_bolt',
               'trim_dark': 'steering_caliper'}
CAM_NAMES = {'trim_dark': 'camera_body', 'trim_grey': 'camera_bezel',
             'glass_dark': 'camera_lens', 'accent_cyan': 'camera_led'}
LIDAR_NAMES = {'trim_dark': 'lidar_body', 'glass_dark': 'lidar_glass',
               'accent_cyan': 'lidar_band', 'trim_grey': 'lidar_cap'}

wheel_joined = {}
for mat, objs in group_by_material(WHEEL_OBJS).items():
    obj = join_objs(objs, WHEEL_NAMES[mat])
    wheel_joined[mat] = obj
    EXPORT.append((WHEEL_NAMES[mat], obj, mat))

steer_joined = {}
for mat, objs in group_by_material(STEER_OBJS).items():
    obj = join_objs(objs, STEER_NAMES[mat])
    steer_joined[mat] = obj
    EXPORT.append((STEER_NAMES[mat], obj, mat))

cam_joined = {}
for mat, objs in group_by_material(CAMERA_OBJS).items():
    obj = join_objs(objs, CAM_NAMES[mat])
    cam_joined[mat] = obj
    EXPORT.append((CAM_NAMES[mat], obj, mat))

lidar_joined = {}
for mat, objs in group_by_material(LIDAR_OBJS).items():
    obj = join_objs(objs, LIDAR_NAMES[mat])
    lidar_joined[mat] = obj
    EXPORT.append((LIDAR_NAMES[mat], obj, mat))

def write_mtl(path, mat):
    col, rough, metal = PALETTE[mat]
    ns = max(8.0, (1.0 - rough) * 220.0)
    ks = 0.12 + 0.6 * metal
    with open(path, 'w') as f:
        f.write(f'# smart_car material {mat}\n')
        f.write(f'newmtl {mat}\n')
        f.write(f'Ka {col[0]*0.35:.4f} {col[1]*0.35:.4f} {col[2]*0.35:.4f}\n')
        f.write(f'Kd {col[0]:.4f} {col[1]:.4f} {col[2]:.4f}\n')
        f.write(f'Ks {ks:.4f} {ks:.4f} {ks:.4f}\n')
        f.write('Ke 0.0000 0.0000 0.0000\n')
        f.write(f'Ns {ns:.1f}\n')
        f.write('d 1.0\nillum 2\n')

stats = {}
for fname, obj, mat in EXPORT:
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    path = os.path.join(OUT, fname + '.obj')
    bpy.ops.wm.obj_export(filepath=path, export_selected_objects=True, apply_modifiers=False,
                          export_materials=True, forward_axis='Y', up_axis='Z',
                          export_normals=True, export_uv=False, export_triangulated_mesh=False)
    write_mtl(os.path.join(OUT, fname + '.mtl'), mat)
    me = obj.data
    xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]; zs = [v.co.z for v in me.vertices]
    stats[fname] = {'verts': len(me.vertices), 'faces': len(me.polygons),
                    'bbox': [[round(min(xs),5), round(min(ys),5), round(min(zs),5)],
                             [round(max(xs),5), round(max(ys),5), round(max(zs),5)]]}
    print('EXPORTED', fname, len(me.polygons), 'faces')
json.dump(stats, open(os.path.join(OUT, 'stats.json'), 'w'), indent=2)

if RENDER:
    # hide export-origin wheel/steer joined meshes; show copies at real link origins
    for o in (list(wheel_joined.values()) + list(steer_joined.values())
              + list(cam_joined.values()) + list(lidar_joined.values())):
        o.hide_render = True
        o.hide_viewport = True
    def preview_copy(obj, loc, name, rot=None):
        c = obj.copy(); c.data = obj.data.copy(); c.name = name
        c.hide_render = False; c.hide_viewport = False
        c.location = loc
        if rot is not None:
            c.rotation_euler = rot
        sc.collection.objects.link(c)
        return c
    wheel_locs = [(0.14, 0.09, -0.06), (0.14, -0.09, -0.06),
                  (-0.14, 0.09, -0.06), (-0.14, -0.09, -0.06)]
    for wi, loc in enumerate(wheel_locs):
        for mat, obj in wheel_joined.items():
            preview_copy(obj, loc, f'pv_wheel_{wi}_{mat}')
    for si, loc in enumerate([(0.14, 0.09, -0.06), (0.14, -0.09, -0.06)]):
        sy = 1 if loc[1] > 0 else -1
        for mat, obj in steer_joined.items():
            # hub cap / bolt sit on the outboard wheel face (same offsets as URDF visual origins)
            y = loc[1] + sy * 0.010 if mat in ('steer_red', 'trim_grey') else loc[1]
            preview_copy(obj, (loc[0], y, loc[2]), f'pv_steer_{si}_{mat}')
    # camera on hood center (pitched up 3 deg); low-profile lidar flush on roof
    for mat, obj in cam_joined.items():
        preview_copy(obj, (0.185, 0.0, 0.034), f'pv_cam_{mat}', rot=(0, -math.radians(3.0), 0))
    for mat, obj in lidar_joined.items():
        preview_copy(obj, (-0.025, 0.0, 0.074), f'pv_lidar_{mat}')

    # ground plane at base_link z=-0.11
    bpy.ops.mesh.primitive_plane_add(size=4.0, location=(0, 0, -0.11))
    g = bpy.context.object; g.name = 'preview_ground'
    gm = bpy.data.materials.new('preview_ground'); gm.use_nodes = True
    bs = gm.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = (0.50, 0.53, 0.58, 1); bs.inputs['Roughness'].default_value = 0.8
    g.data.materials.append(gm)
    w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.72, 0.77, 0.83, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = 0.7
    def add_sun(rot, energy):
        bpy.ops.object.light_add(type='SUN', rotation=rot)
        l = bpy.context.object; l.data.energy = energy; l.data.angle = math.radians(6)
    add_sun((math.radians(48), 0, math.radians(32)), 3.2)
    add_sun((math.radians(62), 0, math.radians(-145)), 1.4)
    camd = bpy.data.cameras.new('Cam'); cam = bpy.data.objects.new('Cam', camd)
    sc.collection.objects.link(cam); sc.camera = cam; camd.lens = 55
    def look_at(obj, target):
        d = Vector(target) - obj.location
        obj.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 40
    sc.cycles.use_denoising = False
    sc.render.resolution_x = 800; sc.render.resolution_y = 600
    views = {
        'iso_front': (0.62, -0.52, 0.28),
        'iso_rear': (-0.62, -0.52, 0.28),
        'side': (0.0, -0.80, 0.06),
        'front': (0.86, 0.0, 0.11),
        'top': (0.0, -0.001, 0.95),
        'iso_high': (0.58, -0.55, 0.48),
    }
    for name, pos in views.items():
        cam.location = Vector(pos); look_at(cam, (0, 0, -0.02))
        sc.render.filepath = os.path.join(PREVIEW_DIR, f'preview_{name}.png')
        bpy.ops.render.render(write_still=True)
        print('RENDERED', name)

print('DONE')
