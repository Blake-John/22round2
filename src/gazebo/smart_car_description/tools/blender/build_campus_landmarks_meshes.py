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
    for i, y in enumerate((-w * 0.70, -w * 0.38, 0.0, w * 0.38, w * 0.70)):
        B.tube(f"net_bv_{i}", "goal_net",
               [(-d + 0.006, y, 0.03), (-d + 0.006, y, hb - 0.01)],
               0.006, sides=4, smooth=False)
    for i, z in enumerate((0.12, 0.28, 0.44)):
        B.tube(f"net_bh_{i}", "goal_net",
               [(-d + 0.006, -w + 0.02, z), (-d + 0.006, w - 0.02, z)],
               0.006, sides=4, smooth=False)
    for tag, y in (("l", -w + 0.008), ("r", w - 0.008)):
        for i, z in enumerate((0.12, 0.28, 0.44)):
            B.tube(f"net_sh_{tag}_{i}", "goal_net",
                   [(0.0, y, z), (-d + 0.01, y, z)],
                   0.006, sides=4, smooth=False)
        for i, x in enumerate((-d * 0.33, -d * 0.66)):
            t = -x / d
            zt = h + (hb - h) * t
            B.tube(f"net_sv_{tag}_{i}", "goal_net",
                   [(x, y, 0.02), (x, y, zt)], 0.006, sides=4, smooth=False)
        for i, x in enumerate((-d * 0.33, -d * 0.66)):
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
        B.box(f"foot_f_{side}", "metal", (0.09, 0.09, 0.024),
              (x, -0.20, 0.012), bevel=0.003, seg=1)
        B.box(f"foot_r_{side}", "metal", (0.09, 0.09, 0.024),
              (x, 0.22, 0.012), bevel=0.003, seg=1)
    for j, (y, z) in enumerate(((-0.20, 0.17), (0.20, 0.50))):
        B.tube(f"cross_{j}", "metal",
               [(-W / 2 + 0.04, y, z), (W / 2 - 0.04, y, z)],
               0.025, sides=6, smooth=True)
    B.tube("rear_rail", "metal",
           [(-W / 2 + 0.035, 0.245, H - 0.018),
            (W / 2 - 0.035, 0.245, H - 0.018)],
           0.022, sides=6, smooth=True)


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
    angs = [math.radians(22.5 + 45.0 * k) for k in range(8)]
    r_post = 0.62
    z_eave = 1.14
    for k, a in enumerate(angs):
        x, y = r_post * math.cos(a), r_post * math.sin(a)
        B.tube(f"post_{k}", "wood", [(x, y, 0.10), (x, y, z_eave)],
               0.042, sides=6, smooth=True)
        B.box(f"post_cap_{k}", "wood_dark", (0.09, 0.09, 0.045),
              (x, y, 1.165), bevel=0.004, seg=1)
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


def bike_rack():
    # 镀锌钢管自行车架：2 根底纵梁 + 4 个倒 U 环 + 钢底板
    for tag, y in (("f", -0.17), ("b", 0.17)):
        B.tube(f"rail_{tag}", "metal_light",
               [(-0.42, y, 0.03), (0.42, y, 0.03)],
               0.018, sides=6, smooth=True)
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
    ]
    for i, (x, y, z) in enumerate(flowers):
        B.ico(f"flower_{i}", "flower_yellow", (x, y, z), 0.032,
              scale=(1.0, 1.0, 0.75), rot=(0.0, 0.0, i * 0.6),
              subdiv=1, jitter=0.08, seed=950 + i, smooth=False)


def shore_rock():
    # 湖岸礁石：3 块分面漂石 + 2 枚小卵石
    B.ico("boulder_a", "stone", (0.0, 0.0, 0.13), 0.18,
          scale=(1.25, 1.0, 0.86), rot=(0.2, 0.1, 0.5),
          subdiv=1, jitter=0.18, seed=3101, smooth=False)
    B.ico("boulder_b", "stone_dark", (-0.16, 0.04, 0.09), 0.11,
          scale=(1.1, 0.95, 0.80), rot=(0.0, 0.0, 1.1),
          subdiv=1, jitter=0.18, seed=3102, smooth=False)
    B.ico("boulder_c", "stone", (0.16, -0.06, 0.075), 0.09,
          scale=(1.1, 0.9, 0.78), rot=(0.1, 0.2, 2.0),
          subdiv=1, jitter=0.16, seed=3103, smooth=False)
    B.ico("pebble_a", "stone_dark", (0.04, 0.16, 0.03), 0.040,
          scale=(1.1, 0.9, 0.7), subdiv=1, jitter=0.10, seed=3104,
          smooth=False)
    B.ico("pebble_b", "stone", (-0.05, -0.15, 0.025), 0.035,
          scale=(1.1, 1.0, 0.7), subdiv=1, jitter=0.10, seed=3105,
          smooth=False)


def shore_reeds():
    # 芦苇丛：16 根弯曲细叶 + 3 支香蒲（棕色穗头）
    rng = random.Random(7301)
    for i in range(16):
        a = i * 2.0 * math.pi / 16.0 + rng.uniform(-0.2, 0.2)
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
                                     (0.01, 0.07, 0.62))):
        B.tube(f"cattail_stem_{i}", "reed",
               [(bx, by, 0.0), (bx * 1.2, by * 1.2, h * 0.55),
                (bx * 1.4, by * 1.4, h)],
               [0.007, 0.006, 0.004], sides=4, smooth=False)
        B.ico(f"cattail_head_{i}", "wood_dark",
              (bx * 1.4, by * 1.4, h - 0.025), 0.026,
              scale=(1.0, 1.0, 2.0), subdiv=1, jitter=0.06,
              seed=7400 + i, smooth=False)


def water_lily():
    # 睡莲：5 片浮叶 + 2 朵粉色莲花（黄花心）
    pads = [
        (0.00, 0.00, 0.14),
        (-0.18, 0.08, 0.10),
        (0.17, 0.10, 0.105),
        (0.12, -0.16, 0.095),
        (-0.13, -0.15, 0.090),
    ]
    for i, (x, y, r) in enumerate(pads):
        B.cyl(f"pad_{i}", "leaf_mid", r, 0.012, (x, y, 0.008),
              segments=10, smooth=False)
    for fi, (cx, cy, sc) in enumerate(((-0.05, 0.02, 0.95),
                                      (0.14, -0.04, 0.85))):
        z0 = 0.045
        for p in range(6):
            a = 2.0 * math.pi * p / 6.0 + fi * 0.4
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
