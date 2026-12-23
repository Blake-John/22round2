# smart_car_description_jazzy

ROS 2 **Jazzy** + **Gazebo Sim 8（Harmonic）** 版本的智能小车描述包。

由 `src/gazebo/smart_car_description`（ROS 2 Humble + Gazebo Classic 11）迁移而来，
两个包在同一工作空间并行维护。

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
  ros-jazzy-ros-gz-image \
  ros-jazzy-robot-state-publisher \
  ros-jazzy-joint-state-publisher \
  ros-jazzy-xacro

# 或在仓库根目录统一补齐依赖：
rosdep install --from-paths src --ignore-src -r -y

source /opt/ros/jazzy/setup.bash
colcon build --packages-select smart_car_description_jazzy
source install/setup.bash
ros2 launch smart_car_description_jazzy spawn_car.launch.py

# 可选参数：world / x / y / z / gui
ros2 launch smart_car_description_jazzy spawn_car.launch.py gui:=false
```

默认出生点已设在基地连接路中线 `(-6.57,-13.5)`、车头朝北（`yaw=+90°`，可用 `yaw:=...` 覆盖）、
高度 `z=0.0`（`base_footprint` 在轮胎接地平面，轮胎底面与地面 `z=0` 直接贴合，不再从 `z=0.1` 下落）；
**不要改成 (0,0)**（那里距墙仅 0.30 m，车会被卡住）。

---

## 当前生效状态（一眼看懂）

| 项 | 当前值 |
|:---|:---|
| **生效的世界文件** | **`worlds/map.sdf`**（SDF 1.10，launch 默认值）；`map.world` 为迁移期产物，**当前不被加载** |
| 地面贴图 | **`campus_map_v3.png`**（由 `campus_map_v2.png` 增强：草地/道路/湖岸细节、家具接触阴影；含黄色引导线 + 14 个灰色货架位） |
| 地面几何 | `<plane>`（不是薄 box），60×40 m 对应世界 x∈[-30,30]、y∈[-20,20] |
| 仓储道具 | **14 个双层开放式方货架 + 112 件日用品货物**（已烘焙进 `map.sdf`） |
| 旧 `cargo_box_*` | 5 个模型保留在 `worlds/`，**不再 include** |
| 出生点 | `(-6.57,-13.5, 0.0)`，朝北 `+90°`，位于基地连接路中线（路面宽约 1.45 m），轮胎直接落地 |
| 激光 | `gpu_lidar`，目标 10 Hz（本机软件渲染实测 ≈9.0 Hz） |
| 相机 | RGB 640×480，目标 30 Hz（本机实测 ≈26 Hz） |
| 物理引擎 | `dartsim`，`max_step_size=0.001` |
| 场景实体 | 265–266 个 include（14 货架 + 112 货物 + 1 信息牌 + 6–7 锥桶 + 4 低矮目标 + 4 交通标志 + 53 树 + 16 灌木 + 6 长椅 + 3 垃圾桶 + 8 路灯 + 4 盆栽 + 4 仓库家具 + 1 校园视觉增强场景 + 13 校园地标 + 16 湖岸与停车细节）+ 10 个动态行人 `<model>` |

> ✅ **两个世界文件现在同步维护**（`import_props.py` 会同时写两份）：
> - `map.sdf` — gz-sim 另存的版本（SDF 1.10），**launch 默认加载它**；
> - `map.world` — 迁移期版本（SDF 1.7），保留同步。
> 两个文件当前都带 `PROPS:BEGIN … PROPS:END` 标记块，`import_props.py` 按标记块整块幂等替换，**不要手工改动标记块内部**。
>
> 因此**改布局只需改 `spec.py` 后重跑 `import_props.py`**，两个文件都会更新。
> 早期版本只写 `map.world` 导致改了不生效，已在 v3 修正。

地面贴图说明：
- `campus_map_v2.png` — 原始底图源（保留）；`campus_map_v3.png` 是由 `props/build_campus_scene.py` 生成的**当前生效贴图**，含地面细节与家具软阴影；`map.sdf`、`map.world`、独立 `my_ground_plane/model.sdf` 与 `.material` 均引用 v3。
- 旧版 `campus_map.png` / `campus_map_original.png` 及重绘工具 `tools/clean_map.py` 已清理，不再作为可执行维护命令。

### 车模视觉升级（车顶平装激光雷达 + 前风挡摄像头）

`urdf/smart_car.urdf.xacro` 的视觉网格已由 `props/build_smart_car_model.py`
（Blender 无头脚本）生成到 `meshes/smart_car/`（24 个 OBJ + 同名 MTL）：

- 车体视觉包络保持 `0.45 × 0.22 × 0.12 m`（`base_link` 坐标 x±0.225 / y±0.11 / z±0.06），
  新增蓝色车壳/座舱/深色包围与侧裙/轮拱/车窗/灯组/后视镜/门把手/牌照/侧饰条与合金轮毂细节；
- **激光雷达低矮平装车顶**：`lidar_joint` 为 `(-0.025, 0, 0.074)`（离地 `0.184 m`），雷达
  外壳压缩为约 `24 mm` 高的低矮圆盘（底面直接落在车顶平面 `z=0.060` 上，无抬升基座/雷达塔），
  仅一圈齐平密封胶圈；
- **摄像头集成到前机盖前端中央**：`camera_joint` 为 `(0.185, 0, 0.034)`、`rpy=(0, -3°, 0)`
  （离地 `0.144 m`，上仰 3°，对应机盖前端的无人车前视摄像头舱；
  前移至 `0.185` 使车体前表面均落在相机 `near=0.05 m` 内，避免机盖/前保险杠自遮挡），`camera_optical_joint`
  仍为 `rpy=(-π/2, 0, -π/2)`；外观为与机盖同色的低矮传感隆起 + 嵌入的深色摄像头模组，
  取消车顶/风挡摄像头舱与横臂/立柱；摄像头外壳仍限制在原 `0.03×0.06×0.03 m` 内，
  雷达视觉保持 `r=0.04 m`；机盖摄像头整流罩最高点 `0.046 m`（离地 `0.156 m`），
  远低于雷达扫描面 `0.074 m`（离地 `0.184 m`）；雷达扫描面上仅有雷达自身
  `r=0.04 m` 外壳（在 `range_min=0.12 m` 内），360° 无遮挡；
  sensor 话题、frame_id、内参和噪声均未改动；
- 车体连接逻辑重整：前/后保险杠改为与车身同色的连续放样壳体（深色仅保留在下进气格栅、
  下唇和扩散器）；门槛裙边做成一体的收口放样并与前后轮拱衔接；车体侧面在前后轮之间
  下探形成完整门槛；轮拱改为内凹深色轮眉 + 外凸同色翼子板唇；车顶小扰流板融入后顶轮廓；
  前/后风挡按座舱前后斜率贴合，雨刮随玻璃斜率布置；机盖传感器舱与机盖棱线顺滑相接；
- 细节精度优化：机盖特征棱线、车门分缝线、左后翼子板充电口盖、前保险杠角部导流口、
  轮毂 6 颗轮毂螺栓，以及更高分段的车轮/雷达/摄像头/车身放样曲面；
- 四个车轮视觉半径 `0.05 m`、宽 `0.03 m`，与轮碰撞圆柱一致；除相机/雷达固定安装位和
  前轮中心/转向几何修正外，其余 `<joint>`、全部 `<collision>`、`<inertial>` 与
  `<gazebo>` 传感器配置与升级前逐项一致；
- 四轮中心均在 `y=±0.09 m`，前/后轮距均为 `0.18 m`（轴距 `0.28 m`）；转向轴穿过前轮中心，
  无内缩偏移；`steering_track_width` / `traction_track_width` 均配置为 `0.18 m`，前轮
  红色转向毂盖作为外侧轮毂盖显示；
- 重新生成：`blender -b --python props/build_smart_car_model.py`（设置 `CAR_RENDER=1` 可输出预览图）。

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

> 配置目标 `/scan` 10 Hz、相机 30 Hz、IMU 100 Hz。本机**纯软件渲染**（无 GPU、
> 主机负载波动明显）下：P0 家具网格版实测 RTF ≈0.61–0.68、`/scan` ≈6.0–6.7 Hz、
> 相机 ≈17–19 Hz；加入 `campus_scene` 视觉增强包（开放屋顶、9 个共享材质静态视觉件、
> 三批及后续视觉细节 488 个简化碰撞 box、无投影）后 RTF ≈0.33–0.51；再加 P2 校园地标
> （+13 个带碰撞共享网格模型）与 P3 湖岸/停车细节（+16 个带碰撞共享网格模型）后
> 实测 RTF ≈0.39–0.51、`/scan` ≈4.0–5.1 Hz、相机 ≈10.5–14.7 Hz。
> IMU 不走渲染管线，实测仍约 100 Hz；有 GPU 的机器可恢复满速。
>
> 2026-12-23 实时性优化后：启动默认 `gpu:=auto`（见下节），在可见
> `/dev/nvidia0` 的宿主机上自动为 Ogre2 主视口与传感器离屏渲染启用 NVIDIA
> PRIME/EGL offload；`gpu:=off` 可关闭。传感器频率/话题/分辨率/几何不变，
> 详见 [`docs/仿真实时性优化方案.md`](../../../docs/仿真实时性优化方案.md)。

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
| `steering_limit_lower` / `steering_limit_upper` | **参数已移除**；`controller_manager` 当前不强制 command limits，机械限位由 URDF/Gazebo 关节 `<limit>` 保证，速度/转角上限须由上游控制节点限幅 |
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

### 预期 warning（不是故障）

- `gz_frame_id` 未在 SDF 定义而 copy 的 warning：URDF 已由 `<gz_frame_id>` 指定 frame，实际话题 frame 正常；
- `IMU sensor 'imu' not found in hardware_info, skipping`：IMU 由 world 的 `gz-sim-imu-system` 插件 + `ros_gz_bridge` 发布，不放在 `ros2_control` 中；
- `Enforcing command limits is disabled. Command limits from URDF will be ignored.`：见上，限幅由物理关节和上游控制节点负责；
- controller update period 与 physics step 不一致的提示：不影响本赛题控制与话题功能。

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
    `(-6.57,-13.5)`、朝北 `+90°`（基地半径 1.0 m 内、道路中线，左右余量约 0.6 m）。已把 launch 默认值改为该位姿，并新增 `yaw` 启动参数。

---

## 看不见小车？

**小车其实已经生成了**，是视角问题，参见上面「GUI 视角」第 8 条。
最快的办法是 GUI 里右键小车 → **Follow**。也可用 `ros2 topic echo /world/map/pose/info --once`
确认 `smart_car` 实体是否存在（gz 侧真值话题）。

---

## 当前道具：v2 仓储场景

地面底图 `campus_map_v2.png` 包含**黄色引导线**和 **14 个灰色货架占位方块**；
`props/build_campus_scene.py` 在其上生成 `campus_map_v3.png` 地面细节版，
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
**不用整体包围盒**。否则激光雷达在 0.184 m 高会扫到一堵实心墙，
而实际结构是 4 根柱子 —— 这会让 Nav2 把整个货架当成障碍并过度膨胀。

**层高验算**（机盖相机离地 0.144 m、上仰 3°、垂直半角 23.4°、任务 3 识别距离 1.0–1.6 m）：
上视界 +26.4°、下视界 -20.4°，可见 z 上限为 0.640 / 0.938 m；两层货物顶约 0.27 / 0.62 m，
在整个识别距离内都完整入镜 —— 已在 gz-sim 相机实拍验证。

**方框尺寸与其他几何的验算**（`tools/wall_geometry.json` 的 109 段墙体）：
- 1.80 方框距最近墙面约 **+0.031 m**（slot 11，最紧；slot 06 约 +0.051 m），不相交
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
即任务 3 的 1.0–1.6 m 段可把一层 4 件同时看全（已在相机实拍中确认）。

**货物为 `static`**：摆在货架上不需要搬运。112 件动态刚体每 1 ms 步进都要做
碰撞检测，实测把 `real_time_factor` 从 0.71 压到 0.28（`/scan` 6.9→2.8 Hz）；
改 static 后物理开销归零，实测 `/scan` 9.0 Hz、相机 26 Hz —— **优于原 28 件时的基线**。
外观、`/scan` 回波、相机检测全部不受影响（任务 3 只做视觉识别，不搬运）。

### 位置与对齐

- 14 个货架坐标在 `props/spec.py` 的 `SHELF_SLOTS`，从 v2 灰块按颜色检测实测
- 已用 `tools/wall_geometry.json` 的 109 段墙体 + 蓝圈叠加复核：**逐个落在灰块中心**
- 方形 1.80 框距最近墙面约 0.031 m（slot 11；slot 06 约 0.051 m），相邻货架间隙 1.03 m，黄色引导线通道保持畅通

### 其余道具（v3.2 更新）

| 道具 | 模型 | 数量 | 位置 | 用途 |
|:---|:---|:---:|:---|:---|
| 信息牌 | `info_board` | 1 | `(18.2, -1.3)` 中心高 `0.60 m`，面朝南 | 任务 5 OCR 目标，`(18.2, -3.2)` 正视完整读全 |
| 锥桶 | `traffic_cone` | 6–7 | `BLOCK_CANDIDATES` 4 条候选主干道随机抽 1 条 | 任务 7 随机封路，不重叠完全封死整条车道 |
| 动态行人 | `pedestrian_00..09` | 10 | 校园马路边缘、斑马线与楼栋出入口闭环巡逻 | 高 `0.50 m` / `r=0.075 m`；`scripts/pedestrian_patrol_gz.py` 按仿真时间 0.42 m/s 调用 `/world/map/set_pose` 确定性闭环驱动（静态模型，不会被门框/盆栽/碰撞卡停）；`z=0.184 m` 激光与 `0.144 m` 上仰相机可稳定检测 |

### 校园环境家具（P0 真实感补充，全部带简化碰撞）

模型位于 `worlds/campus_*`。视觉网格由 `tools/blender/build_campus_meshes.py`
（Blender 4.0 无头）生成，按材质拆成 29 个 OBJ + 同名 MTL（真实低多边形结构与枝干/
板条/灯笼/叶片/托盘细节，不再用球体和方盒堆叠）；SDF 由 `props/build_campus_props.py`
依据 `spec.py` 的尺寸与 `CAMPUS_COLORS` 生成，每个材质对应一个 mesh visual，
全部 `static` 且关闭视觉投影（`<cast_shadows>false</cast_shadows>`）。

| 类别 | 模型 | 数量 | 布置与碰撞 |
|:---|:---|:---:|:---|
| 3D 树 | `campus_tree_round` / `campus_tree_tall` | 53 | 弯曲树干/根部/枝杈 + 多簇分面树冠；按贴图树位；树干圆柱碰撞 `r=0.08 m` |
| 灌木 | `campus_shrub` | 16 | 多球分面枝叶簇；树旁/绿地；圆柱碰撞 `r=0.14 m` |
| 长椅 | `campus_bench` | 6 | 5 条座板 + 3 条靠背板 + 铸铁腿/扶手/横撑；湖滨 4 + 体育场 2；整体包围盒碰撞，正面朝本地 `-Y` |
| 垃圾桶 | `campus_trash_bin` | 3 | 竖肋桶身 + 箍带 + 深色顶盖/桶口；湖滨长椅旁；圆柱碰撞 `r=0.11 m` |
| 路灯 | `campus_street_lamp` | 8 | 铸铁底座/灯杆 + 弧形灯臂 + 六角灯笼（发光玻璃）；湖滨 6 + 体育场 2；灯杆圆柱碰撞 `r=0.055 m` |
| 门头盆栽 | `campus_potted_plant` | 4 | 陶盆/盆土 + 枝茎 + 多片分面叶；A/C 栋南门外两侧；花盆方盒碰撞，不占门洞 0.90 m 净宽 |
| 仓库家具 | `campus_packing_table` / `campus_stool` / `campus_pallet_stack` | 4 | 木板台面/钢腿/下层搁板/纸箱/胶带/标签；木圆凳面/外撇钢腿/踏杆；托盘板条 + 双纸箱；仓库北墙内侧；简化包围盒/圆柱碰撞 |

---

### 校园视觉增强包（P1：建筑立面 / 地面 / 远景）

由 `props/build_campus_scene.py` 生成，模型目录 `worlds/campus_scene/`，
在 `map.sdf` / `map.world` 中以 1 个 include 存在；**开放屋顶、含三批新增立体细节简化碰撞、全静态、关闭投影**，
不改变 `sc_world` 墙体碰撞、门洞净宽与行人/路径语义：

- **墙体与门洞正确解析**：逐 link 读取 `sc_world` 全部 114 个 collision box
  （109 段全高墙 + 5 段门过梁），应用 model/link/child 位姿与 yaw；门洞按相邻墙段真实净开口
  生成，过梁只画在 z=2.0–2.5 m，5 个门洞净空（A/B/C 0.90 m、仓储下层 2.16 m、仓储东门 1.26 m）
  均无立面几何侵入（生成期三角形-SAT 自动断言 `door_clearance=pass`）
- **建筑立面与完整外壳**：两侧粉刷/工业混凝土墙面、深色墙裙、浅色腰线/壁柱/女儿墙压顶；
  每扇窗带窗台/窗楣/侧边窗套；5 个门洞加门框、门楣、门槛石、蓝色雨棚与雨棚牛腿；
  A/B/C/仓储/下层 B 共 8 块中英标识牌（A/B/C/仓储下层/仓储东门牌位于门头雨棚前缘，
  仓储/下层 B 副牌位于实墙）；160 扇窗与 8 块牌共用 1 张 2048×1024 图集
- **开放屋顶（方案 A）**：移除全部平屋面板与屋顶空调/通风机组（`roof_rects=0`、`roof_units=0`），
  保留女儿墙压顶（z=2.50–2.57 m），并在外墙顶部增加约 0.20 m 外挑檐口/排水沟环（z=2.42–2.50 m），
  落水管顶部接入檐沟；建筑内部向俯视完全敞开，生成期校验 `max_z=2.57`、
  高空水平遮挡面积≈216.6 m²（仅檐口/压顶，无整片屋顶）
- **第一批建筑细节**：A/B/C 门洞双扇开启门扇 + 门垫 + 雨棚下双灯；仓储下层/东门卷帘箱、
  导轨、黄黑警示带、防撞垫；12 个遮阳篷、10 个窗下花箱、10 组窗侧百叶/窗扇、
  8 根窗间竖向装饰条、15 根建筑转角隅柱、3 个海报框、4 盏仓库外墙灯、2 组线管/接线盒、
  3 个百叶通风口；图集新增 `hazard` / `flowerbox` / `vent` / `poster_a/b` / `lamp_lens` 贴片
- **第二批校园细节**：8 盏既有路灯道旗；停车位 3 个限位器与 01/02/03 地面编号；
  运动场 4 个角旗、北侧记分牌与看台间既有长椅遮阳棚；东岸木栈桥
  （伸入湖面约 1.85 m，桥板/6 根桩柱/三面栏杆）、固定在栈桥北侧护栏外的救生圈挂板、
  2 根岸桩、8 株粉/白立体睡莲；3 个三向指路立牌（C 广场、湖西北岸桥头草地、下层 B 北入口步道旁草地）；
  A/B/C/仓储/B2 五个低对比度地面区域色块标识（z=0.006 m 平面贴片）。
  图集新增 `banner_a/b` / `wayfind_a/b` / `scoreboard` / `bay_1–3` / `floor_ids` /
  `lily_pink/white` 及花瓣子区贴片
- **第三批室内与场地细节**：A 栋会议室长桌 + 4 椅 + 靠东墙书架、B 栋靠北墙办公桌 + 椅 + 文件柜、
  C 栋操作台 + 2 凳 + 靠北墙储物柜、下层 B 培训桌 + 4 椅 + 靠南墙柜；仓库装卸门西侧设置
  「暂存区」警示贴片，手动托盘车与木箱堆集中停放在暂存区内/旁，南墙上方保留壁挂灭火器柜；
  C 栋门厅内靠南墙新增自动售货机、看台长椅/遮阳棚旁新增双分类垃圾桶；运动场新增 1–4 道次号。
  图集新增 `vending` / `books` / `fire_cab` / `floor_hatch` / `track_lanes` 贴片（另保留 `floor_line` 备用）
- **后续视觉细节增强**：A 栋新增墙挂投影幕、挂钟、角落绿植与会议桌笔记本/文件；B 栋新增
  北墙公告栏、挂钟、饮水机及桌面显示器/键盘/鼠标/主机/文件；C 栋新增实验室安全板、挂钟、
  操作台显示器/显微镜/试管架与废液桶；B2 新增白板、挂钟、演讲台与角落绿植；仓库新增
  打包台纸箱、2 只钢桶、装卸门内侧 2 根黄黑防撞柱与警示门槛、墙挂安全板；C 栋西侧草坪
  新增 3 根旗杆与彩旗；东岸栈桥旁水面新增低模小木船。图集新增 `slide_screen` / `whiteboard` /
  `notice_board` / `safety_board` / `monitor_ui` / `clock_face` / `flag_a–c` / `hazard_post` 贴片
- **简化碰撞（488 个 box）**：三批及后续新增立体细节及门框/雨棚/牛腿/门头牌、落水管、壁挂空调、
  檐口均写入 `campus_scene/model.sdf` 的 `<collision>`（简化 box）；第二批中道旗、限位器、
  角旗、记分牌、遮阳棚、栈桥、救生圈挂板、2 根岸桩、睡莲与指路牌同样带简化碰撞；
  第三批桌椅、书架、柜、托盘车、木箱堆、灭火器柜、售货机与垃圾桶同样带简化碰撞；
  后续墙面板、桌面设备、绿植、饮水机、演讲台、钢桶、防撞柱、纸箱、旗杆与木船等新增
  36 个简化碰撞；
  生成期同时通过 5 个门洞净空三角面断言与碰撞盒不侵入断言；平面门垫/编号/地面标识/导引线贴片、
  窗玻璃、壁面标识及薄装饰线脚不单独加碰撞
- **地面细节**（`campus_map_v3.png`）：草地草叶/小花/割草条纹、沥青颗粒/裂缝/井盖、
  仓库地坪伸缩缝、铺装砖缝、湖岸湿边/浅水浪花/荷叶/卵石/涟漪，以及 94 个校园家具的
  烘焙接触软阴影（零 draw call）
- **远景与天空**：地图边界 70 棵低模远景树线（3 个共享材质 OBJ），场景背景天空改为
  浅蓝 `0.58 0.74 0.90`
- 依赖 `python3-pil`、`numpy`；标识字体优先 Noto Sans CJK SC，缺失时退回 Droid/DejaVu

---

### 校园地标（P2：体育场 / 湖滨 / 广场，全部带简化碰撞）

由 `tools/blender/build_campus_landmarks_meshes.py`（Blender 4.0 无头）生成 OBJ/MTL，
`props/build_campus_props.py` 依据 `props/spec.py` 第 9 节尺寸/位置/`CAMPUS_COLORS` 生成 SDF 1.9，
共 **7 个模型 / 13 个 include**，全部 `static`、`<cast_shadows>false</cast_shadows>`：

| 类别 | 模型 | 数量 | 布置与碰撞 |
|:---|:---|:---:|:---|
| 足球门 | `campus_soccer_goal` | 2 | 白色前框/后框/侧斜梁 + 细杆球网；尺寸 1.00×0.40×0.72 m，对准底图涂装球门框（左门 `(-21.05, 10.33, 0°)`、右门 `(-10.30, 10.33, 180°)`）；前立柱/横梁圆柱 + 后/侧网三面薄箱碰撞，正面开口可进入 |
| 看台 | `campus_bleacher` | 2 | 三排木板座面/踏步立面 + 钢架/斜撑/后栏杆；跑道南侧绿带（不占人行铺装与树列）；整体盒碰撞 |
| 体育场高杆灯 | `campus_stadium_light` | 4 | 混凝土基础 + 8 边变径钢杆（高约 3.09 m）+ 横担 + 4 泛光灯头/发光面；体育场四角；底座圆柱碰撞 `r=0.16 m` |
| 湖滨亭 | `campus_lake_gazebo` | 1 | 八角木台基/踏步/八柱/七面栏杆/攒尖屋顶木肋宝顶；湖东北岸草坪，入口朝湖；圆柱碰撞 `r=0.78 m` |
| 野餐桌 | `campus_picnic_table` | 1 | 三块桌面木板 + 两侧长凳 + A 字腿/托梁/螺栓；湖西岸草坪；整体盒碰撞 |
| 自行车架 | `campus_bike_rack` | 1 | 双底梁 + 4 个倒 U 环 + 钢底板；C 栋南侧铺装（信息牌右后方）；整体盒碰撞 |
| 花箱 | `campus_planter_box` | 2 | 石质箱体/压顶/深色基座/种植土/分面叶丛 + 黄花；C 栋南侧与西侧；箱体碰撞 |

13 个位置均按底图颜色与 `sc_world` 墙体、既有家具、门洞/出生点、信息牌视野、
行人路径、封路候选道路/锥桶/标志牌、路牌/低矮目标及新地标两两净空校核。

---

### 湖岸石草与停放车辆（P3，全部带简化碰撞）

由同一套 `tools/blender/build_campus_landmarks_meshes.py` 生成 OBJ/MTL，
`props/build_campus_props.py` 按 `props/spec.py` 第 10 节生成 SDF 1.9，
共 **5 个模型 / 16 个 include**：

| 类别 | 模型 | 数量 | 布置与碰撞 |
|:---|:---|:---:|:---|
| 湖岸礁石 | `campus_shore_rock` | 4 | 3 块分面漂石 + 2 枚卵石；西北/北/东北/东南岸绿带；圆柱碰撞 `r=0.24 m` |
| 湖岸芦苇 | `campus_shore_reeds` | 5 | 16 根弯曲细叶 + 3 支香蒲穗；西/西北/北/东北/东岸；小圆柱碰撞 `r=0.15 m` |
| 水面睡莲 | `campus_water_lily` | 4 | 5 片浮叶 + 2 朵粉莲/黄花心；开阔水面（半径 0.30 m 全为水体）；薄圆柱碰撞 |
| 停放小型车 | `campus_parked_car` | 2 | 青绿色两厢车（车身/座舱/车窗/灯组/保险杠/轮毂）；东侧停车位 y=2.36/7.50；整车包围盒碰撞 |
| 停放厢式车 | `campus_parked_van` | 1 | 米白车身 + 青色腰线的厢式配送车；东侧停车位 y=6.26；整车包围盒碰撞 |

停车车辆占据既有白色车位线内的灰色车位（x≈24.47，长轴沿 X），不压车道、
行人路线或信息牌视线；湖岸石草均避开桥、亭、桌、步道与任务区。

---

## 尺寸与坐标的唯一来源：`props/spec.py`

所有尺寸、坐标、颜色都写在 `props/spec.py`，建模脚本与导入脚本都读它，
**不要各自定义常量**。

### 常用维护命令

> 以下维护命令在源码工作空间执行；安装后的 `share/smart_car_description_jazzy` 仅包含运行时 launch/config/worlds/urdf 与说明。

```bash
cd src/jazzy/smart_car_description_jazzy

# 从 spec.py 重新生成 41 个道具 SDF 模型（1 货架 + 8 类 × 5 色，幂等覆盖）
python3 tools/blender/export_sdf.py

# 重新生成 10 个校园环境家具的 OBJ/MTL 视觉网格（Blender 4.0 无头，按材质拆 29 个 OBJ）
blender -b --factory-startup -P tools/blender/build_campus_meshes.py

# 重新生成 12 个地标/湖岸/车辆模型（7 地标 + 5 湖岸与车辆）的 OBJ/MTL 网格
blender -b --factory-startup -P tools/blender/build_campus_landmarks_meshes.py

# 依据 spec.py 尺寸/颜色重新生成 10 个校园家具 + 12 个地标/湖岸/车辆 SDF（引用上面生成的 OBJ）
python3 props/build_campus_props.py

# 重新生成地面细节贴图 v3 + 建筑立面/门窗标识/远景树线视觉场景（campus_scene）
python3 props/build_campus_scene.py

# 幂等重排 14 货架 + 112 货物 + 信息牌 + 随机封路锥桶
# 同时写入两个世界文件：map.sdf（生效）+ map.world（迁移期）
python3 props/import_props.py --block random

# 换信息牌文字（换题）
python3 props/make_board_texture.py

colcon build --packages-select smart_car_description_jazzy
```

### 更换地面贴图

> 历史贴图（`campus_map.png` 与 `campus_map_original.png`）和 `tools/clean_map.py` 已从本包清理；
> 如需更换底图，请替换 `worlds/my_ground_plane/materials/textures/campus_map_v2.png`，
> 重跑 `python3 props/build_campus_scene.py` 生成 `campus_map_v3.png` 后重新 `colcon build`。

> 切换贴图会改变货架位视觉，但不影响 `SHELF_SLOTS` 坐标；如需同步改布局，
> 改 `spec.py` 后重跑 `import_props.py`。

### 建模与验证

Blender 造型源码：`tools/blender/build_cargo.py`（8 类货物）、
`tools/blender/export_sdf.py`（SDF 生成）、`tools/blender/build_campus_meshes.py`
（校园家具 OBJ 网格生成，Blender 4.0 无头）。原 41 个货物/货架模型过了网格体检：
**0 开边 / 0 非流形边 / 0 孤立点边 / 法线朝外**；校园家具视觉件为低多边形展示网格
（含桶箍等开放装饰面），碰撞仍使用封闭的简化圆柱/包围盒。

`worlds/` 下共 **79 个 model.sdf 目录**：
- 41 个由 `export_sdf.py` 生成（1 货架 + 40 货物模型 = 8 类 × 5 色）
- 5 个废弃 `cargo_box_*`（保留但不 include）
- 10 个基础/道具模型：`my_ground_plane`、`info_board`、`traffic_cone`、`road_hazard_*`（3 个）、`road_sign_*`（4 个）
- 10 个校园环境家具：`campus_tree_round`、`campus_tree_tall`、`campus_shrub`、`campus_bench`、`campus_trash_bin`、`campus_street_lamp`、`campus_potted_plant`、`campus_packing_table`、`campus_stool`、`campus_pallet_stack`（每个目录下 `meshes/` 含按材质拆分的 OBJ + MTL，共 29 个 OBJ / 29 个 MTL）
- 1 个校园视觉增强场景：`campus_scene`（`meshes/` 9 个 OBJ + 材质图集 `campus_scene_atlas.png`；开放屋顶，含三批及后续视觉细节与 488 个简化碰撞 box）
- 7 个校园地标：`campus_soccer_goal`、`campus_bleacher`、`campus_stadium_light`、`campus_lake_gazebo`、`campus_picnic_table`、`campus_bike_rack`、`campus_planter_box`（每个目录 `meshes/` 含按材质拆分 OBJ + MTL，带简化碰撞）
- 5 个湖岸与停车细节：`campus_shore_rock`、`campus_shore_reeds`、`campus_water_lily`、`campus_parked_car`、`campus_parked_van`（同样按材质拆分 OBJ + MTL，带简化碰撞）

全部 79 个模型均通过 `gz sdf -k`。

几何对齐：贴图 60×40 m 对应世界 x∈[-30,30]、y∈[-20,20]，映射
`px=(x+30)/60*W`、`py=(20-y)/40*H`。`tools/wall_geometry.json` 是 109 段真实墙体，
仓储中心轮廓取墙体 AABB，已用洋红叠加图逐段复核。

---

## 历史变更（压缩记录）

以下为已被取代的早期设计，保留脉络，不是当前状态。

- **早期简化贴图（已清理）**：早期版本 `campus_map_original.png` / `campus_map.png` 与
  生成脚本 `tools/clean_map.py` 已移除；当前以用户提供的 `campus_map_v2.png` 为底图，
  经 `props/build_campus_scene.py` 生成生效贴图 `campus_map_v3.png`。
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
│   ├── import_props.py              # 幂等导入全部道具 + 校园家具
│   ├── build_campus_props.py        # ★ 生成 10 个校园家具 + 12 个地标/湖岸/车辆模型
│   ├── build_campus_scene.py        # ★ 地面细节贴图 v3 + 建筑立面/远景场景生成器
│   └── make_board_texture.py        # 信息牌贴图生成
├── tools/
│   ├── wall_geometry.json           # 109 段真实墙体
│   └── blender/
│       ├── build_cargo.py           # Blender 造型源码
│       ├── build_campus_meshes.py   # ★ 校园家具 Blender 网格生成（OBJ/MTL）
│       ├── build_campus_landmarks_meshes.py # ★ 地标/湖岸/车辆 Blender 网格生成
│       └── export_sdf.py            # spec.py → SDF 生成器
└── worlds/
    ├── map.sdf                      # ★ 生效的世界（SDF 1.10，含 266 个 include）
    ├── map.world                    # 迁移期版本（SDF 1.7，含 PROPS 标记块）
    ├── my_ground_plane/             # 地面模型 + campus_map_v2.png（底图）/ campus_map_v3.png（生效）
    ├── shelf_2tier/                 # 双层货架
    ├── cargo_<type>_<color>/        # 8 类 × 5 色 = 40 个货物模型
    ├── cargo_box_<color>/           # 旧版方块货物（废弃，保留）
    ├── info_board/                  # 任务 5 信息牌（含牌面贴图）
    ├── traffic_cone/                # 任务 7 锥桶
    ├── campus_*/                    # 10 个校园家具模型，每个含 meshes/*.obj + *.mtl
    ├── campus_scene/                # 校园视觉增强：开放屋顶/三批建筑、室内家具、仓储陈设、停车、运动场、湖岸、指路与地面标识细节（含简化碰撞）/远景树线
    └── campus_soccer_goal/ 等 12 个 # 校园地标 + 湖岸礁石/芦苇/睡莲 + 停放小车/厢式车
```

---

## 校园家具验证记录（2026-12-20）

- 新增 10 个 `campus_*` 模型（SDF 1.9，Blender 4.0 无头生成 29 个材质分组 OBJ + MTL；简化碰撞：树干/灯杆/桶身/花盆/桌凳/托盘包围盒；`<cast_shadows>false</cast_shadows>`），`map.sdf` 与 `map.world` 均为 266 个 include（含 1 个 `campus_scene` + 13 个 P2 地标 + 16 个 P3 湖岸/停车细节）
- `colcon build`、`gz sdf -k`（全部 79 个模型）通过；无头启动后控制器均 `active`，`/scan`、相机、`/imu/data`、`/odom`、`/tf` 正常，信息牌仍完整可读
- 树碰撞实测：小车从 `(10.14, -0.50)` 朝北驶向 `(10.14, 0.30)` 的树，停在 `y≈-0.015`（预期接触位置约 `-0.005`），确认物理碰撞生效
- 相机抽检：分面树冠/枝干、板条长椅、带肋垃圾桶、六角灯笼路灯、盆栽叶片、打包台/钢腿/纸箱、四脚凳、托盘堆均正常显示；A/C 门洞、信息牌视野与任务通道无遮挡
- 视觉增强包抽检：地面细节 v3、粉刷/混凝土立面、深色墙裙/浅色腰线、仓库高窗与蓝灰腰线、5 块中英标识牌（A/B/C/仓储/下层 B）、70 棵远景树线与浅蓝天空均正常；信息牌仍完整可读，树碰撞测试不变
- 性能对比（本机纯软件渲染，不同轮负载波动明显）：P0 家具网格版 RTF≈0.61–0.68、`/scan`≈6.0–6.7 Hz、相机≈17–19 Hz；P1 视觉增强后 RTF≈0.40–0.47、`/scan`≈4.0–4.6 Hz、相机≈11–14 Hz（对照 142 include 基线约 0.52 / 5.2 Hz / 14.5 Hz；增强仅增加 9 个共享材质静态视觉件，无碰撞/无投影/无动态更新）
- **P2 校园地标实测**：`campus_*` 7 个新模型 / 13 个 include 全部生成并通过 `gz sdf -k`；`map.sdf` / `map.world` 均为 266 个 include（`lake_east` 为 265）；13 个位置完成底图/墙体/既有道具/门洞/行人/信息牌视线/封路候选与新地标两两净空校核（全部 `ALL_OK True`）
  - 碰撞实测：小车从 `(-19.0, 3.6)` 朝北驶向跑道南侧看台，停在 `y=4.520`（看台南沿 4.87 m - 车半长 0.225 m 预期约 4.645）；树碰撞仍停在 `y≈-0.015`
  - 相机抽检：球门/看台/高杆灯/湖滨亭/野餐桌/自行车架/花箱均正常显示，Classic 与 Jazzy 一致；信息牌仍完整可读，全链路验证通过
  - 性能：P2 实测 RTF≈0.36–0.40、`/scan`≈3.6–4.0 Hz、相机≈9.6–10.6 Hz（同机 P1 对照 0.325–0.47 波动较大，13 个共享网格视觉模型未改变任务路径吞吐）
- **P3 湖岸与停车细节实测**：新增 5 个模型 / 16 个 include（4 礁石 + 5 芦苇 + 4 睡莲 + 2 小型车 + 1 厢式车）；`map.sdf` / `map.world` 均为 266 个 include（`lake_east` 265）；全部 79 个模型通过 `gz sdf -k`
  - 16 个位置全部通过底图（绿地/水体/车位）与道路/墙体/既有道具/门洞/信息牌视线/行人/封路候选/两两净空校核（`ALL_OK True`）；车辆整车足迹无路面/水体像素
  - 厢式车碰撞实测：从 `(23.35, 6.26)` 朝东驶向厢式车，停在 `x≈23.765`（厢式车西面 24.00 - 车半长 0.225 预期约 23.775），确认整车包围盒碰撞生效
  - 相机抽检：礁石/香蒲芦苇/睡莲/停放小车与厢式车均正常显示；信息牌仍完整可读，全链路验证通过
  - 性能：P3 实测 RTF≈0.39、`/scan`≈3.9 Hz、相机≈10.1 Hz（主机负载波动范围内与 P2 同量级）
- **建筑外壳与球门对齐重建实测（2026-12-21）**：
  - 球门与贴图涂装对齐：球门网格包围盒 0.46×1.08×0.75 m；左门世界范围 x≈`[-21.47, -21.01]`、y≈`[9.79, 10.87]`，右门 x≈`[-10.34, -9.88]`、y≈`[9.79, 10.87]`，与底图涂装框（宽约 1.03–1.05 m、深约 0.45 m）对齐；三份世界 include pose 同步更新，include 数仍为 266
  - 门洞遮蔽修复：A/B/C/仓储下层/仓储东门 5 个净空盒全部 `door_clearance=pass`；A/B/C 0.90 m 门洞视觉完全贯通，门框/雨棚/门头牌均位于洞口外；原遮挡门洞的 A/C 实墙牌已改挂门头雨棚，其余副牌仍在实墙
  - 建筑外壳：生成 109 段全高墙 + 5 段过梁、160 扇窗、8 块标识牌、168 个屋顶矩形/挑檐、4 台屋顶机组、5 台壁挂外机、14 根落水管、5 套门框/雨棚/门槛；`campus_scene` 仍为 9 个 OBJ 分组/9 个材质，共约 20.2k 三角形，无碰撞、无投影（该轮屋顶现已被下一轮方案 A 开放屋顶替代）
  - 双环境验证：Jazzy 全链路 `pass=true`；Jazzy 校园碰撞/性能 `pass=true`（RTF≈0.39–0.50、`/scan`≈4.0–5.0 Hz、相机≈10.5–14.7 Hz）；Humble 全链路 `pass=true`；Humble 校园碰撞 `pass=true`（RTF≈0.960、`/scan`≈9.7 Hz、相机≈19.7 Hz）；树/看台/厢式车碰撞实测不变
  - 截图：`log/verify/scene_door_a.png`、`scene_door_b.png`、`scene_door_c.png`、`scene_goal_aligned.png`、`scene_goal_field.png`、`scene_warehouse_west.png`、`scene_warehouse_east.png`、`scene_b_east.png` 均已按新场景重拍
- **开放屋顶（方案 A）与第一批建筑细节实测（2026-12-21）**：
  - 屋顶隐藏：`roof_rects=0`、`roof_units=0`，`max_z=2.57 m`，高空水平遮挡面积≈216.6 m²（仅檐口/女儿墙压顶）；`scene_warehouse_west.png` / `scene_warehouse_east.png` / `humble_scene_warehouse.png` 可见仓库内部与开放天空，俯视不再被屋面板遮挡
  - 第一批细节：12 遮阳篷、10 花箱、10 组百叶/窗扇、3 海报框、8 窗间装饰条、15 转角隅柱、4 仓库壁灯、2 线管+接线盒、3 百叶通风口、5 套门垫/雨棚灯、6 扇开启门扇、2 套仓库卷帘（卷帘箱/导轨/警示带/防撞垫）；新增图集贴片 6 类；`campus_scene` 仍为 9 个 OBJ 分组/9 个材质，约 22.7k 三角形（开放屋顶减少约 2.2k，新增细节净增约 2.4k）
  - 碰撞：`campus_scene/model.sdf` 生成 359 个简化 `<collision>` box；三角面门洞净空断言与碰撞盒门洞净空断言均通过；Jazzy 撞 A 栋右门扇停在 `y=10.088`（门扇外沿 10.41 + 车半长 0.225 ≈ 10.185），Humble 停在 `y=10.174`；A 栋 0.90 m 门洞通行实测 Jazzy 终点 `y=11.266` / Humble `y=11.406`（C 栋 Jazzy `y=0.574`）
  - 双环境回归：Jazzy 全链路 `pass=true`、校园碰撞/性能 `pass=true`（RTF≈0.514、`/scan`≈5.1 Hz、相机≈14.0 Hz）；Humble 全链路 `pass=true`、校园碰撞 `pass=true`（RTF≈0.960、`/scan`≈9.6 Hz、相机≈17.1 Hz）；两包 79 个模型 `gz sdf -k` 全通过，三份世界仍 266 include
  - 截图：`scene_door_a/b/c.png`、`scene_loading_dock.png`、`scene_warehouse_east_door.png`、`scene_lower_b_north.png`、`scene_c_east_awning.png`、`scene_warehouse_west/east.png` 及 Humble 对应 `humble_scene_*.png`
- **第二批校园细节实测（2026-12-21，初版；部分落点/充电桩已在后续摆放整改中调整或移除）**：
  - 细节：8 路灯道旗、3 车位限位器、3 个车位编号贴片、2 个充电桩、4 球场角旗、1 记分牌、1 看台长椅遮阳棚、东岸木栈桥 1 座、救生圈架 1 个、岸桩 3 根、粉/白睡莲 8 株、三向指路立牌 3 个、A/B/C/仓储/B2 地面区域标识 5 处；`campus_scene` 仍为 9 个 OBJ 分组/9 个材质，约 24.7k 三角形（+约 2.1k），图集仍 1 张 2048×1024；开放屋顶指标不变（`max_z=2.57`、高空遮挡≈216.6 m²）
  - 布置校核：全部新增落点经地图分区与既有家具/墙体/门洞/行人/信息牌净空检查；3 个指路牌位于 C 广场、湖西步道、南侧步道空地，2 个充电桩位于东侧停车位绿带、限位器落在 3 个已占用车位内侧，木栈桥伸入东岸湖面、栈桥/救生圈架/岸桩均不占步道；5 处地面区域标识四角均落在对应建筑室内掩膜内（仓储标识置于货架间空档，避让 14 个货架）
  - 碰撞：`campus_scene/model.sdf` 简化碰撞增至 **433 个 box**（+74）；生成期 `door_clearance=pass` 与碰撞盒门洞净空断言通过；实测 Jazzy 小车沿空车位撞充电桩停在 `x=24.96`（理论≈24.96）、撞 C 广场指路牌停在 `y=-1.671`（理论≈-1.685）；Humble 对应为 `x=24.9599`、`y=-1.6713`；平面车位编号与地面区域标识（z=0.004/0.006 m）不加碰撞
  - 双环境回归：Jazzy 全链路 `pass=true`、校园碰撞/性能 `pass=true`；Humble 全链路 `pass=true`、校园碰撞 `pass=true`（RTF≈0.898、`/scan`≈9.0 Hz、相机≈24.2 Hz）；两包 79 个模型 `gz sdf -k` 全部通过，三份世界仍 266 include；脚本/图集/地面贴图一致，OBJ 行数一致（坐标差 ≤1e-4）
  - 截图：`scene_batch2_lamp_banner.png`、`scene_batch2_parking.png`、`scene_batch2_scoreboard.png`、`scene_batch2_field_flag.png`、`scene_batch2_bench_canopy.png`、`scene_batch2_lake_pier.png`、`scene_batch2_lifebuoy.png`、`scene_batch2_wayfind.png`、`scene_batch2_wayfind_lake.png`、`scene_batch2_wayfind_south.png`、`scene_batch2_lily.png`；Humble 同名 `humble_scene_batch2_*.png`；地面标识俯视核验 `batch2_floor_overlay.png`
- **第三批室内家具/仓储陈设/场地标线实测（2026-12-21，初版；落点/虚线与售货机已在后续摆放整改中更新）**：
  - 细节：4 张桌（A 会议桌、B 办公桌、C 操作台、B2 培训桌）、9 把椅、2 个凳、1 个书架（彩条书脊贴图）、3 个储物/文件柜；仓库手动托盘车 1 辆、木箱堆 1 组、壁挂灭火器柜 1 个、暂存区地贴 1 处、黄色地面虚线 17 段；运动场 1–4 道次号 4 个；C 广场售货机 1 台、看台旁分类垃圾桶 1 个；`campus_scene` 仍为 9 个 OBJ 分组/9 个材质，约 26.6k 三角形（+约 1.9k），图集仍 1 张 2048×1024；开放屋顶指标不变（`max_z=2.57`、高空遮挡≈216.6 m²）
  - 布置校核：全部室内家具四角均落在对应建筑室内掩膜内，避开门洞进入走廊与 5 处地面区域标识；仓库托盘车、木箱堆、暂存贴片均避开 14 个货架位、既有仓储家具及装卸/东门通道，灭火器柜安装在 `Wall_5_0` 仓库内侧墙面（z≈0.94–1.48 m）；道次号位于 4 条跑道带内；售货机/垃圾桶避开信息牌视线走廊、指路牌、看台与行人路径
  - 碰撞：`campus_scene/model.sdf` 简化碰撞增至 **457 个 box**（+24）；生成期 `door_clearance=pass` 与碰撞盒门洞净空断言通过；Jazzy 实测小车撞 C 广场售货机停在 `x=17.575`（理论≈17.565），Humble 为 `x=17.5751`；地面暂存区贴片、虚线、道次号为平面贴片不加碰撞
  - 双环境回归：Jazzy 全链路 `pass=true`、校园碰撞/性能 `pass=true`（RTF≈0.39、`/scan`≈3.9 Hz、相机≈10.5 Hz）；Humble 全链路 `pass=true`、校园碰撞 `pass=true`（RTF≈0.974、`/scan`≈9.7 Hz、相机≈25.4 Hz）；两包 79 个模型 `gz sdf -k` 全部通过，三份世界仍 266 include；脚本/图集/地面贴图一致，OBJ 行数一致（坐标差 ≤1e-4）
  - 截图：`scene_batch3_a_room.png`、`scene_batch3_b_office.png`、`scene_batch3_b_cabinet.png`、`scene_batch3_c_lab.png`、`scene_batch3_c_cabinet.png`、`scene_batch3_b2_room.png`、`scene_batch3_b2_cabinet.png`、`scene_batch3_warehouse_staging.png`、`scene_batch3_warehouse_fire.png`、`scene_batch3_warehouse_hatch.png`、`scene_batch3_warehouse_crates.png`、`scene_batch3_track_lanes.png`、`scene_batch3_vending.png`、`scene_batch3_bin.png`；Humble 同名 `humble_scene_batch3_*.png`
- **摆放逻辑整改实测（2026-12-21 后续，当前生效落点）**：
  - 整改：售货机由 C 广场车行道移入 C 栋门厅靠南墙 `(18.15, 0.655, 180°)`；删除原位于停车位后方绿带/树丛图案中的 2 个 EV 充电桩与跨路岸桩 #3；救生圈由路边独立架改为固定在栈桥北侧护栏外侧的挂板；湖西指路牌移到湖西北岸桥头草地 `(-2.35, 8.25)`、南侧指路牌移到下层 B 北入口步道旁草地 `(5.65, -9.65)`；看台垃圾桶移到长椅/遮阳棚旁 `(-15.35, 4.15)`；仓库暂存区/托盘车/木箱堆集中到装卸门西侧（暂存贴片 `(-20.4,-13.55)`、托盘车 `(-19.65,-13.55)`、木箱堆 `(-20.95,-13.55)`），删除与底图黄色货架通道线重复的 17 段虚线；A 书架、B/C/B2 柜及 B 办公桌椅推靠对应墙面；5 处室内地面标识保留
  - 统计/碰撞：`campus_scene` 仍为 9 个 OBJ 分组/9 个材质，总三角形 26,424；简化碰撞 **452 个 box**（457 − 4 个充电桩碰撞 − 1 个岸桩碰撞；售货机/救生圈挂板/家具等随位置调整仍各带简化碰撞）；`door_clearance=pass` 与碰撞盒门洞净空断言通过；平面暂存区/道次号与室内地面标识不加碰撞
  - 布局校核：新售货机位于 C 室内门厅、避开门洞走廊/室内柜/地面标识及门口绿地铺装；所有室内书架/柜体贴墙约 4 cm 缝，办公桌椅成组靠北墙，避开门窗/门洞/标识；三处指路牌、垃圾桶、仓库暂存区均位于草地/铺装/仓库室内并避开道路、跑道、湖面、墙体、货架、装卸门通道与行人路径；救生圈挂板固定于栈桥护栏，不占地面
  - Jazzy 回归：新开模拟全链路 `pass=true`（forward odom≈0.632、turn yaw≈0.591）；校园碰撞/性能 `pass=true`（RTF≈0.417、`/scan`≈4.2 Hz、相机≈12.1 Hz；树/看台/厢式车碰撞终点均在预期范围）；撞室内售货机停在 `x=18.15, y=1.13`（理论≈1.13）
  - Humble 回归：全链路 `pass=true`（forward odom≈0.787、turn yaw≈0.699）；校园碰撞 `pass=true`（树/看台/厢式车碰撞终点均在预期范围）；撞室内售货机停在 `x=18.1518, y=1.1300`；性能实测 RTF≈0.836、`/scan`≈8.4 Hz、相机≈15.0 Hz
  - 静态/一致性：两包各 79 个模型 `gz sdf -k` 全部通过，三份世界仍 266 include，Classic 无 PBR 泄漏；脚本/图集/地面贴图字节一致，9 个 OBJ 行数一致（坐标差≤1e-4）
  - 截图：`scene_batch3_a_room.png`、`scene_batch3_b_office.png`、`scene_batch3_b_cabinet.png`、`scene_batch3_c_lab.png`、`scene_batch3_c_cabinet.png`、`scene_batch3_b2_room.png`、`scene_batch3_b2_cabinet.png`、`scene_batch3_warehouse_staging.png`、`scene_batch3_warehouse_fire.png`、`scene_batch3_warehouse_hatch.png`、`scene_batch3_warehouse_crates.png`、`scene_batch3_track_lanes.png`、`scene_batch3_vending.png`、`scene_batch3_bin.png`、`scene_batch2_lifebuoy.png`、`scene_batch2_parking.png`、`scene_batch2_wayfind.png`、`scene_batch2_wayfind_lake.png`、`scene_batch2_wayfind_south.png`；Humble 同名 `humble_scene_*.png`
- **后续视觉细节增强实测（2026-12-21 后续）**：
  - 细节：A 栋新增墙挂投影幕、挂钟、角落绿植与会议桌笔记本/文件；B 栋新增公告栏、挂钟、饮水机及桌面显示器/键盘/鼠标/主机/文件；C 栋新增实验室安全板、挂钟、操作台显示器/显微镜/试管架与废液桶；B2 新增白板、挂钟、演讲台与角落绿植；仓库新增打包台纸箱 2 个、钢桶 2 只、装卸门内侧黄黑防撞柱 2 根与警示门槛、墙挂安全板；C 栋西侧草坪新增 3 根旗杆彩旗；东岸栈桥旁水面新增低模小木船；`campus_scene` 仍为 9 个 OBJ 分组/9 个材质，总三角形 28,382（+1,958），图集仍 1 张 2048×1024（新增 10 个贴片），开放屋顶指标不变（`max_z=2.57`、高空遮挡≈216.6 m²）
  - 布置/碰撞：新增 36 个简化碰撞（452→**488 个 box**）；新增碰撞与既有 452 个及彼此两两无重叠；`door_clearance=pass` 与碰撞盒门洞净空断言通过；室内设备/绿植靠墙或置于桌面，避开门洞/地面标识/窗；仓库钢桶与防撞柱置于西南侧墙边与装卸门两侧，避开货架、货位与装卸通道；旗杆位于 C 栋西侧草坪并避开道路/树木/行人路径；小木船位于栈桥旁水面并避让栈桥/睡莲/岸桩
  - Jazzy 回归：全链路 `pass=true`（forward odom≈0.464、turn yaw≈0.497）；校园碰撞/性能 `pass=true`（RTF≈0.344、`/scan`≈3.5 Hz、相机≈9.9 Hz；树/看台/厢式车碰撞均通过）；撞室内售货机停 `(18.15,1.13)`；撞仓库防撞柱停 `y=-13.93`（预期≈-13.96）
  - Humble 回归：全链路 `pass=true`（forward odom≈0.816、turn yaw≈0.732）；校园碰撞 `pass=true`；性能实测 RTF≈0.887、`/scan`≈8.7 Hz、相机≈19.6 Hz；撞室内售货机停 `(18.1489,1.1301)`；撞仓库防撞柱停 `y=-13.9322`
  - 静态/一致性：两包各 79 个模型 `gz sdf -k` 全通过，三份世界仍 266 include，Classic 无 PBR 泄漏；脚本/图集/地面贴图字节一致，9 个 OBJ 行数一致（坐标差≤1e-4）
  - 截图：`scene_batch4_a_screen.png`、`scene_batch4_a_table.png`、`scene_batch4_a_plant.png`、`scene_batch4_b_desk.png`、`scene_batch4_b_cabinet.png`、`scene_batch4_c_equip.png`、`scene_batch4_b2_front.png`、`scene_batch4_b2_corner.png`、`scene_batch4_wh_packing.png`、`scene_batch4_wh_drums.png`、`scene_batch4_wh_dock.png`、`scene_batch4_wh_safety.png`、`scene_batch4_flags.png`、`scene_batch4_boat.png`；`scene_batch3_a_room/b_office/c_lab/b2_room.png` 等同步重拍；Humble 同名 `humble_scene_batch4_*.png`
- **建模精度优化（Batch 0–6）实测（详见 `docs/建模精度优化方案.md`）**：
  - 程序化几何/室内/仓库/建筑外壳/室外湖面：新增倒角盒、回转/放样、型材挤出与平滑法线工具，升级室内桌椅/书架/柜/设备/绿植、仓库托盘车/木箱/灭火器柜/钢桶/防撞柱/打包台、建筑窗台/窗楣/中梃/雨棚/卷帘门/落水管/空调格栅/百叶/壁柱/隅柱、旗杆波浪旗/放样木船/栈桥/指路牌等；`campus_scene` **51,922 三角形**、仍 9 OBJ / 9 材质、**488 个碰撞盒（XML 与 HEAD 逐项一致）**、`door_clearance=pass`、`max_z=2.57`、`high_h_area≈216.1–216.2 m²`
  - 货物与货架：8 类货物分角色网格视觉 + 5 套多色配色（`CARGO_COLORWAYS`），8 类货物 176–484 三角形（平均 305，112 实例 34,160 ≤45k 预算），`shelf_2tier` 552 三角形（14 实例），40 货物/112 include/14 货架；46 个货物/货架 SDF 的碰撞、惯性、`static`、模型名与落点与 HEAD 一致（物理签名不变）
  - 独立模型：22 个 Blender 模型合计 **24,844 三角形**（树 996/株平滑树冠、灌木 480、轿车 2,040/厢式车 2,104、湖亭 1,972、看台 1,272、高杆灯 1,216、野餐桌 1,400、长椅 1,072、车架 1,304、花箱 816、垃圾桶 1,360、盆栽 812、路灯 768、托盘 1,536、打包台 1,912、圆凳 636、岸石 180、芦苇 536、睡莲 732、球门 704）
  - 碰撞校准：`log/collision_audit.py` 审计 79 模型/581 碰撞体并输出 `log/verify/collision_audit_batch6.json`；湖岸礁石几何收进 0.60×0.42×0.30 规格、碰撞圆柱调整为半径 0.29/高 0.30；看台脚板与后栏杆收进规格；其余保持语义型简化碰撞（树干/灯杆/软植被/高处檐口/台面纸箱），双包碰撞签名哈希一致
  - 贴图：`campus_scene_atlas.png` 2048×1024→**4096×2048**（`ScaledDraw` 2× 矢量重绘 57 图块 + 7 标识，保留逻辑 UV 版面，`facade_details.obj` 447 面/1,788 UV 索引及范围有效）；`campus_map_v3.png` 2560×1696→**3840×2560**（底图保边放大 + 1.5× 矢量叠加）；图集 256,137 B、地面 13,104,444 B，双包字节一致
  - 静态/一致性：两包各 79 个模型 `gz sdf -k` 通过、`map.sdf`/`map.world` 各 266 include、Classic 无 PBR 泄漏；`build_campus_scene.py`/`build_campus_props.py`/`spec.py`/Blender 建模脚本双包字节一致，场景 9 OBJ 行数一致（坐标差≤1e-4）；`campus_scene` 零退化面/零法线/索引与 UV 均有效
  - 最终回归：Jazzy 全链路 `pass=true`（forward≈0.520、turn≈0.478）、校园碰撞 `pass=true`（树/看台停 y=4.635/厢式车均通过）、撞售货机 `(18.15,1.13)`、撞防撞柱 `(-15.15,-13.9323)`；校园性能 RTF≈0.439、`/scan`≈4.5 Hz、相机≈11.2 Hz（满足相对基线 15%/85% 门限）；Humble 全链路 `pass=true`（forward≈0.856、turn≈0.670）、校园碰撞 `pass=true`（看台 y=4.6349）、撞售货机 `(18.1511,1.13004)`、撞防撞柱 `(-15.1487,-13.9321)`；Classic 性能 RTF≈0.924、`/scan`≈9.2 Hz、相机≈19.8 Hz（RTF ≥0.75）
  - 验收截图：Jazzy `log/verify/final_jazzy/`、Humble `log/verify/final_humble/`（A/B/C/B2 室内、任务 3 货架两层/4 件、打包台/钢桶/装卸门/防撞柱、湖滨栈桥/木船/旗帜/指路牌/垃圾桶、停车区/看台/球门/高杆灯/树木）；锐度对比 `log/verify/batch5_tmp/atlas_sharpness_compare.png`、`ground_compare_road.png`

---

## 实时性优化（2026-12-23）

目标：无头 `gui:=false` 稳态 RTF ≥0.95、GUI `gui:=true` 稳态 RTF ≥0.90。
本方案不改变传感器频率（相机 30 Hz、激光 10 Hz、IMU 100 Hz）、话题、
分辨率、FOV、frame 与碰撞几何。

- **GPU 渲染路径**：`spawn_car.launch.py` 新增 `gpu:=auto|force|off`（默认
  `auto`）。检测到 `/dev/nvidia0` 与 NVIDIA EGL vendor 配置时，在启动
  Gazebo 前注入 `__NV_PRIME_RENDER_OFFLOAD=1`、
  `__GLX_VENDOR_LIBRARY_NAME=nvidia`、`__EGL_VENDOR_LIBRARY_FILENAMES=...`
  并把 `LIBGL_ALWAYS_SOFTWARE` 置 0；`gpu:=off` 可随时回退当前环境。
- **渲染开销**：相机 sensor `<visualize>false</visualize>`；`map.sdf`
  关闭全局阴影与太阳投影；`SceneBroadcaster` 降频为
  `<state_hertz>5</state_hertz>`、`<dynamic_pose_hertz>10</dynamic_pose_hertz>`。
- **物理与稳定性**：全部碰撞体不变；物理步长最终为 **3 ms / 333.33 Hz**
  （控制器仍 50 Hz），DART 保持默认 **ODE** 碰撞检测后端。
  > 曾尝试 `collision_detector=bullet` 降低 CPU，但该后端在轮胎圆柱-地面接触上
  > 不稳定：行驶时出现 roll ±1.8°、车体下沉约 5–20 mm、单侧轮抬离；恢复默认
  > ODE 后同速直行/转向的 roll/pitch/高度均为 0°，故撤回 Bullet。
- **启动时序与残留进程**：`wait_for_clock.py` 等 `/clock` 连续递增为正后再启动
  控制器；`cleanup:=true`（默认）在启动前清理同一 `GZ_PARTITION` 的残留
  `gz sim` 进程，避免关闭/异常中断后旧服务器保留旧车位或导致控制器重复加载；
  `cleanup:=false` 可关闭清理。
- **行人驱动**：`pedestrian_patrol_gz.py` 启动时自动探测
  `/world/map/set_pose_vector`，将 10 名行人 10 Hz 的 10 次单姿态请求合并为
  1 次 `Pose_V` 批量请求，并缓存服务发现结果；无该服务时自动回退原
  `/set_pose` 循环，路径/速度/相位不变。
- **性能探针**：`tools/perf_probe.py`（安装为
  `ros2 run smart_car_description_jazzy perf_probe.py`）在隔离的
  `ROS_DOMAIN_ID`/`GZ_PARTITION` 中测量稳态 RTF、`/scan`/相机/IMU 实际 Hz，
  并记录 `nvidia-smi` 状态和进程是否出现在独显列表。示例：

```bash
python3 src/jazzy/smart_car_description_jazzy/tools/perf_probe.py \
  --role jazzy --duration 30 --warmup 5 --json log/perf/jazzy_headless.json
# GUI（宿主机有可用 DISPLAY）：
python3 src/jazzy/smart_car_description_jazzy/tools/perf_probe.py \
  --role jazzy --gui --duration 30 --warmup 5 --json log/perf/jazzy_gui.json
```

2026-12-23 宿主机 RTX 4060 最终稳定配置（ODE + 3 ms + `gpu:=auto`）实测：

| 模式（20 s 稳态，单实例低负载） | RTF | `/scan` | 相机 | 目标 |
|:---|:---:|:---:|:---:|:---:|
| 无头 `gui:=false` | **0.9853** | 9.85 Hz | 29.55 Hz | ≥0.95，通过 |
| GUI `gui:=true` | **0.9852** | 9.85 Hz | 29.55 Hz | ≥0.90，通过 |

功能回归：`verify_jazzy.py` **pass=true**（前进/转向/停稳/传送/相机读牌/行人）、
`verify_jazzy_campus.py` **pass=true**（树/看台/厢式车碰撞与截图）、
Humble/Classic `verify_humble.py`（Docker + xvfb）**pass=true**。
`campus_scene` 移除/添加检查与三车碰撞停点均保持；无头 `/imu/data`≈98 Hz
（100 Hz 配置未改）。宿主同时运行其他仿真/高负载时 RTF 会明显下降
（曾测到无头≈0.91、GUI≈0.77），建议每次只运行一套仿真。
相机前移至 `camera_joint x=0.185` 后，前视自遮挡消除（见车模章节）；
相机读取信息牌回归 `board_camera std≈50.3` 正常。
自动化沙箱（无 GPU、软件渲染）仅用于相对对比与 CPU 剖析：全量优化后无头
软件 RTF≈0.627–0.659（优化前约 0.36–0.44）。GUI 曾遇到一次启动时 ROS
`/clock` 桥接缺失，重启后正常；若遇到同样启动竞态重新 launch 即可。

## 已知限制

- 以下为 2026-12-23 优化前、无 GPU 软件渲染环境的历史数据：
  P0 家具网格版约 RTF 0.61–0.68；
  加视觉增强包（`campus_scene`）后约 RTF 0.33–0.51；再加 P2 校园地标、P3 湖岸/
  停车细节、开放屋顶与三批建筑/室内外细节后实测 RTF ≈0.33–0.51、`/scan` ≈3.2–5.1 Hz、相机 ≈8.9–14.7 Hz；
  瓶颈是整体负载。现有默认 `gpu:=auto` 会把渲染切到可见独显，Jazzy 物理
  已调整为 2 ms/500 Hz；目标是出现画面/性能回退时用上面的 perf_probe
  重新记录无头/GUI 数据（详见 `docs/仿真实时性优化方案.md`）。
- 货物已改为 `static`（见上文「货物为 static」）。若将来需要货物可被推动，
  把 `spec.py` 的 `CARGO_STATIC` 改回 `False` 后重跑生成脚本，
  但要预期实时因子掉到约 0.28、`/scan` 掉到约 2.8 Hz。
- 请先通过 `apt` 安装 `ros-jazzy-ros2-controllers` 与 `ros-jazzy-ackermann-steering-controller`。
- 当前生效贴图 `campus_map_v3.png` 由用户底图 `campus_map_v2.png` 经 `build_campus_scene.py` 生成；
  v2 底图原样保留，旧简化贴图及其生成工具已清理。
