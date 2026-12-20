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
| 道具模型 | 67 个目录：`shelf_2tier` ×1、`my_ground_plane` ×1、`info_board` ×1（已降矮至 `z=0.60 m`）、`traffic_cone` ×1、8×5 货物 40 个、废弃 `cargo_box_*` ×5、**路面低矮目标 3 类 + 路口交通标志牌 4 个**、**校园环境家具 10 个模型**、**校园视觉增强场景 1 个** | Jazzy，已转 SDF 1.7 + OGRE1 |
| 冻结契约 | `props/spec.py`（尺寸/坐标/摆放规则/路况目标/行人路线唯一来源） | Jazzy `props/` |
| 导入脚本 | `props/import_props.py`（只写 `map.world`，支持 `--block random`）、`props/make_board_texture.py`、`props/make_road_textures.py` | Jazzy，已适配 |
| 动态行人 | **10 个 kinematic 行人（`pedestrian_00..09`，高 `0.50 m`）**：由 `scripts/pedestrian_patrol.py` 通过 `libgazebo_ros_state.so` (`/set_entity_state`) 驱动闭环巡逻 | Classic 11 专有适配 |
| IMU | `imu_link`（base_link 上方 z=0.06）与传感器噪声参数；Classic 由 `libgazebo_ros_imu_sensor.so` 发布 `/imu/data`（100 Hz，frame_id=`imu_link`） | 与 Jazzy 对齐 |
| 建模脚本 | `tools/blender/build_cargo.py`、`export_sdf.py`；`tools/blender/build_campus_meshes.py`（Blender 无头生成校园家具 OBJ/MTL）；`props/build_campus_props.py`（生成校园家具 SDF 1.7）；`props/build_campus_scene.py`（地面细节贴图 v3 + 建筑立面/远景场景） | Jazzy，已适配 |
| 地图布局 | `worlds/map.world`（柔和太阳光照 + 14 货架 + 112 货物 + 信息牌 + 7 锥桶随机封路 + 4 低矮目标 + 4 交通标志牌 + 10 行人 + 53 树 + 16 灌木 + 6 长椅 + 3 垃圾桶 + 8 路灯 + 4 盆栽 + 4 仓库家具） | `import_props.py` 生成 |
| 地面贴图 | 底图 `campus_map.png`（v2，黄色引导线 + 14 灰块位）→ 生成生效 `campus_map_v3.png`（地面细节 + 家具软阴影） | Jazzy |
| 赛题文档 | `docs/正式赛题.md`、`docs/选手接口说明.md` | 工作区同步 |
| 构建/启动 | `CMakeLists.txt` 安装 `scripts/pedestrian_patrol.py`、`package.xml` 补 `rclpy/gazebo_msgs`、launch 含 `gui` 与默认出生点 `(-6,-13)` | 本包 |

---

### 校园环境家具（P0 真实感补充，全部带简化碰撞）

模型位于 `worlds/campus_*`。视觉网格由 `tools/blender/build_campus_meshes.py`
（Blender 4.0 无头）生成，按材质拆成 29 个 OBJ + 同名 MTL（真实低多边形结构与枝干/
板条/灯笼/叶片/托盘细节，不再用球体和方盒堆叠）；`props/build_campus_props.py`
按 `props/spec.py` 第 8 节尺寸与 `CAMPUS_COLORS` 生成 SDF 1.7（无 PBR）、简化碰撞，
并关闭视觉投影以控制 Classic 软件渲染开销：

| 类别 | 模型 | 数量 | 布置与碰撞 |
|:---|:---|:---:|:---|
| 3D 树 | `campus_tree_round` / `campus_tree_tall` | 53 | 弯曲树干/根部/枝杈 + 多簇分面树冠；树干圆柱碰撞 `r=0.08 m` |
| 灌木 | `campus_shrub` | 16 | 多球分面枝叶簇；圆柱碰撞 `r=0.14 m` |
| 长椅 | `campus_bench` | 6 | 5 条座板 + 3 条靠背板 + 铸铁腿/扶手/横撑；整体包围盒碰撞，正面朝本地 `-Y` |
| 垃圾桶 | `campus_trash_bin` | 3 | 竖肋桶身 + 箍带 + 深色顶盖/桶口；圆柱碰撞 `r=0.11 m` |
| 路灯 | `campus_street_lamp` | 8 | 铸铁底座/灯杆 + 弧形灯臂 + 六角灯笼（发光玻璃）；灯杆圆柱碰撞 `r=0.055 m` |
| 门头盆栽 | `campus_potted_plant` | 4 | 陶盆/盆土 + 枝茎 + 多片分面叶；花盆方盒碰撞，不占 0.90 m 门洞 |
| 仓库家具 | `campus_packing_table` / `campus_stool` / `campus_pallet_stack` | 4 | 木板台面/钢腿/下层搁板/纸箱/胶带/标签；木圆凳面/外撇钢腿/踏杆；托盘板条 + 双纸箱；仓库北墙内侧，避开货架与通道 |

---

### 校园视觉增强包（P1：建筑立面 / 地面 / 远景）

由 `props/build_campus_scene.py` 生成，模型目录 `worlds/campus_scene/`，在 `map.world`
中以 1 个 include 存在；纯视觉、无碰撞、全静态、关闭投影，不改变 109 段墙体碰撞与任务路径：

- **建筑立面**：基于 `sc_world` 104 段墙体生成两侧粉刷/工业混凝土墙面、深色墙裙、
  浅色压顶/腰线/壁柱；仓库外墙加蓝灰腰线和高窗；5 块中英标识牌（A/B/C/仓储/下层 B）
  与 152 扇窗共用 1 张 `campus_scene_atlas.png`（Classic 用 OGRE script，Jazzy 用 PBR albedo_map）
- **地面细节**（`campus_map_v3.png`）：草地草叶/小花/割草条纹、沥青颗粒/裂缝/井盖、
  仓库地坪伸缩缝、铺装砖缝、湖岸湿边/浪花/荷叶/卵石/涟漪、94 个家具烘焙软阴影
- **远景与天空**：边界 70 棵低模远景树线（3 个共享材质 OBJ），背景天空改为浅蓝 `0.58 0.74 0.90`
- 依赖 `python3-pil`、`python3-numpy`；标识字体优先 Noto Sans CJK SC，缺失时退回 Droid/DejaVu

---

## 2. Gazebo Classic 11 适配（关键，别漏）

Jazzy 侧模型是 gz-sim 8 的 SDF 1.9 + ogre2 PBR，**Classic 11 不认**。移植时逐项处理：

| 差异 | Jazzy（gz-sim 8） | 本包（Classic 11） |
|:---|:---|:---|
| SDF 版本 | 48 个模型 `version="1.9"` | **全部降为 `1.7`**（`my_ground_plane` 原为 1.6 保持） |
| PBR 材质 | `<pbr><metal><albedo_map>`（信息牌/锥桶/地面） | **移除全部 `<pbr>` 块**；仅保留 ambient/diffuse |
| 牌面与路牌贴图 | `albedo_map` 直引 PNG | 改用 OGRE `.material` script：`InfoBoard/Face`（`info_board.material`）与 `RoadSign/{Slow,Ped,Dock,Keep}`（`road_sign_*.material` + 独立贴图名 `road_sign_*.png`） |
| 动态行人驱动 | `TrajectoryFollower` 系统插件 | Classic 11 下用 `<plugin name="gazebo_ros_state" filename="libgazebo_ros_state.so"/>` + `scripts/pedestrian_patrol.py` 调用 `/set_entity_state` |
| 地面材质 | PBR `albedo_map: campus_map_v3.png` | `my_ground_plane.material` script 引用 `campus_map_v3.png`（由 v2 底图生成） |
| 传感器插件 | `<sensor type="gpu_lidar">` + `ros_gz_bridge`；IMU 为 gz-sim 内置 sensor + bridge | URDF 保持 Classic 原生 `libgazebo_ros_ray_sensor.so` / `libgazebo_ros_camera.so`；新增 `libgazebo_ros_imu_sensor.so`，IMU 参数与 Jazzy 对齐 |
| 控制参数 | Jazzy 新参数名 | `config/ackermann_controllers.yaml` 保持 Humble 参数格式，使用 `reference_timeout: 0.5`；里程计 pose/twist 协方差由 `scripts/odom_covariance_relay.py` 补正 |
| 世界文件 | `map.sdf`(1.10) 生效 + `map.world` 同步 | **只有 `map.world`(1.7)**，`import_props.py` 也只写它 |

> **坐标系已核对一致**：Humble `map.world` 已移除旧 `<state>` 快照；`sc_world`
> 直接模型 pose 为 `(-1.4033, 0.378958)`，`my_ground_plane` pose 为 `(0, 0, 0)`，
> 与 `wall_geometry.json` 的 109 段墙体一致。新道具 include 的 pose 是独立世界坐标。
>
> **里程计协方差补正**：当前 apt 版 `ros-humble-steering-controllers-library` 2.54.1
> 的 `on_configure()` 把 `pose_covariance_diagonal` 误写进 `twist.covariance`，
> 导致 `/odom` 的 pose 协方差恒为 0。本包将控制器输出重映射到 `/odom_raw`，
> 由 `scripts/odom_covariance_relay.py` 按参数补齐 pose/twist 协方差后发布标准 `/odom`。

---

## 3. 明确不移植的部分

本包提供道具/契约/文档与核心传感器：**判分节点不移植**，IMU 已按 Jazzy 对齐，ray/camera 沿用 Classic 原生插件：

| 不移植项 | 原因 |
|:---|:---|
| 判分模块 | 本分支仅包含基础仿真环境与赛题；比赛时由评测端统一接入与评分 |

**因此本分支不含自动判分与答案键**：请参赛同学按 [`docs/正式赛题.md`](docs/正式赛题.md) 与 [`docs/选手接口说明.md`](docs/选手接口说明.md) 完成开发与接口联调。
> 注：2026-12-20 已在 `ros:humble-ros-base-jammy` Docker 容器（Gazebo Classic 11.10.2、
> `ros-humble-gazebo-ros-pkgs` 3.9.0、`ackermann-steering-controller` 2.54.1，Xvfb 无头）
> 完成构建与全链路实测，见第 7 节。带 GUI 窗口（`gui:=true`）仍需在带 X11/GPU 的桌面环境运行。

---

## 4. 目录

```
smart_car_description/
├── config/                 # ackermann_controllers.yaml（Humble 格式 + 显式里程计协方差）、sc.rviz
├── launch/spawn_car.launch.py   # 默认出生点 (-6,-13)
├── scripts/
│   ├── pedestrian_patrol.py      # /set_entity_state 闭环驱动 10 名行人
│   └── odom_covariance_relay.py  # /odom_raw -> /odom（补正 pose/twist 协方差）
├── urdf/smart_car.urdf.xacro    # Classic 原生 ray/camera 插件 + IMU 传感器与插件
├── worlds/
│   ├── map.world           # SDF 1.7，已注入 236–237 个 include（含 94 校园家具 + 1 视觉场景；默认 north_road 237；lake_east 236）
│   ├── my_ground_plane/    # campus_map.png（v2 底图）+ campus_map_v3.png（生效）；ogre1 .material script
│   ├── shelf_2tier/ info_board/ traffic_cone/
│   ├── cargo_<type>_<color>/  # 8 类 × 5 色 = 40 个
│   ├── campus_*/           # 10 个校园家具模型（SDF 1.7 + meshes/*.obj + *.mtl，带简化碰撞）
│   ├── campus_scene/       # 校园视觉增强场景（9 个 OBJ + 图集；无碰撞）
│   └── cargo_box_*/        # 5 个废弃纯色方块（保留但不引用）
├── props/
│   ├── spec.py             # 冻结合同（唯一尺寸/坐标来源）
│   ├── import_props.py     # 只写 map.world
│   ├── build_campus_props.py # 生成 10 个校园家具 SDF（引用 meshes/*.obj）
│   ├── build_campus_scene.py # 地面细节 v3 + 立面/门窗/标识/远景场景生成器
│   └── make_board_texture.py
├── tools/blender/          # build_cargo.py / export_sdf.py / build_campus_meshes.py（校园家具 OBJ 网格）
├── docs/                   # 正式赛题 / 选手接口说明（含 assets 图片，随包安装）
├── CMakeLists.txt / package.xml / README.md
```

---

## 5. 构建与运行（目标机需有 Humble + Classic）

> ✅ 已在 `ros:humble-ros-base-jammy` Docker 容器实测完成 `colcon build` 与
> `spawn_car.launch.py gui:=false` 无头全链路运行（含驱动、里程计、相机读牌、行人）。
> 以下命令供目标机使用。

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
blender -b --factory-startup -P tools/blender/build_campus_meshes.py  # 校园家具 OBJ/MTL（29 个 OBJ）
python3 props/build_campus_props.py      # 重新生成 10 个校园家具 SDF
python3 props/build_campus_scene.py      # 重新生成地面 v3 + 立面/标识/远景场景
python3 props/make_board_texture.py      # 换牌面文字后重生成贴图
```

---

## 6. 已知边界（与 Jazzy 版共通）

1. **碰撞几何**：除 109 段墙体与既有道具外，新增校园环境家具也均带简化碰撞几何（树干/灯杆/桶身/花盆为圆柱或方盒，长椅/桌椅/托盘为包围盒）；精确判罚仍以赛题与现场复核为准。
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

## 预期 warning（不是故障）

- `gazebo_ros2_control` / `controller_manager` 的 deprecated 或 update period 提示：不影响控制器加载，以 `active` 状态和话题数据为准；
- `gz_frame_id` / `IMU sensor 'imu' not found in hardware_info, skipping`：IMU 由 `libgazebo_ros_imu_sensor.so` 发布，不放入 `ros2_control`；
- `libgazebo_ros_state` 的服务异步告警：若 `/imu/data`、行人移动与 `/clock` 正常，可作为日志噪音处理。
- 当前 apt 版 `ackermann_steering_controller` 2.54.1 真正生效的超时参数是 `reference_timeout`；
  旧名 `cmd_vel_timeout` 不参与超时判断。转向限位由 URDF 关节 limit 保证，速度限幅由上游节点负责。

---

## 7. 校验记录

- SDF 版本统一为 1.7；`<pbr>` 块全部移除；信息牌与路牌采用 OGRE 1 script + 独立贴图
- `campus_map.png`（v2 底图）与 Jazzy `campus_map_v2.png` MD5 一致；生成的生效贴图 `campus_map_v3.png` 与 Jazzy 版 MD5 一致
- `import_props.py` 幂等注入 `map.world`（14 货架 + 112 货物 + 1 牌 + 7 锥桶 + 4 路面目标 + 4 路牌 + 10 行人 + 53 树 + 16 灌木 + 6 长椅 + 3 垃圾桶 + 8 路灯 + 4 盆栽 + 4 仓库家具 + 1 视觉增强场景，共 237 个 include）
- `map.world` 与各 `model.sdf` XML 解析正常（SDF 1.7），`pedestrian_patrol.py` 已接入 `/set_entity_state`
- **2026-12-20 无头实测**（Docker `ros:humble-ros-base-jammy` + Gazebo Classic 11.10.2 +
  `ros-humble-gazebo-ros-pkgs` 3.9.0 + `ackermann-steering-controller` 2.54.1 + Xvfb）：
  - `colcon build --packages-select smart_car_description`、`xacro` + `check_urdf` 通过
  - `spawn_car.launch.py gui:=false` 启动成功，`joint_state_broadcaster`、`ackermann_steering_controller` 均为 `active`
  - `/clock` 从 0.1 起算；`/scan`、`/camera/image_raw`、`/camera/camera_info`、`/imu/data`、`/odom`、`/joint_states`、`/tf` 均有数据；`/cmd_vel` 类型为 `geometry_msgs/TwistStamped`
  - `/cmd_vel` 前进/转向可实际驱动车辆，`/odom` 与 Gazebo 模型位姿同向变化，停车后漂移 < 0.001 m，`odom->base_footprint` TF 正常
  - `/odom` pose 协方差 `[0.02, 0.02, 1e6, 1e6, 1e6, 0.03]`、twist 协方差 `[0.02, 0.02, 1e6, 1e6, 1e6, 0.02]`
  - 10 名行人由 `/set_entity_state` 闭环移动（`pedestrian_00` 1.5 s 约 0.64 m）
  - 相机在 `(18.2, -3.2)` 朝北 1.90 m 处可完整读取信息牌：`BUILDING: EAST-2 / FLOOR: 3F / RECIPIENT: LI WEI / ORDER: A7`
  - `/imu/data`：100 Hz，`frame_id=imu_link`，静止均值 `az≈9.83 m/s²`、陀螺均值≈0；Classic ODE 接触抖动使瞬时 std 约 `0.5 m/s² / 0.04 rad/s`（高于配置白噪声 0.02 / 0.002），属接触仿真特性
- **2026-12-20 校园家具（P0）实测**：
  - 新增 10 个 `campus_*` 模型（SDF 1.7，Blender 4.0 无头生成 29 个材质分组 OBJ + MTL，10 类简化碰撞）、94 个 include；全部模型通过 `gz sdf -k`，`map.world` 共 237 个 include 正常加载，Classic 正确显示 OBJ/MTL
  - 树碰撞实测：小车从 `(10.14, -0.50)` 朝北驶向 `(10.14, 0.30)` 的树，最终停在 `y≈-0.015`（预期接触位置约 `-0.005`），未穿树
  - 相机实测可见分面树冠/枝干、板条长椅、带肋垃圾桶、六角灯笼路灯、盆栽叶片、打包台/钢腿/纸箱、四脚凳、托盘堆；A 栋门洞与信息牌仍完整可读
  - 性能对比（Xvfb 无头）：网格版加家具 RTF≈0.94、`/scan`≈9.2 Hz、相机≈25.2 Hz；同机 142 include 基线 RTF≈0.97、`/scan`≈9.7 Hz、相机≈24.5 Hz（吞吐同量级）
- **2026-12-20 校园视觉增强（P1）实测**：
  - 新增 `campus_scene` 1 个模型（9 个共享材质 OBJ、0 碰撞、全静态、无投影）+ 地面贴图 `campus_map_v3.png`；`map.world` 共 237 个 include，全部 67 个模型通过 `gz sdf -k`
  - `props/build_campus_scene.py` 在容器内（`python3-pil` + `python3-numpy`）运行通过；Classic 正确加载 OGRE 图集材质、粉刷/混凝土立面、墙裙/腰线/壁柱、152 扇窗、5 块中英标识牌、70 棵远景树线及浅蓝天空
  - 全链路无头实测通过：`spawn_car.launch.py gui:=false`、控制器 `active`、`/cmd_vel` 驱动、里程计/协方差、行人、信息牌 OCR 场景均正常；树碰撞仍停在 `y≈-0.015`
  - 性能对比（Xvfb）：P1 场景包 RTF≈0.90、`/scan`≈8.9 Hz、相机≈21.7 Hz；同机 P0 家具版（236 include）RTF≈0.94、`/scan`≈9.2 Hz、相机≈24.6 Hz（RTF 约 -4%）
