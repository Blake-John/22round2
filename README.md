# 智能车队创意组二轮考核 · 参赛基础包（驿路通达 v3）

面向第 22 届全国大学生智能汽车竞赛创意组的校内二轮选拔考核 ROS 2 仿真基础工作空间。

本分支仅包含**题目基础仿真包**与**正式赛题/选手文档**，供参赛同学拉取开发。

---

## 1. 文档导航

| 文档 | 内容 |
| :--- | :--- |
| [`docs/正式赛题.md`](docs/正式赛题.md) | 比赛背景、赛场布局、主线任务（任务 1–9）、完成判断依据与 120 分评分体系 |
| [`docs/选手接口说明.md`](docs/选手接口说明.md) | 全部传感器话题、控制接口、任务汇报话题与 `/cargo/deliver` 服务 JSON 契约 |

---

## 2. 工作空间目录（两套环境二选一）

| 包名 | 目录 | 适用 ROS 2 / 仿真器 |
| :--- | :--- | :--- |
| `smart_car_description_jazzy` | `src/jazzy/smart_car_description_jazzy/` | **ROS 2 Jazzy + Gazebo Sim 8 (Harmonic)**（Ubuntu 24.04） |
| `smart_car_description` | `src/gazebo/smart_car_description/` | **ROS 2 Humble + Gazebo Classic 11**（Ubuntu 22.04） |

> ⚠️ 两套仿真包话题名基本一致，请根据自己电脑系统二选一编译启动，不要同时运行。

---

## 3. 快速开始

### 方案 A：Ubuntu 24.04 + ROS 2 Jazzy

```bash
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

source /opt/ros/jazzy/setup.bash
colcon build --packages-select smart_car_description_jazzy
source install/setup.bash

ros2 launch smart_car_description_jazzy spawn_car.launch.py
# 可选无界面模式：
# ros2 launch smart_car_description_jazzy spawn_car.launch.py gui:=false
```

### 方案 B：Ubuntu 22.04 + ROS 2 Humble（Gazebo Classic 11）

```bash
sudo apt install -y \
  ros-humble-gazebo-ros-pkgs \
  ros-humble-gazebo-ros2-control \
  ros-humble-ros2-controllers \
  ros-humble-ackermann-steering-controller \
  ros-humble-robot-state-publisher \
  ros-humble-joint-state-publisher \
  ros-humble-xacro \
  python3-pillow

source /opt/ros/humble/setup.bash
colcon build --packages-select smart_car_description
source install/setup.bash

ros2 launch smart_car_description spawn_car.launch.py
```

> 也可以在仓库根统一补齐 ROS 依赖：`rosdep install --from-paths src --ignore-src -r -y`。

---

## 4. 关键话题与接口差异提示

- **传感器话题**：
  - `/scan`（`sensor_msgs/msg/LaserScan`，10 Hz）
  - `/camera/image_raw`（`sensor_msgs/msg/Image`，`640×480` RGB）
  - `/odom`（`nav_msgs/msg/Odometry`）与 `/tf`
  - `/imu/data`（`sensor_msgs/msg/Imu`，100 Hz；Jazzy 与 Humble 两版均内置）
- **运动控制 `/cmd_vel`**：
  - **Jazzy 版**：接收标准 `geometry_msgs/msg/Twist`（内置 `twist_to_twist_stamped` 中继）。
  - **Humble 版**：`ackermann_controllers.yaml` 配置 `use_stamped_vel: true`，`/cmd_vel` 接收 `geometry_msgs/msg/TwistStamped`。
- 选手汇报话题与 `/cargo/deliver` 交付服务格式请严格按 [`docs/选手接口说明.md`](docs/选手接口说明.md) 实现。
