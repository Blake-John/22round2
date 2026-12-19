# smart_car_description（Humble / Gazebo Classic 11 版）

ROS 2 Humble + Gazebo Classic 11 的智能小车描述包，**原包**（`src/gazebo/`）。
2026-11-12 按用户要求「仅移植、不用跑」，把 Jazzy 侧已完善的考核道具/契约/文档
**移植到本包并做 Classic 11 兼容适配**。

> 与 [`smart_car_description_jazzy`](../../jazzy/smart_car_description_jazzy/README.md)
> 并行共存：同一套道具、坐标、分值、答案键；差别只在仿真器适配与判分方式。
> 两包话题同名，**勿同时运行**。

---

## 1. 移植范围（本次完成）

| 类别 | 内容 | 来源 |
|:---|:---|:---|
| 道具模型 | 55 个目录：`shelf_2tier` ×1、`info_board` ×1（已降矮至 `z=0.60 m`）、`traffic_cone` ×1、8×5 货物 40 个、废弃 `cargo_box_*` ×5、**路面低矮目标 3 类 + 路口交通标志牌 4 个** | Jazzy，已转 SDF 1.7 + OGRE1 |
| 冻结契约 | `props/spec.py`（尺寸/坐标/摆放规则/路况目标/行人路线唯一来源） | Jazzy `props/` |
| 导入脚本 | `props/import_props.py`（只写 `map.world`，支持 `--block random`）、`props/make_board_texture.py`、`props/make_road_textures.py` | Jazzy，已适配 |
| 动态行人 | **10 个动态行人（`pedestrian_00..09`，高 `0.50 m`）**：由 `scripts/pedestrian_patrol.py` 通过 `libgazebo_ros_state.so` (`/set_entity_state`) 驱动闭环巡逻 | Classic 11 专有适配 |
| IMU | `imu_link`（base_link 上方 z=0.06）与传感器噪声参数；Classic 由 `libgazebo_ros_imu_sensor.so` 发布 `/imu/data`（100 Hz，frame_id=`imu_link`） | 与 Jazzy 对齐 |
| 建模脚本 | `tools/blender/build_cargo.py`、`export_sdf.py`（路径去硬编码、输出 SDF 1.7） | Jazzy，已适配 |
| 地图布局 | `worlds/map.world`（柔和太阳光照 + 14 货架 + 112 货物 + 信息牌 + 7 锥桶随机封路 + 4 低矮目标 + 4 交通标志牌 + 10 行人） | `import_props.py` 生成 |
| 地面贴图 | `campus_map_v2.png`（黄色引导线 + 14 灰块位）覆盖 `campus_map.png` | Jazzy |
| 赛题文档 | `docs/正式赛题.md`、`docs/选手接口说明.md` | 工作区同步 |
| 构建/启动 | `CMakeLists.txt` 安装 `scripts/pedestrian_patrol.py`、`package.xml` 补 `rclpy/gazebo_msgs`、launch 含 `gui` 与默认出生点 `(-6,-13)` | 本包 |

---

## 2. Gazebo Classic 11 适配（关键，别漏）

Jazzy 侧模型是 gz-sim 8 的 SDF 1.9 + ogre2 PBR，**Classic 11 不认**。移植时逐项处理：

| 差异 | Jazzy（gz-sim 8） | 本包（Classic 11） |
|:---|:---|:---|
| SDF 版本 | 48 个模型 `version="1.9"` | **全部降为 `1.7`**（`my_ground_plane` 原为 1.6 保持） |
| PBR 材质 | `<pbr><metal><albedo_map>`（信息牌/锥桶/地面） | **移除全部 `<pbr>` 块**；仅保留 ambient/diffuse |
| 牌面与路牌贴图 | `albedo_map` 直引 PNG | 改用 OGRE `.material` script：`InfoBoard/Face`（`info_board.material`）与 `RoadSign/{Slow,Ped,Dock,Keep}`（`road_sign_*.material` + 独立贴图名 `road_sign_*.png`） |
| 动态行人驱动 | `TrajectoryFollower` 系统插件 | Classic 11 下用 `<plugin name="gazebo_ros_state" filename="libgazebo_ros_state.so"/>` + `scripts/pedestrian_patrol.py` 调用 `/set_entity_state` |
| 地面材质 | PBR `albedo_map: campus_map_v2.png` | `my_ground_plane.material` script 引用 `campus_map.png`（内容已换成 v2） |
| 传感器插件 | `<sensor type="gpu_lidar">` + `ros_gz_bridge`；IMU 为 gz-sim 内置 sensor + bridge | URDF 保持 Classic 原生 `libgazebo_ros_ray_sensor.so` / `libgazebo_ros_camera.so`；新增 `libgazebo_ros_imu_sensor.so`，IMU 参数与 Jazzy 对齐 |
| 控制参数 | Jazzy 新参数名 | `config/ackermann_controllers.yaml` 保持 Humble 参数格式，并显式补齐与 Jazzy 一致的里程计协方差 |
| 世界文件 | `map.sdf`(1.10) 生效 + `map.world` 同步 | **只有 `map.world`(1.7)**，`import_props.py` 也只写它 |

> **坐标系已核对一致**：Humble `map.world` 的 `<state>` 只覆盖 `my_ground_plane`/
> `sc_world`，其 link pose 是世界坐标；`SHELF_SLOTS` 与 `wall_geometry.json`
> 的 109 段障碍同量级（x≈-25..23, y≈-15..16）。新道具 include 的 pose 是独立
> 世界坐标，不受 `<state>` 的整体平移 `(-1.4033, 0.378958)` 影响。

---

## 3. 明确不移植的部分

本包提供道具/契约/文档与核心传感器：**判分节点不移植**，IMU 已按 Jazzy 对齐，ray/camera 沿用 Classic 原生插件：

| 不移植项 | 原因 |
|:---|:---|
| 判分模块 | 本分支仅包含基础仿真环境与赛题；比赛时由评测端统一接入与评分 |

**因此本分支不含自动判分与答案键**：请参赛同学按 [`docs/正式赛题.md`](docs/正式赛题.md) 与 [`docs/选手接口说明.md`](docs/选手接口说明.md) 完成开发与接口联调。
> 注：已通过 `ros:humble-ros-base-jammy` Docker 容器完成 `colcon build --packages-select smart_car_description`、`spawn_car.launch.py gui:=false` 无头运行（含 `/scan`、`/camera/image_raw`、`pedestrian_patrol.py` 行人移动与 `TwistStamped` 驱车）、以及 OGRE 贴图与 SDF 1.7 解析验证；新增 IMU 传感器目前仅完成静态检查（未启动仿真复测）。带 GUI 窗口（`gui:=true`）需在带 X11/GPU 的桌面环境运行。

---

## 4. 目录

```
smart_car_description/
├── config/                 # ackermann_controllers.yaml（Humble 格式 + 显式里程计协方差）、sc.rviz
├── launch/spawn_car.launch.py   # 默认出生点 (-6,-13)
├── urdf/smart_car.urdf.xacro    # Classic 原生 ray/camera 插件 + IMU 传感器与插件
├── worlds/
│   ├── map.world           # SDF 1.7，已注入 141–142 个道具 include（默认 north_road 为 142；lake_east 为 141）
│   ├── my_ground_plane/    # campus_map.png = v2 贴图；ogre1 .material script
│   ├── smart_car/          # 原有车体模型
│   ├── shelf_2tier/ info_board/ traffic_cone/
│   ├── cargo_<type>_<color>/  # 8 类 × 5 色 = 40 个
│   └── cargo_box_*/        # 5 个废弃纯色方块（保留但不引用）
├── props/
│   ├── spec.py             # 冻结合同（唯一尺寸/坐标来源）
│   ├── import_props.py     # 只写 map.world
│   └── make_board_texture.py
├── tools/blender/          # build_cargo.py / export_sdf.py（输出 SDF 1.7）
├── docs/                   # 正式赛题 / 选手接口说明
├── CMakeLists.txt / package.xml / README.md
```

---

## 5. 构建与运行（目标机需有 Humble + Classic）

> ✅ 已通过 `ros:humble-ros-base-jammy` Docker 容器实测完成 `colcon build` 与 `spawn_car.launch.py gui:=false` 无头仿真运行。以下命令供目标机使用。

```bash
source /opt/ros/humble/setup.bash
colcon build --packages-select smart_car_description --symlink-install
source install/setup.bash
ros2 launch smart_car_description spawn_car.launch.py
# 默认加载 worlds/map.world，出生点 (-6,-13)
```

重新生成道具布局（改 `spec.py` 后）：
```bash
python3 props/import_props.py            # 幂等，只替换 map.world 的 PROPS 块
python3 props/make_board_texture.py      # 换牌面文字后重生成贴图
```

---

## 6. 已知边界（与 Jazzy 版共通）

1. **碰撞几何只有 109 段墙**：不含货架/锥桶/货物，人工判碰撞需目视。
2. **里程计是相对帧**：`odom` 从原点起算，与 gz 世界坐标不重合。
3. **任务 7 随机封路**：当前 `props/spec.py` 与 `map.world` 已为候选道路 7 个锥桶
   （4 条候选道路抽 1 条完全封路），全程自主、禁止人工遥控接管；判分以正式赛题为准。
4. **任务 6 进楼送达**：当前赛题已定义 C 栋南门 `(16.45, 0.31)`、A 栋南门
   `(11.27, 10.87)` 两个 `0.90 m` 实体门洞及 B 栋内部送达点 `(18.0, 8.3)`；判据以正式赛题为准。
5. **组合覆盖 28/40**：8 类×5 色共 40 种组合，场上 28 个层位各占一个互不重复的组合，
   实际在场 28/40，比赛抽取目标仅从在场组合中选取。
6. **订单卡图片**：比赛现场统一发放订单卡文本与截图。
7. **评测方式**：比赛评测由现场统一组织复核。正式开考前须由裁判替换 `board_face.png` 与 `spec.py` 中的 `BOARD_TEXT` 示例值；`import_props.py` 默认不生成 `docs/货位清单.md`（裁判出题时显式加 `--write-inventory`），且需注意 `libgazebo_ros_state.so` 暴露的真值接口须在测评侧监控。

---

## 7. 校验记录

- SDF 版本统一为 1.7；`<pbr>` 块全部移除；信息牌与路牌采用 OGRE 1 script + 独立贴图
- `campus_map.png` 与 Jazzy `campus_map_v2.png` MD5 一致
- `import_props.py` 幂等注入 `map.world`（14 货架 + 112 货物 + 1 牌 + 7 锥桶 + 4 路面目标 + 4 路牌 + 10 行人）
- `map.world` 与各 `model.sdf` XML 解析正常（SDF 1.7），`pedestrian_patrol.py` 已接入 `/set_entity_state`
- 已在 `ros:humble-ros-base-jammy` Docker 容器完成 `colcon build` 与 `spawn_car.launch.py gui:=false` 无头全链路验证
