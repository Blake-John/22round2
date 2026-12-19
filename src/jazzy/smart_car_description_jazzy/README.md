# smart_car_description_jazzy

ROS 2 **Jazzy** + **Gazebo Sim 8（Harmonic）** 版本的智能小车描述包。

由 `src/gazebo/smart_car_description`（ROS 2 Humble + Gazebo Classic 11）迁移而来，
**原包保持原样不动**，两个包在同一工作空间并存。

---

## 快速开始

```bash
# 依赖（正式环境）
sudo apt install -y \
  ros-jazzy-ros2-controllers \
  ros-jazzy-ackermann-steering-controller \
  ros-jazzy-gz-ros2-control \
  ros-jazzy-ros-gz-sim \
  ros-jazzy-ros-gz-bridge \
  ros-jazzy-ros-gz-image

source /opt/ros/jazzy/setup.bash
colcon build --packages-select smart_car_description_jazzy
source install/setup.bash
ros2 launch smart_car_description_jazzy spawn_car.launch.py

# 可选参数：world / x / y / z / gui
ros2 launch smart_car_description_jazzy spawn_car.launch.py gui:=false
```

默认出生点已是安全的 `(-6,-13)`，**不要改成 (0,0)**（那里距墙仅 0.30 m，车会被卡住）。

---

## 当前生效状态（一眼看懂）

| 项 | 当前值 |
|:---|:---|
| **生效的世界文件** | **`worlds/map.sdf`**（SDF 1.10，launch 默认值）；`map.world` 为迁移期产物，**当前不被加载** |
| 地面贴图 | **`campus_map_v2.png`**（含黄色引导线 + 14 个灰色货架位） |
| 地面几何 | `<plane>`（不是薄 box），60×40 m 对应世界 x∈[-30,30]、y∈[-20,20] |
| 仓储道具 | **14 个双层开放式方货架 + 112 件日用品货物**（已烘焙进 `map.sdf`） |
| 旧 `cargo_box_*` | 5 个模型保留在 `worlds/`，**不再 include** |
| 出生点 | `(-6,-13)`，净空 2.46 m |
| 激光 | `gpu_lidar`，目标 10 Hz（本机软件渲染实测 ≈9.0 Hz） |
| 相机 | RGB 640×480，目标 30 Hz（本机实测 ≈26 Hz） |
| 物理引擎 | `dartsim`，`max_step_size=0.001` |
| 场景实体 | 141–142 个道具 include（14 货架 + 112 货物 + 1 信息牌 + 6–7 锥桶 + 4 低矮目标 + 4 交通标志）+ 10 个动态行人 `<model>` |

> ✅ **两个世界文件现在同步维护**（`import_props.py` 会同时写两份）：
> - `map.sdf` — gz-sim 另存的版本（SDF 1.10），**launch 默认加载它**。
>   该文件**没有** `PROPS` 注释标记（gz-sim 另存时会把注释丢掉），
>   `import_props.py` 靠匹配道具模型的 `<uri>` 定位并整块重建。
> - `map.world` — 迁移期手工维护的版本（SDF 1.7），带
>   `PROPS:BEGIN … PROPS:END` 标记块，按标记块替换，**当前不生效**。
>
> 因此**改布局只需改 `spec.py` 后重跑 `import_props.py`**，两个文件都会更新。
> 早期版本只写 `map.world` 导致改了不生效，已在 v3 修正。

三份贴图的关系：
- `campus_map_original.png` — 最初的原图（含大量装饰）
- `campus_map.png` — 早期简化重绘版（**当前未使用**，由 `tools/clean_map.py` 生成）
- `campus_map_v2.png` — **当前生效**，用户更新，新增引导线与货架位

---

## 话题

| 话题 | 类型 | 说明 |
|:---|:---|:---|
| `/scan` | `sensor_msgs/LaserScan` | 2D 激光，360 线，量程 0.12–8.0 m，`frame_id: lidar_link` |
| `/camera/image_raw` | `sensor_msgs/Image` | RGB 640×480，`frame_id: camera_optical_link` |
| `/camera/camera_info` | `sensor_msgs/CameraInfo` | 相机内参 |
| **`/imu/data`** | **`sensor_msgs/Imu`** | **IMU，100 Hz，`frame_id: imu_link`（见下节）** |
| `/joint_states` | `sensor_msgs/JointState` | `joint_state_broadcaster` 发布 |
| `/odom` | `nav_msgs/Odometry` | 阿克曼里程计 |
| `/cmd_vel` | `geometry_msgs/Twist` | **标准入口**，遥操作 / Nav2 / 脚本往这里发 |
| `/cmd_vel_stamped` | `geometry_msgs/TwistStamped` | 控制器的 reference 话题（内部用） |
| `/tf` | `tf2_msgs/TFMessage` | 含 `odom→base_footprint` |

> 配置目标 `/scan` 10 Hz、相机 30 Hz、IMU 100 Hz。本机**纯软件渲染**（无 GPU）下
> 142 个道具 include + 10 名动态行人（当前默认场景）使实时因子约 0.48，实测 `/scan` ≈9.0 Hz、相机 ≈26 Hz、
> **IMU ≈95 Hz**（IMU 不走渲染管线，几乎不受算力影响）。属环境算力限制，
> 有 GPU 的机器可恢复满速。

### IMU 传感器

装在 `base_link` 正上方、底盘顶面（**车体几何中心**，`imu_link` 在 z=+0.06）。
放中心是刻意的：偏前/偏后时车体转向会叠加向心分量，被融合算法当成真实加速度。

| 项 | 值 |
|:---|:---|
| 话题 | `/imu/data`（`sensor_msgs/Imu`） |
| 帧 | `imu_link` |
| 频率 | 100 Hz（实测 ≈95 Hz） |
| 陀螺噪声 | stddev 0.002 rad/s，再加零偏 ±0.0002~0.0003 rad/s |
| 加速度噪声 | stddev 0.02 m/s² |
| 实测静止 | `\|a\| = 9.794 m/s²`（≈g），az 标准差 0.018 |
| 实测转向 | 指令 0.6 rad/s 时陀螺 z 读到 **0.526 rad/s** |

**两个必须记住的坑**（都是本次踩到的）：

1. **IMU 需要独立的 `gz-sim-imu-system` 插件**
   gz-sim 8 的 `sensors-system` **不覆盖 IMU**。world 里只写 `sensors-system` 时：
   日志会打印 `Loading sensor: imu`，`gz topic -l` 里也能看到 `/imu/data`，
   但 `gz topic -i -t /imu/data` 显示 **No publishers** —— 排查时极易误判成
   桥接或 `frame_id` 问题。必须在 world 里显式加：
   ```xml
   <plugin name="gz::sim::systems::Imu" filename="gz-sim-imu-system"/>
   ```

2. **不要在 `<ros2_control>` 里加 `<sensor name="imu">`**
   尝试过在 ros2_control 的 `<hardware>` 下声明 `<sensor name="imu">`，
   结果 `joint_state_broadcaster` 启动时报
   `No state interfaces found to publish` → 控制器全部 `unconfigured`，
   车完全无法驱动。而且该声明**并不会**让 ROS 侧自动出现 IMU 话题。
   正确做法就是「world 加 imu-system 插件 + launch 加 bridge」两件事，
   `ros2_control` 里不碰。

**重力约定**：gz 的 `linear_acceleration` **含重力**（静止平放时 z≈+9.81），
ROS 约定不含。`ros_gz_bridge` 不做补偿，下游融合前需自行减重力或做初始对齐。

控制指令示例：

```bash
# 标准 Twist（与 teleop_twist_keyboard、Nav2 一致）
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist \
  "{linear: {x: 0.3}, angular: {z: 0.3}}" -r 10
```

### `/cmd_vel` 类型：为什么有两个话题

Jazzy 的 `ackermann_steering_controller` **只订阅 `TwistStamped`** —— 库里
根本没有 `Twist` 的回调（`libsteering_controllers_library.so` 的符号里只有
`reference_callback(TwistStamped)`）。而生态里大家都发标准 `Twist`：

- `teleop_twist_keyboard` → `Twist`
- Nav2 的 `controller_server`（Jazzy 默认）→ `Twist`
- 各种示例脚本 / RViz 插件 → `Twist`

因此本包加了转换节点 `scripts/twist_to_twist_stamped.py`，launch 自动拉起：

```
/cmd_vel (Twist)  ──[twist_to_twist_stamped]──►  /cmd_vel_stamped (TwistStamped)  ──►  控制器
```

- **发指令一律用 `/cmd_vel`**（标准 Twist），不用手写 Stamped
- 节点带 **0.5 s 看门狗**：输入静默超时后自动补发零速度，
  避免遥控松手后车"卡在上一帧"继续跑
- 单独运行：`ros2 run smart_car_description_jazzy twist_to_twist_stamped.py`

---

## 与 Gazebo Classic 版的差异（迁移记录）

### 1. 仿真器与插件

| 项 | Humble + Classic | Jazzy + gz-sim |
|:---|:---|:---|
| 启动世界 | `gazebo_ros/gazebo.launch.py` | `ros_gz_sim/gz_sim.launch.py` |
| 生成实体 | `gazebo_ros/spawn_entity.py -topic` | `ros_gz_sim/create -topic` |
| ros2_control 硬件插件 | `gazebo_ros2_control/GazeboSystem` | `gz_ros2_control/GazeboSimSystem` |
| 插件库 | `libgazebo_ros2_control.so` | `libgz_ros2_control-system.so` |
| 激光 | `sensor type="ray"` + `libgazebo_ros_ray_sensor.so` | `sensor type="gpu_lidar"` + `<topic>` + `<gz_frame_id>` |
| 相机 | `sensor type="camera"` + `libgazebo_ros_camera.so` | `sensor type="camera"` + `<topic>` + `<gz_frame_id>` |
| 话题桥接 | 插件直接出 ROS 话题 | gz 话题经 `ros_gz_bridge` 转 ROS |
| 模型路径 | `<export><gazebo_ros gazebo_model_path>` | `GZ_SIM_RESOURCE_PATH`（launch 内设置） |

### 2. 控制器参数（`config/ackermann_controllers.yaml`）

Jazzy 的 `steering_controllers_library` 用 `generate_parameter_library` 重写了参数集：

| 原参数 | Jazzy 处置 |
|:---|:---|
| `front_wheels_names` | → `steering_joints_names`，顺序必须是 **`[右, 左]`** |
| `rear_wheels_names` | → `traction_joints_names`，顺序必须是 **`[右, 左]`** |
| `front_steering` | 删除（deprecated，只读） |
| `front_wheel_track` / `rear_wheel_track` | 删除，改用 `traction_track_width` + `steering_track_width` |
| `front_wheels_radius` / `rear_wheels_radius` | 删除，改用 `traction_wheels_radius` |
| `steering_limit_lower` / `steering_limit_upper` | **参数已移除**，限位只由 URDF `<limit>` 与 `<command_interface>` 的 `min/max` 承担 |
| `linear_velocity_limit` / `angular_velocity_limit` | **参数已移除**，限速须由上游（teleop / Nav2 `velocity_smoother`）保证 |
| `publish_rate` | **参数已移除**，里程计每个控制周期发布 |
| `cmd_vel_timeout` | → `reference_timeout` |
| `use_stamped_vel` | **参数已移除**，Jazzy 恒用 `TwistStamped` |
| — | 新增 `position_feedback: false`、`open_loop`、`velocity_rolling_window_size` |

> ⚠️ **`[右, 左]` 顺序是本迁移最容易踩的坑。** 写反会导致车辆转向反向或原地打转。

### 3. 世界文件（迁移记录，`map.world` → 现生效 `map.sdf`）

| 项 | 处理 |
|:---|:---|
| Gazebo Classic `<state>` 运行快照（原 5168–5823 行） | **删除**；其中 `sc_world` 的整体平移 `(-1.4033, 0.378958)` 已烘焙进 `<model><pose>`，世界坐标与 `tools/wall_geometry.json` 完全一致 |
| world 级系统插件 | 新增 `Physics` / `UserCommands` / `SceneBroadcaster` / `Sensors(ogre2)` 四个 plugin |
| 物理引擎 | `type='ode'` → `type="dartsim"`，`max_step_size=0.001` 保留 |
| 摩擦 | Classic ODE 的 `mu=100 / mu2=50` → dartsim 下重标定为 `1.0 / 1.0` |
| 地面纹理 | OGRE `.material` 脚本 → PBR `<albedo_map>` + `ambient/diffuse` 基础色 |
| 墙体材质 | `Gazebo/Grey`、`Gazebo/CeilingTiled` → 纯色 `<ambient>/<diffuse>` |
| `<meta><layer>` / `<audio>` / `<wind>` | 删除（Classic 专用，gz-sim 不识别） |

### 4. 依赖替换

- 移除：`gazebo_ros`、`gazebo_plugins`、`gazebo_ros2_control`
- 新增：`ros_gz_sim`、`ros_gz_bridge`、`ros_gz_image`、`gz_ros2_control`、`controller_manager`

### 5. 已知差异

1. **摩擦/阻尼需重标定**：dartsim 与 ODE 接触模型不同，如打滑或推不动，调**实际生效的 `worlds/map.sdf`** 里的 `<mu>`/`<mu2>`（`map.world` 需同步才有效）。
2. **限速不再由控制器承担**：需在上游加 `nav2 velocity_smoother` 或 teleop 限幅。
3. **`TwistStamped`**：控制器只接受带 header 的 `TwistStamped`。
4. **`use_sim_time`**：`gz_ros2_control` 内部强制控制器侧 `use_sim_time:=true`；其余节点已在 launch 显式传入。

---

## 踩坑记录（均已实测）

这些是迁移与建模过程中实际踩过的坑，保留供后续排查。

### 地面视觉

1. **纯 PBR 材质会渲染成纯黑**：ogre2 无 GPU 时，若 `<material>` 只有 `<pbr>` 而没有
   `<ambient>`/`<diffuse>` 基础色，物体全黑。必须同时给基础色。
2. **贴图方向错误，根因是几何体 UV**：曾误判为"`<plane>` 贴图不生效"并改用
   `60×40×0.001` 薄 box，反而引入 90° 旋转。受控对比（`plane`/`box` × `model://`/绝对路径）确认：

   | 几何体 | `model://` | 绝对路径 | 贴图方向 |
   |:---|:---:|:---:|:---|
   | `<plane>` | 正常 | 正常 | **正确** |
   | `<box>` | 正常 | 正常 | **额外旋转 90°** |

   **路径不是根因**；地面视觉必须用 `<plane>`。
3. **`<camera_pose>` 必须写在 `<plugin filename="MinimalScene">` 内部**，写在 `<gui>` 顶层会被静默忽略；
   且 gz 相机实际朝向与 `pose` 的 yaw 差 180°，算反会让画面全空白。

### SDF 与道具

4. **`<include>` 不接受 `<material>` 子元素**：想给同形状不同颜色，必须每个颜色一个 model
   （所以有 5 个 `cargo_box_*`、20 个 `cargo_<type>_<color>` 目录）。
5. **`<cone>` 以几何中心为原点、`<radius>` 是底半径**：分段拼反光带时每段 `z1` 必须等于
   下一段 `z0`，否则出现 1.75–4 cm 可见悬空。
6. **`cyl` visual 的 `<pose>` 必须是 6 值**：写成 3 值会报 `Error Code 34`。
7. **同一 model 内 visual name 不可重复**：`handle_post` 重名会报 `Error Code 2`。

### IMU（两个坑都很隐蔽）

8. **IMU 需要独立的 `gz-sim-imu-system` 插件**：gz-sim 8 的 `sensors-system`
   **不覆盖 IMU**。只在 world 里写 `sensors-system` 时，日志会打印
   `Loading sensor: imu`、`gz topic -l` 也看得到 `/imu/data`，但
   `gz topic -i -t /imu/data` 显示 **No publishers**，ROS 侧永远收不到数据。
   必须在 world 里显式加：
   ```xml
   <plugin name="gz::sim::systems::Imu" filename="gz-sim-imu-system"/>
   ```
   排查时若只看"话题存在"就会误判成 bridge 或 `frame_id` 问题。

9. **不要在 `<ros2_control>` 里声明 `<sensor name="imu">`**：加了之后
   `joint_state_broadcaster` 报 `No state interfaces found to publish`，
   两个控制器全部变 `unconfigured`，车完全无法驱动（而 IMU 话题仍然不出现）。
   正确做法只有两步：**world 加 imu-system 插件 + launch 加 bridge**。

10. **gz 的 `linear_acceleration` 含重力**：静止平放时 `az ≈ +9.81`，
    与 `sensor_msgs/Imu` 的 ROS 约定（不含重力）不同，`ros_gz_bridge` 不做补偿。
    验证时务必先看静止状态的 `|a|` 是否 ≈9.81，以确认传感器真的在工作。

### 里程计 / 指令话题

11. **上游库的里程计协方差默认值是错的**：不设置
    `pose_covariance_diagonal` / `twist_covariance_diagonal` 时，
    `steering_controllers_library` 会用其 data 段里硬编码的
    `[0, 7, 14, 21, 28, 35]`（本机 `.so` 偏移 681680 处可直接看到这 6 个 double）。
    这是 `i*7` 的**数组下标**，不是方差，属于上游调试残留。
    后果：**x 方向方差 = 0**，机器人认为 x 绝对精确，EKF / Nav2 融合时
    会把轮速里程计的 x 当真理，与激光/IMU 打架，定位会跳。
    → 本包已显式设置（`config/ackermann_controllers.yaml`）：
    `pose = [0.02, 0.02, 1e6, 1e6, 1e6, 0.03]`、
    `twist = [0.02, 0.02, 1e6, 1e6, 1e6, 0.02]`。
    z / roll / pitch 给 1e6 表示"地面车基本不信任这些自由度"。

12. **控制器只吃 `TwistStamped`，生态只发 `Twist`**：见上文
    「`/cmd_vel` 类型」一节。不加转换节点时，`teleop_twist_keyboard`
    和 Nav2 都**完全驱动不了车**，且订阅关系看起来是正常的（
    `ros2 topic info` 显示 1 个订阅者），极易误判为控制器参数问题。

### GUI 视角

13. **gz-sim 会记住上次视角**：关闭窗口时写回 `~/.gz/sim/8/gui.config`，下次启动**后加载并覆盖**
    `--gui-config`，所以 world 里的 `<gui><camera>` 常不生效。应对：GUI 里右键小车 → **Follow**，
    或 `rm ~/.gz/sim/8/gui.config` 后重启。本包 `config/gui.config` 已把初始视角设到车附近
    （距车 4.5 m、俯视 28°），新环境可直接看到车。

### 出生点

14. **默认 `(0,0)` 会被墙卡住**：实测距最近墙仅 **0.30 m**，且落在中央湖纹理上；
    `(-6,-13)` 净空 **2.46 m**。已把 launch 默认值改为 `(-6,-13)`。

---

## 看不见小车？

**小车其实已经生成了**，是视角问题，参见上面「GUI 视角」第 8 条。
最快的办法是 GUI 里右键小车 → **Follow**。也可用 `ros2 topic echo /world/map/pose/info --once`
确认 `smart_car` 实体是否存在（gz 侧真值话题）。

---

## 当前道具：v2 仓储场景

地面贴图 `campus_map_v2.png` 新增了**黄色引导线**和 **14 个灰色货架占位方块**，
**当前生效的世界文件 `map.sdf`** 已引用该贴图（`map.world` 也已同步）。

### 双层开放式方货架 `shelf_2tier`

按确认规格建模（Blender 4.0.2 → SDF）。**四面全空**：只有 2 块搁板 + 4 根角柱，
没有侧板、没有顶板、没有挡条。

| 项 | 值 | 理由 |
|:---|:---|:---|
| 配色 | 全浅灰 (0.78, 0.80, 0.82) | 与 v2 淡紫地坪协调，突出彩色货物 |
| 平面形状 | **正方形 1.80 × 1.80 m** | 四面等距，小车可从任一侧接近 |
| 立面结构 | **仅 2 板 + 4 柱** | 四面通透，两侧视线都不被挡 |
| 底脚 | **无** | 第一层搁板直接贴地 |
| 第一层板面 | z = 0.03（板体 0–0.03） | 小车视角能看全两层 |
| 第二层板面 | z = **0.34**（板体 0.34–0.37） | 由相机几何验算得出 |
| 角柱 | 0.05 方管，位于四角，0 → 0.62 m | 柱顶即总高，无顶板 |
| 板面尺寸 | 1.72 × 1.72 m | = 外形 − 2×柱宽 + 0.02，避免与柱面共面 |
| 数量 | 14 个 | 对应 14 个灰块，坐标从 v2 颜色检测实测 |

**四面全空的碰撞影响**：碰撞体按"板 + 柱"分件（2 板 + 4 柱 = 6 个），
**不用整体包围盒**。否则激光雷达在 0.135 m 高会扫到一堵实心墙，
而实际结构是 4 根柱子 —— 这会让 Nav2 把整个货架当成障碍并过度膨胀。

**层高验算**（相机离地 0.17 m、垂直半角 23.4°、任务 3 识别距离 0.8–1.5 m）：
可见 z 上限为 0.52 / 0.60 / 0.82 m；两层货物顶约 0.27 / 0.62 m，
在整个识别距离内都完整入镜 —— 已在 gz-sim 相机实拍验证。

**方框尺寸与其他几何的验算**（`tools/wall_geometry.json` 的 109 段墙体）：
- 1.80 方框距最近墙面 **+0.106 m**（slot 11），不相交
- 相邻两个 1.80 方框最小间隙 **1.03 m**，小车（宽 0.22 m）可通行
- 贴图灰块实测 **2.09 × 2.12 m**，方架居中留约 0.15 m 余量

### 8 类日用品货物（不再是简单箱子）

8 类**刻意做成不同的基本轮廓**，让视觉分类不必依赖颜色 —— 圆柱 / 长条箱 /
矮宽箱 / 多圆柱组 / 方壶(侧把手) / 半球(带檐) / 软袋(鼓包) / 横置管束。

| 类 | 造型 | 外形 L×W×H | 独有特征 |
|:---|:---|:---|:---|
| `oil_drum` | 矮圆柱油桶，双加强箍 + 顶盖 | 0.28×0.28×0.24 | 全场唯一正圆柱 |
| `tool_case` | 带提手/卡扣/盖缝的工具箱 | 0.34×0.24×0.20 | 顶部提手横杆 |
| `crate_tote` | 带盖周转箱，侧壁横肋 | 0.36×0.28×0.24 | 侧壁横肋条纹 |
| `bottle_pack` | 瓶装组（托盘 + 瓶 + 瓶颈 + 盖） | 0.30×0.22×0.24 | 多立柱束状 |
| `jerry_can` | 方油壶：矮方体 + 侧提手 + 顶壶嘴 | 0.24×0.18×0.25 | 侧面凸出把手 |
| `helmet` | 安全帽：扁穹顶 + 外伸帽檐 + 前鸭舌 + 顶脊 | 0.272×0.316×0.129 | **全场唯一穹顶带檐** |
| `bucket` | 水桶：上宽下窄锥台 + 桶腔 + 桶沿 + 连续提梁 | 0.290×0.290×0.237 | **全场唯一锥台** |
| `pipe_bundle` | 管束：3 根横置圆管 + 两道捆带 | 0.38×0.26×0.14 | **全场最扁**，横向条状 |

每类 × 5 色（红/蓝/橙/青绿/绿）= **40 个模型**，全部高度 ≤0.25 m。

**每层 2×2 = 4 件**（不再是一层一件），14 货架 × 2 层 × 4 件 = **112 件货物**。

**摆放遵循两条硬约束**：

① **一个货架只放同一类物品** —— 货架编号决定类别：`类别 = types[si % 8]`
② **同一层 4 件完全一样** —— 同类别、同颜色，层内无差异

因此一个货架 = **一类货物 + 上下两层各一种颜色**。任务 3 找货是先按类别锁定货架、
再按颜色锁定层，两步都能一眼判定。

实际分配到 14 个货架：

| 货架 | 类别 | 层1 颜色 | 层2 颜色 |
|:---:|:---|:---|:---|
| 00 | `oil_drum` | 红 `red` | 蓝 `blue` |
| 01 | `tool_case` | 橙 `orange` | 青绿 `teal` |
| 02 | `crate_tote` | 绿 `green` | 红 `red` |
| 03 | `bottle_pack` | 蓝 `blue` | 橙 `orange` |
| 04 | `jerry_can` | 青绿 `teal` | 绿 `green` |
| 05 | `helmet` | 红 `red` | 蓝 `blue` |
| 06 | `bucket` | 橙 `orange` | 青绿 `teal` |
| 07 | `pipe_bundle` | 绿 `green` | 红 `red` |
| 08 | `oil_drum` | 橙 `orange` | 青绿 `teal` |
| 09 | `tool_case` | 绿 `green` | 红 `red` |
| 10 | `crate_tote` | 蓝 `blue` | 橙 `orange` |
| 11 | `bottle_pack` | 青绿 `teal` | 绿 `green` |
| 12 | `jerry_can` | 红 `red` | 蓝 `blue` |
| 13 | `helmet` | 橙 `orange` | 青绿 `teal` |

### ⚠️ 组合覆盖只有 28/40，出题必须查清单

8 类 × 5 色 = **40 个 `(类别, 颜色)` 组合**，但场上只有 14 架 × 2 层 = **28 个层位**，
放不下全部。当前分配让 28 个层位各占一个**互不重复**的组合（已达上限），
覆盖 **28/40**，缺 12 个。

场上 28 个货架层位各占一个互不重复的 `(类别, 颜色)` 组合（共 8 类 × 5 色）。

若要让 40 个组合全部到场，需把 `spec.py` 的 `SHELF_SLOTS` 扩到 **20 个位置**
（场地放得下，相邻间隙仍 >1 m，但会进一步压低本机软件渲染频率），属可选升级。

**栅格验算**：四格中心在 (±0.40, ±0.40)；最宽货 0.38 m（`pipe_bundle`），
外侧占宽 0.59 m，板面两侧各余 0.27 m 不出沿；
相机水平半角 30°，全宽入镜需 1.18 / (2·tan30°) = **1.02 m**，
即任务 3 的 1.0–1.5 m 段可把一层 4 件同时看全（已在相机实拍中确认）。

**货物为 `static`**：摆在货架上不需要搬运。112 件动态刚体每 1 ms 步进都要做
碰撞检测，实测把 `real_time_factor` 从 0.71 压到 0.28（`/scan` 6.9→2.8 Hz）；
改 static 后物理开销归零，实测 `/scan` 9.0 Hz、相机 26 Hz —— **优于原 28 件时的基线**。
外观、`/scan` 回波、相机检测全部不受影响（任务 3 只做视觉识别，不搬运）。

### 位置与对齐

- 14 个货架坐标在 `props/spec.py` 的 `SHELF_SLOTS`，从 v2 灰块按颜色检测实测
- 已用 `tools/wall_geometry.json` 的 109 段墙体 + 蓝圈叠加复核：**逐个落在灰块中心**
- 方形 1.80 框距最近墙面 0.106 m，相邻货架间隙 1.03 m，黄色引导线通道保持畅通

### 其余道具（v3.2 更新）

| 道具 | 模型 | 数量 | 位置 | 用途 |
|:---|:---|:---:|:---|:---|
| 信息牌 | `info_board` | 1 | `(18.2, -1.3)` 中心高 `0.60 m`，面朝南 | 任务 5 OCR 目标，`(18.2, -3.2)` 正视完整读全 |
| 锥桶 | `traffic_cone` | 6–7 | `BLOCK_CANDIDATES` 4 条候选主干道随机抽 1 条 | 任务 7 随机封路，不重叠完全封死整条车道 |
| 动态行人 | `pedestrian_00..09` | 10 | 校园马路边缘、斑马线与楼栋出入口闭环巡逻 | 高 `0.50 m` / `r=0.075 m`（`TrajectoryFollower`，离线无外网依赖），`z=0.135 m` 激光与 `0.17 m` 相机可稳定检测 |

---

## 尺寸与坐标的唯一来源：`props/spec.py`

所有尺寸、坐标、颜色都写在 `props/spec.py`，建模脚本与导入脚本都读它，
**不要各自定义常量**。

### 常用维护命令

```bash
cd src/jazzy/smart_car_description_jazzy

# 从 spec.py 重新生成 41 个道具 SDF 模型（1 货架 + 8 类 × 5 色，幂等覆盖）
python3 tools/blender/export_sdf.py

# 幂等重排 14 货架 + 112 货物 + 信息牌 + 随机封路锥桶
# 同时写入两个世界文件：map.sdf（生效）+ map.world（迁移期）
python3 props/import_props.py --block random

# 换信息牌文字（换题）
python3 props/make_board_texture.py

# 从原图重新生成简化版 campus_map.png（注意：当前生效的是 campus_map_v2.png）
python3 tools/clean_map.py

colcon build --packages-select smart_car_description_jazzy
```

### 恢复贴图

```bash
# 切回早期简化版
cp worlds/my_ground_plane/materials/textures/campus_map.png \
   worlds/my_ground_plane/materials/textures/campus_map_v2.png
# 或恢复最原始版本
cp worlds/my_ground_plane/materials/textures/campus_map_original.png \
   worlds/my_ground_plane/materials/textures/campus_map_v2.png
colcon build --packages-select smart_car_description_jazzy
```

> 切换贴图会改变货架位视觉，但不影响 `SHELF_SLOTS` 坐标；如需同步改布局，
> 改 `spec.py` 后重跑 `import_props.py`。

### 建模与验证

Blender 造型源码：`tools/blender/build_cargo.py`（4 类货物）、
`tools/blender/export_sdf.py`（SDF 生成）。
全部模型过了网格体检：**0 开边 / 0 非流形边 / 0 孤立点边 / 法线朝外**。

`worlds/` 下共 **50 个 model.sdf 目录**：
- 41 个新建（1 货架 + 40 货物模型 = 8 类 × 5 色）
- 5 个废弃 `cargo_box_*`
- 4 个基础模型（`info_board`、`traffic_cone`、`my_ground_plane`、`smart_car`）

其中 41 个新建模型与 5 个废弃模型（共 46 个）全部通过 `gz sdf -k`。

几何对齐：贴图 60×40 m 对应世界 x∈[-30,30]、y∈[-20,20]，映射
`px=(x+30)/60*W`、`py=(20-y)/40*H`。`tools/wall_geometry.json` 是 109 段真实墙体，
仓储中心轮廓取墙体 AABB，已用洋红叠加图逐段复核。

---

## 历史变更（压缩记录）

以下为已被取代的早期设计，保留脉络，不是当前状态。

- **早期简化贴图**：`tools/clean_map.py` 从 `campus_map_original.png` 重绘出
  `campus_map.png`，去掉了仓储中心的沙发状货架、机械臂、乱码文字，以及足球场分道线、
  树丛、停车位斜线等。当前已改用用户提供的 `campus_map_v2.png`。
- **旧版货物**：5 个纯色方块 `cargo_box_{red,blue,orange,teal,green}` 是任务 3 初版取货目标，
  坐标来自旧贴图、与 v2 灰块错开 1.4–1.8 m。模型文件保留在 `worlds/`，
  **`import_props.py` 不再 include**，已标注废弃。
- **首个道具集**：信息牌、锥桶、货物箱三类，用 `props/import_props.py` 的
  `PROPS:BEGIN … PROPS:END` 标记块幂等导入；该机制沿用至今。

---

## 目录

```
smart_car_description_jazzy/
├── CMakeLists.txt
├── package.xml
├── README.md
├── config/
│   ├── ackermann_controllers.yaml   # Jazzy 新参数集
│   ├── gui.config                   # GUI 初始视角（俯视出生点）
│   └── sc.rviz
├── launch/
│   └── spawn_car.launch.py          # gz_sim + create + bridge + spawner
├── urdf/
│   └── smart_car.urdf.xacro         # gz_ros2_control + gpu_lidar + camera
├── props/
│   ├── spec.py                      # ★ 唯一尺寸/坐标来源
│   ├── import_props.py              # 幂等导入 14 货架 + 28 货物
│   └── make_board_texture.py        # 信息牌贴图生成
├── tools/
│   ├── wall_geometry.json           # 109 段真实墙体
│   ├── clean_map.py                 # 早期简化贴图生成器
│   └── blender/
│       ├── build_cargo.py           # Blender 造型源码
│       └── export_sdf.py            # spec.py → SDF 生成器
└── worlds/
    ├── map.sdf                      # ★ 生效的世界（SDF 1.10，含 142 个 include）
    ├── map.world                    # 迁移期版本（SDF 1.7，含 PROPS 标记块）
    ├── my_ground_plane/             # 地面模型 + 三份贴图
    ├── shelf_2tier/                 # 双层货架
    ├── cargo_<type>_<color>/        # 8 类 × 5 色 = 40 个货物模型
    ├── cargo_box_<color>/           # 旧版方块货物（废弃，保留）
    ├── info_board/                  # 任务 5 信息牌（含牌面贴图）
    ├── traffic_cone/                # 任务 7 锥桶
    └── smart_car/                   # 历史遗留模型（world 未引用）
```

---

## 已知限制

- 本机**纯软件渲染**（无 GPU），142 个道具 include + 10 名动态行人使实时因子约 **0.48**，
  因此 `/scan` 实测 ≈9.0 Hz、相机 ≈26 Hz（配置目标 10 / 30 Hz）。
  瓶颈是整体负载，有 GPU 的机器可恢复满速。
- 货物已改为 `static`（见上文「货物为 static」）。若将来需要货物可被推动，
  把 `spec.py` 的 `CARGO_STATIC` 改回 `False` 后重跑生成脚本，
  但要预期实时因子掉到约 0.28、`/scan` 掉到约 2.8 Hz。
- 请先通过 `apt` 安装 `ros-jazzy-ros2-controllers` 与 `ros-jazzy-ackermann-steering-controller`。
- 早期简化贴图 `campus_map.png` 里中央湖上残留两座小桥、东侧楼群旁有少量细线；
  当前生效的 `campus_map_v2.png` 由用户提供，未做该清理。
