"""从 props/spec.py 生成 gz-sim SDF 模型（货架 + 4 类货物）。

设计：SDF 只认 box/cylinder/sphere/mesh，不直接塞 .dae（避免材质/路径坑）。
按 Blender 造型用**多个基本体组合**还原细节；碰撞用单个简化几何体。
所有尺寸来自 spec.py，颜色来自 spec.CARGO_COLORS。

输出目录：worlds/shelf_2tier/、worlds/cargo_<type>_<color>/
用法：python3 tools/blender/export_sdf.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'props'))
import spec as S  # noqa: E402

PKG = os.path.dirname(os.path.dirname(HERE))
WORLDS = os.path.join(PKG, 'worlds')


def mat(color, specular=0.12):
    r, g, b = color
    return (f'<ambient>{r} {g} {b} 1</ambient>\n'
            f'          <diffuse>{r} {g} {b} 1</diffuse>\n'
            f'          <specular>{specular} {specular} {specular} 1</specular>')


def box_visual(name, size, at, color, extra=''):
    sx, sy, sz = size
    x, y, z = at
    return (f'      <visual name="{name}">\n'
            f'        <pose>{x} {y} {z} 0 0 0</pose>\n'
            f'        <geometry><box><size>{sx} {sy} {sz}</size></box></geometry>\n'
            f'        <material>{mat(color)}</material>{extra}\n'
            f'      </visual>')


def ellipsoid_visual(name, at, color, rx, ry, rz):
    """椭球：SDF 的 <ellipsoid> 用三个半轴。用于扁穹顶、鸭舌、压条。"""
    x, y, z = at
    return (f'      <visual name="{name}">\n'
            f'        <pose>{x} {y} {z} 0 0 0</pose>\n'
            f'        <geometry><ellipsoid><radii>{rx} {ry} {rz}</radii>'
            f'</ellipsoid></geometry>\n'
            f'        <material>{mat(color)}</material>\n'
            f'      </visual>')


def sphere_visual(name, radius, at, color, rx=None, ry=None, rz=None):
    """球体。给 rx/ry/rz 时用 <ellipsoid> 做非等比压扁；只给 radius 用 <sphere>。"""
    x, y, z = at
    geom = (f'<sphere><radius>{radius}</radius></sphere>' if rx is None else
            f'<ellipsoid><radii>{rx} {ry} {rz}</radii></ellipsoid>')
    return (f'      <visual name="{name}">\n'
            f'        <pose>{x} {y} {z} 0 0 0</pose>\n'
            f'        <geometry>{geom}</geometry>\n'
            f'        <material>{mat(color)}</material>\n'
            f'      </visual>')


def cone_visual(name, r_bottom, r_top, length, at, color):
    x, y, z = at
    return (f'      <visual name="{name}">\n'
            f'        <pose>{x} {y} {z} 0 0 0</pose>\n'
            f'        <geometry><cone><radius>{r_bottom}</radius>'
            f'<length>{length}</length></cone></geometry>\n'
            f'        <material>{mat(color)}</material>\n'
            f'      </visual>')


def cyl_x_visual(name, radius, length, at, color):
    """沿 x 轴横置的圆柱：SDF 的 cylinder 默认沿 z，靠 pose 的 rpy 绕 y 转 90°。"""
    x, y, z = at
    import math as _m
    return (f'      <visual name="{name}">\n'
            f'        <pose>{x} {y} {z} 0 {_m.pi / 2:.6f} 0</pose>\n'
            f'        <geometry><cylinder><radius>{radius}</radius>'
            f'<length>{length}</length></cylinder></geometry>\n'
            f'        <material>{mat(color)}</material>\n'
            f'      </visual>')


def box_collision(name, size, at):
    sx, sy, sz = size
    x, y, z = at
    return (f'      <collision name="{name}">\n'
            f'        <pose>{x} {y} {z} 0 0 0</pose>\n'
            f'        <geometry><box><size>{sx} {sy} {sz}</size></box></geometry>\n'
            f'        <max_contacts>10</max_contacts>\n'
            f'      </collision>')


def cyl_visual(name, radius, length, at, color, pose_extra='', r_top=None):
    x, y, z = at
    geom = (f'<cylinder><radius>{radius}</radius><length>{length}</length></cylinder>'
            if r_top is None else
            f'<cone><radius>{radius}</radius><length>{length}</length></cone>')
    return (f'      <visual name="{name}">\n'
            f'        <pose>{x} {y} {z} 0 0 0</pose>\n'
            f'        <geometry>{geom}</geometry>\n'
            f'        <material>{mat(color)}</material>\n'
            f'      </visual>')


def config(name, desc):
    return (f'<?xml version="1.0"?>\n<model>\n'
            f'  <name>{name}</name>\n  <version>1.0</version>\n'
            f'  <sdf version="1.9">model.sdf</sdf>\n'
            f'  <description>{desc}</description>\n</model>\n')


def write_model(dirname, name, desc, body):
    d = os.path.join(WORLDS, dirname)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, 'model.sdf'), 'w', encoding='utf-8') as f:
        f.write(body)
    with open(os.path.join(d, 'model.config'), 'w', encoding='utf-8') as f:
        f.write(config(name, desc))
    print(f'  {dirname}')


# ============================================================
# 1. 双层货架（四面全空开放式方架）
#    - 正方形 1.80×1.80，全浅灰
#    - 只有 2 块搁板 + 4 根角柱：无侧板 / 无顶板 / 无挡条 → 四面全空
#    - 第 1 层板贴地（0~0.03），第 2 层板 0.34~0.37，角柱到 0.62
# ============================================================
def build_shelf():
    L = S.SHELF_L
    P, T = S.SHELF_POST, S.SHELF_BOARD_T
    B = S.SHELF_BOARD_SIZE
    z2, zt = S.SHELF_TIER2_Z, S.SHELF_TOP_Z
    c = S.SHELF_COLOR
    post_off = (L - P) / 2          # 0.875，角柱中心到货架中心
    vs, cs = [], []

    # ---- 2 块搁板（板面 z=0.03 / z=0.34，板体各厚 0.03）----
    for name, z_face in (('board_tier1', 0.0), ('board_tier2', z2)):
        vs.append(box_visual(name, (B, B, T), (0, 0, z_face + T / 2), c))
        cs.append(box_collision(name + '_coll', (B, B, T), (0, 0, z_face + T / 2)))

    # ---- 4 根角柱（方管 0.05，从地面直通柱顶 0.62）----
    for sx in (-1, 1):
        for sy in (-1, 1):
            tag = f'{"e" if sx > 0 else "w"}{"n" if sy > 0 else "s"}'
            at = (sx * post_off, sy * post_off, zt / 2)
            vs.append(box_visual(f'post_{tag}', (P, P, zt), at, c))
            cs.append(box_collision(f'post_{tag}_coll', (P, P, zt), at))

    body = f'''<?xml version="1.0"?>
<sdf version="1.9">
  <!-- 双层开放式货架（v3）：正方形 {L}×{L}，四面全空。
       仅 2 块搁板（板面 z={S.SHELF_TIER1_Z} / {z2}，厚 {T}）
       + 4 根 {P} 方角柱（0~{zt}），无侧板、无顶板、无挡条。
       层高按小车相机（0.17 m 高、垂直半角 23.4°）验算，
       保证 0.8–1.5 m 处两层都完整入镜。尺寸来自 props/spec.py。
       碰撞按"板 + 柱"分件，不用整体包围盒：四面是通的，
       激光雷达在 0.135 m 高会扫到 4 根柱子而不是一堵墙。 -->
  <model name="shelf_2tier">
    <static>true</static>
    <link name="link">
{chr(10).join(cs)}
{chr(10).join(vs)}
    </link>
  </model>
</sdf>
'''
    write_model('shelf_2tier', 'shelf_2tier',
                '双层开放式方货架（v3 四面全空，1.80×1.80）', body)


# ============================================================
# 2. 四类货物（每个颜色一个模型，因为 include 不接受 material 覆盖）
# ============================================================
def build_cargo(tname, size, default_color, color_name, color):
    L, W, H = size
    vs = []
    if tname == 'oil_drum':
        R = L / 2
        vs.append(cyl_visual('body', R, H, (0, 0, H / 2), color))
        vs.append(cyl_visual('hoop_lo', R + 0.008, 0.022, (0, 0, 0.045), color))
        vs.append(cyl_visual('hoop_hi', R + 0.008, 0.022, (0, 0, H - 0.045), color))
        vs.append(cyl_visual('lid', R * 0.85, 0.012, (0, 0, H - 0.001), color))
        coll = (f'<cylinder><radius>{R}</radius><length>{H}</length></cylinder>')
    elif tname == 'tool_case':
        vs.append(box_visual('base', (L, W, H * 0.77), (0, 0, H * 0.385), color))
        vs.append(box_visual('lid', (L * 1.02, W * 1.02, H * 0.20),
                             (0, 0, H * 0.77 + H * 0.10), color))
        for i, sx in enumerate((-1, 1)):
            vs.append(box_visual(f'handle_post_{i}', (0.018, 0.018, 0.016),
                                 (sx * 0.05, 0, H + 0.008), color))
        vs.append(box_visual('handle_bar', (0.12, 0.02, 0.014),
                             (0, 0, H + 0.022), color))
        for i, sx in enumerate((-1, 1)):
            vs.append(box_visual(f'latch_{i}', (0.03, 0.03, 0.018),
                                 (sx * 0.10, -W / 2 - 0.005, H * 0.77), color))
        coll = f'<box><size>{L} {W} {H}</size></box>'
    elif tname == 'crate_tote':
        vs.append(box_visual('shell', (L, W, H * 0.88), (0, 0, H * 0.44), color))
        vs.append(box_visual('lid', (L * 1.03, W * 1.03, H * 0.14),
                             (0, 0, H * 0.88 + H * 0.07), color))
        for sy, tag in [(-1, 'front'), (1, 'back')]:
            vs.append(box_visual(f'rib_{tag}', (L * 0.92, 0.008, 0.012),
                                 (0, sy * (W / 2 + 0.002), 0.10), color))
        coll = f'<box><size>{L} {W} {H}</size></box>'
    elif tname == 'bottle_pack':
        vs.append(box_visual('tray', (L, W, 0.025), (0, 0, 0.0125), color))
        # 4 瓶身：用 2 块长条 box 近似（前排/后排），保留"瓶组"轮廓
        for sy, tag in [(-1, 'front'), (1, 'back')]:
            vs.append(box_visual(f'bottles_{tag}', (L * 0.82, 0.075, 0.155),
                                 (0, sy * 0.045, 0.025 + 0.155 / 2), color))
        # 瓶颈 + 瓶盖各 1 条
        vs.append(box_visual('necks', (L * 0.78, 0.05, 0.045),
                             (0, 0, 0.025 + 0.155 + 0.0225), color))
        vs.append(box_visual('caps', (L * 0.78, 0.04, 0.022),
                             (0, 0, 0.025 + 0.155 + 0.045 + 0.011), color))
        coll = f'<box><size>{L} {W} {H}</size></box>'
    elif tname == 'jerry_can':
        # 矮方体 + 侧提手 + 顶壶嘴，总高 ≤0.25
        body_h = H * 0.784                       # 0.196
        vs.append(box_visual('body', (L, W, body_h), (0, 0, body_h / 2), color))
        hb = L / 2 + 0.020
        vs.append(box_visual('handle_bar', (0.014, 0.012, 0.062),
                             (hb, 0, 0.168), color))
        for i, sy in enumerate((-1, 1)):
            vs.append(box_visual(f'handle_post_{i}', (0.026, 0.012, 0.014),
                                 (L / 2 + 0.009, sy * 0.030, 0.200), color))
        vs.append(cyl_visual('spout', 0.020, 0.026,
                             (-L / 2 + 0.036, 0, body_h + 0.013), color))
        vs.append(cyl_visual('spout_cap', 0.023, 0.010,
                             (-L / 2 + 0.036, 0, body_h + 0.030), color))
        coll = f'<box><size>{L} {W} {H}</size></box>'
    elif tname == 'helmet':
        # 对齐 Blender 实测：壳 R=0.115 H=0.112、檐 R=0.132、鸭舌居前
        SHELL_R, SHELL_H, LIFT_T = 0.115, 0.112, 0.012
        BRIM_R, BRIM_TT = 0.132, 0.014
        vs.append(ellipsoid_visual('shell',
                                   (0, 0, LIFT_T + SHELL_H * 0.5),
                                   color, rx=SHELL_R, ry=SHELL_R,
                                   rz=SHELL_H * 0.52))
        vs.append(cyl_visual('brim', BRIM_R, BRIM_TT,
                             (0, 0, LIFT_T + BRIM_TT / 2), color))
        vs.append(cyl_visual('brim_lip', BRIM_R + 0.004, 0.008,
                             (0, 0, LIFT_T + BRIM_TT - 0.002), color))
        vs.append(ellipsoid_visual('peak',
                                   (0, -(BRIM_R - 0.014), LIFT_T + BRIM_TT * 0.55),
                                   color, rx=0.078, ry=0.062,
                                   rz=BRIM_TT * 0.52))
        vs.append(ellipsoid_visual('ridge',
                                   (0, 0, LIFT_T + SHELL_H * 0.52),
                                   color, rx=SHELL_R * 0.995, ry=0.030,
                                   rz=SHELL_H * 0.53))
        coll = f'<box><size>{L} {W} {H}</size></box>'
    elif tname == 'bucket':
        # 对齐 Blender 实测：锥台 R 0.105→0.140、高 0.170、桶沿外翻、提梁扫掠
        R_BOT, R_TOP, body_h, WALL = 0.105, 0.140, 0.170, 0.008
        # 桶身用 cone 近似锥台（SDF 没有带内腔的回转体，用薄壁近似）
        vs.append(cone_visual('body', R_BOT, R_TOP, body_h,
                              (0, 0, body_h / 2), color))
        vs.append(cyl_visual('rim', R_TOP + 0.005, 0.013,
                             (0, 0, body_h + 0.006), color))
        vs.append(cyl_visual('base', R_BOT - 0.002, 0.010, (0, 0, 0.005), color))
        # 提梁：用扁椭球压条近似半圆拱（SDF 无扫掠）
        vs.append(ellipsoid_visual('handle', (0, 0, body_h + 0.036),
                                   color, rx=R_TOP, ry=0.014, rz=0.026))
        for i, sx in enumerate((-1, 1)):
            vs.append(box_visual(f'ear_{i}', (0.016, 0.024, 0.020),
                                 (sx * (R_TOP - 0.006), 0, body_h + 0.010), color))
        coll = f'<box><size>{L} {W} {H}</size></box>'
    elif tname == 'pipe_bundle':
        # 3 根横置圆管（沿 x）+ 两道捆带；场上最扁
        pr = 0.042
        for i, sy in enumerate((-1, 0, 1)):
            vs.append(cyl_x_visual(f'pipe_{i}', pr, L,
                                   (0, sy * (2 * pr), H / 2), color))
        for i, sx in enumerate((-1, 1)):
            vs.append(box_visual(f'strap_{i}', (0.014, 6 * pr + 0.008, 2 * pr + 0.010),
                                 (sx * L * 0.26, 0, H / 2), color))
        coll = f'<box><size>{L} {W} {H}</size></box>'
    else:
        raise ValueError(tname)

    body = f'''<?xml version="1.0"?>
<sdf version="1.9">
  <!-- 货物 {tname} / {color_name}：按 Blender 造型用基本体还原，
       碰撞用单个简化几何体。尺寸来自 props/spec.py。
       static={str(S.CARGO_STATIC).lower()}：货物摆在货架上不需要搬运，
       112 件动态刚体每 1 ms 步进做碰撞检测会把 RTF 从 0.71 压到 0.28。 -->
  <model name="cargo_{tname}_{color_name}">
    <static>{str(S.CARGO_STATIC).lower()}</static>
    <link name="link">
{'' if S.CARGO_STATIC else f"""      <inertial>
        <mass>0.8</mass>
        <inertia><ixx>0.004</ixx><ixy>0</ixy><ixz>0</ixz>
                 <iyy>0.004</iyy><iyz>0</iyz><izz>0.004</izz></inertia>
      </inertial>
"""}      <collision name="collision">
        <pose>0 0 {H/2} 0 0 0</pose>
        <geometry>{coll}</geometry>
        <max_contacts>10</max_contacts>
      </collision>
{chr(10).join(vs)}
    </link>
  </model>
</sdf>
'''
    write_model(f'cargo_{tname}_{color_name}',
                f'cargo_{tname}_{color_name}',
                f'货物 {tname} / {color_name}（v3 仓储场景）', body)


def main():
    print('[export_sdf] 生成 SDF 模型：')
    build_shelf()
    for tname, size, color, _ in S.CARGO_TYPES:
        for cname, cval in S.CARGO_COLORS.items():
            build_cargo(tname, size, color, cname, cval)
    print(f'  共 {1 + len(S.CARGO_TYPES) * len(S.CARGO_COLORS)} 个模型')


if __name__ == '__main__':
    main()
