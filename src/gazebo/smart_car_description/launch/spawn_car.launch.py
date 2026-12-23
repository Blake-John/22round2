import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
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
import xacro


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
    """Optionally force Gazebo/Ogre onto the NVIDIA dGPU (see Jazzy twin)."""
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


def generate_launch_description():
    pkg_path = get_package_share_directory('smart_car_description')
    xacro_file = os.path.join(pkg_path, 'urdf', 'smart_car.urdf.xacro')
    controller_config = os.path.join(pkg_path, 'config', 'ackermann_controllers.yaml')

    # 可配置参数（默认值保持原有行为）
    world = LaunchConfiguration('world')
    spawn_x = LaunchConfiguration('x')
    spawn_y = LaunchConfiguration('y')
    spawn_z = LaunchConfiguration('z')
    spawn_yaw = LaunchConfiguration('yaw')
    gui = LaunchConfiguration('gui')

    declare_world = DeclareLaunchArgument(
        'world',
        default_value=os.path.join(pkg_path, 'worlds', 'map.world'),
        description='Full path to the world file to load'
    )
    declare_x = DeclareLaunchArgument(
        'x', default_value='-6.57',
        description='Initial x position. Default is the center of the base road '
                    'connector around (-6.57, -13.5)'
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
        description='Start Gazebo Classic GUI (false = gzserver headless)'
    )
    declare_gpu = DeclareLaunchArgument(
        'gpu', default_value='auto',
        description='GPU GL offload: auto (default), force, or off'
    )

    doc = xacro.process_file(xacro_file)
    robot_desc = doc.toxml()

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        parameters=[{'robot_description': robot_desc, 'use_sim_time': True}]
    )

    # 控制器 odometry 先发 /odom_raw；本节点补正 pose/twist 协方差后发 /odom。
    # 兼容 ros-humble-steering-controllers-library 2.54.1 的 pose 协方差为 0 的上游 bug。
    odom_covariance_relay = Node(
        package='smart_car_description',
        executable='odom_covariance_relay.py',
        parameters=[controller_config, {'use_sim_time': True}],
        output='screen'
    )

    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([
            os.path.join(get_package_share_directory('gazebo_ros'),
                         'launch', 'gazebo.launch.py')
        ]),
        launch_arguments={
            'world': world,
            'gui': gui,
            'verbose': 'true'
        }.items()
    )

    pedestrian_patrol = Node(
        package='smart_car_description',
        executable='pedestrian_patrol.py',
        parameters=[{'use_sim_time': True}],
        output='screen'
    )

    # 在 Gazebo 中生成机器人
    spawn_entity = Node(
        package='gazebo_ros',
        executable='spawn_entity.py',
        arguments=['-topic', 'robot_description',
                   '-entity', 'smart_car',
                   '-x', spawn_x, '-y', spawn_y, '-z', spawn_z,
                   '-Y', spawn_yaw],
        output='screen'
    )
    # 使用 spawner 加载 joint_state_broadcaster
    load_joint_state_broadcaster = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['joint_state_broadcaster'],
        output='screen'
    )

    # 使用 spawner 加载 ackermann_steering_controller，并传入参数文件
    load_ackermann_controller = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['ackermann_steering_controller',
                   '--param-file', controller_config],
        output='screen'
    )

    # 生成机器人后先等待 /clock 连续递增且为正，再激活控制器，
    # 避免启动瞬间 joint_states 时间戳回退触发 robot_state_publisher 警告。
    wait_for_clock = Node(
        package='smart_car_description',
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

    return LaunchDescription([
        declare_world,
        declare_x,
        declare_y,
        declare_z,
        declare_yaw,
        declare_gui,
        declare_gpu,
        OpaqueFunction(function=_configure_gpu),
        gazebo,
        robot_state_publisher,
        odom_covariance_relay,
        spawn_entity,
        load_controllers,
        load_controllers_after_clock,
        pedestrian_patrol,
    ])
