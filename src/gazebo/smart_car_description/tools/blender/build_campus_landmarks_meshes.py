#!/usr/bin/env python3
"""生成校园地标（P2）的 OBJ/MTL 视觉网格（Blender 4.0 无头）。

模型：球门、看台、体育场高杆灯、湖滨亭、野餐桌、自行车架、花箱。
复用 build_campus_meshes.py 的建模辅助与材质色表（props/spec.py）。

用法：
    blender -b --factory-startup -P tools/blender/build_campus_landmarks_meshes.py
"""
import math
import os
import random
import sys

import bpy  # noqa: F401  (由 Blender 提供)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_campus_meshes as B  # noqa: E402
S = B.S


def soccer_goal():
    w = S.CAMPUS_SOCCER_GOAL_WIDTH / 2.0
    d = S.CAMPUS_SOCCER_GOAL_DEPTH
    h = S.CAMPUS_SOCCER_GOAL_HEIGHT
    hb = 0.56  # 后框顶高
    # 前框：两根立柱 + 横梁（本地 +X 为开口方向）
    for tag, y in (("l", -w), ("r", w)):
        B.tube(f"post_{tag}", "goal_white", [(0.0, y, 0.0), (0.0, y, h)],
               0.032, sides=8, smooth=True)
        B.cyl(f"foot_{tag}", "goal_white", 0.040, 0.024,
              (0.0, y, 0.012), segments=8, smooth=True)
    B.tube("crossbar", "goal_white", [(0.0, -w, h), (0.0, w, h)],
           0.032, sides=8, smooth=True)
    # 后框与侧斜梁
    B.tube("back_bottom", "goal_white",
           [(-d, -w, 0.025), (-d, w, 0.025)], 0.020, sides=6, smooth=True)
    B.tube("back_top", "goal_white",
           [(-d, -w, hb), (-d, w, hb)], 0.022, sides=6, smooth=True)
    for tag, y in (("l", -w), ("r", w)):
        B.tube(f"back_post_{tag}", "goal_white",
               [(-d, y, 0.02), (-d, y, hb)], 0.020, sides=6, smooth=True)
        B.tube(f"side_top_{tag}", "goal_white",
               [(0.0, y, h), (-d, y, hb)], 0.022, sides=6, smooth=True)
    # 网：背面竖/横细杆，侧面与顶面简化网线
    for i, y in enumerate((-w * 0.86, -w * 0.64, -w * 0.42, -w * 0.21, 0.0,
                           w * 0.21, w * 0.42, w * 0.64, w * 0.86)):
        B.tube(f"net_bv_{i}", "goal_net",
               [(-d + 0.006, y, 0.03), (-d + 0.006, y, hb - 0.01)],
               0.006, sides=4, smooth=False)
    for i, z in enumerate((0.10, 0.22, 0.34, 0.46)):
        B.tube(f"net_bh_{i}", "goal_net",
               [(-d + 0.006, -w + 0.02, z), (-d + 0.006, w - 0.02, z)],
               0.006, sides=4, smooth=False)
    for tag, y in (("l", -w + 0.008), ("r", w - 0.008)):
        for i, z in enumerate((0.10, 0.22, 0.34, 0.46)):
            B.tube(f"net_sh_{tag}_{i}", "goal_net",
                   [(0.0, y, z), (-d + 0.01, y, z)],
                   0.006, sides=4, smooth=False)
        for i, x in enumerate((-d * 0.22, -d * 0.44, -d * 0.66, -d * 0.84)):
            t = -x / d
            zt = h + (hb - h) * t
            B.tube(f"net_sv_{tag}_{i}", "goal_net",
                   [(x, y, 0.02), (x, y, zt)], 0.006, sides=4, smooth=False)
        for i, x in enumerate((-d * 0.22, -d * 0.44, -d * 0.66, -d * 0.84)):
            t = -x / d
            zt = h + (hb - h) * t
            B.tube(f"net_roof_{tag}_{i}", "goal_net",
                   [(x, -w + 0.02, zt), (x, w - 0.02, zt)],
                   0.005, sides=4, smooth=False)


def bleacher():
    W, D, H = S.CAMPUS_BLEACHER_SIZE
    # 三排座板（本地 -Y 为正面，+Y 为后排升高方向）
    rows = ((-0.18, 0.22), (0.0, 0.40), (0.18, 0.58))
    for i, (y, top) in enumerate(rows):
        B.box(f"seat_{i}", "wood", (W, 0.16, 0.04), (0.0, y, top - 0.02),
              bevel=0.003, seg=2)
    # 踏步立面
    for i, (y, zc) in enumerate(((-0.075, 0.315), (0.105, 0.495))):
        B.box(f"riser_{i}", "wood", (W, 0.028, 0.16), (0.0, y, zc),
              bevel=0.002, seg=1)
    # 钢架：前后腿 + 斜撑 + 底部托梁 + 后栏杆
    for side, x in (("l", -W / 2 + 0.035), ("r", W / 2 - 0.035)):
        B.box(f"leg_front_{side}", "metal", (0.05, 0.05, 0.20),
              (x, -0.20, 0.10), bevel=0.003, seg=1)
        B.box(f"leg_rear_{side}", "metal", (0.05, 0.05, 0.70),
              (x, 0.22, 0.35), bevel=0.003, seg=1)
        B.tube(f"stringer_{side}", "metal",
               [(x, -0.22, 0.20), (x, 0.22, 0.55)], 0.030,
               sides=4, smooth=False)
        B.box(f"foot_f_{side}", "metal", (0.07, 0.09, 0.024),
              (x, -0.20, 0.012), bevel=0.003, seg=1)
        B.box(f"foot_r_{side}", "metal", (0.07, 0.09, 0.024),
              (x, 0.22, 0.012), bevel=0.003, seg=1)
    for x in (-W * 0.32, W * 0.32):
        for i, (y, zc) in enumerate(((-0.18, 0.19), (0.0, 0.365),
                                     (0.18, 0.545))):
            B.box(f"seat_bracket_{x}_{i}", "metal", (0.045, 0.14, 0.055),
                  (x, y, zc), bevel=0.003, seg=1)
    for i, y in enumerate((-0.20, 0.22)):
        for x in (-W * 0.40, 0.0, W * 0.40):
            B.cyl(f"frame_bolt_{i}_{x}", "metal", 0.010, 0.010,
                  (x, y, 0.158 if y < 0 else 0.53), segments=6)
    for j, (y, z) in enumerate(((-0.20, 0.17), (0.20, 0.50))):
        B.tube(f"cross_{j}", "metal",
               [(-W / 2 + 0.04, y, z), (W / 2 - 0.04, y, z)],
               0.025, sides=6, smooth=True)
    B.tube("rear_rail", "metal",
           [(-W / 2 + 0.035, 0.245, H - 0.020),
            (W / 2 - 0.035, 0.245, H - 0.020)],
           0.020, sides=6, smooth=True)
    for x in (-W * 0.30, W * 0.30):
        B.tube(f"rail_post_{x}", "metal",
               [(x, 0.245, 0.58), (x, 0.245, H - 0.018)],
               0.014, sides=6, smooth=True)


def stadium_light():
    # 混凝土基础 + 变径钢杆 + 顶部横担 + 四盏泛光灯（本地 +X 为出光方向）
    B.lathe("footing", "scene_concrete",
            [(0.0, 0.18), (0.04, 0.18), (0.075, 0.15), (0.12, 0.12)],
            segments=10, smooth=False)
    B.lathe("pole", "metal",
            [(0.10, 0.075), (0.17, 0.068), (0.22, 0.055), (0.27, 0.070),
             (0.34, 0.060), (1.35, 0.052), (1.43, 0.066), (1.52, 0.052),
             (2.72, 0.041), (2.82, 0.069), (2.92, 0.055), (2.98, 0.030)],
            segments=8, smooth=True)
    B.box("crossbar", "metal", (0.07, 1.00, 0.075), (0.0, 0.0, 2.98),
          bevel=0.004, seg=1)
    for i in range(4):
        a = 2.0 * math.pi * i / 4.0 + 0.4
        B.cyl(f"anchor_bolt_{i}", "metal", 0.012, 0.018,
              (0.135 * math.cos(a), 0.135 * math.sin(a), 0.135),
              segments=6)
    B.box("service_door", "metal", (0.018, 0.085, 0.24),
          (0.073, 0.0, 0.28), bevel=0.004, seg=1)
    for i, z in enumerate((1.85, 2.05, 2.25, 2.45)):
        B.tube(f"ladder_rung_{i}", "metal",
               [(0.045, -0.10, z), (0.045, 0.10, z)], 0.008,
               sides=6, smooth=True)
    for i, y in enumerate((-0.36, -0.12, 0.12, 0.36)):
        B.box(f"bracket_{i}", "metal", (0.07, 0.05, 0.16),
              (0.02, y, 2.98), bevel=0.003, seg=1)
        B.box(f"housing_{i}", "metal", (0.17, 0.17, 0.13),
              (0.08, y, 3.00), bevel=0.006, seg=1)
        B.box(f"visor_{i}", "metal", (0.19, 0.18, 0.025),
              (0.10, y, 3.076), bevel=0.004, seg=1)
        B.box(f"glow_{i}", "lamp_glow", (0.018, 0.125, 0.09),
              (0.172, y, 2.995), bevel=0.002, seg=1)


def lake_gazebo():
    # 八角木亭：台基/踏步/八柱/七面栏杆/攒尖屋顶+木肋+宝顶（本地 -Y 为入口）
    B.lathe("deck", "wood",
            [(0.0, 0.68), (0.015, 0.72), (0.10, 0.72)],
            segments=8, smooth=False)
    B.box("step", "wood", (0.52, 0.18, 0.06), (0.0, -0.76, 0.03),
          bevel=0.004, seg=2)
    B.lathe("deck_trim", "wood_dark",
            [(0.10, 0.72), (0.115, 0.735), (0.13, 0.715)],
            segments=8, smooth=False, caps=False)
    angs = [math.radians(22.5 + 45.0 * k) for k in range(8)]
    r_post = 0.62
    z_eave = 1.14
    for k, a in enumerate(angs):
        x, y = r_post * math.cos(a), r_post * math.sin(a)
        B.tube(f"post_{k}", "wood", [(x, y, 0.10), (x, y, z_eave)],
               0.042, sides=6, smooth=True)
        B.box(f"post_cap_{k}", "wood_dark", (0.09, 0.09, 0.045),
              (x, y, 1.165), bevel=0.004, seg=1)
        B.box(f"post_base_{k}", "wood_dark", (0.10, 0.10, 0.035),
              (x, y, 0.115), bevel=0.004, seg=1)
        B.tube(f"post_brace_{k}", "wood",
               [(x * 0.88, y * 0.88, 1.04), (x * 1.04, y * 1.04, 1.12)],
               0.018, sides=5, smooth=True)
    # 七面栏杆（跳过朝向湖面的入口侧 k=5）
    for k in range(8):
        if k == 5:
            continue
        a0, a1 = angs[k], angs[(k + 1) % 8]
        p0 = (0.60 * math.cos(a0), 0.60 * math.sin(a0))
        p1 = (0.60 * math.cos(a1), 0.60 * math.sin(a1))
        for j, (z, rr) in enumerate(((0.19, 0.022), (0.36, 0.020),
                                     (0.53, 0.025))):
            B.tube(f"rail_{k}_{j}", "wood_dark",
                   [(p0[0], p0[1], z), (p1[0], p1[1], z)],
                   rr, sides=6, smooth=True)
    # 屋顶（八角攒尖，略挑檐）
    B.lathe("roof", "wood_dark",
            [(1.12, 0.88), (1.16, 0.84), (1.23, 0.66),
             (1.38, 0.40), (1.53, 0.17), (1.65, 0.055)],
            segments=8, smooth=False)
    for k, a in enumerate(angs):
        ca, sa = math.cos(a), math.sin(a)
        B.tube(f"rib_{k}", "wood",
               [(0.10 * ca, 0.10 * sa, 1.63),
                (0.82 * ca, 0.82 * sa, 1.17)],
               0.018, sides=4, smooth=False)
    B.lathe("finial", "wood_dark",
            [(1.64, 0.040), (1.69, 0.055), (1.74, 0.025), (1.76, 0.004)],
            segments=8, smooth=True)
    for k in range(8):
        a0, a1 = angs[k], angs[(k + 1) % 8]
        p0 = (0.86 * math.cos(a0), 0.86 * math.sin(a0))
        p1 = (0.86 * math.cos(a1), 0.86 * math.sin(a1))
        B.tube(f"eave_rail_{k}", "wood_dark",
               [(p0[0], p0[1], 1.125), (p1[0], p1[1], 1.125)],
               0.014, sides=5, smooth=True)


def picnic_table():
    L = S.CAMPUS_PICNIC_TABLE_SIZE[0] - 0.04  # 0.88 m 桌面/凳面长度
    # 桌面三块木板
    for i, y in enumerate((-0.21, 0.0, 0.21)):
        B.box(f"top_{i}", "wood", (L, 0.18, 0.04), (0.0, y, 0.58),
              bevel=0.004, seg=2)
    # 两侧长凳（各两块窄板）
    for tag, y in (("f", -0.41), ("b", 0.41)):
        for j, dy in enumerate((-0.045, 0.045)):
            B.box(f"bench_{tag}_{j}", "wood", (L, 0.08, 0.045),
                  (0.0, y + dy, 0.29), bevel=0.003, seg=2)
    # A 字腿、凳面托梁、中间拉杆
    for tag, x in (("l", -0.30), ("r", 0.30)):
        B.tube(f"leg_fl_{tag}", "wood",
               [(x, -0.33, 0.02), (x, -0.015, 0.54)],
               0.034, sides=4, smooth=False)
        B.tube(f"leg_fr_{tag}", "wood",
               [(x, 0.33, 0.02), (x, 0.015, 0.54)],
               0.034, sides=4, smooth=False)
        B.box(f"beam_{tag}", "wood", (0.055, 0.96, 0.045),
              (x, 0.0, 0.245), bevel=0.003, seg=1)
    B.box("stretcher", "wood", (0.64, 0.05, 0.045), (0.0, 0.0, 0.17),
          bevel=0.003, seg=1)
    # 金属螺栓头（细节）
    for tag, x in (("l", -0.30), ("r", 0.30)):
        for j, y in enumerate((-0.41, 0.41)):
            B.cyl(f"bolt_{tag}_{j}", "metal", 0.016, 0.010,
                  (x, y, 0.320), segments=8, smooth=True)
        for j, (y, z) in enumerate(((-0.36, 0.26), (0.36, 0.26),
                                    (-0.02, 0.53), (0.02, 0.53))):
            B.box(f"leg_cleat_{tag}_{j}", "wood", (0.045, 0.075, 0.035),
                  (x, y, z), bevel=0.003, seg=1)


def bike_rack():
    # 镀锌钢管自行车架：2 根底纵梁 + 4 个倒 U 环 + 钢底板
    for tag, y in (("f", -0.17), ("b", 0.17)):
        B.tube(f"rail_{tag}", "metal_light",
               [(-0.42, y, 0.03), (0.42, y, 0.03)],
               0.018, sides=6, smooth=True)
        for x in (-0.37, 0.37):
            B.tube(f"rail_cross_{tag}_{x}", "metal_light",
                   [(x, -0.17, 0.03), (x, 0.17, 0.03)],
                   0.012, sides=6, smooth=True)
    for i, x in enumerate((-0.33, -0.11, 0.11, 0.33)):
        pts = [(x, -0.17, 0.03), (x, -0.17, 0.50), (x, -0.165, 0.58),
               (x, -0.135, 0.65), (x, -0.075, 0.69), (x, 0.0, 0.70),
               (x, 0.075, 0.69), (x, 0.135, 0.65), (x, 0.165, 0.58),
               (x, 0.17, 0.50), (x, 0.17, 0.03)]
        B.tube(f"loop_{i}", "metal_light", pts, 0.018,
               sides=6, smooth=True)
        for tag, y in (("f", -0.17), ("b", 0.17)):
            B.box(f"plate_{i}_{tag}", "metal", (0.09, 0.08, 0.018),
                  (x, y, 0.009), bevel=0.002, seg=1)
            for bx in (-0.028, 0.028):
                B.cyl(f"plate_bolt_{i}_{tag}_{bx}", "metal", 0.009, 0.008,
                      (x + bx, y, 0.021), segments=6)


def planter_box():
    L, D, H = S.CAMPUS_PLANTER_SIZE
    # 石质基座/箱体/压顶
    B.box("plinth", "stone_dark", (L, D, 0.055), (0.0, 0.0, 0.0275),
          bevel=0.008, seg=2)
    B.box("body", "stone", (L - 0.04, D - 0.04, 0.29), (0.0, 0.0, 0.20),
          bevel=0.010, seg=2)
    for tag, y in (("f", -(D - 0.055) / 2), ("b", (D - 0.055) / 2)):
        B.box(f"rim_{tag}", "stone", (L, 0.055, 0.06),
              (0.0, y, 0.375), bevel=0.005, seg=1)
    for tag, x in (("l", -(L - 0.055) / 2), ("r", (L - 0.055) / 2)):
        B.box(f"rim_{tag}", "stone", (0.055, D - 0.11, 0.06),
              (x, 0.0, 0.375), bevel=0.005, seg=1)
    B.box("soil", "soil", (L - 0.12, D - 0.12, 0.03), (0.0, 0.0, 0.368),
          bevel=0.004, seg=1)
    # 低矮叶丛（两层色）
    leaves = [
        (0.00, 0.00, 0.45, 0.125, (1.0, 1.0, 0.80), "leaf_mid", 1),
        (-0.15, 0.03, 0.43, 0.100, (1.0, 0.9, 0.80), "leaf_light", 1),
        (0.15, -0.04, 0.43, 0.100, (1.0, 0.9, 0.80), "leaf_mid", 2),
        (0.02, 0.12, 0.44, 0.090, (1.0, 0.9, 0.80), "leaf_light", 3),
        (-0.10, -0.11, 0.43, 0.090, (1.0, 0.9, 0.80), "leaf_mid", 4),
        (0.00, 0.00, 0.49, 0.090, (1.0, 1.0, 0.75), "leaf_light", 5),
    ]
    for i, (x, y, z, r, sc, mat, seed) in enumerate(leaves):
        B.ico(f"leaf_{i}", mat, (x, y, z), r, scale=sc,
              rot=(0.1 * i, 0.15 * i, 0.7 * i),
              subdiv=1, jitter=0.12, seed=910 + seed, smooth=False)
    # 黄色小花
    flowers = [
        (-0.18, 0.06, 0.485), (-0.10, -0.08, 0.505), (0.00, 0.10, 0.515),
        (0.06, 0.02, 0.535), (0.15, 0.07, 0.490), (-0.04, 0.02, 0.530),
        (0.18, -0.07, 0.480), (-0.16, -0.06, 0.480), (0.03, -0.12, 0.475),
        (0.08, -0.03, 0.505),
        (-0.19, -0.04, 0.495), (0.12, 0.10, 0.500), (0.02, -0.14, 0.490),
    ]
    for i, (x, y, z) in enumerate(flowers):
        B.ico(f"flower_{i}", "flower_yellow", (x, y, z), 0.032,
              scale=(1.0, 1.0, 0.75), rot=(0.0, 0.0, i * 0.6),
              subdiv=1, jitter=0.08, seed=950 + i, smooth=False)


def shore_rock():
    # 湖岸礁石：5 块分面漂石 + 4 枚小卵石（整体收在 0.60×0.42×0.30 规格内）
    B.ico("boulder_a", "stone", (0.0, 0.0, 0.150), 0.160,
          scale=(1.12, 0.90, 0.78), rot=(0.2, 0.1, 0.5),
          subdiv=1, jitter=0.16, seed=3101, smooth=False)
    B.ico("boulder_b", "stone_dark", (-0.160, 0.040, 0.085), 0.095,
          scale=(1.05, 0.90, 0.75), rot=(0.0, 0.0, 1.1),
          subdiv=1, jitter=0.16, seed=3102, smooth=False)
    B.ico("boulder_c", "stone", (0.180, -0.060, 0.075), 0.085,
          scale=(1.05, 0.90, 0.75), rot=(0.1, 0.2, 2.0),
          subdiv=1, jitter=0.16, seed=3103, smooth=False)
    B.ico("pebble_a", "stone_dark", (0.040, 0.160, 0.030), 0.040,
          scale=(1.10, 0.90, 0.70), subdiv=1, jitter=0.10, seed=3104,
          smooth=False)
    B.ico("pebble_b", "stone", (-0.050, -0.150, 0.030), 0.035,
          scale=(1.10, 1.00, 0.70), subdiv=1, jitter=0.10, seed=3105,
          smooth=False)
    B.ico("boulder_d", "stone_dark", (0.245, 0.120, 0.045), 0.040,
          scale=(1.00, 0.85, 0.75), rot=(0.1, 0.1, 1.8),
          subdiv=1, jitter=0.15, seed=3106, smooth=False)
    B.ico("boulder_e", "stone", (-0.245, -0.060, 0.040), 0.038,
          scale=(1.00, 0.85, 0.75), rot=(0.0, 0.1, 0.4),
          subdiv=1, jitter=0.15, seed=3107, smooth=False)
    B.ico("pebble_c", "stone", (0.240, -0.160, 0.026), 0.030,
          scale=(1.00, 1.00, 0.70), subdiv=1, jitter=0.12, seed=3108,
          smooth=False)
    B.ico("pebble_d", "stone_dark", (-0.230, 0.150, 0.025), 0.028,
          scale=(1.00, 0.90, 0.70), subdiv=1, jitter=0.12, seed=3109,
          smooth=False)


def shore_reeds():
    # 芦苇丛：24 根弯曲细叶 + 5 支香蒲（棕色穗头）
    rng = random.Random(7301)
    for i in range(24):
        a = i * 2.0 * math.pi / 24.0 + rng.uniform(-0.2, 0.2)
        br = rng.uniform(0.02, 0.15)
        bx, by = br * math.cos(a), br * math.sin(a)
        h = rng.uniform(0.30, 0.62)
        leanx = bx * 0.35 + rng.uniform(-0.08, 0.08)
        leany = by * 0.35 + rng.uniform(-0.08, 0.08)
        B.tube(f"blade_{i}", "reed",
               [(bx, by, 0.0),
                (bx + leanx * 0.3, by + leany * 0.3, h * 0.45),
                (bx + leanx, by + leany, h)],
               [0.008, 0.006, 0.0025], sides=3, smooth=False)
    for i, (bx, by, h) in enumerate(((-0.06, 0.02, 0.60),
                                     (0.05, -0.04, 0.58),
                                     (0.01, 0.07, 0.62),
                                     (-0.10, -0.05, 0.56),
                                     (0.09, 0.06, 0.60))):
        B.tube(f"cattail_stem_{i}", "reed",
               [(bx, by, 0.0), (bx * 1.2, by * 1.2, h * 0.55),
                (bx * 1.4, by * 1.4, h)],
               [0.007, 0.006, 0.004], sides=4, smooth=False)
        B.ico(f"cattail_head_{i}", "wood_dark",
              (bx * 1.4, by * 1.4, h - 0.025), 0.026,
              scale=(1.0, 1.0, 2.0), subdiv=1, jitter=0.06,
              seed=7400 + i, smooth=False)


def water_lily():
    # 睡莲：7 片浮叶 + 3 朵粉色莲花（黄花心）
    pads = [
        (0.00, 0.00, 0.14),
        (-0.18, 0.08, 0.10),
        (0.17, 0.10, 0.105),
        (0.12, -0.16, 0.095),
        (-0.13, -0.15, 0.090),
        (0.28, -0.06, 0.082),
        (-0.27, 0.14, 0.078),
    ]
    for i, (x, y, r) in enumerate(pads):
        B.cyl(f"pad_{i}", "leaf_mid", r, 0.012, (x, y, 0.008),
              segments=10, smooth=False)
    for fi, (cx, cy, sc) in enumerate(((-0.05, 0.02, 0.95),
                                      (0.14, -0.04, 0.85),
                                      (0.24, 0.11, 0.75))):
        z0 = 0.045
        for p in range(7):
            a = 2.0 * math.pi * p / 7.0 + fi * 0.4
            px = cx + 0.030 * math.cos(a)
            py = cy + 0.030 * math.sin(a)
            B.ico(f"flower_{fi}_petal_{p}", "flower_pink",
                  (px, py, z0 + 0.022), 0.032 * sc,
                  scale=(0.75, 0.45, 1.30),
                  rot=(0.45 * math.sin(a), 0.45 * math.cos(a), a),
                  subdiv=1, jitter=0.06, seed=7500 + fi * 10 + p,
                  smooth=False)
        B.ico(f"flower_{fi}_center", "flower_yellow",
              (cx, cy, z0 + 0.026), 0.020 * sc,
              scale=(1.0, 1.0, 0.8), subdiv=1, jitter=0.05,
              seed=7600 + fi, smooth=False)


def _wheel(prefix, x, y, r, width):
    B.cyl(f"{prefix}_tire", "tire", r, width, (x, y, r),
          rot=(math.pi / 2.0, 0.0, 0.0), segments=12, smooth=True)
    B.cyl(f"{prefix}_hub", "metal", r * 0.45, width + 0.004,
          (x, y, r), rot=(math.pi / 2.0, 0.0, 0.0),
          segments=10, smooth=True)


def parked_car():
    # 小型两厢车（本地 +X 为车头；长 0.84 m，宽 0.40 m，高 0.46 m）
    B.box("body", "car_teal", (0.78, 0.34, 0.16), (0.0, 0.0, 0.195),
          bevel=0.028, seg=2)
    B.box("cabin", "car_teal", (0.42, 0.30, 0.16), (-0.04, 0.0, 0.355),
          bevel=0.040, seg=2)
    B.box("roof", "car_teal", (0.34, 0.28, 0.022), (-0.04, 0.0, 0.442),
          bevel=0.020, seg=2)
    for tag, y in (("l", -0.154), ("r", 0.154)):
        B.box(f"side_window_{tag}", "car_glass", (0.30, 0.014, 0.10),
              (-0.04, y, 0.36), bevel=0.008, seg=2)
    B.box("windshield", "car_glass", (0.018, 0.28, 0.11),
          (0.162, 0.0, 0.355), rot=(0.0, 0.28, 0.0), bevel=0.006, seg=1)
    B.box("rear_glass", "car_glass", (0.018, 0.27, 0.10),
          (-0.252, 0.0, 0.36), rot=(0.0, -0.25, 0.0), bevel=0.006, seg=1)
    for tag, y in (("l", -0.10), ("r", 0.10)):
        B.box(f"headlight_{tag}", "lamp_glow", (0.02, 0.08, 0.045),
              (0.394, y, 0.235), bevel=0.004, seg=1)
        B.box(f"taillight_{tag}", "taillight", (0.02, 0.075, 0.045),
              (-0.394, y, 0.235), bevel=0.004, seg=1)
    for tag, sy in (("l", -1), ("r", 1)):
        B.box(f"mirror_arm_{tag}", "metal", (0.022, 0.020, 0.012),
              (0.145, sy * 0.174, 0.345), bevel=0.003, seg=1)
        B.box(f"mirror_{tag}", "car_teal", (0.028, 0.026, 0.032),
              (0.150, sy * 0.183, 0.350), bevel=0.005, seg=1)
        for x in (-0.02, -0.13):
            B.box(f"handle_{tag}_{x}", "metal", (0.040, 0.006, 0.012),
                  (x, sy * 0.171, 0.272), bevel=0.002, seg=1)
        for x in (-0.065, -0.190):
            B.box(f"door_seam_{tag}_{x}", "metal", (0.004, 0.004, 0.215),
                  (x, sy * 0.171, 0.325))
    for i, z in enumerate((0.212, 0.240, 0.268)):
        B.box(f"grille_bar_{i}", "metal", (0.012, 0.090, 0.012),
              (0.393, 0.0, z), bevel=0.002, seg=1)
    B.box("plate_f", "metal", (0.005, 0.080, 0.022),
          (0.4165, 0.0, 0.155), bevel=0.002, seg=1)
    B.box("plate_r", "metal", (0.005, 0.080, 0.022),
          (-0.4165, 0.0, 0.155), bevel=0.002, seg=1)
    for xw in (-0.25, 0.25):
        for tag, sy in (("l", -1), ("r", 1)):
            pts = [(xw + 0.082 * math.cos(a), sy * 0.176,
                    0.070 + 0.082 * math.sin(a))
                   for a in (0.05, 0.55, 1.05, 1.57, 2.09, 2.59, 3.09)]
            B.tube(f"arch_{xw}_{tag}", "car_teal", pts, 0.009,
                   sides=4, smooth=True)
    B.box("bumper_f", "metal", (0.035, 0.34, 0.055), (0.398, 0.0, 0.16),
          bevel=0.006, seg=1)
    B.box("bumper_r", "metal", (0.035, 0.34, 0.055), (-0.398, 0.0, 0.16),
          bevel=0.006, seg=1)
    for i, x in enumerate((-0.25, 0.25)):
        for tag, y in (("l", -0.163), ("r", 0.163)):
            _wheel(f"wheel_{i}_{tag}", x, y, 0.070, 0.048)


def parked_van():
    # 厢式配送车（本地 +X 为车头；长 0.94 m，宽 0.42 m，高 0.52 m）
    B.box("body", "car_cream", (0.86, 0.38, 0.37), (0.0, 0.0, 0.325),
          bevel=0.030, seg=2)
    B.box("windshield", "car_glass", (0.016, 0.32, 0.13),
          (0.435, 0.0, 0.39), rot=(0.0, 0.12, 0.0), bevel=0.006, seg=1)
    for tag, y in (("l", -0.188), ("r", 0.188)):
        B.box(f"cab_window_{tag}", "car_glass", (0.22, 0.014, 0.12),
              (0.24, y, 0.39), bevel=0.008, seg=2)
        B.box(f"stripe_side_{tag}", "car_teal", (0.70, 0.012, 0.055),
              (0.0, y, 0.27), bevel=0.004, seg=1)
    for tag, y in (("l", -0.085), ("r", 0.085)):
        B.box(f"rear_window_{tag}", "car_glass", (0.014, 0.13, 0.11),
              (-0.433, y, 0.40), bevel=0.006, seg=1)
    B.box("stripe_rear", "car_teal", (0.014, 0.34, 0.055),
          (-0.434, 0.0, 0.27), bevel=0.004, seg=1)
    for tag, y in (("l", -0.13), ("r", 0.13)):
        B.box(f"headlight_{tag}", "lamp_glow", (0.02, 0.075, 0.05),
              (0.438, y, 0.24), bevel=0.004, seg=1)
        B.box(f"taillight_{tag}", "taillight", (0.02, 0.07, 0.06),
              (-0.438, y, 0.30), bevel=0.004, seg=1)
    for tag, sy in (("l", -1), ("r", 1)):
        B.box(f"mirror_arm_{tag}", "metal", (0.024, 0.022, 0.014),
              (0.315, sy * 0.191, 0.395), bevel=0.003, seg=1)
        B.box(f"mirror_{tag}", "car_cream", (0.030, 0.024, 0.044),
              (0.318, sy * 0.198, 0.402), bevel=0.005, seg=1)
        for x in (0.16, 0.02):
            B.box(f"handle_{tag}_{x}", "metal", (0.045, 0.006, 0.012),
                  (x, sy * 0.191, 0.335), bevel=0.002, seg=1)
        for x in (0.12, -0.07, -0.28):
            B.box(f"door_seam_{tag}_{x}", "metal", (0.004, 0.004, 0.300),
                  (x, sy * 0.191, 0.345))
    for i, z in enumerate((0.215, 0.245, 0.275)):
        B.box(f"grille_bar_{i}", "metal", (0.012, 0.100, 0.012),
              (0.433, 0.0, z), bevel=0.002, seg=1)
    B.box("plate_f", "metal", (0.005, 0.090, 0.024),
          (0.4615, 0.0, 0.195), bevel=0.002, seg=1)
    B.box("plate_r", "metal", (0.005, 0.090, 0.024),
          (-0.4615, 0.0, 0.195), bevel=0.002, seg=1)
    for xw in (-0.29, 0.29):
        for tag, sy in (("l", -1), ("r", 1)):
            pts = [(xw + 0.098 * math.cos(a), sy * 0.198,
                    0.085 + 0.098 * math.sin(a))
                   for a in (0.05, 0.55, 1.05, 1.57, 2.09, 2.59, 3.09)]
            B.tube(f"arch_{xw}_{tag}", "metal", pts, 0.008,
                   sides=4, smooth=True)
    for sy in (-0.130, 0.130):
        B.tube(f"roof_rail_{sy}", "metal",
               [(-0.32, sy, 0.506), (0.30, sy, 0.506)], 0.008,
               sides=5, smooth=True)
    for x in (-0.24, 0.0, 0.24):
        B.tube(f"roof_cross_{x}", "metal",
               [(x, -0.130, 0.506), (x, 0.130, 0.506)], 0.007,
               sides=5, smooth=True)
    B.box("bumper_f", "metal", (0.035, 0.36, 0.07), (0.44, 0.0, 0.175),
          bevel=0.006, seg=1)
    B.box("bumper_r", "metal", (0.035, 0.36, 0.07), (-0.44, 0.0, 0.175),
          bevel=0.006, seg=1)
    for i, x in enumerate((-0.29, 0.29)):
        for tag, y in (("l", -0.168), ("r", 0.168)):
            _wheel(f"wheel_{i}_{tag}", x, y, 0.085, 0.055)


BUILDERS = {
    "campus_soccer_goal": soccer_goal,
    "campus_bleacher": bleacher,
    "campus_stadium_light": stadium_light,
    "campus_lake_gazebo": lake_gazebo,
    "campus_picnic_table": picnic_table,
    "campus_bike_rack": bike_rack,
    "campus_planter_box": planter_box,
    "campus_shore_rock": shore_rock,
    "campus_shore_reeds": shore_reeds,
    "campus_water_lily": water_lily,
    "campus_parked_car": parked_car,
    "campus_parked_van": parked_van,
}


def main():
    for model, fn in BUILDERS.items():
        B.reset_scene()
        fn()
        B.export_model(model)
        print(f"[campus_landmark] built {model}")
    print(f"[campus_landmark] done: {len(BUILDERS)} models")


if __name__ == "__main__":
    main()
