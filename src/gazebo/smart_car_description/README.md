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
| 道具模型 | 79 个目录：`shelf_2tier` ×1、`my_ground_plane` ×1、`info_board` ×1（已降矮至 `z=0.60 m`）、`traffic_cone` ×1、8×5 货物 40 个、废弃 `cargo_box_*` ×5、**路面低矮目标 3 类 + 路口交通标志牌 4 个**、**校园环境家具 10 个模型**、**校园视觉增强场景 1 个**、**校园地标 + 湖岸/停车细节 12 个模型** | Jazzy，已转 SDF 1.7 + OGRE1 |
| 冻结契约 | `props/spec.py`（尺寸/坐标/摆放规则/路况目标/行人路线唯一来源） | Jazzy `props/` |
| 导入脚本 | `props/import_props.py`（只写 `map.world`，支持 `--block random`）、`props/make_board_texture.py`、`props/make_road_textures.py` | Jazzy，已适配 |
| 动态行人 | **10 个 kinematic 行人（`pedestrian_00..09`，高 `0.50 m`）**：由 `scripts/pedestrian_patrol.py` 通过 `libgazebo_ros_state.so` (`/set_entity_state`) 驱动闭环巡逻 | Classic 11 专有适配 |
| IMU | `imu_link`（base_link 上方 z=0.06）与传感器噪声参数；Classic 由 `libgazebo_ros_imu_sensor.so` 发布 `/imu/data`（100 Hz，frame_id=`imu_link`） | 与 Jazzy 对齐 |
| 建模脚本 | `tools/blender/build_cargo.py`、`export_sdf.py`；`tools/blender/build_campus_meshes.py`（生成校园家具 OBJ/MTL）；`tools/blender/build_campus_landmarks_meshes.py`（生成地标/湖岸/车辆 OBJ/MTL）；`props/build_campus_props.py`（生成校园家具/地标/湖岸/车辆 SDF 1.7）；`props/build_campus_scene.py`（地面细节贴图 v3 + 建筑立面/远景场景） | Jazzy，已适配 |
| 地图布局 | `worlds/map.world`（柔和太阳光照 + 14 货架 + 112 货物 + 信息牌 + 7 锥桶随机封路 + 4 低矮目标 + 4 交通标志牌 + 10 行人 + 53 树 + 16 灌木 + 6 长椅 + 3 垃圾桶 + 8 路灯 + 4 盆栽 + 4 仓库家具 + 13 校园地标 + 16 湖岸/停车细节） | `import_props.py` 生成 |
| 地面贴图 | 底图 `campus_map.png`（v2，黄色引导线 + 14 灰块位）→ 生成生效 `campus_map_v3.png`（地面细节 + 家具软阴影） | Jazzy |
| 赛题文档 | `docs/正式赛题.md`、`docs/选手接口说明.md` | 工作区同步 |
| 构建/启动 | `CMakeLists.txt` 安装 `scripts/pedestrian_patrol.py`、`package.xml` 补 `rclpy/gazebo_msgs`、launch 含 `gui`、`yaw` 与默认出生点 `(-6.57,-13.5,0.0)`（朝北 `+90°`，轮胎直接落地） | 本包 |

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
中以 1 个 include 存在；开放屋顶（方案 A）、含三批新增立体细节简化碰撞、全静态、关闭投影，
不改变 `sc_world` 墙体碰撞与任务路径：

- **墙体与门洞正确解析**：逐 link 读取 `sc_world` 全部 114 个 collision box
  （109 段全高墙 + 5 段门过梁），应用 model/link/child 位姿与 yaw；门洞按相邻墙段真实净开口
  生成，过梁只画在 z=2.0–2.5 m，5 个门洞净空（A/B/C 0.90 m、仓储下层 2.16 m、仓储东门 1.26 m）
  均无立面几何侵入（生成期三角形-SAT 自动断言 `door_clearance=pass`）
- **建筑立面与完整外壳**：两侧粉刷/工业混凝土墙面、深色墙裙、浅色腰线/壁柱/女儿墙压顶；
  每扇窗带窗台/窗楣/侧边窗套；5 个门洞加门框、门楣、门槛石、蓝色雨棚与雨棚牛腿；
  A/B/C/仓储/下层 B 共 8 块中英标识牌（A/B/C/仓储下层/仓储东门牌位于门头雨棚前缘，
  仓储/下层 B 副牌位于实墙）；160 扇窗与 8 块牌共用 1 张 `campus_scene_atlas.png`
  （Classic 用 OGRE script，Jazzy 用 PBR albedo_map，无 PBR 混入 Classic）
- **开放屋顶（方案 A）**：移除全部平屋面板与屋顶空调/通风机组（`roof_rects=0`、`roof_units=0`），
  保留女儿墙压顶（z=2.50–2.57 m）及约 0.20 m 外挑檐口/排水沟环（z=2.42–2.50 m），
  落水管顶部接入檐沟；内部向俯视敞开；校验 `max_z=2.57`、高空水平遮挡面积≈216.6 m²
- **第一批建筑细节**：A/B/C 门洞双扇开启门扇 + 门垫 + 雨棚下双灯；仓储下层/东门卷帘箱、
  导轨、黄黑警示带、防撞垫；12 个遮阳篷、10 个窗下花箱、10 组窗侧百叶/窗扇、
  8 根窗间竖向装饰条、15 根建筑转角隅柱、3 个海报框、4 盏仓库外墙灯、2 组线管/接线盒、
  3 个百叶通风口；图集新增 `hazard` / `flowerbox` / `vent` / `poster_a/b` / `lamp_lens` 贴片
- **第二批校园细节**：8 盏既有路灯道旗；停车位 3 个限位器与 01/02/03 地面编号；
  运动场 4 个角旗、北侧记分牌与看台间既有长椅遮阳棚；东岸木栈桥、固定在栈桥北侧护栏外的
  救生圈挂板、2 根岸桩、8 株粉/白立体睡莲；3 个三向指路立牌（C 广场、湖西北岸桥头草地、
  下层 B 北入口步道旁草地）；A/B/C/仓储/B2 五个低对比度地面区域色块标识。
  图集新增 `banner_a/b` / `wayfind_a/b` / `scoreboard` / `bay_1–3` / `floor_ids` /
  `lily_pink/white` 及花瓣子区贴片
- **第三批室内与场地细节**：A 栋会议室长桌 + 4 椅 + 靠东墙书架、B 栋靠北墙办公桌 + 椅 + 文件柜、
  C 栋操作台 + 2 凳 + 靠北墙储物柜、下层 B 培训桌 + 4 椅 + 靠南墙柜；仓库装卸门西侧设置
  「暂存区」警示贴片，手动托盘车与木箱堆集中停放在暂存区内/旁，南墙上方保留壁挂灭火器柜；
  C 栋门厅内靠南墙新增自动售货机、看台长椅/遮阳棚旁新增双分类垃圾桶；运动场新增 1–4 道次号。
  图集新增 `vending` / `books` / `fire_cab` / `floor_hatch` / `track_lanes` 贴片（另保留 `floor_line` 备用）
- **后续视觉细节增强**：A 栋墙挂投影幕/挂钟/绿植与会议桌笔记本；B 栋公告栏/挂钟/饮水机与
  显示器/键盘/主机；C 栋实验室安全板/挂钟/显示器/显微镜/试管架与废液桶；B2 白板/挂钟/
  演讲台/绿植；仓库打包台纸箱、2 只钢桶、2 根装卸门防撞柱与警示门槛、墙挂安全板；
  C 栋西侧草坪 3 根旗杆彩旗；东岸栈桥旁低模小木船。图集新增 `slide_screen` / `whiteboard` /
  `notice_board` / `safety_board` / `monitor_ui` / `clock_face` / `flag_a–c` / `hazard_post`
- **简化碰撞（488 个 box）**：三批及后续新增立体细节及门框/雨棚/牛腿/门头牌、落水管、壁挂空调、
  檐口写入 `campus_scene/model.sdf` 的 `<collision>`（简化 box）；第二批道旗、限位器、
  角旗、记分牌、遮阳棚、栈桥、救生圈挂板、2 根岸桩、睡莲与指路牌同样带简化碰撞；
  第三批桌椅、书架、柜、托盘车、木箱堆、灭火器柜、售货机与垃圾桶同样带简化碰撞；
  后续墙面板、桌面设备、绿植、饮水机、演讲台、钢桶、防撞柱、纸箱、旗杆与木船等新增
  36 个简化碰撞；
  三角面/碰撞盒门洞净空断言均通过；平面门垫/编号/地面标识/导引线贴片、窗玻璃、壁面标识及薄装饰线脚不单独加碰撞
- **地面细节**（`campus_map_v3.png`）：草地草叶/小花/割草条纹、沥青颗粒/裂缝/井盖、
  仓库地坪伸缩缝、铺装砖缝、湖岸湿边/浪花/荷叶/卵石/涟漪、94 个家具烘焙软阴影
- **远景与天空**：边界 70 棵低模远景树线（3 个共享材质 OBJ），背景天空改为浅蓝 `0.58 0.74 0.90`
- 依赖 `python3-pil`、`python3-numpy`；标识字体优先 Noto Sans CJK SC，缺失时退回 Droid/DejaVu

---

### 校园地标（P2：体育场 / 湖滨 / 广场，全部带简化碰撞）

由 `tools/blender/build_campus_landmarks_meshes.py` 生成 OBJ/MTL，
`props/build_campus_props.py` 依据 `props/spec.py` 第 9 节生成 SDF 1.7（无 PBR），
共 **7 个模型 / 13 个 include**，全部 `static`、`<cast_shadows>false</cast_shadows>`：

| 类别 | 模型 | 数量 | 布置与碰撞 |
|:---|:---|:---:|:---|
| 足球门 | `campus_soccer_goal` | 2 | 白色前框/后框/侧斜梁 + 细杆网；尺寸 1.00×0.40×0.72 m，对准底图涂装球门框（左门 `(-21.05, 10.33, 0°)`、右门 `(-10.30, 10.33, 180°)`）；前立柱/横梁圆柱 + 后/侧网薄箱碰撞，正面开口可进 |
| 看台 | `campus_bleacher` | 2 | 三排木板座面/踏步 + 钢架/斜撑/后栏杆；跑道南侧绿带；整体盒碰撞 |
| 体育场高杆灯 | `campus_stadium_light` | 4 | 混凝土基础 + 变径钢杆（约 3.09 m）+ 横担 + 4 泛光灯头/发光面；体育场四角；底座圆柱碰撞 |
| 湖滨亭 | `campus_lake_gazebo` | 1 | 八角木台基/踏步/八柱/七面栏杆/攒尖屋顶木肋宝顶；湖东北岸草坪；圆柱碰撞 `r=0.78 m` |
| 野餐桌 | `campus_picnic_table` | 1 | 三块桌面木板 + 双长凳 + A 字腿/托梁/螺栓；湖西岸草坪；整体盒碰撞 |
| 自行车架 | `campus_bike_rack` | 1 | 双底梁 + 4 倒 U 环 + 钢底板；C 栋南侧铺装；整体盒碰撞 |
| 花箱 | `campus_planter_box` | 2 | 石质箱体/压顶/深色基座/种植土/分面叶丛 + 黄花；C 栋南侧与西侧；箱体碰撞 |

位置均已按底图/墙体/既有道具/门洞/信息牌视线/行人/封路候选/新地标两两净空校核。

---

### 湖岸石草与停放车辆（P3，全部带简化碰撞）

同一套 `tools/blender/build_campus_landmarks_meshes.py` 生成 OBJ/MTL，
`props/build_campus_props.py` 按 `props/spec.py` 第 10 节生成 SDF 1.7，
共 **5 个模型 / 16 个 include**：

| 类别 | 模型 | 数量 | 布置与碰撞 |
|:---|:---|:---:|:---|
| 湖岸礁石 | `campus_shore_rock` | 4 | 3 块分面漂石 + 2 枚卵石；湖岸绿带；圆柱碰撞 `r=0.24 m` |
| 湖岸芦苇 | `campus_shore_reeds` | 5 | 16 根弯曲细叶 + 3 支香蒲穗；湖岸；小圆柱碰撞 `r=0.15 m` |
| 水面睡莲 | `campus_water_lily` | 4 | 5 片浮叶 + 2 朵粉莲/黄花心；开阔水面；薄圆柱碰撞 |
| 停放小型车 | `campus_parked_car` | 2 | 青绿两厢车；东侧停车位 y=2.36/7.50；整车包围盒碰撞 |
| 停放厢式车 | `campus_parked_van` | 1 | 米白车身 + 青色腰线厢式车；东侧停车位 y=6.26；整车包围盒碰撞 |

---

### 车模视觉升级（车顶平装激光雷达 + 前风挡摄像头）

`urdf/smart_car.urdf.xacro` 的视觉网格由 `props/build_smart_car_model.py`
（与 Jazzy 包字节一致的 Blender 4.0 无头脚本）生成到 `meshes/smart_car/`：

- 车体视觉包络保持 `0.45 × 0.22 × 0.12 m`，替换为蓝色车壳/座舱/深色包围与侧裙/
  轮拱/车窗/灯组/后视镜/门把手/牌照/侧饰条与多辐合金轮毂；
- **激光雷达低矮平装车顶**：`lidar_joint` 为 `(-0.025, 0, 0.074)`（离地 `0.184 m`），
  外壳约 `24 mm` 高、直接落在车顶 `z=0.060` 上，无抬升基座/雷达塔，仅一圈齐平密封胶圈；
- **摄像头集成到前机盖前端中央**：`camera_joint` 为 `(0.185, 0, 0.034)`、`rpy=(0, -3°, 0)`
  （离地 `0.144 m`，上仰 3°；前移至 `0.185` 避免车体进入 `near=0.05 m` 造成自遮挡），`camera_optical_joint` 仍为 `rpy=(-π/2, 0, -π/2)`；
  外观为与机盖同色的低矮传感隆起 + 嵌入的深色摄像头模组；摄像头外壳仍在原
  `0.03×0.06×0.03 m` 内、雷达视觉 `r=0.04 m`；机盖传感隆起最高点离地 `0.156 m`，
  低于雷达扫描面 `0.184 m`；雷达扫描面仅有自身 `r=0.04 m` 外壳（`range_min=0.12 m` 内），
  360° 无遮挡；
- 车体连接逻辑：前/后同色保险杠壳体、一体门槛与轮拱收口、内凹深色轮眉 + 外凸同色
  翼子板唇、融入后顶的扰流板、贴合座舱斜率的前后风挡与随形雨刮；另含机盖棱线、
  门缝线、充电口、导流口、轮毂螺栓、高分段车身/车轮/传感器曲面等细节；
  sensor 插件、frame_id、内参和碰撞几何均未改动；
- 四轮视觉半径 `0.05 m`、宽 `0.03 m`，与轮碰撞圆柱一致；除相机/雷达固定安装位和
  前轮中心/转向几何修正外，其余 `<joint>`、全部 `<collision>`、`<inertial>` 与
  `<gazebo>` 配置逐项不变；
- 四轮中心均在 `y=±0.09 m`，前/后轮距均为 `0.18 m`（轴距 `0.28 m`）；转向轴穿过前轮中心，
  无内缩偏移；`front_wheel_track` / `rear_wheel_track` 均配置为 `0.18 m`；
- 重新生成：`blender -b --python props/build_smart_car_model.py`（双包脚本字节一致）；
  `CMakeLists.txt` 已将 `meshes/` 安装到 `share/smart_car_description/`。

---

## 2. Gazebo Classic 11 适配（关键，别漏）

Jazzy 侧模型是 gz-sim 8 的 SDF 1.9 + ogre2 PBR，**Classic 11 不认**。移植时逐项处理：

| 差异 | Jazzy（gz-sim 8） | 本包（Classic 11） |
|:---|:---|:---|
| SDF 版本 | 48 个模型 `version="1.9"` | **全部降为 `1.7`**（`my_ground_plane` 原为 1.6 保持） |
| PBR 材质 | `<pbr><metal><albedo_map>`（信息牌/锥桶/地面） | **移除全部 `<pbr>` 块**；仅保留 ambient/diffuse |
| 牌面与路牌贴图 | `albedo_map` 直引 PNG | 改用 OGRE `.material` script：`InfoBoard/Face`（`info_board.material`）与 `RoadSign/{Slow,Ped,Dock,Keep}`（`road_sign_*.material` + 独立贴图名 `road_sign_*.png`） |
| 动态行人驱动 | Jazzy 下用 `scripts/pedestrian_patrol_gz.py` 调用 `/world/map/set_pose`（确定性闭环，不再用 `TrajectoryFollower` 物理推力） | Classic 11 下用 `<plugin name="gazebo_ros_state" filename="libgazebo_ros_state.so"/>` + `scripts/pedestrian_patrol.py` 调用 `/set_entity_state`（本包） |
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
├── launch/spawn_car.launch.py   # 默认出生点 (-6.57,-13.5,0.0)，朝北 +90°
├── scripts/
│   ├── pedestrian_patrol.py      # /set_entity_state 闭环驱动 10 名行人
│   └── odom_covariance_relay.py  # /odom_raw -> /odom（补正 pose/twist 协方差）
├── urdf/smart_car.urdf.xacro    # Classic 原生 ray/camera 插件 + IMU 传感器与插件
├── worlds/
│   ├── map.world           # SDF 1.7，已注入 265–266 个 include（含 94 校园家具 + 1 视觉场景 + 13 地标 + 16 湖岸/停车；默认 north_road 266；lake_east 265）
│   ├── my_ground_plane/    # campus_map.png（v2 底图）+ campus_map_v3.png（生效）；ogre1 .material script
│   ├── shelf_2tier/ info_board/ traffic_cone/
│   ├── cargo_<type>_<color>/  # 8 类 × 5 色 = 40 个
│   ├── campus_*/           # 10 个校园家具模型（SDF 1.7 + meshes/*.obj + *.mtl，带简化碰撞）
│   ├── campus_scene/       # 校园视觉增强场景（9 个 OBJ + 图集；开放屋顶，三批细节，含简化碰撞）
│   ├── campus_soccer_goal/ 等 7 个  # 校园地标：球门/看台/高杆灯/湖亭/野餐桌/车架/花箱
│   ├── campus_shore_rock/ 等 5 个   # 湖岸石草与停车细节：礁石/芦苇/睡莲/小车/厢式车
│   └── cargo_box_*/        # 5 个废弃纯色方块（保留但不引用）
├── props/
│   ├── spec.py             # 冻结合同（唯一尺寸/坐标来源）
│   ├── import_props.py     # 只写 map.world
│   ├── build_campus_props.py # 生成 10 个校园家具 + 7 地标 + 5 湖岸/车辆 SDF（引用 meshes/*.obj）
│   ├── build_campus_scene.py # 地面细节 v3 + 立面/门窗/标识/远景场景生成器
│   └── make_board_texture.py
├── tools/blender/          # build_cargo.py / export_sdf.py / build_campus_meshes.py / build_campus_landmarks_meshes.py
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
# 默认加载 worlds/map.world，出生点 (-6.57,-13.5,0.0)，朝北 +90°；base_footprint 位于轮胎接地面
```

重新生成道具布局（改 `spec.py` 后）：
```bash
python3 props/import_props.py            # 幂等，只替换 map.world 的 PROPS 块
blender -b --factory-startup -P tools/blender/build_campus_meshes.py  # 校园家具 OBJ/MTL（29 个 OBJ）
blender -b --factory-startup -P tools/blender/build_campus_landmarks_meshes.py  # 12 个地标/湖岸/车辆 OBJ/MTL
python3 props/build_campus_props.py      # 重新生成 10 个校园家具 + 12 个地标/湖岸/车辆 SDF
python3 props/build_campus_scene.py      # 重新生成地面 v3 + 立面/标识/远景场景
python3 props/make_board_texture.py      # 换牌面文字后重生成贴图
```

### 实时性优化（2026-12-23）

- `launch/spawn_car.launch.py` 新增 `gpu:=auto|force|off`（默认 `auto`）：
  检测到 `/dev/nvidia0` 与 NVIDIA EGL vendor 配置时为 Gazebo/Ogre 注入
  独显 PRIME/EGL offload 环境变量，`gpu:=off` 可关闭；不改变任何传感器。
- 新增 `cleanup:=true|false`（默认 `true`）：启动前清理同一
  `GAZEBO_MASTER_URI` 下残留的 `gzserver/gzclient`，避免异常关闭后旧仿真
  保留车位或重复加载控制器；同时新增 `/clock` 稳定门控再启动控制器。
- 相机 sensor `<visualize>false</visualize>`（仅去掉 GUI 可视化叠加）；
  `worlds/map.world` 关闭场景阴影与太阳投影；传感器频率/话题/几何不变。
- `tools/perf_probe.py`（安装为
  `ros2 run smart_car_description perf_probe.py`）用于在隔离环境中测量
  稳态 RTF、`/scan` 与相机实际频率并记录 GPU 进程可见性：

```bash
python3 src/gazebo/smart_car_description/tools/perf_probe.py \
  --role classic --duration 30 --warmup 5 --json log/perf/classic_headless.json
```

2026-12-23 在 `ros:humble-ros-base-jammy` Docker + Xvfb 回归：
`verify_humble.py` `pass=true, failures=[]`（前进 odom≈0.938、转向 yaw≈1.031、
相机读牌 `std≈55.9`）。Classic 保持 1 ms ODE 物理与全部碰撞几何，
传感器频率/话题不变；阴影关闭与 `gpu:=auto` 在无独显容器内自动跳过且不报错。

完整方案与验收标准见 [`docs/仿真实时性优化方案.md`](docs/仿真实时性优化方案.md)。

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
- `import_props.py` 幂等注入 `map.world`（14 货架 + 112 货物 + 1 牌 + 7 锥桶 + 4 路面目标 + 4 路牌 + 10 行人 + 53 树 + 16 灌木 + 6 长椅 + 3 垃圾桶 + 8 路灯 + 4 盆栽 + 4 仓库家具 + 1 视觉增强场景 + 13 校园地标 + 16 湖岸/停车细节，共 266 个 include）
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
  - 新增 10 个 `campus_*` 模型（SDF 1.7，Blender 4.0 无头生成 29 个材质分组 OBJ + MTL，10 类简化碰撞）、94 个 include；全部模型通过 `gz sdf -k`，`map.world` 共 266 个 include 正常加载，Classic 正确显示 OBJ/MTL
  - 树碰撞实测：小车从 `(10.14, -0.50)` 朝北驶向 `(10.14, 0.30)` 的树，最终停在 `y≈-0.015`（预期接触位置约 `-0.005`），未穿树
  - 相机实测可见分面树冠/枝干、板条长椅、带肋垃圾桶、六角灯笼路灯、盆栽叶片、打包台/钢腿/纸箱、四脚凳、托盘堆；A 栋门洞与信息牌仍完整可读
  - 性能对比（Xvfb 无头）：网格版加家具 RTF≈0.94、`/scan`≈9.2 Hz、相机≈25.2 Hz；同机 142 include 基线 RTF≈0.97、`/scan`≈9.7 Hz、相机≈24.5 Hz（吞吐同量级）
- **2026-12-20 校园视觉增强（P1）实测**：
  - 新增 `campus_scene` 1 个模型（9 个共享材质 OBJ、0 碰撞、全静态、无投影）+ 地面贴图 `campus_map_v3.png`；`map.world` 共 266 个 include，全部 79 个模型通过 `gz sdf -k`
  - `props/build_campus_scene.py` 在容器内（`python3-pil` + `python3-numpy`）运行通过；Classic 正确加载 OGRE 图集材质、粉刷/混凝土立面、墙裙/腰线/壁柱、152 扇窗、5 块中英标识牌、70 棵远景树线及浅蓝天空
  - 全链路无头实测通过：`spawn_car.launch.py gui:=false`、控制器 `active`、`/cmd_vel` 驱动、里程计/协方差、行人、信息牌 OCR 场景均正常；树碰撞仍停在 `y≈-0.015`
  - 性能对比（Xvfb）：P1 场景包 RTF≈0.90、`/scan`≈8.9 Hz、相机≈21.7 Hz；同机 P0 家具版（236 include）RTF≈0.94、`/scan`≈9.2 Hz、相机≈24.6 Hz（RTF 约 -4%）
- **2026-12-21 校园地标（P2）实测**：
  - 新增 7 个地标模型 / 13 个 include（2 球门 + 2 看台 + 4 高杆灯 + 1 湖滨亭 + 1 野餐桌 + 1 车架 + 2 花箱）；Classic 与 Jazzy 包内 OBJ/MTL/SDF 对齐，全部 79 个模型通过 `gz sdf -k`，`map.world` 共 266 个 include 正常加载
  - 13 个位置通过底图颜色/道路/水体/墙体/既有道具/门洞/信息牌视线/行人路径/封路候选/两两净空校核（`ALL_OK True`）
  - 看台碰撞实测：小车从 `(-19.0, 3.6)` 朝北驶向看台，停在 `y=4.635`（看台南沿 4.87 m - 车半长 0.225 m 预期约 4.645）；树碰撞仍停在 `y≈-0.015`，未穿透
  - 相机实测：球门/看台/高杆灯/湖滨亭/野餐桌/自行车架/花箱在 Classic 正确显示，信息牌仍完整可读；全链路（控制器/驱动/里程计/协方差/行人/OCR 场景）通过
  - 性能对比（Xvfb）：P2 地标包 RTF≈0.874、`/scan`≈8.6 Hz、相机≈20.1 Hz；同机 P1 场景包（237 include）RTF≈0.874、`/scan`≈8.6 Hz、相机≈18.0 Hz（无显著额外开销）
- **2026-12-21 湖岸石草与停放车辆（P3）实测**：
  - 新增 5 个模型 / 16 个 include（4 礁石 + 5 芦苇 + 4 睡莲 + 2 小型车 + 1 厢式车）；`map.world` 共 266 个 include，全部 79 个模型通过 `gz sdf -k`，Classic 正确加载全部 OBJ/MTL
  - 16 个位置全部通过底图/道路/水体/墙体/既有道具/门洞/信息牌视线/行人/封路候选/两两净空校核（`ALL_OK True`）
  - 厢式车碰撞实测：小车从 `(23.35, 6.26)` 朝东驶向厢式车，停在 `x≈23.765`（预期约 23.775），确认整车盒碰撞生效
  - 相机抽检：礁石/香蒲芦苇/睡莲/停放小车与厢式车正常显示；信息牌仍可完整读取，全链路验证通过
  - 性能对比（Xvfb）：P3 湖岸/停车包 RTF≈0.861、`/scan`≈8.6 Hz、相机≈19.2 Hz；同机 P2 场景包（250 include）RTF≈0.873、`/scan`≈8.6 Hz、相机≈19.3 Hz（无显著额外开销）
- **2026-12-21 建筑外壳与球门对齐重建实测**：
  - 球门与贴图涂装对齐：球门网格包围盒 0.46×1.08×0.75 m；左门世界范围 x≈`[-21.47, -21.01]`、y≈`[9.79, 10.87]`，右门 x≈`[-10.34, -9.88]`、y≈`[9.79, 10.87]`，与底图涂装框对齐；`map.world` include pose 同步更新，include 数仍为 266
  - 门洞遮蔽修复：A/B/C/仓储下层/仓储东门 5 个净空盒全部 `door_clearance=pass`；A/B/C 0.90 m 门洞视觉完全贯通，门框/雨棚/门头牌均位于洞口外；原遮挡门洞的 A/C 实墙牌已改挂门头雨棚
  - 建筑外壳：生成 109 段全高墙 + 5 段过梁、160 扇窗、8 块标识牌、168 个屋顶矩形/挑檐、4 台屋顶机组、5 台壁挂外机、14 根落水管、5 套门框/雨棚/门槛；`campus_scene` 仍为 9 个 OBJ 分组/9 个材质，共约 20.2k 三角形，无碰撞、无投影（该轮屋顶现已被下一轮方案 A 开放屋顶替代）
  - Classic 验证：`verify_humble.py` 全链路 `pass=true`；`verify_humble_campus.py` 树/看台/厢式车碰撞 `pass=true`；性能实测 RTF≈0.960、`/scan`≈9.7 Hz、相机≈19.7 Hz；Jazzy 同步全链路与校园验证 `pass=true`
  - 截图：`log/verify/humble_scene_door_a.png`、`humble_scene_door_b.png`、`humble_scene_door_c.png`、`humble_scene_stadium_goal.png`、`humble_scene_warehouse.png` 等按新场景重拍
- **开放屋顶（方案 A）与第一批建筑细节实测（2026-12-21）**：
  - 屋顶隐藏：`roof_rects=0`、`roof_units=0`，`max_z=2.57 m`，高空水平遮挡面积≈216.6 m²（仅檐口/女儿墙压顶）；Classic `humble_scene_warehouse.png` 可见开放天空与内部货架/家具
  - 第一批细节：12 遮阳篷、10 花箱、10 组百叶/窗扇、3 海报框、8 窗间装饰条、15 转角隅柱、4 仓库壁灯、2 线管+接线盒、3 百叶通风口、5 套门垫/雨棚灯、6 扇开启门扇、2 套仓库卷帘（卷帘箱/导轨/警示带/防撞垫）；`campus_scene` 仍为 9 个 OBJ 分组/9 个材质，约 22.7k 三角形
  - 碰撞与通行：`campus_scene/model.sdf` 生成 359 个简化 `<collision>` box；Classic 撞 A 栋右门扇停在 `y=10.174`（门扇外沿 10.41 + 车半长 0.225 ≈ 10.185），A 栋 0.90 m 门洞通行终点 `y=11.406`
  - 回归：Classic 全链路 `pass=true`、校园碰撞 `pass=true`；性能实测 RTF≈0.960、`/scan`≈9.6 Hz、相机≈17.1 Hz；`map.world` 仍 266 include、全部 79 个模型 `gz sdf -k` 通过
  - 截图：`humble_scene_door_a/b/c.png`、`humble_scene_warehouse.png`、`humble_scene_b_east.png` 等已按新场景重拍；Jazzy 对应新细节截图为 `scene_loading_dock.png`、`scene_warehouse_east_door.png`、`scene_lower_b_north.png`、`scene_c_east_awning.png`
- **第二批校园细节实测（2026-12-21，初版；部分落点/充电桩已在后续摆放整改中调整或移除）**：
  - 细节：8 路灯道旗、3 车位限位器、3 个车位编号贴片、2 个充电桩、4 球场角旗、1 记分牌、1 看台长椅遮阳棚、东岸木栈桥 1 座、救生圈架 1 个、岸桩 3 根、粉/白睡莲 8 株、三向指路立牌 3 个、A/B/C/仓储/B2 地面区域标识 5 处；`campus_scene` 仍为 9 个 OBJ 分组/9 个材质，约 24.7k 三角形；Classic 图集材质正常显示全部新贴片（无 PBR 混入）
  - 碰撞：`campus_scene/model.sdf` 简化碰撞增至 **433 个 box**（+74）；Classic 实测撞充电桩停在 `x=24.9599`、撞 C 广场指路牌停在 `y=-1.6713`；平面车位编号/地面区域标识不加碰撞
  - 回归：Classic 全链路 `pass=true`、校园碰撞 `pass=true`；性能实测 RTF≈0.898、`/scan`≈9.0 Hz、相机≈24.2 Hz；`map.world` 仍 266 include、全部 79 个模型 `gz sdf -k` 通过
  - 截图：`humble_scene_batch2_lamp_banner.png`、`humble_scene_batch2_parking.png`、`humble_scene_batch2_scoreboard.png`、`humble_scene_batch2_field_flag.png`、`humble_scene_batch2_bench_canopy.png`、`humble_scene_batch2_lake_pier.png`、`humble_scene_batch2_lifebuoy.png`、`humble_scene_batch2_wayfind.png`、`humble_scene_batch2_wayfind_lake.png`、`humble_scene_batch2_wayfind_south.png`、`humble_scene_batch2_lily.png`；地面标识俯视核验 `batch2_floor_overlay.png`
- **第三批室内家具/仓储陈设/场地标线实测（2026-12-21，初版；落点/虚线与售货机已在后续摆放整改中更新）**：
  - 细节：4 张桌、9 把椅、2 个凳、1 个书架、3 个柜；仓库托盘车 1 辆、木箱堆 1 组、壁挂灭火器柜 1 个、暂存区地贴 1 处、黄色地面虚线 17 段；运动场 1–4 道次号 4 个；售货机 1 台、分类垃圾桶 1 个；`campus_scene` 仍为 9 个 OBJ 分组/9 个材质，约 26.6k 三角形；Classic 图集材质正常显示书架/售货机/灭火器/暂存区/道次号新贴片（无 PBR 混入）
  - 碰撞：`campus_scene/model.sdf` 简化碰撞增至 **457 个 box**（+24）；Classic 实测撞售货机停在 `x=17.5751`（理论≈17.565）；平面暂存区/虚线/道次号贴片不加碰撞
  - 回归：Classic 全链路 `pass=true`、校园碰撞 `pass=true`；性能实测 RTF≈0.974、`/scan`≈9.7 Hz、相机≈25.4 Hz；`map.world` 仍 266 include、全部 79 个模型 `gz sdf -k` 通过
  - 截图：`humble_scene_batch3_a_room.png`、`humble_scene_batch3_b_office.png`、`humble_scene_batch3_b_cabinet.png`、`humble_scene_batch3_c_lab.png`、`humble_scene_batch3_c_cabinet.png`、`humble_scene_batch3_b2_room.png`、`humble_scene_batch3_b2_cabinet.png`、`humble_scene_batch3_warehouse_staging.png`、`humble_scene_batch3_warehouse_fire.png`、`humble_scene_batch3_warehouse_hatch.png`、`humble_scene_batch3_warehouse_crates.png`、`humble_scene_batch3_track_lanes.png`、`humble_scene_batch3_vending.png`、`humble_scene_batch3_bin.png`
- **摆放逻辑整改实测（2026-12-21 后续，当前生效落点）**：
  - 整改：售货机由 C 广场车行道移入 C 栋门厅靠南墙 `(18.15, 0.655, 180°)`；删除 2 个 EV 充电桩与跨路岸桩 #3；救生圈改为栈桥北侧护栏挂板；湖西指路牌移到湖西北岸桥头草地 `(-2.35, 8.25)`、南侧指路牌移到下层 B 北入口步道旁草地 `(5.65, -9.65)`；垃圾桶移到长椅/遮阳棚旁 `(-15.35, 4.15)`；仓库暂存区/托盘车/木箱堆集中到装卸门西侧 `(-20.4/-19.65/-20.95, -13.55)`，删除 17 段重复黄色虚线；室内书架/柜与 B 办公桌椅贴墙布置；5 处地面标识保留
  - 统计/碰撞：`campus_scene` 仍为 9 个 OBJ 分组/9 个材质，总三角形 26,424；简化碰撞 **452 个 box**；Classic 无 PBR 混入；`door_clearance=pass` 与碰撞盒门洞净空断言通过
  - Classic 回归：全链路 `pass=true`（forward odom≈0.787、turn yaw≈0.699）；校园碰撞/性能 `pass=true`（树/看台/厢式车碰撞均通过）；撞室内售货机停在 `x=18.1518, y=1.1300`（理论≈1.13）；性能实测 RTF≈0.836、`/scan`≈8.4 Hz、相机≈15.0 Hz；`map.world` 仍 266 include、全部 79 个模型 `gz sdf -k` 通过
  - Jazzy 同步回归：全链路与校园碰撞/性能 `pass=true`（RTF≈0.417、`/scan`≈4.2 Hz、相机≈12.1 Hz）；撞室内售货机停在 `x=18.15, y=1.13`
  - 截图：`humble_scene_batch3_vending.png`（室内门厅）、`humble_scene_batch2_lifebuoy.png`（栈桥挂板）、`humble_scene_batch2_parking.png`（无充电桩）、`humble_scene_batch2_wayfind_lake.png`、`humble_scene_batch2_wayfind_south.png`、`humble_scene_batch3_bin.png`（看台长椅旁）、`humble_scene_batch3_warehouse_staging.png`（装卸门西侧暂存区）及 `humble_scene_batch3_a_room/b_office/b_cabinet/c_lab/c_cabinet/b2_room/b2_cabinet/warehouse_fire/warehouse_hatch/warehouse_crates/track_lanes.png`
- **后续视觉细节增强实测（2026-12-21 后续）**：
  - 细节：A 栋墙挂投影幕/挂钟/绿植与会议桌笔记本；B 栋公告栏/挂钟/饮水机与桌面显示器/键盘/鼠标/主机/文件；C 栋实验室安全板/挂钟/显示器/显微镜/试管架与废液桶；B2 白板/挂钟/演讲台/绿植；仓库打包台纸箱 2 个、钢桶 2 只、装卸门防撞柱 2 根与警示门槛、墙挂安全板；C 西侧草坪 3 根旗杆彩旗；东岸栈桥旁小木船；`campus_scene` 仍为 9 个 OBJ 分组/9 个材质，总三角形 28,382，图集新增 10 个贴片；Classic 图集材质显示正常（无 PBR 混入）
  - 碰撞：新增 36 个简化碰撞（452→**488 个 box**），新增碰撞与既有及彼此两两无重叠；`door_clearance=pass`、门洞净空断言通过
  - Classic 回归：全链路 `pass=true`（forward odom≈0.816、turn yaw≈0.732）；校园碰撞 `pass=true`；性能实测 RTF≈0.887、`/scan`≈8.7 Hz、相机≈19.6 Hz；撞室内售货机停 `(18.1489,1.1301)`；撞仓库防撞柱停 `y=-13.9322`；`map.world` 仍 266 include、79 个模型 `gz sdf -k` 通过
  - Jazzy 同步回归：全链路与校园碰撞/性能 `pass=true`（RTF≈0.344、`/scan`≈3.5 Hz、相机≈9.9 Hz）；撞售货机 `(18.15,1.13)`、撞防撞柱 `y=-13.93`
  - 截图：`humble_scene_batch4_a_screen/a_table/a_plant.png`、`b_desk/b_cabinet.png`、`c_equip.png`、`b2_front/b2_corner.png`、`wh_packing/wh_drums/wh_dock/wh_safety.png`、`flags/boat.png`；`humble_scene_batch3_a_room/b_office/c_lab/b2_room.png` 等同步重拍
- **建模精度优化（Batch 0–6）实测（详见 `docs/建模精度优化方案.md`）**：
  - 程序化几何/室内/仓库/建筑外壳/室外湖面：新增倒角盒、回转/放样、型材挤出与平滑法线工具，升级室内桌椅/书架/柜/设备/绿植、仓库托盘车/木箱/灭火器柜/钢桶/防撞柱/打包台、建筑窗台/窗楣/中梃/雨棚/卷帘门/落水管/空调格栅/百叶/壁柱/隅柱、旗杆波浪旗/放样木船/栈桥/指路牌等；Classic 同步生成，`campus_scene` **51,922 三角形**、仍 9 OBJ / 9 材质、**488 个碰撞盒（XML 与 HEAD 逐项一致）**、`door_clearance=pass`、`max_z=2.57`、`high_h_area≈216.1–216.2 m²`，无 PBR 泄漏
  - 货物与货架：8 类货物分角色网格视觉 + 5 套多色配色（`CARGO_COLORWAYS`），8 类货物 176–484 三角形（平均 305，112 实例 34,160），`shelf_2tier` 552 三角形（14 实例），40 货物/112 include/14 货架；46 个货物/货架 SDF 的碰撞、惯性、`static`、模型名与落点与 HEAD 一致（物理签名不变）
  - 独立模型：22 个 Blender 模型合计 **24,844 三角形**（树 996/株平滑树冠、灌木 480、轿车 2,040/厢式车 2,104、湖亭 1,972、看台 1,272、高杆灯 1,216、野餐桌 1,400、长椅 1,072、车架 1,304、花箱 816、垃圾桶 1,360、盆栽 812、路灯 768、托盘 1,536、打包台 1,912、圆凳 636、岸石 180、芦苇 536、睡莲 732、球门 704）
  - 碰撞校准：`log/collision_audit.py` 审计 79 模型/581 碰撞体并输出 `log/verify/collision_audit_batch6.json`；湖岸礁石几何收进 0.60×0.42×0.30 规格、碰撞圆柱调整为半径 0.29/高 0.30；看台脚板与后栏杆收进规格；其余保持语义型简化碰撞（树干/灯杆/软植被/高处檐口/台面纸箱），双包碰撞签名哈希一致
  - 贴图：`campus_scene_atlas.png` 2048×1024→**4096×2048**（`ScaledDraw` 2× 矢量重绘 57 图块 + 7 标识，保留逻辑 UV 版面，`facade_details.obj` 447 面/1,788 UV 索引及范围有效）；`campus_map_v3.png` 2560×1696→**3840×2560**（底图保边放大 + 1.5× 矢量叠加）；图集 256,137 B、地面 13,104,444 B，双包字节一致
  - 静态/一致性：两包各 79 个模型 `gz sdf -k` 通过、`map.world` 266 include（Jazzy 包 `map.sdf`/`map.world` 各 266 include）、Classic 无 PBR 泄漏；`build_campus_scene.py`/`build_campus_props.py`/`spec.py`/Blender 建模脚本双包字节一致，场景 9 OBJ 行数一致（坐标差≤1e-4）；`campus_scene` 零退化面/零法线/索引与 UV 均有效
  - 最终回归：Humble（Classic 11 + Xvfb）全链路 `pass=true`（forward≈0.856、turn≈0.670）、校园碰撞 `pass=true`（看台停 y=4.6349、厢式车 x=23.6189、树 y=-0.0150）、撞售货机 `(18.1511,1.13004)`、撞防撞柱 `(-15.1487,-13.9321)`；性能 RTF≈0.924、`/scan`≈9.2 Hz、相机≈19.8 Hz（RTF ≥0.75）；Jazzy 同步全链路/校园碰撞 `pass=true`（forward≈0.520、turn≈0.478、RTF≈0.439、`/scan`≈4.5 Hz、相机≈11.2 Hz，满足相对基线 15%/85% 门限）
  - 验收截图：Humble `log/verify/final_humble/`、Jazzy `log/verify/final_jazzy/`（A/B/C/B2 室内、任务 3 货架两层/4 件、打包台/钢桶/装卸门/防撞柱、湖滨栈桥/木船/旗帜/指路牌/垃圾桶、停车区/看台/球门/高杆灯/树木）；锐度对比 `log/verify/batch5_tmp/atlas_sharpness_compare.png`、`ground_compare_road.png`
