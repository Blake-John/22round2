"""启动 Gazebo Sim（gz-sim 8）并生成 smart_car 模型。

对应 Gazebo Classic 版本的 launch/spawn_car.launch.py，主要变化：

  1. gazebo_ros/gazebo.launch.py  ->  ros_gz_sim/gz_sim.launch.py
  2. gazebo_ros/spawn_entity.py   ->  ros_gz_sim/create
  3. 模型资源路径由 <export><gazebo_ros gazebo_model_path> 改为
     GZ_SIM_RESOURCE_PATH 环境变量
  4. gz-sim 的传感器话题是 gz transport 话题，需要用 ros_gz_bridge 转成 ROS 话题
  5. controller_manager spawner 的 --param-file 改名为 -p
"""

import os
import signal
import time

# run_judge:=true 会 Include 独立包 smart_car_judge 的判分节点（混合式判分，
# 计时基准 = gz 仿真秒）。默认 false，主线保持「只跑车」的纯净；判分包未安装
# 时只发一条日志警告，不影响主线启动。见下方 _include_judge()。

import xacro
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    AppendEnvironmentVariable,
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    LogInfo,
    OpaqueFunction,
    RegisterEventHandler,
    SetEnvironmentVariable,
)
from launch.event_handlers import OnProcessExit
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def _cleanup_stale_gazebo(context, *args, **kwargs):
    """Stop leftover gz-sim processes on the same GZ transport partition.

    When a previous terminal/launcher dies abruptly (or a GUI is closed in an
    unusual way), an orphan `gz sim server` can survive. It keeps the old
    world state and makes the next launch show the car at its previous pose
    (or fail to activate controllers). Clean only processes whose GZ_PARTITION
    matches this launch, and skip with cleanup:=false.
    """
    mode = LaunchConfiguration('cleanup').perform(context).strip().lower()
    if mode in ('false', '0', 'no', 'off'):
        return [LogInfo(msg='[spawn_car] cleanup=off: keeping existing Gazebo processes')]
    partition = os.environ.get('GZ_PARTITION', '')
    current = {os.getpid(), os.getppid()}
    stale = []
    for entry in os.listdir('/proc'):
        if not entry.isdigit():
            continue
        pid = int(entry)
        if pid in current:
            continue
        try:
            raw = open(f'/proc/{pid}/cmdline', 'rb').read().split(b'\0')
            argv = [x.decode(errors='ignore') for x in raw if x]
            if not argv:
                continue
            head = argv[0].strip()
            tokenized = (
                os.path.basename(head) == 'gz' and len(argv) >= 2 and argv[1] == 'sim'
            )
            # gz-sim sets its process title to a single argv[0] like
            # "gz sim server" / "gz sim gui" (not separate argv tokens).
            titled = head == 'gz sim' or head.startswith('gz sim ')
            if not (tokenized or titled):
                continue
            env_raw = open(f'/proc/{pid}/environ', 'rb').read().split(b'\0')
            env_map = {}
            for item in env_raw:
                if b'=' in item:
                    key, value = item.decode(errors='ignore').split('=', 1)
                    env_map[key] = value
            if env_map.get('GZ_PARTITION', '') != partition:
                continue
            stale.append((pid, ' '.join(argv)[:100]))
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
    if not stale:
        return []
    for pid, _ in stale:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    deadline = time.monotonic() + 2.0
    remaining = [pid for pid, _ in stale]
    while remaining and time.monotonic() < deadline:
        time.sleep(0.1)
        remaining = [pid for pid in remaining if os.path.exists(f'/proc/{pid}')]
    for pid in remaining:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    detail = ', '.join(f'{pid} ({cmd})' for pid, cmd in stale)
    return [LogInfo(
        msg=f'[spawn_car] cleaned stale Gazebo process(es) on GZ_PARTITION='
            f'"{partition}": {detail}'
    )]


def _find_nvidia_egl_vendor():
    """Locate the NVIDIA EGL vendor JSON (Ubuntu / Debian / NVIDIA container layouts)."""
    candidates = []
    for base in ('/usr/share/glvnd/egl_vendor.d', '/etc/glvnd/egl_vendor.d'):
        if os.path.isdir(base):
            for fn in sorted(os.listdir(base)):
                if fn.endswith('.json') and 'nvidia' in fn.lower():
                    candidates.append(os.path.join(base, fn))
    return candidates[0] if candidates else None


def _configure_gpu(context, *args, **kwargs):
    """Optionally force Gazebo/Ogre2 onto the NVIDIA dGPU.

    auto   - enable only when /dev/nvidia0 is visible and NVIDIA EGL config exists
    force  - enable unconditionally (set gpu:=force on a hybrid-GPU host)
    off    - leave environment untouched (software / no-GPU debugging)
    """
    mode = LaunchConfiguration('gpu').perform(context).strip().lower()
    if mode in ('off', '0', 'false', 'no', 'none'):
        return [LogInfo(msg='[spawn_car] gpu=off: keeping current GL render environment')]

    has_nvidia_dev = os.path.exists('/dev/nvidia0')
    egl_vendor = _find_nvidia_egl_vendor()
    if mode in ('auto', ''):
        if not has_nvidia_dev:
            return [LogInfo(
                msg='[spawn_car] gpu=auto: /dev/nvidia0 not visible; keeping current GL '
                    'environment (use gpu:=force on a hybrid-GPU host)'
            )]
        if egl_vendor is None:
            return [LogInfo(
                msg='[spawn_car] gpu=auto: /dev/nvidia0 found but NVIDIA EGL vendor config '
                    'missing; keeping current GL environment'
            )]
    elif mode not in ('force', '1', 'true', 'on', 'nvidia'):
        return [LogInfo(
            msg=f'[spawn_car] unknown gpu mode "{mode}" (expected auto/force/off); '
                'keeping current GL environment'
        )]

    actions = [
        LogInfo(msg='[spawn_car] GPU offload enabled for Gazebo/Ogre2 '
                    f'(mode={mode}, egl_vendor={egl_vendor or "auto"})'),
        SetEnvironmentVariable('__NV_PRIME_RENDER_OFFLOAD', '1'),
        SetEnvironmentVariable('__GLX_VENDOR_LIBRARY_NAME', 'nvidia'),
        SetEnvironmentVariable('LIBGL_ALWAYS_SOFTWARE', '0'),
    ]
    if egl_vendor:
        actions.append(SetEnvironmentVariable(
            '__EGL_VENDOR_LIBRARY_FILENAMES', egl_vendor
        ))
    return actions


def _launch_gz_sim(context, *args, **kwargs):
    """根据 gui 参数决定是否启动客户端。"""
    ros_gz_sim_pkg = get_package_share_directory('ros_gz_sim')
    world = LaunchConfiguration('world').perform(context)
    gui = LaunchConfiguration('gui').perform(context).lower() in ('true', '1', 'yes')

    # -r 立即运行；-s 仅服务端（无 GUI）；-v3 日志级别
    # --gui-config 锁定初始视角：gz-sim 会记住上次退出的视角并覆盖 world 里的
    # <gui><camera>，导致每次启动看到的画面都不一样，容易误判成"车没生成"。
    if gui:
        gui_cfg = os.path.join(
            get_package_share_directory('smart_car_description_jazzy'),
            'config', 'gui.config'
        )
        parts = ['-r', '-v3', '--gui-config', gui_cfg, world]
    else:
        parts = ['-r', '-s', '-v3', world]
    gz_args = ' '.join(parts)

    return [
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(ros_gz_sim_pkg, 'launch', 'gz_sim.launch.py')
            ),
            launch_arguments={
                'gz_args': gz_args,
                'on_exit_shutdown': 'true',
            }.items(),
        )
    ]


def generate_launch_description():
    pkg_path = get_package_share_directory('smart_car_description_jazzy')
    xacro_file = os.path.join(pkg_path, 'urdf', 'smart_car.urdf.xacro')
    controller_config = os.path.join(pkg_path, 'config', 'ackermann_controllers.yaml')
    worlds_path = os.path.join(pkg_path, 'worlds')

    # 可配置参数（默认值与 Gazebo Classic 版保持一致）
    world = LaunchConfiguration('world')
    spawn_x = LaunchConfiguration('x')
    spawn_y = LaunchConfiguration('y')
    spawn_z = LaunchConfiguration('z')
    spawn_yaw = LaunchConfiguration('yaw')

    declare_world = DeclareLaunchArgument(
        'world',
        default_value=os.path.join(worlds_path, 'map.sdf'),
        description='Full path to the world file to load'
    )
    declare_x = DeclareLaunchArgument(
        'x', default_value='-6.57',
        description='Initial x position. Default is the center of the base road '
                    'connector around (-6.57, -13.5); (0,0) has only 0.30 m wall '
                    'clearance and the car gets stuck between lake-side walls'
    )
    declare_y = DeclareLaunchArgument(
        'y', default_value='-13.5',
        description='Initial y position (inside the 1.0 m base circle around -6,-13.5)'
    )
    declare_z = DeclareLaunchArgument(
        'z', default_value='0.0',
        description='Initial z position of the car (0.0: tyre bottoms already rest on ground z=0; '
                    'base_footprint is defined at the tyre contact plane)'
    )
    declare_yaw = DeclareLaunchArgument(
        'yaw', default_value='1.5708',
        description='Initial yaw in radians (default +90 deg: along the N-S road, northbound)'
    )
    declare_gui = DeclareLaunchArgument(
        'gui', default_value='true',
        description='Start the Gazebo Sim GUI (false = server only / headless)'
    )
    declare_gpu = DeclareLaunchArgument(
        'gpu', default_value='auto',
        description='GPU GL offload: auto (default), force, or off'
    )
    declare_cleanup = DeclareLaunchArgument(
        'cleanup', default_value='true',
        description='Stop leftover gz-sim processes on the same GZ_PARTITION before launch'
    )
    # 判分节点（独立包 smart_car_judge）：随主线一起可选启动。
    # 用 IncludeLaunchDescription 组合，判分包不产生编译/运行硬依赖；
    # 默认 false，保持主线"只跑车"的纯净；考核时 run_judge:=true 打开。
    declare_run_judge = DeclareLaunchArgument(
        'run_judge', default_value='false',
        description='true = 同时启动混合式判分节点（smart_car_judge）'
    )

    # gz-sim 通过 GZ_SIM_RESOURCE_PATH 解析 model:// 资源，
    # 替代 Classic 的 <export><gazebo_ros gazebo_model_path>
    set_gz_resource_path = AppendEnvironmentVariable(
        'GZ_SIM_RESOURCE_PATH', worlds_path
    )

    # 处理 xacro。$(find smart_car_description_jazzy) 在此处展开为绝对路径，
    # 因为 gz_ros2_control 自身不会展开 $(find)。
    doc = xacro.process_file(xacro_file)
    robot_desc = doc.toxml()

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        parameters=[{
            'robot_description': robot_desc,
            'use_sim_time': True,
        }],
        output='screen'
    )

    # gz-sim 世界（gui 与否在 OpaqueFunction 里决定）
    gazebo = OpaqueFunction(function=_launch_gz_sim)


    # 在 gz-sim 中生成实体。
    # -topic robot_description 直接读取 robot_state_publisher 发布的 URDF，
    # 由 sdformat 内部完成 URDF -> SDF 转换。
    spawn_entity = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=['-topic', 'robot_description',
                   '-entity', 'smart_car',
                   '-x', spawn_x, '-y', spawn_y, '-z', spawn_z,
                   '-Y', spawn_yaw],
        output='screen'
    )

    # gz <-> ROS 话题桥接
    # 传感器在 URDF 中已指定 ROS 风格话题名，但仍需 bridge 完成消息类型转换
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
            '/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan',
            '/camera/image_raw@sensor_msgs/msg/Image[gz.msgs.Image',
            '/camera/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo',
            # IMU：由 world 里的 **gz-sim-imu-system** 插件发布（注意不是
            # sensors-system，它不覆盖 IMU），这里桥到 sensor_msgs/Imu。
            # URDF 里 <ros2_control><sensor name="imu"> 只是给控制器内部
            # 状态接口用，**不会**自动在 ROS 侧生成话题 —— 两件事都要做。
            '/imu/data@sensor_msgs/msg/Imu[gz.msgs.IMU',
        ],
        parameters=[{'use_sim_time': True}],
        output='screen'
    )

    # Twist -> TwistStamped 转换
    # 控制器只订阅 TwistStamped，而 teleop / Nav2 发标准 Twist。
    # 转换后：外部照常发 /cmd_vel (Twist)，控制器从 /cmd_vel_stamped 收指令。
    twist_relay = Node(
        package='smart_car_description_jazzy',
        executable='twist_to_twist_stamped.py',
        parameters=[{
            'use_sim_time': True,
            'input_topic': '/cmd_vel',
            'output_topic': '/cmd_vel_stamped',
            'frame_id': 'base_footprint',
            'timeout': 0.5,
        }],
        output='screen'
    )

    # 10 名动态行人：确定性闭环巡逻（不依赖 TrajectoryFollower 物理推力）
    pedestrian_patrol = Node(
        package='smart_car_description_jazzy',
        executable='pedestrian_patrol_gz.py',
        parameters=[{
            'use_sim_time': True,
            'speed_mps': 0.42,
            'rate_hz': 10.0,
            'world_name': 'map',
        }],
        output='screen'
    )

    load_joint_state_broadcaster = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['--switch-timeout', '30', 'joint_state_broadcaster'],
        output='screen'
    )

    # Jazzy 的 spawner 使用 -p/--param-file
    load_ackermann_controller = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['--switch-timeout', '30',
                   'ackermann_steering_controller',
                   '-p', controller_config],
        output='screen'
    )

    # 生成机器人后先等待 /clock 连续递增且为正，再激活控制器，
    # 避免启动瞬间 joint_states 时间戳回退触发 robot_state_publisher 警告。
    wait_for_clock = Node(
        package='smart_car_description_jazzy',
        executable='wait_for_clock.py',
        name='wait_for_clock',
        output='screen'
    )

    load_controllers = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=spawn_entity,
            on_exit=[wait_for_clock]
        )
    )
    load_controllers_after_clock = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=wait_for_clock,
            on_exit=[load_joint_state_broadcaster,
                     load_ackermann_controller]
        )
    )

    # 条件组合判分节点：run_judge:=true 才 Include judge.launch.py。
    # 用 OpaqueFunction 延迟到 launch 执行期解析，避免判分包未安装时
    # 在 generate_launch_description 阶段就抛 PackageNotFoundError。
    def _include_judge(context, *args, **kwargs):
        if LaunchConfiguration('run_judge').perform(context).lower() not in ('true', '1', 'yes'):
            return []
        try:
            judge_launch = os.path.join(
                get_package_share_directory('smart_car_judge'),
                'launch', 'judge.launch.py')
        except Exception:
            # 判分包未安装：只警告，不影响主线启动
            return [LogInfo(msg='[spawn_car] run_judge=true 但 smart_car_judge 未安装，跳过判分节点')]
        return [
            LogInfo(msg='[spawn_car] 启动混合式判分节点（计时基准 = gz 仿真时间）'),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(judge_launch),
                launch_arguments={'run_judge': 'true',
                                  'use_sim_time': 'true'}.items(),
            ),
        ]

    include_judge = OpaqueFunction(function=_include_judge)

    return LaunchDescription([
        declare_world,
        declare_x,
        declare_y,
        declare_z,
        declare_yaw,
        declare_gui,
        declare_gpu,
        declare_cleanup,
        declare_run_judge,
        OpaqueFunction(function=_cleanup_stale_gazebo),
        set_gz_resource_path,
        OpaqueFunction(function=_configure_gpu),
        gazebo,
        robot_state_publisher,
        spawn_entity,
        bridge,
        twist_relay,
        pedestrian_patrol,
        load_controllers,
        load_controllers_after_clock,
        include_judge,
    ])
