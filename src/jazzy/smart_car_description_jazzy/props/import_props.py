"""把考核道具导入世界文件（幂等：重复执行只替换道具区）。

用法：
    python3 props/import_props.py [--block <id|random>] [--seed <int>]

导入内容：
  - 14 个双层开放式方货架（1.80×1.80，四面全空），位置来自 spec.SHELF_SLOTS
  - 112 件货物（14 货架 × 2 层 × 2×2 件），8 类日用品 × 5 色，
    一个货架只放同一类、同一层 4 件完全相同
  - 信息牌（任务 5，中心 z=0.60 m）、锥桶随机封路（任务 7，4 条候选道路抽 1 条）
  - 校园环境家具（P0）：53 树 + 16 灌木 + 6 长椅 + 3 垃圾桶 + 8 路灯
    + 4 门头盆栽 + 4 仓库家具（打包台/凳子/托盘）；Blender OBJ 网格 + 简化碰撞
  - 校园视觉增强（P1）：1 个 campus_scene include（建筑立面/门窗标识/远景树线，纯视觉无碰撞）
  - 校园地标（P2）：2 球门 + 2 看台 + 4 高杆灯 + 1 湖滨亭 + 1 野餐桌 + 1 自行车架 + 2 花箱（均带简化碰撞）
  - 湖岸与停车细节（P3）：4 礁石 + 5 芦苇 + 4 睡莲 + 2 小型车 + 1 厢式车（均带简化碰撞）
  - 旧版 5 个 cargo_box_*（纯色方块）不再 include，模型文件保留但标注废弃

**两个世界文件都会写**：
  - worlds/map.sdf   —— 当前 launch 默认加载的生效世界（SDF 1.10）
  - worlds/map.world —— 迁移期世界（SDF 1.7），保留同步以免两套不一致
若 launch 改回 map.world，布局仍然一致。

坐标、尺寸、摆放规则全部来自 props/spec.py，不许各自定义常量。
"""
import argparse
import math
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import spec as S  # noqa: E402

PKG = os.path.dirname(HERE)
WORLDS = [
    os.path.join(PKG, "worlds", "map.sdf"),     # 生效世界（launch 默认）
    os.path.join(PKG, "worlds", "map.world"),   # 迁移期世界，同步更新
]

BEGIN = "  <!-- ===== PROPS:BEGIN (由 props/import_props.py 生成) ===== -->"
END = "  <!-- ===== PROPS:END ===== -->"

# 道具模型的目录名模式：用于在无标记的世界文件里定位"道具区"
PROPS_URI_RE = re.compile(
    r'<uri>[^<]*(?:shelf_2tier|info_board|traffic_cone|road_hazard_[a-z_]+|road_sign_[a-z_]+|cargo_(?!box_)[a-z_]+|campus_[a-z_]+)</uri>'
)


def layout():
    """生成货物摆放表（可复现）。

    两条硬约束（v3.1）：
      ① 同一个货架只放**同一类**物品：类别 = types[si % len(types)]
      ② 同一层摆的物品**完全一样**：层内 4 件的类别与颜色都相同

    因此一个货架 = 一类货物 + 上下两层各一种颜色。

    颜色分配目标是**组合覆盖最大化**：28 个层位、40 个 (类别,颜色) 组合，
    理论最多只能覆盖 28 个。做法是保证**同一类别内的所有层位颜色互不相同**
    （每类再给一个不同的起始偏移），这样 28 个层位恰好落在 28 个不同组合上，
    达到上限，且各类覆盖的颜色子集也彼此错开。

    同架上下层在类别内相邻，颜色必然不同。

    返回 [(slot_index, tier, cell, type_name, color_name, x, y, z)]。
    """
    types = [t[0] for t in S.CARGO_TYPES]
    colors = list(S.CARGO_COLORS.keys())
    h = S.CARGO_HALF_PITCH
    cells = [(dx, dy) for dy in (h, -h) for dx in (-h, h)]   # 前排(-y)先排

    # 1) 先按货架求出每个层位的类别
    tiers = []                                   # [(si, tier, tname)]
    for si in range(len(S.SHELF_SLOTS)):
        tname = types[si % len(types)]
        for tier in (1, 2):
            tiers.append((si, tier, tname))

    # 2) 每个类别内部按出现顺序取互不相同的颜色，起始偏移按类别错开
    cursor = {t: 0 for t in types}
    out = []
    for si, tier, tname in tiers:
        base = (types.index(tname) * 2) % len(colors)
        k = cursor[tname]
        cursor[tname] = k + 1
        cname = colors[(base + k) % len(colors)]
        sx, sy = S.SHELF_SLOTS[si]
        for ci, (dx, dy) in enumerate(cells):
            out.append((si, tier, ci, tname, cname,
                        sx + dx, sy + dy, S.CARGO_TIER_Z[tier]))
    return out


def coverage_table():
    """汇总每个 (类别, 颜色) 组合在场上的位置，用于出题。

    返回 [(type_name, color_name, [(shelf_index, tier), ...])]，
    按类别顺序、再按颜色顺序排列；未出现的组合也列出（位置为空）。
    """
    lay = layout()
    seen = {}
    for si, tier, _ci, tname, cname, *_ in lay:
        seen.setdefault((tname, cname), []).append((si, tier))
    rows = []
    for tname, *_ in S.CARGO_TYPES:
        for cname in S.CARGO_COLORS:
            rows.append((tname, cname, sorted(seen.get((tname, cname), []))))
    return rows


def shelf_block():
    out = [f"    <!-- ===== 双层开放式方货架（v3：14 个灰块位，"
           f"{S.SHELF_L}×{S.SHELF_W}，四面全空）===== -->"]
    for i, (x, y) in enumerate(S.SHELF_SLOTS):
        yaw = S.SHELF_SLOT_YAW.get(i, 0.0)
        out.append(f"""    <include>
      <uri>model://shelf_2tier</uri>
      <name>shelf_{i:02d}</name>
      <pose>{x:.3f} {y:.3f} 0 0 0 {math.radians(yaw):.4f}</pose>
    </include>""")
    return "\n".join(out)


def cargo_block():
    lay = layout()
    n_t = len(S.CARGO_TYPES)
    out = [f"    <!-- ===== 货物（{n_t} 类日用品 × 5 色，14 货架 × 2 层 × 4 件 = {len(lay)} 件）"
           f"===== -->"]
    for si, tier, ci, tname, cname, x, y, z in lay:
        out.append(f"""    <include>
      <uri>model://cargo_{tname}_{cname}</uri>
      <name>cargo_s{si:02d}_t{tier}_c{ci}_{tname}</name>
      <pose>{x:.3f} {y:.3f} {z:.3f} 0 0 0</pose>
    </include>""")
    return "\n".join(out)


def board_block():
    """信息牌（任务 5 OCR 目标）—— 保持不变。"""
    x, y = S.BOARD_POS
    yaw = math.radians(S.BOARD_YAW_DEG)
    return f"""    <!-- ===== 信息牌（任务 5 OCR 目标，牌面贴图可替换）===== -->
    <include>
      <uri>model://info_board</uri>
      <name>info_board</name>
      <pose>{x:.3f} {y:.3f} 0 0 0 {yaw:.4f}</pose>
    </include>"""


def cone_block(block_id=None):
    """锥桶封路（任务 7）：从 spec.BLOCK_CANDIDATES 选一条路横跨整条车道封死。"""
    bid = block_id or S.DEFAULT_BLOCK_ID
    cfg = S.BLOCK_CANDIDATES[bid]
    cx, cy = cfg["center"]
    yaw_deg = cfg["yaw_deg"]
    yaw = math.radians(yaw_deg)
    road = (math.cos(yaw), math.sin(yaw))
    side = (-road[1], road[0])
    span = cfg["span_m"]
    cone_d, n = S.CONE_SQUARE_BASE, cfg["cone_count"]
    start = -span / 2 + cone_d / 2
    end = span / 2 - cone_d / 2
    ts = ([0.0] if n == 1 else [start + i * (end - start) / (n - 1) for i in range(n)])
    lines = [f"    <!-- ===== 锥桶封路（任务 7 · {bid}）：中心 ({cx}, {cy})，"
             f"道路朝向 {yaw_deg}°，跨度 {span:.2f} m，{n} 桶不重叠完全封死 ===== -->"]
    for i, t in enumerate(ts):
        px, py = cx + side[0] * t, cy + side[1] * t
        lines.append(f"""    <include>
      <uri>model://traffic_cone</uri>
      <name>cone_block_{i}</name>
      <pose>{px:.3f} {py:.3f} 0 0 0 {yaw:.4f}</pose>
    </include>""")
    return "\n".join(lines), bid, cfg


def pedestrian_block():
    """生成 10 个与地图比例匹配的动态行人模型（高 0.50 m + 多路点闭环巡逻）。"""
    lines = [f"    <!-- ===== 动态行人（{len(S.PEDESTRIANS)} 个，无外部依赖，沿道路边缘与斑马线巡逻）===== -->"]
    for name, desc, cidx, wps in S.PEDESTRIANS:
        _, (r, g, b) = S.PED_COLORS[cidx % len(S.PED_COLORS)]
        x0, y0 = wps[0]
        x1, y1 = wps[1]
        yaw = math.atan2(y1 - y0, x1 - x0)
        wp_xml = "\n          ".join(f"<waypoint>{wx:.3f} {wy:.3f}</waypoint>" for wx, wy in wps)
        lines.append(f"""    <model name="{name}">
      <!-- {desc} -->
      <pose>{x0:.3f} {y0:.3f} 0 0 0 {yaw:.4f}</pose>
      <link name="link">
        <inertial>
          <pose>0 0 0.03 0 0 0</pose>
          <mass>5.0</mass>
          <inertia><ixx>10.0</ixx><iyy>10.0</iyy><izz>0.05</izz></inertia>
        </inertial>
        <velocity_decay><linear>1.4</linear><angular>0.8</angular></velocity_decay>
        <collision name="collision">
          <pose>0 0 {S.PED_HEIGHT / 2:.3f} 0 0 0</pose>
          <geometry><cylinder><radius>{S.PED_RADIUS}</radius><length>{S.PED_HEIGHT:.2f}</length></cylinder></geometry>
          <surface><friction><ode><mu>0.10</mu><mu2>0.10</mu2></ode></friction></surface>
        </collision>
        <visual name="leg_l">
          <pose>0 0.028 0.110 0 0 0</pose>
          <geometry><cylinder><radius>0.022</radius><length>0.22</length></cylinder></geometry>
          <material><ambient>0.15 0.18 0.25 1</ambient><diffuse>0.15 0.18 0.25 1</diffuse></material>
        </visual>
        <visual name="leg_r">
          <pose>0 -0.028 0.110 0 0 0</pose>
          <geometry><cylinder><radius>0.022</radius><length>0.22</length></cylinder></geometry>
          <material><ambient>0.15 0.18 0.25 1</ambient><diffuse>0.15 0.18 0.25 1</diffuse></material>
        </visual>
        <visual name="torso">
          <pose>0 0 0.305 0 0 0</pose>
          <geometry><box><size>0.08 0.12 0.18</size></box></geometry>
          <material><ambient>{r} {g} {b} 1</ambient><diffuse>{r} {g} {b} 1</diffuse></material>
        </visual>
        <visual name="vest_band">
          <pose>0 0 0.315 0 0 0</pose>
          <geometry><box><size>0.084 0.124 0.035</size></box></geometry>
          <material><ambient>0.95 0.95 0.20 1</ambient><diffuse>0.95 0.95 0.20 1</diffuse></material>
        </visual>
        <visual name="arm_l">
          <pose>0 0.076 0.300 0 0 0</pose>
          <geometry><box><size>0.032 0.028 0.15</size></box></geometry>
          <material><ambient>{r} {g} {b} 1</ambient><diffuse>{r} {g} {b} 1</diffuse></material>
        </visual>
        <visual name="arm_r">
          <pose>0 -0.076 0.300 0 0 0</pose>
          <geometry><box><size>0.032 0.028 0.15</size></box></geometry>
          <material><ambient>{r} {g} {b} 1</ambient><diffuse>{r} {g} {b} 1</diffuse></material>
        </visual>
        <visual name="head">
          <pose>0 0 0.440 0 0 0</pose>
          <geometry><sphere><radius>0.042</radius></sphere></geometry>
          <material><ambient>0.92 0.76 0.64 1</ambient><diffuse>0.92 0.76 0.64 1</diffuse></material>
        </visual>
        <visual name="cap">
          <pose>0 0 0.478 0 0 0</pose>
          <geometry><cylinder><radius>0.044</radius><length>0.022</length></cylinder></geometry>
          <material><ambient>0.12 0.12 0.14 1</ambient><diffuse>0.12 0.12 0.14 1</diffuse></material>
        </visual>
      </link>
      <plugin filename="gz-sim-trajectory-follower-system" name="gz::sim::systems::TrajectoryFollower">
        <link_name>link</link_name>
        <loop>true</loop>
        <force>{S.PED_FORCE}</force>
        <torque>{S.PED_TORQUE}</torque>
        <range_tolerance>0.25</range_tolerance>
        <bearing_tolerance>2.0</bearing_tolerance>
        <zero_vel_on_bearing_reached>true</zero_vel_on_bearing_reached>
        <waypoints>
          {wp_xml}
        </waypoints>
      </plugin>
    </model>""")
    return "\n".join(lines)


def road_visual_block():
    """生成 4 个路面低矮视觉目标（低于激光扫描面）与 4 个路口交通标志牌。"""
    lines = [f"    <!-- ===== 路面低矮视觉目标（{len(S.ROAD_HAZARDS)} 个，z≤0.075 m 激光盲区）===== -->"]
    for name, mdir, desc, (x, y), yaw_deg, _rad in S.ROAD_HAZARDS:
        yaw = math.radians(yaw_deg)
        lines.append(f"""    <!-- {desc} -->
    <include>
      <uri>model://{mdir}</uri>
      <name>{name}</name>
      <pose>{x:.3f} {y:.3f} 0 0 0 {yaw:.4f}</pose>
    </include>""")

    lines.append(f"    <!-- ===== 路口语义交通标志牌（{len(S.ROAD_SIGNS)} 个，含限速/让行/引导/警示）===== -->")
    for name, mdir, label, desc, (x, y), yaw_deg, _rad in S.ROAD_SIGNS:
        yaw = math.radians(yaw_deg)
        lines.append(f"""    <!-- {label} | {desc} -->
    <include>
      <uri>model://{mdir}</uri>
      <name>{name}</name>
      <pose>{x:.3f} {y:.3f} 0 0 0 {yaw:.4f}</pose>
    </include>""")
    return "\n".join(lines)


def campus_furniture_block():
    """生成校园环境家具（P0 真实感补充；全部 static，模型自带简化碰撞）。"""
    lines = [
        f"    <!-- ===== 校园环境家具（{len(S.CAMPUS_TREES)} 棵树 + "
        f"{len(S.CAMPUS_SHRUBS)} 灌木 + {len(S.CAMPUS_BENCHES)} 长椅 + "
        f"{len(S.CAMPUS_TRASH_BINS)} 垃圾桶 + {len(S.CAMPUS_STREET_LAMPS)} 路灯 + "
        f"{len(S.CAMPUS_POTTED_PLANTS)} 门头盆栽 + "
        f"{len(S.CAMPUS_WAREHOUSE_PROPS)} 仓库家具；均带简化碰撞）===== -->",
        "    <!-- 树/灌木/长椅/垃圾桶/路灯分布在湖滨、体育场南侧、B/C 栋周边绿地；"
        "门头盆栽在 A/C 南门外侧；仓库家具在仓库北墙内侧 -->",
    ]
    for i, (x, y) in enumerate(S.CAMPUS_TREES):
        mdir = S.CAMPUS_TREE_MODELS[i % len(S.CAMPUS_TREE_MODELS)]
        yaw = math.radians((i * 47) % 360)
        lines.append(f"""    <include>
      <uri>model://{mdir}</uri>
      <name>campus_tree_{i:03d}</name>
      <pose>{x:.3f} {y:.3f} 0 0 0 {yaw:.4f}</pose>
    </include>""")

    for i, (x, y) in enumerate(S.CAMPUS_SHRUBS):
        yaw = math.radians((i * 61) % 360)
        lines.append(f"""    <include>
      <uri>model://{S.CAMPUS_SHRUB_MODEL}</uri>
      <name>campus_shrub_{i:02d}</name>
      <pose>{x:.3f} {y:.3f} 0 0 0 {yaw:.4f}</pose>
    </include>""")

    for i, (x, y, yaw_deg) in enumerate(S.CAMPUS_BENCHES):
        yaw = math.radians(yaw_deg)
        lines.append(f"""    <include>
      <uri>model://{S.CAMPUS_BENCH_MODEL}</uri>
      <name>campus_bench_{i:02d}</name>
      <pose>{x:.3f} {y:.3f} 0 0 0 {yaw:.4f}</pose>
    </include>""")

    for i, (x, y) in enumerate(S.CAMPUS_TRASH_BINS):
        lines.append(f"""    <include>
      <uri>model://{S.CAMPUS_TRASH_BIN_MODEL}</uri>
      <name>campus_trash_bin_{i:02d}</name>
      <pose>{x:.3f} {y:.3f} 0 0 0 0</pose>
    </include>""")

    for i, (x, y, yaw_deg) in enumerate(S.CAMPUS_STREET_LAMPS):
        yaw = math.radians(yaw_deg)
        lines.append(f"""    <include>
      <uri>model://{S.CAMPUS_STREET_LAMP_MODEL}</uri>
      <name>campus_street_lamp_{i:02d}</name>
      <pose>{x:.3f} {y:.3f} 0 0 0 {yaw:.4f}</pose>
    </include>""")

    for i, (x, y) in enumerate(S.CAMPUS_POTTED_PLANTS):
        lines.append(f"""    <include>
      <uri>model://{S.CAMPUS_POTTED_PLANT_MODEL}</uri>
      <name>campus_potted_plant_{i:02d}</name>
      <pose>{x:.3f} {y:.3f} 0 0 0 0</pose>
    </include>""")

    for i, (model, x, y, yaw_deg) in enumerate(S.CAMPUS_WAREHOUSE_PROPS):
        yaw = math.radians(yaw_deg)
        lines.append(f"""    <include>
      <uri>model://{model}</uri>
      <name>{model}_{i:02d}</name>
      <pose>{x:.3f} {y:.3f} 0 0 0 {yaw:.4f}</pose>
    </include>""")
    return "\n".join(lines)


def campus_scene_block():
    """建筑立面/门窗标识/远景树线视觉增强模型（纯视觉、无碰撞）。"""
    return """    <!-- ===== 校园视觉增强：建筑立面/门窗标识/远景树线（纯视觉无碰撞） ===== -->
    <include>
      <uri>model://campus_scene</uri>
      <name>campus_scene</name>
      <pose>0 0 0 0 0 0</pose>
    </include>"""


def campus_landmarks_block():
    """生成校园地标（P2：体育场/湖滨/广场；全部 static，模型自带简化碰撞）。"""
    groups = (
        (S.CAMPUS_SOCCER_GOAL_MODEL, S.CAMPUS_SOCCER_GOALS, "campus_soccer_goal"),
        (S.CAMPUS_BLEACHER_MODEL, S.CAMPUS_BLEACHERS, "campus_bleacher"),
        (S.CAMPUS_STADIUM_LIGHT_MODEL, S.CAMPUS_STADIUM_LIGHTS, "campus_stadium_light"),
        (S.CAMPUS_LAKE_GAZEBO_MODEL, S.CAMPUS_LAKE_GAZEBOS, "campus_lake_gazebo"),
        (S.CAMPUS_PICNIC_TABLE_MODEL, S.CAMPUS_PICNIC_TABLES, "campus_picnic_table"),
        (S.CAMPUS_BIKE_RACK_MODEL, S.CAMPUS_BIKE_RACKS, "campus_bike_rack"),
        (S.CAMPUS_PLANTER_MODEL, S.CAMPUS_PLANTER_BOXES, "campus_planter_box"),
        (S.CAMPUS_SHORE_ROCK_MODEL, S.CAMPUS_SHORE_ROCKS, "campus_shore_rock"),
        (S.CAMPUS_SHORE_REEDS_MODEL, S.CAMPUS_SHORE_REEDS, "campus_shore_reeds"),
        (S.CAMPUS_WATER_LILY_MODEL, S.CAMPUS_WATER_LILIES, "campus_water_lily"),
        (S.CAMPUS_PARKED_CAR_MODEL, S.CAMPUS_PARKED_CARS, "campus_parked_car"),
        (S.CAMPUS_PARKED_VAN_MODEL, S.CAMPUS_PARKED_VANS, "campus_parked_van"),
    )
    n = sum(len(items) for _, items, _ in groups)
    lines = [
        f"    <!-- ===== 校园地标（P2/P3：体育场/湖滨/广场/停车区，共 {n} 个；均带简化碰撞）===== -->",
    ]
    for model, items, prefix in groups:
        for i, (x, y, yaw_deg) in enumerate(items):
            yaw = math.radians(yaw_deg)
            lines.append(f"""    <include>
      <uri>model://{model}</uri>
      <name>{prefix}_{i:02d}</name>
      <pose>{x:.3f} {y:.3f} 0 0 0 {yaw:.4f}</pose>
    </include>""")
    return "\n".join(lines)


def build_block(block_id=None):
    cones_xml, bid, cfg = cone_block(block_id)
    xml = "\n".join([
        BEGIN,
        shelf_block(),
        cargo_block(),
        board_block(),
        cones_xml,
        road_visual_block(),
        campus_furniture_block(),
        campus_landmarks_block(),
        campus_scene_block(),
        pedestrian_block(),
        END,
    ])
    return xml, bid, cfg


def patch_world(path, block):
    """把道具区写进一个世界文件，返回动作名。"""
    with open(path, encoding="utf-8") as f:
        src = f.read()

    # 无论标记块是否还在，先剥离任何散落在标记块外的旧内联行人模型
    ped_re = re.compile(r'[ \t]*<model\s+name=[\'"]pedestrian_\d+[\'"]>.*?</model>\n?', re.S)
    pat = re.compile(r'[ \t]*' + re.escape(BEGIN.strip()) + r".*?" + re.escape(END.strip()), re.S)

    if pat.search(src):
        # 只清理标记块外部残留的行人，再整块替换标记区
        parts = pat.split(src, maxsplit=1)
        cleaned = ped_re.sub('', parts[0]) + block + ped_re.sub('', parts[1])
        with open(path, "w", encoding="utf-8") as f:
            f.write(cleaned)
        return "replaced(marker)"

    # 无标记块（gz-sim 另存过的 map.sdf 会丢注释）→ 先剔除旧道具 include 与行人 model，再插入
    inc = re.compile(r'[ \t]*<include>\s*<uri>[^<]*</uri>.*?</include>\n?', re.S)
    removed = 0

    def drop(m):
        nonlocal removed
        if PROPS_URI_RE.search(m.group(0)):
            removed += 1
            return ''
        return m.group(0)

    src = inc.sub(drop, src)
    src, ped_removed = ped_re.subn('', src)
    removed += ped_removed

    # 插到 </world> 之前（light 等世界级元素之后，保持原有顺序）
    idx = src.rfind("</world>")
    if idx < 0:
        raise SystemExit(f"{path} 里没找到 </world>")
    src = src[:idx] + block + "\n" + src[idx:]

    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    return f"rebuilt(-{removed})"


def main():
    parser = argparse.ArgumentParser(description="生成并写入考核道具到世界文件")
    choices = list(S.BLOCK_CANDIDATES.keys()) + ["random"]
    parser.add_argument(
        "--block", default=S.DEFAULT_BLOCK_ID, choices=choices,
        help=f"任务 7 封锁路段（默认 {S.DEFAULT_BLOCK_ID}；random 表示随机抽取）",
    )
    parser.add_argument("--seed", type=int, default=None, help="random 模式下的随机种子")
    parser.add_argument(
        "--write-inventory", action="store_true",
        help="显式生成 docs/货位清单.md（供裁判出题使用，默认不生成以免误发给选手）",
    )
    args = parser.parse_args()

    if args.block == "random":
        rng = random.Random(args.seed)
        chosen = rng.choice(list(S.BLOCK_CANDIDATES.keys()))
    else:
        chosen = args.block

    block, bid, cfg = build_block(chosen)
    for path in WORLDS:
        if not os.path.exists(path):
            print(f"[import_props] 跳过（不存在）: {path}")
            continue
        action = patch_world(path, block)
        print(f"[import_props] {action}: {os.path.relpath(path, PKG)}")

    lay = layout()
    per_shelf = len(lay) // len(S.SHELF_SLOTS)
    print(f"  双层开放式方货架 {len(S.SHELF_SLOTS)} 个"
          f"（{S.SHELF_L}×{S.SHELF_W}，四面全空，二层 {S.SHELF_TIER2_Z} m）")
    print(f"  货物 {len(lay)} 件（{len(S.CARGO_TYPES)} 类 × {len(S.CARGO_COLORS)} 色，"
          f"{len(S.SHELF_SLOTS)} 货架 × {per_shelf} 件 = 2 层 × {S.CARGO_PER_TIER} 件）")
    print(f"  信息牌 1 个  ({S.BOARD_POS[0]:.2f}, {S.BOARD_POS[1]:.2f}), "
          f"panel_z={S.BOARD_PANEL_Z:.2f} m")
    print(f"  锥桶 {cfg['cone_count']} 个  任务 7 随机封路={bid} {cfg['center']} ({cfg['desc']})")
    print(f"  动态行人 {len(S.PEDESTRIANS)} 个  TrajectoryFollower 往返巡逻")
    print(f"  行进视觉目标 {len(S.ROAD_HAZARDS)} 个低矮路面目标 + {len(S.ROAD_SIGNS)} 个路口标志牌")
    print(f"  校园环境家具 {len(S.CAMPUS_TREES)} 棵树 + {len(S.CAMPUS_SHRUBS)} 灌木 + "
          f"{len(S.CAMPUS_BENCHES)} 长椅 + {len(S.CAMPUS_TRASH_BINS)} 垃圾桶 + "
           f"{len(S.CAMPUS_STREET_LAMPS)} 路灯 + {len(S.CAMPUS_POTTED_PLANTS)} 盆栽 + "
           f"{len(S.CAMPUS_WAREHOUSE_PROPS)} 仓库家具（均带简化碰撞）")
    print("  校园视觉增强 1 个模型（立面/门窗标识/远景树线，纯视觉无碰撞）")
    print(f"  校园地标 {len(S.CAMPUS_SOCCER_GOALS)} 球门 + {len(S.CAMPUS_BLEACHERS)} 看台 + "
          f"{len(S.CAMPUS_STADIUM_LIGHTS)} 高杆灯 + {len(S.CAMPUS_LAKE_GAZEBOS)} 湖滨亭 + "
          f"{len(S.CAMPUS_PICNIC_TABLES)} 野餐桌 + {len(S.CAMPUS_BIKE_RACKS)} 自行车架 + "
          f"{len(S.CAMPUS_PLANTER_BOXES)} 花箱（均带简化碰撞）")
    print(f"  湖岸与停车细节 {len(S.CAMPUS_SHORE_ROCKS)} 礁石 + {len(S.CAMPUS_SHORE_REEDS)} 芦苇 + "
          f"{len(S.CAMPUS_WATER_LILIES)} 睡莲 + {len(S.CAMPUS_PARKED_CARS)} 小型车 + "
          f"{len(S.CAMPUS_PARKED_VANS)} 厢式车（均带简化碰撞）")
    print(f"  旧 cargo_box_* 5 个模型保留在 worlds/ 但不再 include")

    if args.write_inventory:
        # 货位清单（8 类 × 5 色 = 40 组合 > 28 层位，仅供裁判出题时显式生成）
        inv = os.path.abspath(os.path.join(PKG, "..", "..", "..", "docs", "货位清单.md"))
        os.makedirs(os.path.dirname(inv), exist_ok=True)
        n_present, n_total = write_inventory(inv)
        print(f"  货位清单: {n_present}/{n_total} 个 (类别, 颜色) 组合到场")
        print(f"    -> {os.path.relpath(inv, PKG)}")
    else:
        print("  货位清单: 未生成（如需裁判出题用清单，请加 --write-inventory）")


def write_inventory(path):
    """把货位清单写成 Markdown（出题与人工判分用）。

    8 类 × 5 色 = 40 个组合，但场上只有 28 个层位，放不下全部。
    出题必须从这份清单里挑，否则会抽到场外不存在的组合。
    """
    lay = layout()
    pos = {}
    for si, tier, _ci, tname, cname, x, y, _z in lay:
        pos.setdefault((tname, cname), []).append((si, tier, x, y))
    for k in pos:
        pos[k].sort()

    cn_type = {
        "oil_drum": "油桶", "tool_case": "工具箱", "crate_tote": "周转箱",
        "bottle_pack": "瓶组", "jerry_can": "方油壶", "helmet": "安全帽",
        "bucket": "水桶", "pipe_bundle": "管束",
    }
    cn_color = {
        "red": "红", "blue": "蓝", "orange": "橙", "teal": "青绿", "green": "绿",
    }
    layers = len(S.SHELF_SLOTS) * 2
    total = len(S.CARGO_TYPES) * len(S.CARGO_COLORS)
    L = []
    L.append("# 货位清单（由 `props/import_props.py` 自动生成，勿手改）\n")
    L.append(f"货物 **{len(S.CARGO_TYPES)} 类 × {len(S.CARGO_COLORS)} 色 = {total} 个组合**，"
             f"但场上只有 **{len(S.SHELF_SLOTS)} 货架 × 2 层 = {layers} 个层位**，"
             f"放不下全部组合。\n")
    L.append(f"**实际到场 {len(pos)} / {total} 个组合。出题请从本表挑，"
             f"否则会抽到场上不存在的组合。**\n")
    L.append("摆放规则：① 一个货架只放同一类物品；② 同一层 4 件完全相同（同类别同颜色）。\n")
    L.append("| 类别 | 颜色 | 在场 | 货架 | 层 | 世界坐标 (x, y) |")
    L.append("|:---|:---|:---:|:---:|:---:|:---|")
    for tname, *_ in S.CARGO_TYPES:
        for cname in S.CARGO_COLORS:
            spots = pos.get((tname, cname), [])
            if spots:
                si, tier, x, y = spots[0]
                ok = "✅"
                shelf, layer, xy = f"{si:02d}", str(tier), f"({x:.2f}, {y:.2f})"
            else:
                ok = "❌"
                shelf = layer = xy = "—"
            L.append(f"| {cn_type.get(tname, tname)} `{tname}` | "
                     f"{cn_color.get(cname, cname)} `{cname}` | {ok} | "
                     f"{shelf} | {layer} | {xy} |")
    L.append("")
    L.append("> 若要让 40 个组合全部到场，需把 `spec.py` 的 `SHELF_SLOTS` 扩到 20 个位置")
    L.append("> （场地放得下，但会进一步压低本机软件渲染频率），属可选升级。")
    L.append("")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    return len(pos), total


if __name__ == "__main__":
    main()
