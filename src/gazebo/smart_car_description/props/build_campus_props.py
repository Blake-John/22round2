#!/usr/bin/env python3
"""生成校园环境家具模型（P0：树/灌木/长椅/垃圾桶/路灯/盆栽/打包台/凳子/托盘）。

尺寸、位置与颜色唯一来源：props/spec.py 第 8 节。视觉网格由
tools/blender/build_campus_meshes.py 用 Blender 无头生成（OBJ 按材质拆分，
一个材质一个 OBJ）；本脚本只写 SDF 1.9（Jazzy / gz-sim）或 SDF 1.7
（Humble / Gazebo Classic），并附加简化碰撞体与统一材质色。

用法：
    blender -b --factory-startup -P tools/blender/build_campus_meshes.py
    blender -b --factory-startup -P tools/blender/build_campus_landmarks_meshes.py
    python3 props/build_campus_props.py
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import spec as S  # noqa: E402

PKG = os.path.dirname(HERE)
WORLDS = os.path.join(PKG, "worlds")
SDF_VERSION = "1.9" if "jazzy" in os.path.basename(PKG) else "1.7"


def rgba(name):
    c = S.CAMPUS_COLORS[name]
    return f"{c[0]:.3f} {c[1]:.3f} {c[2]:.3f} 1"


def pose3(x, y, z):
    return f"{x:.4f} {y:.4f} {z:.4f} 0 0 0"


def box_geom(sx, sy, sz):
    return f"<box><size>{sx:.4f} {sy:.4f} {sz:.4f}</size></box>"


def cyl_geom(radius, length):
    return f"<cylinder><radius>{radius:.4f}</radius><length>{length:.4f}</length></cylinder>"


def visual_mesh(model, name, obj_file, color, specular=0.05):
    return f"""        <visual name="{name}">
          <pose>0 0 0 0 0 0</pose>
          <geometry>
            <mesh><uri>model://{model}/meshes/{obj_file}</uri></mesh>
          </geometry>
          <cast_shadows>false</cast_shadows>
          <material>
            <ambient>{rgba(color)}</ambient>
            <diffuse>{rgba(color)}</diffuse>
            <specular>{specular:.2f} {specular:.2f} {specular:.2f} 1</specular>
          </material>
        </visual>"""


def collision(name, geom, pose):
    return f"""        <collision name="{name}">
          <pose>{pose}</pose>
          <geometry>{geom}</geometry>
          <max_contacts>10</max_contacts>
        </collision>"""


def model_defs():
    tree_h = S.CAMPUS_TREE_TRUNK_COLLISION_HEIGHT
    tree_r = S.CAMPUS_TREE_TRUNK_COLLISION_RADIUS
    bench_L, _, _ = S.CAMPUS_BENCH_SIZE
    bin_r = S.CAMPUS_TRASH_BIN_RADIUS
    bin_h = S.CAMPUS_TRASH_BIN_HEIGHT
    lamp_h = S.CAMPUS_STREET_LAMP_HEIGHT
    lamp_r = S.CAMPUS_STREET_LAMP_COLLISION_RADIUS
    pot_x, pot_y, _ = S.CAMPUS_POTTED_PLANT_SIZE
    table_L, table_D, table_H = S.CAMPUS_PACKING_TABLE_SIZE
    stool_r = S.CAMPUS_STOOL_RADIUS
    stool_h = S.CAMPUS_STOOL_HEIGHT
    pallet_L, pallet_D, _ = S.CAMPUS_PALLET_SIZE
    goal_w = S.CAMPUS_SOCCER_GOAL_WIDTH / 2.0
    goal_d = S.CAMPUS_SOCCER_GOAL_DEPTH
    goal_h = S.CAMPUS_SOCCER_GOAL_HEIGHT
    bl_L, bl_D, bl_H = S.CAMPUS_BLEACHER_SIZE
    light_r = S.CAMPUS_STADIUM_LIGHT_COLLISION_RADIUS
    light_h = S.CAMPUS_STADIUM_LIGHT_COLLISION_HEIGHT
    gaz_r = S.CAMPUS_LAKE_GAZEBO_RADIUS
    gaz_ch = 0.95
    pic_L, pic_D, pic_H = S.CAMPUS_PICNIC_TABLE_SIZE
    rack_L, rack_D, rack_H = S.CAMPUS_BIKE_RACK_SIZE
    plant_L, plant_D, _ = S.CAMPUS_PLANTER_SIZE
    plant_ch = S.CAMPUS_PLANTER_COLLISION_HEIGHT
    rock_r = S.CAMPUS_SHORE_ROCK_COLLISION_RADIUS
    rock_h = S.CAMPUS_SHORE_ROCK_COLLISION_HEIGHT
    reeds_r = S.CAMPUS_SHORE_REEDS_COLLISION_RADIUS
    reeds_h = S.CAMPUS_SHORE_REEDS_COLLISION_HEIGHT
    lily_r = S.CAMPUS_WATER_LILY_RADIUS
    lily_h = S.CAMPUS_WATER_LILY_COLLISION_HEIGHT
    car_L, car_D, car_H = S.CAMPUS_PARKED_CAR_SIZE
    van_L, van_D, van_H = S.CAMPUS_PARKED_VAN_SIZE
    return {
        "campus_tree_round": {
            "comment": "圆冠行道树（Blender 网格：弯曲树干/枝杈/分面树冠；树干碰撞）",
            "collisions": [
                ("trunk_collision", cyl_geom(tree_r, tree_h), pose3(0, 0, tree_h / 2)),
            ],
            "visuals": [
                ("trunk", "trunk.obj", "trunk", 0.06),
                ("canopy_low", "leaf_mid.obj", "leaf_mid", 0.03),
                ("canopy_high", "leaf_light.obj", "leaf_light", 0.04),
            ],
        },
        "campus_tree_tall": {
            "comment": "高冠景观树（Blender 网格：细高树干/枝杈/分层树冠；树干碰撞）",
            "collisions": [
                ("trunk_collision", cyl_geom(tree_r, tree_h), pose3(0, 0, tree_h / 2)),
            ],
            "visuals": [
                ("trunk", "trunk.obj", "trunk", 0.06),
                ("canopy_low", "leaf_dark.obj", "leaf_dark", 0.03),
                ("canopy_high", "leaf_mid.obj", "leaf_mid", 0.04),
            ],
        },
        "campus_shrub": {
            "comment": "低矮灌木丛（Blender 网格：多球分面枝叶簇 + 圆柱碰撞）",
            "collisions": [
                ("shrub_collision", cyl_geom(S.CAMPUS_SHRUB_COLLISION_RADIUS,
                                             S.CAMPUS_SHRUB_COLLISION_HEIGHT),
                 pose3(0, 0, S.CAMPUS_SHRUB_COLLISION_HEIGHT / 2)),
            ],
            "visuals": [
                ("foliage_low", "leaf_mid.obj", "leaf_mid", 0.03),
                ("foliage_high", "leaf_light.obj", "leaf_light", 0.04),
            ],
        },
        "campus_bench": {
            "comment": "湖滨/球场长椅（Blender 网格：木板条 + 铸铁腿/扶手/靠背；整体简化碰撞；正面朝本地 -Y）",
            "collisions": [
                ("bench_collision", box_geom(bench_L, 0.30, 0.48), pose3(0, 0.01, 0.24)),
            ],
            "visuals": [
                ("wood", "wood.obj", "wood", 0.10),
                ("frame", "metal.obj", "metal", 0.18),
            ],
        },
        "campus_trash_bin": {
            "comment": "户外垃圾桶（Blender 网格：带竖肋桶身/箍带/顶盖；桶身圆柱碰撞）",
            "collisions": [
                ("bin_collision", cyl_geom(bin_r + 0.01, bin_h), pose3(0, 0, bin_h / 2)),
            ],
            "visuals": [
                ("body", "bin.obj", "bin", 0.12),
                ("trim", "bin_lid.obj", "bin_lid", 0.18),
            ],
        },
        "campus_street_lamp": {
            "comment": "步道路灯（Blender 网格：铸铁底座/灯杆/弧形灯臂/六角灯笼；灯杆碰撞）",
            "collisions": [
                ("pole_collision", cyl_geom(lamp_r, lamp_h), pose3(0, 0, lamp_h / 2)),
            ],
            "visuals": [
                ("metal", "metal.obj", "metal", 0.20),
                ("glow", "lamp_glow.obj", "lamp_glow", 0.25),
            ],
        },
        "campus_potted_plant": {
            "comment": "门头盆栽（Blender 网格：陶盆/盆土/枝茎/分面叶片；花盆方盒碰撞）",
            "collisions": [
                ("pot_collision", box_geom(pot_x, pot_y, 0.22), pose3(0, 0, 0.11)),
            ],
            "visuals": [
                ("pot", "pot.obj", "pot", 0.06),
                ("soil", "soil.obj", "soil", 0.02),
                ("leaves_mid", "leaf_mid.obj", "leaf_mid", 0.04),
                ("leaves_light", "leaf_light.obj", "leaf_light", 0.04),
            ],
        },
        "campus_packing_table": {
            "comment": "仓库打包台（Blender 网格：木板台面/钢腿/下层搁板/纸箱/胶带/标签；整体简化碰撞）",
            "collisions": [
                ("table_collision", box_geom(table_L, table_D, table_H),
                 pose3(0, 0, table_H / 2)),
            ],
            "visuals": [
                ("wood", "table_top.obj", "table_top", 0.08),
                ("frame", "metal.obj", "metal", 0.18),
                ("cartons", "cardboard.obj", "cardboard", 0.03),
                ("tape", "tape.obj", "tape", 0.04),
                ("labels", "paper.obj", "paper", 0.02),
            ],
        },
        "campus_stool": {
            "comment": "仓库工作凳（Blender 网格：木质圆凳面/外撇钢腿/脚垫/环形踏杆；圆柱碰撞）",
            "collisions": [
                ("stool_collision", cyl_geom(stool_r, stool_h), pose3(0, 0, stool_h / 2)),
            ],
            "visuals": [
                ("seat", "wood.obj", "wood", 0.10),
                ("frame", "metal.obj", "metal", 0.18),
            ],
        },
        "campus_pallet_stack": {
            "comment": "仓库托盘 + 纸箱堆（Blender 网格：托盘板条/双纸箱/胶带/标签；整体简化碰撞）",
            "collisions": [
                ("stack_collision", box_geom(pallet_L, pallet_D, 0.435),
                 pose3(0, 0, 0.2175)),
            ],
            "visuals": [
                ("pallet", "pallet_wood.obj", "pallet_wood", 0.05),
                ("cartons", "cardboard.obj", "cardboard", 0.03),
                ("tape", "tape.obj", "tape", 0.04),
                ("labels", "paper.obj", "paper", 0.02),
            ],
        },
        "campus_soccer_goal": {
            "comment": "足球门（Blender 网格：白色前框/后框/侧斜梁 + 简化网线；前立柱/横梁/三面网碰撞，开口可进）",
            "collisions": [
                ("post_l_collision", cyl_geom(0.032, goal_h),
                 pose3(0, -goal_w, goal_h / 2)),
                ("post_r_collision", cyl_geom(0.032, goal_h),
                 pose3(0, goal_w, goal_h / 2)),
                ("crossbar_collision", cyl_geom(0.030, 2 * goal_w),
                 f"0 0 {goal_h:.4f} 1.5708 0 0"),
                ("back_net_collision", box_geom(0.04, 2 * goal_w, 0.56),
                 pose3(-goal_d, 0, 0.30)),
                ("side_net_l_collision", box_geom(goal_d, 0.03, 0.56),
                 pose3(-goal_d / 2, -goal_w, 0.30)),
                ("side_net_r_collision", box_geom(goal_d, 0.03, 0.56),
                 pose3(-goal_d / 2, goal_w, 0.30)),
            ],
            "visuals": [
                ("frame", "goal_white.obj", "goal_white", 0.08),
                ("net", "goal_net.obj", "goal_net", 0.02),
            ],
        },
        "campus_bleacher": {
            "comment": "三排运动场看台（Blender 网格：木板座面/踏步立面 + 钢架/斜撑/后栏杆；整体包围盒碰撞）",
            "collisions": [
                ("bleacher_collision", box_geom(bl_L, bl_D, bl_H),
                 pose3(0, 0, bl_H / 2)),
            ],
            "visuals": [
                ("seats", "wood.obj", "wood", 0.04),
                ("frame", "metal.obj", "metal", 0.08),
            ],
        },
        "campus_stadium_light": {
            "comment": "体育场高杆泛光灯（Blender 网格：混凝土基础/变径钢杆/横担/四灯头+发光面；底座圆柱碰撞）",
            "collisions": [
                ("base_collision", cyl_geom(light_r, light_h),
                 pose3(0, 0, light_h / 2)),
            ],
            "visuals": [
                ("metal", "metal.obj", "metal", 0.08),
                ("glow", "lamp_glow.obj", "lamp_glow", 0.03),
                ("footing", "scene_concrete.obj", "scene_concrete", 0.02),
            ],
        },
        "campus_lake_gazebo": {
            "comment": "湖滨八角木亭（Blender 网格：台基/踏步/八柱/七面栏杆/攒尖屋顶木肋宝顶；圆柱碰撞）",
            "collisions": [
                ("gazebo_collision", cyl_geom(gaz_r, gaz_ch),
                 pose3(0, 0, gaz_ch / 2)),
            ],
            "visuals": [
                ("timber", "wood.obj", "wood", 0.04),
                ("roof", "wood_dark.obj", "wood_dark", 0.05),
            ],
        },
        "campus_picnic_table": {
            "comment": "湖滨野餐桌（Blender 网格：三块桌面木板/双长凳/A 字腿/螺栓；整体包围盒碰撞）",
            "collisions": [
                ("table_collision", box_geom(pic_L, pic_D, pic_H),
                 pose3(0, 0, pic_H / 2)),
            ],
            "visuals": [
                ("wood", "wood.obj", "wood", 0.04),
                ("bolts", "metal.obj", "metal", 0.08),
            ],
        },
        "campus_bike_rack": {
            "comment": "广场自行车架（Blender 网格：双底梁 + 4 个倒 U 环 + 钢底板；整体包围盒碰撞）",
            "collisions": [
                ("rack_collision", box_geom(rack_L, rack_D, rack_H),
                 pose3(0, 0, rack_H / 2)),
            ],
            "visuals": [
                ("loops", "metal_light.obj", "metal_light", 0.10),
                ("plates", "metal.obj", "metal", 0.08),
            ],
        },
        "campus_planter_box": {
            "comment": "广场石质花箱（Blender 网格：石箱/压顶/深色基座/种植土/分面叶丛 + 黄花；箱体碰撞）",
            "collisions": [
                ("planter_collision", box_geom(plant_L, plant_D, plant_ch),
                 pose3(0, 0, plant_ch / 2)),
            ],
            "visuals": [
                ("stone", "stone.obj", "stone", 0.04),
                ("plinth", "stone_dark.obj", "stone_dark", 0.04),
                ("soil", "soil.obj", "soil", 0.01),
                ("leaves", "leaf_mid.obj", "leaf_mid", 0.03),
                ("leaves_light", "leaf_light.obj", "leaf_light", 0.04),
                ("flowers", "flower_yellow.obj", "flower_yellow", 0.04),
            ],
        },
        "campus_shore_rock": {
            "comment": "湖岸礁石（Blender 网格：3 块分面漂石 + 2 枚卵石；圆柱碰撞）",
            "collisions": [
                ("rock_collision", cyl_geom(rock_r, rock_h),
                 pose3(0, 0, rock_h / 2)),
            ],
            "visuals": [
                ("stone", "stone.obj", "stone", 0.04),
                ("stone_dark", "stone_dark.obj", "stone_dark", 0.04),
            ],
        },
        "campus_shore_reeds": {
            "comment": "湖岸芦苇丛（Blender 网格：16 根弯曲细叶 + 3 支香蒲穗；小圆柱碰撞）",
            "collisions": [
                ("reeds_collision", cyl_geom(reeds_r, reeds_h),
                 pose3(0, 0, reeds_h / 2)),
            ],
            "visuals": [
                ("reeds", "reed.obj", "reed", 0.03),
                ("cattails", "wood_dark.obj", "wood_dark", 0.02),
            ],
        },
        "campus_water_lily": {
            "comment": "水面睡莲（Blender 网格：5 片浮叶 + 2 朵粉莲/黄花心；薄圆柱碰撞）",
            "collisions": [
                ("lily_collision", cyl_geom(lily_r, lily_h),
                 pose3(0, 0, lily_h / 2)),
            ],
            "visuals": [
                ("pads", "leaf_mid.obj", "leaf_mid", 0.03),
                ("petals", "flower_pink.obj", "flower_pink", 0.04),
                ("centers", "flower_yellow.obj", "flower_yellow", 0.04),
            ],
        },
        "campus_parked_car": {
            "comment": "停放的小型两厢车（Blender 网格：车身/座舱/车窗/灯组/保险杠/轮毂；整车包围盒碰撞）",
            "collisions": [
                ("car_collision", box_geom(car_L, car_D, car_H),
                 pose3(0, 0, car_H / 2)),
            ],
            "visuals": [
                ("paint", "car_teal.obj", "car_teal", 0.08),
                ("glass", "car_glass.obj", "car_glass", 0.08),
                ("tires", "tire.obj", "tire", 0.02),
                ("trim", "metal.obj", "metal", 0.08),
                ("headlights", "lamp_glow.obj", "lamp_glow", 0.03),
                ("taillights", "taillight.obj", "taillight", 0.04),
            ],
        },
        "campus_parked_van": {
            "comment": "停放的厢式配送车（Blender 网格：米白车身/青色腰线/车窗/灯组/保险杠/车轮；整车包围盒碰撞）",
            "collisions": [
                ("van_collision", box_geom(van_L, van_D, van_H),
                 pose3(0, 0, van_H / 2)),
            ],
            "visuals": [
                ("paint", "car_cream.obj", "car_cream", 0.08),
                ("stripe", "car_teal.obj", "car_teal", 0.08),
                ("glass", "car_glass.obj", "car_glass", 0.08),
                ("tires", "tire.obj", "tire", 0.02),
                ("trim", "metal.obj", "metal", 0.08),
                ("headlights", "lamp_glow.obj", "lamp_glow", 0.03),
                ("taillights", "taillight.obj", "taillight", 0.04),
            ],
        },
    }


def write_model(name, spec):
    comment = spec["comment"]
    colls = [collision(*c) for c in spec["collisions"]]
    visits = []
    for vname, obj_file, color, specular in spec["visuals"]:
        path = os.path.join(WORLDS, name, "meshes", obj_file)
        if not os.path.isfile(path):
            raise FileNotFoundError(
                f"missing mesh {path}; run: "
                "blender -b --factory-startup -P tools/blender/build_campus_meshes.py && "
                "blender -b --factory-startup -P tools/blender/build_campus_landmarks_meshes.py"
            )
        visits.append(visual_mesh(name, vname, obj_file, color, specular))
    mdir = os.path.join(WORLDS, name)
    os.makedirs(mdir, exist_ok=True)
    sdf = f"""<?xml version="1.0"?>
<sdf version="{SDF_VERSION}">
  <!-- {comment} -->
  <model name="{name}">
    <static>true</static>
    <link name="link">
{chr(10).join(colls)}
{chr(10).join(visits)}
    </link>
  </model>
</sdf>
"""
    with open(os.path.join(mdir, "model.sdf"), "w", encoding="utf-8") as f:
        f.write(sdf)
    cfg = f"""<?xml version="1.0"?>
<model>
  <name>{name}</name>
  <version>1.0</version>
  <sdf version="{SDF_VERSION}">model.sdf</sdf>
  <description>{comment}</description>
</model>
"""
    with open(os.path.join(mdir, "model.config"), "w", encoding="utf-8") as f:
        f.write(cfg)
    print(f"[build_campus_props] {name}: {len(colls)} collisions, {len(visits)} OBJ visuals")


def main():
    defs = model_defs()
    for name, spec in defs.items():
        write_model(name, spec)
    print(f"[build_campus_props] SDF {SDF_VERSION} -> {WORLDS}")


if __name__ == "__main__":
    main()
